"""Freeze, validate, then separately measure the four OS1 search modes."""
import argparse
from collections import Counter
from itertools import combinations,permutations
import json
import random
from statistics import median
from time import perf_counter_ns
from os_support import *
from cases import corpus,event,query,state
from search import search,closure,MODES
from verification import exact,check_certificate,total_orders


def closure_guards():
    events=[event(k,t,x=1) for k,t in zip('pqr','abc')];options=[[a,b] for a in 'pqr' for b in 'pqr' if a!=b];count=0
    for base in [[],[['p','q']],[['p','q'],['q','r']],[['p','q'],['p','r']]]:
        plan=bs2.model.plan_context([],events,base);signatures={}
        for size in range(7):
            for extra in combinations(options,size):
                result=closure(plan,extra);valid=[]
                for p in permutations('pqr'):
                    if all(p.index(a)<p.index(b) for a,b in base+list(extra)):valid.append(p)
                assert (result is None)==(not valid)
                if valid:
                    expected=tuple(sum(1<<j for j,b in enumerate('pqr') if b!=a and all(p.index(b)<p.index(a) for p in valid)) for a in 'pqr')
                    assert result==expected
                    signature=tuple(valid)
                    if result in signatures:assert signatures[result]==signature
                    signatures[result]=signature
                count+=1
    return dict(status='pass',graph_cases=count)


def validate(run_id):
    data=corpus();out=freeze(run_id,data);save(out/'closure-guards.json',closure_guards())
    smt_cache={};uses=[];records=[];certificates=[];smt_count=0
    smtlog=(out/'smt-records.jsonl').open('w',encoding='utf-8')
    def verify_smt(q,reference,case,role):
        nonlocal smt_count
        signature=key(q)
        if signature not in smt_cache:
            decision=solve(q);index=smt_count;smt_count+=1;smt_cache[signature]=(index,decision)
            smtlog.write(encode(dict(index=index,query=q,result=decision))+'\n');smtlog.flush()
        index,decision=smt_cache[signature];uses.append(dict(case=case,role=role,index=index))
        if not equal(decision,reference):raise AssertionError(f'SMT mismatch {case} {role}')
        return index
    with (out/'records.jsonl').open('w',encoding='utf-8') as log:
        for i,row in enumerate(data['unique']):
            try:
                q=row['query'];reference=exact(q);results={};totals=[]
                if reference['base_label']=='CONFLICT':
                    totals=total_orders(q)
                    for t in totals:t['smt_index']=verify_smt(dict(q,edges=q['edges']+t['extra_edges']),t['result'],i,'total_order')
                else:verify_smt(q,reference['attempts'][0]['result'],i,'base')
                for mode in MODES:
                    r=search(q,mode,True);results[mode]=r
                    assert (r['status'],r['min_edges'],r['base_label'])==(reference['status'],reference['min_edges'],reference['base_label']),mode
                    for attempt in r['attempts']:
                        fresh=bs2.independent(dict(q,edges=q['edges']+attempt['extra_edges']))
                        assert equal(attempt['result'],fresh),(mode,'attempt')
                    if r['status']=='PLANNED':
                        chosen=dict(q,edges=q['edges']+r['extra_edges']);fresh=bs2.independent(chosen)
                        assert fresh['status']=='SAFE' and fresh['state']==r['state']
                        r['smt_index']=verify_smt(chosen,fresh,i,mode)
                    certificate=r['certificate']
                    if certificate:
                        assert totals and all(t['result']['status']=='CONFLICT' for t in totals)
                        verification=check_certificate(q,certificate)
                        if verification:certificates.append(dict(index=i,mode=mode,verification=verification))
                if 'expected' in row:assert (reference['status'],reference['min_edges'])==(row['expected']['status'],row['expected']['min_edges'])
                record=dict(index=i,kind=row['kind'],name=row['name'],query=q,reference=reference,results=results,total_orders=totals)
                log.write(encode(record)+'\n');log.flush();records.append(record)
                if i%25==0:print(f'validated {i+1}/{len(data["unique"])}',flush=True)
            except Exception as exc:
                save(out/'failure.json',dict(index=i,case=row,exception=repr(exc),reference=locals().get('reference'),results=locals().get('results')))
                smtlog.close();save(out/'smt-uses.json',uses);raise
    smtlog.close();save(out/'smt-uses.json',uses);save(out/'certificates.json',certificates)
    for row,mapping in zip(data['entries'],data['mapping']):
        if 'expected' in row:
            ref=records[mapping['unique_index']]['reference'];assert (ref['status'],ref['min_edges'])==(row['expected']['status'],row['expected']['min_edges'])
    old=[decode(s) for s in (hs.OUT/'ordering/records.jsonl').read_text(encoding='utf-8').splitlines()]
    inherited_checks=0
    for row,mapping in zip(data['entries'],data['mapping']):
        if row['kind']=='inherited':
            previous=old[row['source_index']]['results']['semantic_min_edges'];current=records[mapping['unique_index']]['results']['naive']
            assert current['status']==previous['status']
            if current['status']=='PLANNED':assert current['extra_edges']==previous['extra_edges'] and current['state']==previous['state']
            inherited_checks+=1
    summary=dict(status='pass',source_entries=len(data['entries']),unique=len(records),kinds=dict(Counter(r['kind'] for r in data['entries'])),
        statuses=dict(Counter(r['reference']['status'] for r in records)),base_labels=dict(Counter(r['reference']['base_label'] for r in records)),
        four_mode_comparisons=len(records)*4,reference_edge_checks=sum(len(r['reference']['attempts']) for r in records),
        candidate_attempt_replay_checks=sum(len(v['attempts']) for r in records for v in r['results'].values()),
        smt_unique=smt_count,smt_uses=len(uses),certificate_count=len(certificates),inherited_checks=inherited_checks,
        certificates_by_kind=dict(Counter(c['verification']['kind'] for c in certificates)),
        checks_by_mode={m:sum(r['results'][m]['counts']['checks'] for r in records) for m in MODES})
    save(out/'summary.json',summary);print(json.dumps(summary),flush=True)


