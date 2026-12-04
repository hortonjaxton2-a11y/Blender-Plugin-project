import argparse
from collections import Counter
import hashlib
from itertools import combinations
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
from inputs import manual
from codec import decode,encode
import oracle
import admission


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--run-id',required=True)
    args=parser.parse_args()
    out=ROOT/'results/reactive-v1/2026-11-25'/args.run_id
    out.mkdir(parents=True,exist_ok=False)
    source=ROOT/'results/semantic-v2/2026-11-24/inputs.jsonl'
    assert hashlib.sha256(source.read_bytes()).hexdigest()=='8eb4d9ff6c429460a92c70603211e5a9f64f2233b9795c46a85dd77b3c3972b5'
    items=manual()+[decode(line) for line in source.read_text(encoding='utf-8').splitlines()]
    normalized=[]
    changed_operations=0
    for item in items:
        if item.get('normalize',True):
            p1,o1=oracle.prepare(item['initial'],item['history'],item['operations'])
            p2,o2=admission.prepare(item['initial'],item['history'],item['operations'])
            assert (p1,o1)==(p2,o2), 'Capture mismatch: '+item['name']
            changed_operations+=sum(a!=b for a,b in zip(item['operations'],o1))
        else:
            p1,o1=item['history'],item['operations']
        normalized.append(dict(item,history=p1,operations=o1))
    payload=''.join(encode(item)+'\n' for item in normalized)
    (out/'normalized-inputs.jsonl').write_text(payload,encoding='utf-8',newline='\n')
    manifest=dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),normalized_sha256=hashlib.sha256(payload.encode()).hexdigest(),
                  sources={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.iterdir() if p.suffix in {'.py','.md'}},
                  kernels={name:hashlib.sha256((ROOT/'experiments/semantic-v2'/name).read_bytes()).hexdigest() for name in ['reference.py','detector.py']})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    old={r['name']:r['reference'] for r in [decode(line) for line in (ROOT/'results/semantic-v2/2026-11-24/initial/records.jsonl').read_text(encoding='utf-8').splitlines()]}
    counts,transitions=Counter(),Counter()
    plans=[]
    work={'oracle':Counter(),'candidate':Counter()}
    records_hash=hashlib.sha256()
    manual_passed=0
    with (out/'records.jsonl').open('w',encoding='utf-8',newline='\n') as stream:
        for index,item in enumerate(normalized):
            ref=oracle.assess(item['initial'],item['history'],item['operations'])
            candidate=admission.assess(item['initial'],item['history'],item['operations'])
            mismatch=ref['status']!=candidate['status'] or (ref['status']=='SAFE' and ref['state']!=candidate['state'])
            if 'expected_rr' in item:
                mismatch|=ref['status']!=item['expected_rr']
                manual_passed+=ref['status']==item['expected_rr']
            if mismatch:
                (out/'failure.json').write_text(encode(dict(case=item,reference=ref,candidate=candidate))+'\n',encoding='utf-8')
                raise AssertionError('Retained RR1 mismatch: '+item['name'])
            counts[ref['status']]+=1
            if item['name'] in old:
                transitions[old[item['name']]+' -> '+ref['status']]+=1
            work['oracle'].update(ref['work']);work['candidate'].update(candidate['work'])
            line=encode(dict(name=item['name'],reference=ref,candidate=candidate))+'\n'
            stream.write(line);records_hash.update(line.encode())
            if 'expected_edges' in item:
                plan=admission.coordinate(item['initial'],item['history'],item['operations'])
                expected=item['expected_edges']
                all_edges=[(a,b) for a in range(len(item['operations'])) for b in range(len(item['operations'])) if a!=b]
                if expected is not None:
                    assert plan['status']=='COORDINATE' and plan['edge_count']==expected, plan
                    proof=oracle.assess(item['initial'],item['history'],item['operations'],plan['precedence'])
                    assert proof['status']=='SAFE' and proof['state']==plan['state']
                    upto=expected-1
                else:
                    assert plan['status']=='UNRESOLVED', plan
                    upto=len(all_edges)
                # Independently verify no smaller plan (or any plan for UNRESOLVED).
                for size in range(upto+1):
                    for smaller in combinations(all_edges,size):
                        assert oracle.assess(item['initial'],item['history'],item['operations'],smaller)['status']!='SAFE'
                plans.append(dict(case=item['name'],plan=plan,independent_verification=True))
            if (index+1)%1000==0:
                print(f'{index+1}/{len(normalized)} reactive comparisons; mismatches=0',flush=True)
    summary=dict(cases=len(normalized),manual_passed=manual_passed,status=dict(counts),mismatches=0,
                 old_snapshot_to_reactive=dict(transitions),capture_augmented_operation_instances=changed_operations,
                 work={k:dict(v) for k,v in work.items()},records_sha256=records_hash.hexdigest(),
                 coordination_cases=plans,
                 scope='RR1 user-selected reactive effects; previous corpus reinterpreted, not a new independent holdout')
    (out/'summary.json').write_text(encode(summary)+'\n',encoding='utf-8')
    print(encode(summary),flush=True)


if __name__=='__main__':
    main()
