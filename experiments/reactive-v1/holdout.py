"""New RR1 cases; generated without an evaluator or a decision-based filter."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
from itertools import combinations
import json
from pathlib import Path
import random
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'experiments/semantic-v2'))
from codec import decode,encode
import oracle
import admission

SEED=2026112501
COUNT=2000
COORDINATION_PREFIX=48


def generate():
    rng=random.Random(SEED)
    def number():
        return Fraction(rng.choice([-2,-1,0,1,2]),rng.choice([1,2]))
    def expression(parents):
        if rng.randrange(3)==0:
            return dict(kind='select',control=rng.choice(parents),threshold=number(),
                        low=rng.choice(parents),high=rng.choice(parents))
        selected=rng.sample(parents,rng.randint(1,min(2,len(parents))))
        return dict(kind='affine',terms=[[p,number()] for p in selected],bias=number())
    def sources(expr):
        if expr is None:
            return set()
        if expr['kind']=='affine':
            return {p for p,w in expr['terms']}
        return {expr['control'],expr['low'],expr['high']}
    for index in range(COUNT):
        keys=[f'n{i}' for i in range(4 if index%4<2 else 6)]
        order=rng.sample(keys,len(keys))
        state={}
        for i,key in enumerate(order):
            expr=expression(order[:i]) if i and rng.randrange(3) else None
            state[key]=dict(x=number(),expr=expr)
        free=[k for k in keys if state[k]['expr'] is None]
        history=[dict(base=i,writes={rng.choice(free):dict(x=number())}) for i in range(index%3)]
        operations=[]
        for _ in range(2+index%2):
            target=rng.choice(keys)
            descendants={target}
            while True:
                extra={k for k in keys if sources(state[k]['expr'])&descendants}
                if extra<=descendants:
                    break
                descendants|=extra
            parents=[k for k in keys if k not in descendants]
            kind=rng.randrange(3)
            if kind==0 and state[target]['expr'] is None:
                fields=dict(x=number())
            elif kind==1 or not parents:
                fields=dict(expr=None)
            else:
                fields=dict(expr=expression(parents))
            operations.append(dict(base=len(history),writes={target:fields}))
        yield dict(name=f'rr_holdout_{index:04d}',initial=state,history=history,operations=operations)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--run-id',required=True)
    args=parser.parse_args()
    out=ROOT/'results/reactive-v1/2026-11-25'/args.run_id
    out.mkdir(parents=True,exist_ok=False)
    payload=''.join(encode(case)+'\n' for case in generate())
    (out/'inputs.jsonl').write_text(payload,encoding='utf-8',newline='\n')
    lock=dict(seed=SEED,cases=COUNT,coordination_prefix=COORDINATION_PREFIX,
              policy='All generated cases retained; no decision-based filtering; source and input lock before comparison',
              sources={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.iterdir() if p.suffix in {'.py','.md'}},
              inputs_sha256=hashlib.sha256(payload.encode()).hexdigest())
    (out/'plan.lock.json').write_text(json.dumps(lock,indent=2)+'\n',encoding='utf-8')
    counts,witnesses=Counter(),Counter()
    plans=[]
    with (out/'records.jsonl').open('w',encoding='utf-8',newline='\n') as stream:
        for index,line in enumerate(payload.splitlines()):
            case=decode(line)
            h,ops=oracle.prepare(case['initial'],case['history'],case['operations'])
            assert (h,ops)==admission.prepare(case['initial'],case['history'],case['operations'])
            ref=oracle.assess(case['initial'],h,ops)
            candidate=admission.assess(case['initial'],h,ops)
            if ref['status']!=candidate['status'] or (ref['status']=='SAFE' and ref['state']!=candidate['state']):
                (out/'failure.json').write_text(encode(dict(case=case,history=h,operations=ops,reference=ref,candidate=candidate))+'\n',encoding='utf-8')
                raise AssertionError('Retained independent holdout mismatch: '+case['name'])
            counts[ref['status']]+=1
            witness=candidate.get('witness')
            if witness:
                witnesses[witness.get('kind') if isinstance(witness,dict) else witness]+=1
            stream.write(encode(dict(name=case['name'],history=h,operations=ops,reference=ref,candidate=candidate))+'\n')
            if index<COORDINATION_PREFIX:
                plan=admission.coordinate(case['initial'],h,ops)
                if ref['status']=='CONFLICT':
                    edges=[(a,b) for a in range(len(ops)) for b in range(len(ops)) if a!=b]
                    independent_min=None
                    for size in range(len(edges)+1):
                        found=False
                        for choice in combinations(edges,size):
                            if oracle.assess(case['initial'],h,ops,choice)['status']=='SAFE':
                                independent_min=size;found=True;break
                        if found:
                            break
                    if independent_min is None:
                        assert plan['status']=='UNRESOLVED',plan
                    else:
                        assert plan['status']=='COORDINATE' and plan['edge_count']==independent_min,plan
                        confirmation=oracle.assess(case['initial'],h,ops,plan['precedence'])
                        assert confirmation['status']=='SAFE' and confirmation['state']==plan['state']
                else:
                    assert plan['status']==ref['status']
                    independent_min=0 if ref['status']=='SAFE' else None
                plans.append(dict(case=case['name'],plan=plan,independent_min=independent_min))
            if (index+1)%500==0:
                print(f'{index+1}/{COUNT} fresh RR1 cases; mismatches=0',flush=True)
    summary=dict(cases=COUNT,seed=SEED,status=dict(counts),mismatches=0,witnesses=dict(witnesses),
                 coordination_prefix=COORDINATION_PREFIX,coordination_status=dict(Counter(p['plan']['status'] for p in plans)),
                 coordination_plans=plans,inputs_sha256=lock['inputs_sha256'],
                 records_sha256=hashlib.sha256((out/'records.jsonl').read_bytes()).hexdigest(),
                 scope='Fresh generator frozen after candidate implementation; all cases retained; not independent authors or arbitrary-state proof')
    (out/'summary.json').write_text(encode(summary)+'\n',encoding='utf-8')
    print(encode({k:v for k,v in summary.items() if k!='coordination_plans'}),flush=True)


if __name__=='__main__':
    main()
