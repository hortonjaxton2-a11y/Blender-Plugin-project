"""Freeze FP1 sources/inputs, run two isolated binaries and read-only reopen checks."""
from datetime import datetime, timezone, timedelta
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/float-boundary-v1/2026-12-04/verified-final'
PRIOR = ROOT / 'results/prefix-checkpoint-v1/2026-12-04/delivery-verification.json'
sys.path.insert(0, str(ROOT / 'experiments/semantic-v2'))
from codec import encode, decode
from model import cases, EPS


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read(path):
    return decode(Path(path).read_text(encoding='utf-8'))


def save(path, value):
    Path(path).write_text(encode(value) + '\n', encoding='utf-8')


def summarize(folder):
    rows = [decode(line) for line in (folder / 'records.jsonl').read_text(encoding='utf-8').splitlines()]
    return dict(cases=len(rows), objects=sum(len(r['actual']) for r in rows),
                accepted=sum(r['accepted'] for r in rows),
                numeric_guard=sum(r['mapping_supported'] and not r['predictions']['accepted'] for r in rows),
                unsupported_mapping=sum(not r['mapping_supported'] for r in rows),
                bounds_failures=sum(not r['bounds_cover'] for r in rows),
                branch_mismatch=sum(any(not x['equal'] for x in r['branches'].values()) for r in rows),
                output_over_epsilon=sum(r['output_error'] > EPS for r in rows),
                max_output_error=max(r['output_error'] for r in rows),
                max_object_error=max(e for r in rows for e in r['errors'].values()),
                affine_max_output_error=max(r['output_error'] for r in rows if not r['branches']),
                all_bounds_cover=all(r['bounds_cover'] for r in rows),
                all_f32_equal=all(r['f32_equal'] for r in rows),
                all_simple=all(d['simple'] and d['valid'] for r in rows for d in r['drivers'].values()),
                reopened=len(read(folder / 'reopened.json')))


def main():
    for p, h in read(PRIOR)['artifacts'].items():
        assert sha(ROOT / p) == h, p
    OUT.mkdir(parents=True, exist_ok=False)
    inputs = cases()
    assert len(inputs) == 363 and len({r['name'] for r in inputs}) == 363
    save(OUT / 'inputs.json', inputs)
    sources = {}
    paths = list(HERE.glob('*.py')) + list(HERE.glob('*.md'))
    paths += [ROOT / 'experiments/semantic-v2/blender_client.py', ROOT / 'experiments/semantic-v2/codec.py']
    for path in paths:
        rel = path.relative_to(ROOT)
        dest = OUT / 'snapshot' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(path.read_bytes())
        sources[rel.as_posix()] = sha(path)
    binaries = {v: Path(f'D:/Blender/blender-{v}-windows-x64/blender.exe') for v in ['4.5.15', '5.2.3']}
    save(OUT / 'plan.lock.json', dict(
        created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(), sources=sources,
        inputs_sha256=sha(OUT / 'inputs.json'), python=sys.version,
        prior_receipt_sha256=sha(PRIOR),
        binaries={v: dict(path=str(p), sha256=sha(p)) for v, p in binaries.items()}))
    results = {}
    try:
        for version, binary in binaries.items():
            results[version] = {}
            for variant in ['default', 'identity']:
                folder = OUT / version / variant
                folder.mkdir(parents=True)
                codes = {}
                for mode in [variant, 'reopen']:
                    with (folder / f'{mode}.log').open('w', encoding='utf-8') as log:
                        proc = subprocess.run([str(binary), '--background', '--factory-startup',
                                               '--python-exit-code', '7', '--python', str(HERE / 'host.py'),
                                               '--', mode, str(folder), str(OUT / 'inputs.json')],
                                              stdout=log, stderr=subprocess.STDOUT, timeout=900,
                                              creationflags=subprocess.CREATE_NO_WINDOW)
                    codes[mode] = proc.returncode
                    save(folder / 'exit-codes.json', codes)
                    assert proc.returncode == 0, (version, mode, proc.returncode)
                    print(version, variant, mode, 'exit', proc.returncode, flush=True)
                results[version][variant] = summarize(folder)
                save(folder / 'summary.json', results[version][variant])
                if variant == 'identity':
                    assert results[version][variant]['unsupported_mapping'] == 0
                    assert results[version][variant]['accepted'] > 0
        save(OUT / 'summary.json', dict(status='pass', results=results))
        print(encode(results), flush=True)
    except Exception:
        save(OUT / 'failure.json', dict(traceback=traceback.format_exc()))
        raise


if __name__ == '__main__':
    main()
