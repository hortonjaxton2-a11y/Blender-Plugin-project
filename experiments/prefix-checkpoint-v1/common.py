"""IS1 source/input snapshots, exact result codec, and immutable provenance."""
from datetime import datetime, timezone, timedelta
import hashlib
import importlib.util
from pathlib import Path
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/prefix-checkpoint-v1/2026-12-04'
PRIOR = ROOT / 'results/multievent-host-v1/2026-12-03/delivery-verification.json'
CONTRACT = 'HC2-M1-unbounded-same-value-binding-v1'
sys.path.insert(0, str(ROOT / 'experiments/multievent-scale-v1'))
import me_summary as baseline
import me_oracle as oracle
import me_cases
spec = importlib.util.spec_from_file_location('is1_codec', ROOT / 'experiments/semantic-v2/codec.py')
codec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(codec)
encode, decode = codec.encode, codec.decode


def read(path):
    return decode(Path(path).read_text(encoding='utf-8'))


def save(path, value):
    Path(path).write_text(encode(value) + '\n', encoding='utf-8')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def semantic(result):
    return {k: v for k, v in result.items() if k != 'work'}


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def freeze(stage, inputs):
    receipt = read(PRIOR)
    for p, h in receipt['artifacts'].items():
        assert sha(ROOT / p) == h, p
    folder = OUT / stage
    folder.mkdir(parents=True, exist_ok=False)
    save(folder / 'inputs.json', inputs)
    paths = set(HERE.glob('*.py')) | set(HERE.glob('*.md'))
    pending = list(sys.modules.values())
    seen = set()
    while pending:
        module = pending.pop()
        if not isinstance(module, ModuleType) or id(module) in seen:
            continue
        seen.add(id(module))
        location = getattr(module, '__file__', None)
        if not location:
            continue
        path = Path(location).resolve()
        if ROOT / 'experiments' in path.parents and path.suffix == '.py':
            paths.add(path)
            pending.extend(v for v in vars(module).values() if isinstance(v, ModuleType))
    sources = {}
    for path in sorted(paths):
        relative = path.relative_to(ROOT)
        dest = folder / 'snapshot' / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(path.read_bytes())
        sources[relative.as_posix()] = sha(path)
    dep_path = baseline.DEPENDENCY / 'installation.lock.json'
    dep = read(dep_path)
    for p, h in dep['files'].items():
        assert sha(baseline.DEPENDENCY / p) == h, p
    save(folder / 'plan.lock.json', dict(
        created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        contract=CONTRACT, sources=sources, inputs_sha256=sha(folder / 'inputs.json'),
        prior_receipt_sha256=sha(PRIOR), python=sys.version, executable=sys.executable,
        dependency_lock=dep_path.relative_to(ROOT).as_posix(), dependency_sha256=sha(dep_path)))
    return folder
