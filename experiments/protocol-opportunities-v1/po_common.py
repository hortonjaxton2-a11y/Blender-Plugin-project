"""Pinned legacy modules, isolated imports, and stage snapshots."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/protocol-opportunities-v1/2026-12-03'
sys.path.insert(0, str(ROOT / 'experiments/active-entry-v1'))
from ae_support import bs2, read, save, encode, decode, sha, key, exact, equal, DEPENDENCY
from ae_strengthen import search
from ae_verify import check as check_evidence, groups, NEW_KINDS
sys.path.insert(0, str(HERE))

MODES = ['oc1', 'n2_lean', 'active']
planner = bs2.load('experiments/reuse-coordination-v1/planner.py', 'po1_legacy_planner')
planner.engine = bs2.model
protocol = bs2.load('experiments/reuse-coordination-v1/protocol.py', 'po1_legacy_protocol')


def freeze(stage, data):
    prior_folder = ROOT / 'results/active-entry-v1/2026-12-03'
    receipt = read(prior_folder / 'delivery-verification.json')
    prior_path = prior_folder / 'measured-strong/plan.lock.json'
    assert sha(prior_path) == receipt['artifacts'][prior_path.relative_to(ROOT).as_posix()]
    prior = read(prior_path)
    for relative, digest in prior['sources'].items(): assert sha(ROOT / relative) == digest, relative
    dep = read(DEPENDENCY / 'installation.lock.json')
    for relative, digest in dep['files'].items(): assert sha(DEPENDENCY / relative) == digest, relative
    folder = OUT / stage
    folder.mkdir(parents=True, exist_ok=False)
    save(folder / 'inputs.json', data)
    paths = {ROOT / path for path in prior['sources']}
    paths.update(path for path in HERE.iterdir() if path.suffix in {'.py', '.md'})
    pending = [module for module in list(sys.modules.values()) if isinstance(module, ModuleType)] + [bs2, planner, protocol]
    visited = set()
    while pending:
        module = pending.pop()
        if id(module) in visited: continue
        visited.add(id(module))
        location = getattr(module, '__file__', None)
        if not location: continue
        path = Path(location).resolve()
        if ROOT / 'experiments' not in path.parents or path.suffix != '.py': continue
        paths.add(path)
        pending.extend(value for value in vars(module).values() if isinstance(value, ModuleType))
    sources = {}
    for path in sorted(paths):
        relative = path.relative_to(ROOT)
        target = folder / 'snapshot' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
        sources[relative.as_posix()] = sha(path)
    save(folder / 'plan.lock.json', dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        inputs_sha256=sha(folder / 'inputs.json'), sources=sources, python=sys.version, executable=sys.executable,
        previous_receipt=sha(ROOT / 'results/servois2-multievent-v1/2026-12-03/delivery-verification.json'),
        dependency_path=DEPENDENCY.relative_to(ROOT).as_posix(), dependency=dep))
    return folder
