"""Resolve TS2 inventory exceptions via read-only historical copies & WSL Ubuntu SHA-256 check."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from ts2_synthesize import ROOT, OUT, read, save, sha


def linux_hashes():
    receipt = ROOT / 'results/servois2-bridge-v1/2026-12-02/runtime-verification.json'
    expected = read(receipt)['executable_and_linked_hashes']
    base = '/mnt/c/Users/control/Desktop/Blender-Plugin-project/tools/servois2-runtime-v1/'
    paths = {}
    for p in expected:
        assert p.startswith(('/usr/lib/x86_64-linux-gnu/', 'build/servois2/', 'sysroot/usr/bin/'))
        paths[p] = p if p.startswith('/') else base + p
    code = """import hashlib,json,sys
from pathlib import Path
out={}
for key,value in json.load(sys.stdin).items():
 p=Path(value);h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 out[key]={'resolved':str(p.resolve()),'sha256':h.hexdigest()}
print(json.dumps(out,sort_keys=True))
"""
    result = subprocess.run(
        ['wsl.exe', '--distribution', 'Ubuntu', '--exec', 'python3', '-c', code],
        input=json.dumps(paths).encode(),
        capture_output=True,
        timeout=60,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    assert result.returncode == 0, result.stderr.decode('utf-16-le', errors='replace')
    actual = json.loads(result.stdout)
    return dict(
        source=receipt.relative_to(ROOT).as_posix(),
        source_sha256=sha(receipt),
        expected=expected,
        actual=actual,
        command_scope='WSL Ubuntu read-only SHA-256; no author executions',
    )


def inspect():
    inv = read(OUT / 'inventory.json')
    unknown = [x for x in inv['exceptions'] if x['status'] == 'unresolved']
    needed = {x['expected'] for x in unknown}
    paths = sorted(p for p in (ROOT / '.research/verification').rglob('*') if p.is_file())
    paths += [
        ROOT / 'experiments/incremental-baselines-v1/audit_memo.py',
        ROOT / 'results/incremental-baselines-v1/2026-11-27/delivery-verification.json',
        ROOT / 'experiments/servois2-bridge-v1/closeout.py',
        ROOT / 'results/semantic-reference/2026-11-24/cases.jsonl',
    ]
    paths += sorted(
        p for p in (ROOT / 'results/reuse-workloads-v1/2026-11-25/benchmark-with-partition/source-snapshot').rglob('*')
        if p.is_file()
    )
    found = defaultdict(list)
    for p in paths:
        h = sha(p)
        if h in needed:
            found[h].append(p.relative_to(ROOT).as_posix())

    runtime = linux_hashes()
    rows, evidence_files = [], {}
    for x in unknown:
        row = dict(x)
        if x['expected'] in found:
            path = found[x['expected']][0]
            row.update(status='matched_file_or_historical_copy', resolved_path=path)
            evidence_files[path] = x['expected']
        elif x['source'] == runtime['source']:
            path = x['declared']
            actual = runtime['actual'][path]
            row.update(
                status=('runtime_match' if actual['sha256'] == x['expected'] else 'runtime_changed'),
                linux_path=actual['resolved'],
                actual=actual['sha256'],
            )
        elif x['expected'] == '0520cd57b11882fb947188225ba8f303089f69ce070e6388a25195bf0e79912e':
            row.update(
                status='known_helper_version_gap',
                evidence='results/active-entry-v1/2026-12-03/delivery-verification.json#/known_prior_drift/0',
                explanation='SV1 closeout.py old receipt hash differs from current helper; disclosed since OC1/AE1/TS1. Not an algorithm/runtime source.',
            )
        elif x['declared'] in ['.research/STATE.md', 'study/research-progress-2026-11-24.md']:
            row.update(
                status='historical_ledger_copy_not_located',
                explanation='Pre-TS1 mutable ledger version; no exact byte copy found under .research/verification. Disclosed explicitly without claiming byte equality.',
            )
        else:
            row['status'] = 'unresolved'
        rows.append(row)

    counts = dict(Counter(r['status'] for r in rows))
    assert 'unresolved' not in counts and 'runtime_changed' not in counts, counts
    result = dict(
        status='reconciled_with_historical_gaps',
        initial_exceptions=len(unknown),
        counts=counts,
        checks=rows,
        evidence_files=evidence_files,
        runtime=runtime,
        source_inventory_sha256=sha(OUT / 'inventory.json'),
    )
    return result


def main(write=False):
    result = inspect()
    path = OUT / 'reconciliation.json'
    if write:
        assert not path.exists()
        save(path, result)
    else:
        assert result == read(path)
    print(json.dumps(dict(status=result['status'], counts=result['counts']), ensure_ascii=False))


if __name__ == '__main__':
    main('--write' in sys.argv)
