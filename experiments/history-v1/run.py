import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
sys.path.append(str(ROOT/'experiments/semantic-v2'))
from codec import encode,decode
import oracle
import admission
from corpus import manual,generated,SEED,COUNT


def ablations(item):
    """Diagnostic policies, not implementations of real collaboration plugins."""
    history,incoming=item['history'],item['incoming']
    stale_reject=any(e['base']!=len(history) for e in incoming)
    current_ok=True
    try:
        work=admission.kernel.new_work()
        state=admission.kernel.evaluate(item['initial'],{},work)
        for event in history+incoming:
            state=admission.step(state,event,work)
    except ValueError:
        current_ok=False
    rewritten=deepcopy(incoming)
    for event in rewritten:
        event['base']=len(history)
    relabeled=admission.assess(item['initial'],history,rewritten)['status']
    return dict(reject_stale=stale_reject,current_append_legal=current_ok,rewrite_base_status=relabeled)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--run-id',required=True)
    args=parser.parse_args()
    out=ROOT/'results/history-v1/2026-11-25'/args.run_id
    out.mkdir(parents=True,exist_ok=False)
    items=manual()+list(generated())
    payload=''.join(encode(item)+'\n' for item in items)
    (out/'inputs.jsonl').write_text(payload,encoding='utf-8',newline='\n')
    manifest=dict(seed=SEED,generated=COUNT,manual=len(manual()),event_limit=5,
                  inputs_sha256=hashlib.sha256(payload.encode()).hexdigest(),
                  sources={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in list(HERE.glob('*.py'))+list(HERE.glob('*.md'))+[ROOT/'experiments/semantic-v2/reference.py',ROOT/'experiments/semantic-v2/detector.py',ROOT/'experiments/semantic-v2/codec.py']})
    (out/'plan.lock.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    counts={'manual':Counter(),'generated':Counter()}
    comparisons=Counter()
    witnesses=Counter()
    work={'oracle':Counter(),'candidate':Counter()}
    with (out/'records.jsonl').open('w',encoding='utf-8',newline='\n') as stream:
        for index,item in enumerate(items):
            before=encode(item)
            ref=oracle.assess(item['initial'],item['history'],item['incoming'])
            candidate=admission.assess(item['initial'],item['history'],item['incoming'])
            mismatch=ref['status']!=candidate['status'] or (ref['status']=='SAFE' and ref['state']!=candidate['state'])
            if 'contexts' in ref and 'contexts' in candidate:
                mismatch|=ref['contexts']!=candidate['contexts']
            if item['expected'] is not None:
                mismatch|=ref['status']!=item['expected']
            mismatch|=encode(item)!=before
            if mismatch:
                (out/'failure.json').write_text(encode(dict(case=item,reference=ref,candidate=candidate))+'\n',encoding='utf-8')
                raise AssertionError('Retained HC1 mismatch: '+item['name'])
            counts['manual' if item['expected'] is not None else 'generated'][ref['status']]+=1
            for label,result in [('oracle',ref),('candidate',candidate)]:
                work[label].update(result['work'])
            witness=candidate.get('witness')
            if isinstance(witness,dict) and 'kind' in witness:
                witnesses[witness['kind']]+=1
            controls=ablations(item)
            if ref['status']=='SAFE' and controls['reject_stale']:
                comparisons['safe_but_stale_policy_rejects']+=1
            if ref['status'] in {'CONFLICT','INVALID'} and controls['current_append_legal']:
                comparisons['non_safe_but_current_append_legal']+=1
            if ref['status'] in {'CONFLICT','INVALID'} and controls['rewrite_base_status']=='SAFE':
                comparisons['non_safe_but_rewrite_base_accepts']+=1
            stream.write(encode(dict(name=item['name'],reference=ref,candidate=candidate,ablations=controls))+'\n')
            if (index+1)%200==0:
                print(f'{index+1}/{len(items)} historical-context cases; mismatches=0',flush=True)
    summary=dict(cases=len(items),manual=len(manual()),generated=COUNT,seed=SEED,status={k:dict(v) for k,v in counts.items()},
                 mismatches=0,diagnostic_ablations=dict(comparisons),witnesses=dict(witnesses),
                 work={k:dict(v) for k,v in work.items()},records_sha256=hashlib.sha256((out/'records.jsonl').read_bytes()).hexdigest(),
                 scope='HC1 bounded causal-view model; independent decision implementations, no performance or novelty claim')
    (out/'summary.json').write_text(encode(summary)+'\n',encoding='utf-8')
    print(encode(summary),flush=True)


if __name__=='__main__':
    main()