def group(ref):
    if ref['base_label']=='SAFE':return 'already_safe'
    if ref['base_label']=='CONFLICT':return 'resolved' if ref['status']=='PLANNED' else 'unresolved'
    return 'invalid_unknown_wait'


def measure(run_id,validated):
    source=OUT/validated;data=read(source/'inputs.json');records=[decode(s) for s in (source/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    out=freeze(run_id,dict(cases=data['unique'],validation=validated,validation_sha256=sha(source/'summary.json')))
    rng=random.Random(2026113006);samples=[]
    for mode in MODES:search(data['unique'][0]['query'],mode)
    with (out/'samples.jsonl').open('w',encoding='utf-8') as log:
        for repeat in range(5):
            for i,row in enumerate(data['unique']):
                order=MODES.copy();rng.shuffle(order)
                for mode in order:
                    then=perf_counter_ns();result=search(row['query'],mode);elapsed=perf_counter_ns()-then
                    expected=records[i]['results'][mode]
                    assert all(result[k]==expected[k] for k in ['status','min_edges','extra_edges','counts','certificate'])
                    if result['status']=='PLANNED':assert result['state']==expected['state']
                    s=dict(repeat=repeat,index=i,kind=row['kind'],name=row['name'],group=group(records[i]['reference']),mode=mode,elapsed_ns=elapsed,
                           status=result['status'],checks=result['counts']['checks']);samples.append(s);log.write(encode(s)+'\n');log.flush()
                if i%75==0:print(f'measure repeat {repeat+1}: {i+1}/{len(records)}',flush=True)
    per={(i,m):median(s['elapsed_ns'] for s in samples if s['index']==i and s['mode']==m) for i in range(len(records)) for m in MODES}
    groups={};paired=[]
    for i,row in enumerate(records):
        paired.append(dict(index=i,name=row['name'],kind=row['kind'],group=group(row['reference']),median_ns={m:per[i,m] for m in MODES},
            checks={m:row['results'][m]['counts']['checks'] for m in MODES},
            ratios_to_naive={m:per[i,m]/per[i,'naive'] for m in MODES},effects_to_total=per[i,'effects_gate']/per[i,'total_gate']))
    for g in ['all']+sorted({r['group'] for r in paired}):
        selected=[r for r in paired if g=='all' or r['group']==g];groups[g]={}
        for m in MODES:
            groups[g][m]=dict(inputs=len(selected),median_ms=median(r['median_ns'][m] for r in selected)/1e6,
                paired_ratio_to_naive=median(r['ratios_to_naive'][m] for r in selected),slower_than_naive=sum(r['ratios_to_naive'][m]>1 for r in selected),
                checks=sum(r['checks'][m] for r in selected))
        groups[g]['effects_vs_total']=dict(paired_ratio=median(r['effects_to_total'] for r in selected),slower=sum(r['effects_to_total']>1 for r in selected))
    summary=dict(status='pass',inputs=len(records),samples=len(samples),repeats=5,groups=groups)
    save(out/'paired.json',paired);save(out/'summary.json',summary);print(json.dumps(summary),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['validate','measure']);parser.add_argument('--run-id',required=True);parser.add_argument('--validated',default='validated');args=parser.parse_args()
    if args.action=='validate':validate(args.run_id)
    else:measure(args.run_id,args.validated)
