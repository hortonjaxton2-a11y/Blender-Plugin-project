"""Frozen held-out validation followed by isolated whole-search timing."""
import argparse
from collections import Counter
import json
import random
from statistics import median
from time import perf_counter_ns
from os2_support import *
from os2_cases import corpus
from staged import search,MODES
from os2_verify import check_new


def validate(run_id):
    data=corpus();out=freeze(run_id,data);records=[];uses=[];smt_cache={};proofs=[];checks=0;prunes=0
    smtlog=(out/'smt-records.jsonl').open('w',encoding='utf-8')
    def smt_check(q,reference,case,role):
        k=key(q)
        if k not in smt_cache:
            r=solve(q);index=len(smt_cache);smt_cache[k]=(index,r)
            smtlog.write(encode(dict(index=index,query=q,result=r))+'\n');smtlog.flush()
        index,r=smt_cache[k];uses.append(dict(case=case,role=role,index=index));assert equal(r,reference),(case,role,'SMT')
        return index
    with (out/'records.jsonl').open('w',encoding='utf-8') as log:
        for i,row in enumerate(data['unique']):
            results={};reference=None
            try:
                q=row['query'];reference=exact(q);totals=[]
                if reference['base_label']=='CONFLICT':
                    totals=total_orders(q)
                    for t in totals:t['smt_index']=smt_check(dict(q,edges=q['edges']+t['extra_edges']),t['result'],i,'total_order')
                else:smt_check(q,reference['attempts'][0]['result'],i,'base')
                for mode in MODES:
                    r=search(q,mode,True);results[mode]=r
                    assert (r['status'],r['min_edges'],r['base_label'])==(reference['status'],reference['min_edges'],reference['base_label']),(mode,'decision')
                    for attempt in r['attempts']:
                        ref=bs2.independent(dict(q,edges=q['edges']+attempt['extra_edges']));checks+=1
                        assert equal(ref,attempt['result']),(mode,'attempt')
                    for skipped in r.get('skipped',[]):
                        ref=bs2.independent(dict(q,edges=q['edges']+skipped['extra_edges']));prunes+=1
                        assert ref['status']=='CONFLICT';skipped['reference']=ref
                    if r['status']=='PLANNED':
                        chosen=dict(q,edges=q['edges']+r['extra_edges']);ref=bs2.independent(chosen)
                        assert ref['status']=='SAFE' and ref['state']==r['state'];r['smt_index']=smt_check(chosen,ref,i,mode)
                    proof=check_new(q,r['certificate'],r.get('necessary',[]),totals) if r['certificate'] or r.get('necessary') else None
                    if proof:proofs.append(dict(index=i,mode=mode,verification=proof))
                if 'expected' in row:
                    e=row['expected'];assert (reference['status'],reference['min_edges'])==(e['status'],e['min_edges'])
                    cert=results['rules_staged']['certificate'];new_kind=cert['kind'] if cert and cert['kind'] in {'forced_definition_cycle','invariant_binding_entry_mismatch'} else None
                    assert new_kind==e['new_certificate'],('new_certificate',new_kind,e)
                record=dict(index=i,kind=row['kind'],name=row['name'],query=q,reference=reference,results=results,total_orders=totals)
                log.write(encode(record)+'\n');log.flush();records.append(record)
                if i%40==0:print(f'validated {i+1}/{len(data["unique"])}',flush=True)
            except Exception as exc:
                save(out/'failure.json',dict(index=i,case=row,exception=repr(exc),reference=reference,results=results));save(out/'smt-uses.json',uses);smtlog.close();raise
    smtlog.close();save(out/'smt-uses.json',uses);save(out/'proof-checks.json',proofs)
    for row,m in zip(data['entries'],data['mapping']):
        if 'expected' in row:
            r=records[m['unique_index']]['reference'];assert (r['status'],r['min_edges'])==(row['expected']['status'],row['expected']['min_edges'])
    previous=[decode(s) for s in (old.OUT/'validated-initial/records.jsonl').read_text(encoding='utf-8').splitlines()];inherited=0
    for row,m in zip(data['entries'],data['mapping']):
        if row['kind']=='inherited':
            before=previous[row['source_index']];current=records[m['unique_index']]
            for mode in ['dag_unique','effects_gate']:
                a=before['results'][mode];b=current['results'][mode]
                assert all(a[k]==b[k] for k in ['status','min_edges','extra_edges','counts','certificate'])
                if a['status']=='PLANNED':assert a['state']==b['state']
            inherited+=1
    summary=dict(status='pass',source_entries=len(data['entries']),unique=len(records),kinds=dict(Counter(r['kind'] for r in data['entries'])),
        statuses=dict(Counter(r['reference']['status'] for r in records)),base_labels=dict(Counter(r['reference']['base_label'] for r in records)),
        mode_comparisons=len(records)*4,reference_edge_checks=sum(len(r['reference']['attempts']) for r in records),attempt_replay_checks=checks,
        necessary_prune_checks=prunes,necessary_reverse_checks=sum(p['verification']['necessary_reverse_checks'] for p in proofs),
        smt_unique=len(smt_cache),smt_uses=len(uses),inherited_inputs=inherited,
        rules_certificates=dict(Counter(r['results']['rules_staged']['certificate']['kind'] for r in records if r['results']['rules_staged']['certificate'])),
        necessary_cases=sum(bool(r['results']['rules_staged'].get('necessary')) for r in records),checks_by_mode={m:sum(r['results'][m]['counts']['checks'] for r in records) for m in MODES})
    save(out/'summary.json',summary);print(json.dumps(summary),flush=True)


