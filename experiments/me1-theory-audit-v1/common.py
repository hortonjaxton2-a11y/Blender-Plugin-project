"""TA1 exact codec and immutable provenance; no experimental decisions here."""
from datetime import datetime, timezone, timedelta
import hashlib
import importlib.util
from pathlib import Path
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/me1-theory-audit-v1/2026-12-04'
PRIOR = ROOT / 'results/thesis-evidence-v1/2026-12-04/delivery-verification.json'
MUTABLE = ['.research/STATE.md', 'study/research-progress-2026-11-24.md']
BACKUPS = ['.research/verification/STATE-before-2026-12-04-ta1-rev60.md',
           '.research/verification/plan-before-2026-12-04-ta1-rev60.md']
sys.path.insert(0, str(ROOT / 'experiments/multievent-scale-v1'))
spec = importlib.util.spec_from_file_location('ta1_codec', ROOT / 'experiments/semantic-v2/codec.py')
codec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(codec)
read = lambda p: codec.decode(Path(p).read_text(encoding='utf-8'))


def save(path, value):
    Path(path).write_text(codec.encode(value) + '\n', encoding='utf-8')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')


def freeze(stage, inputs):
    import me_summary
    prior = read(PRIOR)
    for p, h in prior['artifacts'].items():
        assert sha(ROOT / p) == h, p
    for p, b in zip(MUTABLE, BACKUPS):
        if not (ROOT / b).exists():
            (ROOT / b).write_bytes((ROOT / p).read_bytes())
        assert sha(ROOT / b) == prior['artifacts'][p]
    folder = OUT / stage
    folder.mkdir(exist_ok=False)
    save(folder / 'inputs.json', inputs)
    paths = set(HERE.glob('*.py')) | set(HERE.glob('*.md'))
    pending, seen = list(sys.modules.values()), set()
    while pending:
        module = pending.pop()
        if not isinstance(module, ModuleType) or id(module) in seen:
            continue
        seen.add(id(module))
        location = getattr(module, '__file__', None)
        if location:
            path = Path(location).resolve()
            if ROOT / 'experiments' in path.parents and path.suffix == '.py':
                paths.add(path)
                pending.extend(v for v in vars(module).values() if isinstance(v, ModuleType))
    sources = {}
    for path in sorted(paths):
        rel = path.relative_to(ROOT)
        dest = folder / 'snapshot' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(path.read_bytes())
        sources[rel.as_posix()] = sha(path)
    lock = me_summary.DEPENDENCY / 'installation.lock.json'
    for p, h in read(lock)['files'].items():
        assert sha(me_summary.DEPENDENCY / p) == h, p
    save(folder / 'plan.lock.json', dict(created_at=now(), sources=sources,
         inputs_sha256=sha(folder / 'inputs.json'), prior_receipt_sha256=sha(PRIOR),
         dependency_lock_sha256=sha(lock), python=sys.version, executable=sys.executable,
         z3=me_summary.z3.get_version_string()))
    return folder
