"""Shared evidence I/O and fixed author invocation, without candidate imports."""
from datetime import datetime, timezone, timedelta
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/servois2-history-v1/2026-12-03'
PRIOR = ROOT / 'results/n2-host-v1/2026-12-03'
SV2 = ROOT / 'results/servois2-multievent-v1/2026-12-03'
sys.path.insert(0, str(ROOT / 'experiments/servois2-multievent-v1'))
spec = importlib.util.spec_from_file_location('sv3_author_support', ROOT / 'experiments/servois2-multievent-v1/run.py')
author = importlib.util.module_from_spec(spec); sys.modules[spec.name] = author; spec.loader.exec_module(author)
sha, save, encode = author.sha, author.save, author.encode


def decode(value):
    if isinstance(value, dict):
        if set(value) == {'$q'}: return Fraction(*value['$q'])
        return {k: decode(v) for k, v in value.items()}
    if isinstance(value, list): return [decode(v) for v in value]
    return value


def read(path): return decode(json.loads(path.read_text(encoding='utf-8')))


def key(value): return json.dumps(encode(value), sort_keys=True, separators=(',', ':'))


def freeze(stage, data, modules=(), runtime=None):
    receipt = read(PRIOR / 'delivery-verification.json')
    lock_path = PRIOR / 'native/plan.lock.json'
    assert sha(lock_path) == receipt['artifacts'][lock_path.relative_to(ROOT).as_posix()]
    prior = read(lock_path)
    for p, h in prior['sources'].items(): assert sha(ROOT / p) == h, p
    paths = {ROOT / p for p in prior['sources']}
    paths.update(p for p in HERE.iterdir() if p.suffix in {'.py', '.md'})
    pending = [m for m in list(sys.modules.values()) if isinstance(m, ModuleType)] + list(modules)
    visited = set()
    while pending:
        m = pending.pop()
        if id(m) in visited: continue
        visited.add(id(m)); location = getattr(m, '__file__', None)
        if not location: continue
        path = Path(location).resolve()
        if ROOT / 'experiments' not in path.parents or path.suffix != '.py': continue
        paths.add(path)
        pending.extend(v for v in vars(m).values() if isinstance(v, ModuleType))
    folder = OUT / stage; folder.mkdir(parents=True, exist_ok=False)
    save(folder / 'inputs.json', data); sources = {}
    for path in sorted(paths):
        relative = path.relative_to(ROOT); target = folder / 'snapshot' / relative
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(path.read_bytes())
        sources[relative.as_posix()] = sha(path)
    save(folder / 'plan.lock.json', dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        sources=sources, inputs_sha256=sha(folder / 'inputs.json'), runtime=runtime,
        python=sys.version, executable=sys.executable, prior_receipt=sha(PRIOR / 'delivery-verification.json'),
        sv2_receipt=sha(SV2 / 'delivery-verification.json'), dependency_path=prior['dependency_path'], dependency=prior['dependency']))
    return folder


def verify_snapshot(folder):
    lock = read(folder / 'plan.lock.json')
    assert sha(folder / 'inputs.json') == lock['inputs_sha256']
    for p, h in lock['sources'].items(): assert sha(ROOT / p) == sha(folder / 'snapshot' / p) == h, p
    for p, h in lock['dependency']['files'].items(): assert sha(ROOT / lock['dependency_path'] / p) == h, p
    return lock


def prefix_reference(compiler, prefix, oracle):
    q = compiler.query
    history = [e for e in q['history'] if e['id'] in prefix]
    proposals = [compiler.events[k] for k in prefix if k not in compiler.history_ids]
    result = oracle.assess(initial=q['initial'], history=history, proposals=proposals, edges=list(zip(prefix, prefix[1:])))
    assert result['status'] in {'SAFE', 'CONFLICT'}, result
    return result
