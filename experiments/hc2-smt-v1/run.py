"""Frozen three-way decisions, formula read-back, and complete-cost measurement."""
import argparse
from collections import Counter
from copy import deepcopy
from fractions import Fraction
import json
import random
from statistics import median
from time import perf_counter_ns
from hs_support import *
from hs_cases import corpus,query,state,event


def validate(run_id):
    data=corpus();out=freeze(run_id,data);records=[];formula_checks=[]
    with (out/'records.jsonl').open('w',encoding='utf-8') as log:
        for i,row in enumerate(data['unique']):
            q=row['query'];capture=row['kind']=='manual_new' or (row['kind']=='generated_new' and row['name'].endswith('-00'))
            actual=solve(q,capture);reference=bs2.independent(q);candidate=invoke('full',q)
            formulas=actual.pop('formulas',{})
            for stage,formula in formulas.items():
                folder=out/'formulas';folder.mkdir(exist_ok=True);path=folder/f'{i:04d}-{stage}.smt2';path.write_text(formula,encoding='utf-8')
                solver=z3.Solver();solver.set(timeout=5000,random_seed=0);solver.from_string(formula);result=str(solver.check())
                expected=next(c['result'] for c in actual['checks'] if c['stage']==stage)
                formula_checks.append(dict(file=path.relative_to(out).as_posix(),sha256=sha(path),expected=expected,actual=result))
                if result!=expected:save(out/'failure.json',dict(kind='formula_readback',index=i,stage=stage,expected=expected,actual=result));raise AssertionError('formula readback')
            record=dict(index=i,kind=row['kind'],name=row['name'],query=q,smt=actual,reference=reference,candidate=candidate)
            log.write(encode(record)+'\n');log.flush();records.append(record)
            if not equal(actual,reference) or not equal(candidate,reference) or ('expected' in row and actual['status']!=row['expected']):
                save(out/'failure.json',dict(record=record,expected=row.get('expected')));raise AssertionError(f"three-way mismatch {i} {row['name']}")
            if i%50==0:print(f'validated {i+1}/{len(data["unique"])}',flush=True)
    guards=[]
    for field,value in [('x',True),('x',0.5),('x',{'$q':[1,2]}),('weight',{'$q':[1,2]})]:
        s=state();p=event('p','a',x=value)
        if field=='weight':p=event('p','t',expr=dict(kind='affine',terms=[['a',value]],bias=0))
        q=query(s,[],[p]);r=solve(q);ref=bs2.independent(q);candidate=invoke('full',q)
        guards.append(dict(field=field,raw_value_repr=repr(value),statuses=[r['status'],ref['status'],candidate['status']]))
        assert r['status']==ref['status']==candidate['status']=='UNKNOWN'
    for row in data['manual']:
        got=records[next(m['unique_index'] for m in data['mapping'] if m['kind']==row['kind'] and m['name']==row['name'])]
        assert got['smt']['status']==row['expected']
    summary=dict(status='pass',source_entries=len(data['mapping']),unique=len(records),new_manual=len(data['manual']),new_generated=len(data['generated']),inherited=len(data['inherited']),
                 labels=dict(Counter(r['smt']['status'] for r in records)),solver_case_count=sum(bool(r['smt']['checks']) for r in records),
                 solver_queries=dict(Counter(c['result'] for r in records for c in r['smt']['checks'])),
                 solver_stages={stage:dict(Counter(c['result'] for r in records for c in r['smt']['checks'] if c['stage']==stage)) for stage in ['states_feasible','history_counterexample','full_counterexample']},
                 not_called=sum(not r['smt']['checks'] for r in records),formula_readbacks=len(formula_checks),type_guards=len(guards))
    save(out/'formula-readback.json',formula_checks);save(out/'guards.json',guards);save(out/'summary.json',summary)
    print(json.dumps(summary),flush=True)


def measure(run_id,validated):
    source=OUT/validated;data=read(source/'inputs.json');out=freeze(run_id,dict(queries=data['cost'],validation=str(source),validation_sha256=sha(source/'summary.json')))
    references=[bs2.independent(row['query']) for row in data['cost']]
    modes=['full','components_fresh','smt'];rng=random.Random(2026113004);samples=[]
    for mode in modes:assert equal(invoke(mode,data['cost'][0]['query']),references[0])
    with (out/'samples.jsonl').open('w',encoding='utf-8') as log:
        for repeat in range(3):
            for i,row in enumerate(data['cost']):
                order=modes.copy();rng.shuffle(order)
                for mode in order:
                    start=perf_counter_ns();result=invoke(mode,row['query']);elapsed=perf_counter_ns()-start
                    sample=dict(repeat=repeat,index=i,kind=row['kind'],name=row['name'],mode=mode,elapsed_ns=elapsed,status=result['status'])
                    if mode=='smt':sample.update(build_ns=result['build_ns'],solver_ns=result['solver_ns'],other_ns=elapsed-result['build_ns']-result['solver_ns'])
                    log.write(encode(sample)+'\n');log.flush();samples.append(sample)
                    if not equal(result,references[i]):save(out/'failure.json',dict(sample=sample,result=result,reference=references[i]));raise AssertionError('timed result mismatch')
                if i%50==0:print(f'measure repeat {repeat+1}, {i+1}/{len(data["cost"])}',flush=True)
    per={(i,m):median(s['elapsed_ns'] for s in samples if s['index']==i and s['mode']==m) for i in range(len(data['cost'])) for m in modes}
    groups={}
    for kind in sorted({r['kind'] for r in data['cost']}):
        ids=[i for i,r in enumerate(data['cost']) if r['kind']==kind];groups[kind]={}
        for mode in modes:
            ratios=[per[i,mode]/per[i,'components_fresh'] for i in ids]
            groups[kind][mode]=dict(entries=len(ids),median_ms=median(per[i,mode] for i in ids)/1e6,paired_ratio_median=median(ratios),slower_than_components=sum(r>1 for r in ratios))
    summary=dict(status='pass',entries=len(data['cost']),unique_inputs=len({key(r['query']) for r in data['cost']}),repeats=3,samples=len(samples),groups=groups,
                 smt_split_ms={f:median(s[f] for s in samples if s['mode']=='smt')/1e6 for f in ['build_ns','solver_ns','other_ns']})
    save(out/'summary.json',summary);print(json.dumps(summary),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['validate','measure']);parser.add_argument('--run-id',required=True);parser.add_argument('--validated',default='validated');args=parser.parse_args()
    if args.action=='validate':validate(args.run_id)
    else:measure(args.run_id,args.validated)
