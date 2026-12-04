"""Compare the frozen SR2 inputs to independent SMT state constraints."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import platform
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'experiments/semantic-v2'))
from codec import decode, encode
import reference  # Comparison only; never imported by the SMT encoding.
from model import assess
from runtime import z3


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    out = ROOT / 'results/semantic-smt/2026-11-25' / args.run_id
    out.mkdir(parents=True, exist_ok=False)
    formulas = out / 'manual-formulas'
    formulas.mkdir()
    data = ROOT / 'results/semantic-v2/2026-11-24/inputs.jsonl'
    input_hash = hashlib.sha256(data.read_bytes()).hexdigest()
    assert input_hash == '8eb4d9ff6c429460a92c70603211e5a9f64f2233b9795c46a85dd77b3c3972b5'
    wheel = next((ROOT/'tools/research-smt/wheels').glob('*.whl'))
    manifest = dict(inputs_sha256=input_hash, z3=z3.get_full_version(), python=sys.executable,
                    python_version=platform.python_version(), wheel=wheel.name,
                    wheel_sha256=hashlib.sha256(wheel.read_bytes()).hexdigest(),
                    smt_sources={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.iterdir() if p.suffix in {'.py','.md'}},
                    reference_sha256=hashlib.sha256((ROOT/'experiments/semantic-v2/reference.py').read_bytes()).hexdigest())
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    counts, solver_counts = Counter(), Counter()
    manual_passed = mismatches = solver_unknown = 0
    record_hash = hashlib.sha256()
    with (out/'records.jsonl').open('w',encoding='utf-8',newline='\n') as stream:
        for index, line in enumerate(data.read_text(encoding='utf-8').splitlines()):
            case = decode(line)
            oracle = reference.assess(case['initial'], case['history'], case['operations'])
            result = assess(case['initial'], case['history'], case['operations'], capture=case['expected'] is not None)
            formula = result.pop('smt2', None)
            if formula:
                (formulas/(case['name']+'.smt2')).write_text(formula, encoding='utf-8')
            counts[result['status']] += 1
            solver_counts[result['solver_status']] += 1
            unknown = result['solver_status'] == 'unknown' or (result['status']=='UNKNOWN' and result['solver_status']!='not_called')
            solver_unknown += unknown
            mismatch = not unknown and (result['status'] != oracle['status'] or (result['status']=='SAFE' and result['state']!=oracle['state']))
            mismatches += mismatch
            if case['expected'] is not None:
                manual_passed += result['status'] == case['expected']
            record = dict(name=case['name'], reference_status=oracle['status'], mismatch=bool(mismatch), result=result)
            text = encode(record)+'\n'
            record_hash.update(text.encode())
            stream.write(text)
            if mismatch:
                (out/'failure.json').write_text(encode(dict(case=case, reference=oracle, smt=result))+'\n',encoding='utf-8')
                raise AssertionError('Retained SMT mismatch: '+case['name'])
            if (index+1)%500 == 0:
                print(f'{index+1}/7528 SMT comparisons; unknown={solver_unknown}; mismatches={mismatches}',flush=True)
    summary = dict(cases=index+1, manual_passed=manual_passed, status=dict(counts), solver_status=dict(solver_counts),
                   mismatches=mismatches, solver_unknown=solver_unknown, records_sha256=record_hash.hexdigest(),
                   inputs_sha256=input_hash, z3=z3.get_full_version(),
                   scope='Concrete SR2 instances; independent structural prechecks plus SMT numeric effects; not condition synthesis')
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(encode(summary),flush=True)
    assert solver_unknown == 0 and manual_passed == 28


if __name__ == '__main__':
    main()
