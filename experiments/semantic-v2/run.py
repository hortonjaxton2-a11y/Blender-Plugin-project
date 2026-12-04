"""Freeze inputs, then compare independently implemented SR2 decisions."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import platform
import sys

from codec import encode
from corpus import generated, manual
import detector
import reference

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    parent = ROOT / 'results/semantic-v2/2026-11-24'
    out = parent / args.run_id
    out.mkdir(parents=True, exist_ok=False)
    items = manual() + list(generated())
    inputs = ''.join(encode(item) + '\n' for item in items)
    frozen = parent / 'inputs.jsonl'
    if frozen.exists():
        assert frozen.read_text(encoding='utf-8') == inputs, 'Input corpus changed; version it before comparing'
    else:
        frozen.write_text(inputs, encoding='utf-8', newline='\n')
    manifest = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob('*') if p.suffix in {'.py', '.md'}}
    (out / 'manifest.json').write_text(encode(dict(inputs_sha256=digest(inputs), files=manifest, python=sys.executable, python_version=platform.python_version())) + '\n', encoding='utf-8')
    status_counts, methods, mismatch_counts = Counter(), Counter(), Counter()
    work = {name: Counter() for name in ['reference', 'full', 'slice', 'rules']}
    failures = []
    records_hash = hashlib.sha256()
    manual_passed = 0
    with (out / 'records.jsonl').open('w', encoding='utf-8', newline='\n') as stream:
        for index, item in enumerate(items):
            before = encode(item)
            ref = reference.assess(item['initial'], item['history'], item['operations'])
            status_counts[ref['status']] += 1
            work['reference'].update(ref['work'])
            if item['expected'] is not None:
                if ref['status'] != item['expected']:
                    failures.append(dict(case=item, error='manual_label', reference=ref))
                else:
                    manual_passed += 1
            row = dict(name=item['name'], reference=ref['status'], reference_work=ref['work'], reference_witness=ref.get('witness'), modes={})
            for mode in ['full', 'slice', 'rules']:
                result = detector.assess(item['initial'], item['history'], item['operations'], mode)
                work[mode].update(result['work'])
                if mode == 'rules':
                    methods[result.get('method', result['status'])] += 1
                mismatch = result['status'] != ref['status'] or (ref['status'] == 'SAFE' and result.get('state') != ref['state'])
                if mismatch:
                    mismatch_counts[mode] += 1
                    failures.append(dict(case=item, mode=mode, reference=ref, candidate=result))
                row['modes'][mode] = {k: v for k, v in result.items() if k != 'state'}
                if result['status'] == 'SAFE':
                    row['modes'][mode]['state_sha256'] = digest(encode(result['state']))
            assert encode(item) == before, 'Input mutated'
            line = encode(row) + '\n'
            records_hash.update(line.encode('utf-8'))
            stream.write(line)
            if (index + 1) % 1000 == 0:
                print(f'{index + 1}/{len(items)} cases; mismatches={sum(mismatch_counts.values())}', flush=True)
    summary = dict(cases=len(items), generated_cases=7500, manual_cases=len(manual()), manual_passed=manual_passed,
                   reference_status=dict(status_counts), methods=dict(methods), mismatches=dict(mismatch_counts),
                   failures=len(failures), work={k: dict(v) for k, v in work.items()},
                   inputs_sha256=digest(inputs), records_sha256=records_hash.hexdigest(),
                   scope='SR2 v1 finite same-context 2-3 operation corpus; not general correctness or novelty')
    (out / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (out / 'failures.json').write_text(encode(failures) + '\n', encoding='utf-8')
    print(encode(summary), flush=True)
    if failures:
        raise SystemExit('Retained failures; inspect before proceeding')


if __name__ == '__main__':
    main()