def group(r):
    if r['base_label']=='SAFE':return 'already_safe'
    if r['base_label']=='CONFLICT':return 'resolved' if r['status']=='PLANNED' else 'unresolved'
    return 'invalid_unknown_wait'


def measure(run_id,validated):
    source=OUT/validated;data=read(source/'inputs.json');records=[decode(s) for s in (source/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    out=freeze(run_id,dict(cases=data['unique'],validation=validated,validation_sha256=sha(source/'summary.json')))
    rng=random.Random(2026120102);samples=[]
    for mode in MODES:search(data['unique'][0]['query'],mode)
    with (out/'samples.jsonl').open('w',encoding='utf-8') as log:
        for repeat in range(5):
            for i,row in enumerate(data['unique']):
                order=MODES.copy();rng.shuffle(order)
                for mode in order:
                    then=perf_counter_ns();r=search(row['query'],mode);elapsed=perf_counter_ns()-then;expected=records[i]['results'][mode]
                    assert all(r[k]==expected[k] for k in ['status','min_edges','extra_edges','counts','certificate'])
                    if r['status']=='PLANNED':assert r['state']==expected['state']
                    s=dict(repeat=repeat,index=i,name=row['name'],kind=row['kind'],group=group(records[i]['reference']),mode=mode,elapsed_ns=elapsed,status=r['status'],checks=r['counts']['checks'])
                    samples.append(s);log.write(encode(s)+'\n');log.flush()
                if i%125==0:print(f'measure repeat {repeat+1}: {i+1}/{len(records)}',flush=True)
    per={(i,m):median(s['elapsed_ns'] for s in samples if s['index']==i and s['mode']==m) for i in range(len(records)) for m in MODES}
    paired=[dict(index=i,name=r['name'],kind=r['kind'],group=group(r['reference']),median_ns={m:per[i,m] for m in MODES},
        checks={m:r['results'][m]['counts']['checks'] for m in MODES},ratios_to_dag={m:per[i,m]/per[i,'dag_unique'] for m in MODES},
        staged_to_effects=per[i,'staged']/per[i,'effects_gate'],rules_to_staged=per[i,'rules_staged']/per[i,'staged']) for i,r in enumerate(records)]
    groups={}
    for g in ['all']+sorted({r['group'] for r in paired}):
        chosen=[p for p in paired if g=='all' or p['group']==g];groups[g]={}
        for mode in MODES:groups[g][mode]=dict(inputs=len(chosen),median_ms=median(p['median_ns'][mode] for p in chosen)/1e6,
            paired_ratio_to_dag=median(p['ratios_to_dag'][mode] for p in chosen),slower_than_dag=sum(p['ratios_to_dag'][mode]>1 for p in chosen),checks=sum(p['checks'][mode] for p in chosen))
        for comparison in ['staged_to_effects','rules_to_staged']:groups[g][comparison]=dict(ratio=median(p[comparison] for p in chosen),slower=sum(p[comparison]>1 for p in chosen))
    summary=dict(status='pass',inputs=len(records),samples=len(samples),repeats=5,groups=groups)
    save(out/'paired.json',paired);save(out/'summary.json',summary);print(json.dumps(summary),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['validate','measure']);parser.add_argument('--run-id',required=True);parser.add_argument('--validated',default='validated-initial');args=parser.parse_args()
    if args.action=='validate':validate(args.run_id)
    else:measure(args.run_id,args.validated)
