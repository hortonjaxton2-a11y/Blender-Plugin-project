"""Frozen correctness validation, then separate full-call timing."""
import argparse
from collections import Counter
import random
from statistics import median
from time import perf_counter_ns
from os4_support import *
from os4_cases import corpus
from os4_search import search,MODES
from os4_verify import coverage
from os3_verify import coverage as previous_coverage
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
                domain_checks={}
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
                    cert=r['certificate']
                    if mode=='values_staged':
                        old_cert=None if cert and cert['kind']=='variable_binding_entry_exclusion' else cert
                        proof=check_new(q,old_cert,r.get('necessary',[]),totals) if old_cert or r.get('necessary') else None
                        if proof:proofs.append(dict(index=i,verification=proof))
                        domain_checks[mode]=previous_coverage(q,r['domains'])
                    else:
                        assert r.get('necessary',[])==results['values_staged'].get('necessary',[])
                        domain_checks[mode]=coverage(q,r['domains'])
                    if cert and cert['kind'] in {'variable_binding_entry_exclusion','conditioned_binding_entry_exclusion'}:
                        assert cert['excluded'] and totals and all(t['result']['status']=='CONFLICT' for t in totals)
                if 'expected' in row:
                    assert (reference['status'],reference['min_edges'])==(row['expected']['status'],row['expected']['min_edges']),('manual',row['name'],reference)
                    for name,wanted in row.get('domain_checks',{}).items():
                        if name=='head_used':
                            analyses=results['entry_values']['domains'];assert len(analyses)==1
                            assert analyses[0]['condition']['head_used']==wanted,(row['name'],name,wanted,analyses)
                        else:
                            cert=results[name]['certificate'];excluded=bool(cert and cert['kind']=='conditioned_binding_entry_exclusion')
                            assert excluded==wanted,(row['name'],name,wanted,cert)
                record=dict(index=i,kind=row['kind'],name=row['name'],query=q,reference=reference,results=results,total_orders=totals,domain_checks=domain_checks)
                log.write(encode(record)+'\n');log.flush();records.append(record)
                if i%40==0:print(f'validated {i+1}/{len(data["unique"])}',flush=True)
            except Exception as exc:
                save(out/'failure.json',dict(index=i,case=row,exception=repr(exc),reference=reference,results=results));save(out/'smt-uses.json',uses);smtlog.close();raise
    smtlog.close();save(out/'smt-uses.json',uses);save(out/'proof-checks.json',proofs)
    prior=[decode(s) for s in (previous.OUT/'validated-initial/records.jsonl').read_text(encoding='utf-8').splitlines()];inherited=0
    for row,m in zip(data['entries'],data['mapping']):
        current=records[m['unique_index']]
        if 'expected' in row:assert (current['reference']['status'],current['reference']['min_edges'])==(row['expected']['status'],row['expected']['min_edges'])
        if row['kind']=='inherited':
            a=prior[row['source_index']]['results']['values_staged'];b=current['results']['values_staged']
            assert all(a[k]==b[k] for k in ['status','min_edges','extra_edges','counts','certificate'])
            if a['status']=='PLANNED':assert a['state']==b['state']
            inherited+=1
    summary=dict(status='pass',source_entries=len(data['entries']),unique=len(records),kinds=dict(Counter(r['kind'] for r in data['entries'])),
        statuses=dict(Counter(r['reference']['status'] for r in records)),base_labels=dict(Counter(r['reference']['base_label'] for r in records)),
        mode_comparisons=len(records)*len(MODES),reference_edge_checks=sum(len(r['reference']['attempts']) for r in records),attempt_replay_checks=checks,
        necessary_prune_checks=prunes,necessary_reverse_checks=sum(p['verification']['necessary_reverse_checks'] for p in proofs),smt_unique=len(smt_cache),smt_uses=len(uses),inherited_inputs=inherited,
        coverage_by_mode={m:{f:sum(r['domain_checks'][m].get(f,0) for r in records) for f in ['node_checks','entry_checks','head_checks']} for m in MODES},
        certificates={m:dict(Counter(r['results'][m]['certificate']['kind'] for r in records if r['results'][m]['certificate'])) for m in MODES},
        checks_by_mode={m:sum(r['results'][m]['counts']['checks'] for r in records) for m in MODES})
    save(out/'summary.json',summary);print(encode(summary),flush=True)


def group(r):
    if r['base_label']=='SAFE':return 'already_safe'
    if r['base_label']=='CONFLICT':return 'resolved' if r['status']=='PLANNED' else 'unresolved'
    return 'invalid_unknown_wait'


def measure(run_id,validated):
    source=OUT/validated;data=read(source/'inputs.json');records=[decode(s) for s in (source/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    assert read(source/'summary.json')['status']=='pass'
    out=freeze(run_id,dict(cases=data['unique'],validation=validated,validation_sha256=sha(source/'summary.json')))
    rng=random.Random(2026120106);samples=[]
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
                if i%150==0:print(f'measure {repeat+1}: {i+1}/{len(records)}',flush=True)
    per={(i,m):median(s['elapsed_ns'] for s in samples if s['index']==i and s['mode']==m) for i in range(len(records)) for m in MODES}
    paired=[dict(index=i,name=r['name'],kind=r['kind'],group=group(r['reference']),median_ns={m:per[i,m] for m in MODES},
        checks={m:r['results'][m]['counts']['checks'] for m in MODES},ratios={m:per[i,m]/per[i,'values_staged'] for m in MODES}) for i,r in enumerate(records)]
    groups={}
    for scope in ['all','generated_new','inherited','manual_new']:
        for g in ['all','already_safe','resolved','unresolved','invalid_unknown_wait']:
            chosen=[p for p in paired if (scope=='all' or p['kind']==scope) and (g=='all' or p['group']==g)]
            if chosen:groups[scope+'/'+g]={m:dict(inputs=len(chosen),median_ms=median(p['median_ns'][m] for p in chosen)/1e6,
                paired_ratio=median(p['ratios'][m] for p in chosen),slower=sum(p['ratios'][m]>1 for p in chosen),checks=sum(p['checks'][m] for p in chosen)) for m in MODES}
    summary=dict(status='pass',inputs=len(records),samples=len(samples),repeats=5,groups=groups)
    save(out/'paired.json',paired);save(out/'summary.json',summary);print(encode(dict(status='pass',inputs=len(records),samples=len(samples),groups={k:v for k,v in groups.items() if k.startswith('all/')})),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['validate','measure']);parser.add_argument('--run-id',required=True);parser.add_argument('--validated',default='validated-initial');args=parser.parse_args()
    if args.action=='validate':validate(args.run_id)
    else:measure(args.run_id,args.validated)
