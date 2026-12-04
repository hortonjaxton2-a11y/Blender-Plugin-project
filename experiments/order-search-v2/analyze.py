"""Derive attribution and verify old reduced witnesses; not held-out performance."""
from collections import Counter
from statistics import median
from os2_support import *
from staged import search,MODES
from os2_verify import check_new


def main():
    data=read(OUT/'validated-initial/inputs.json');records=[decode(s) for s in (OUT/'validated-initial/records.jsonl').read_text(encoding='utf-8').splitlines()]
    smt=[decode(s) for s in (OUT/'validated-initial/smt-records.jsonl').read_text(encoding='utf-8').splitlines()]
    reduced=[decode(s) for s in (OUT/'reduced/records.jsonl').read_text(encoding='utf-8').splitlines()];paired=read(OUT/'measured/paired.json')
    result=dict(validation=read(OUT/'validated-initial/summary.json'),cost=read(OUT/'measured/summary.json'),reduction=read(OUT/'reduced/summary.json'))
    result['smt']=dict(inputs=len(smt),entered=sum(bool(r['result']['checks']) for r in smt),labels=dict(Counter(r['result']['status'] for r in smt)),
                      query_results=dict(Counter(c['result'] for r in smt for c in r['result']['checks'])))
    result['source_entries']={kind:dict(Counter(records[m['unique_index']]['reference']['status'] for r,m in zip(data['entries'],data['mapping']) if r['kind']==kind)) for kind in sorted({r['kind'] for r in data['entries']})}
    result['cost_new_generated']={}
    for group in ['all','resolved','unresolved','already_safe']:
        selected=[p for p in paired if p['kind']=='generated_new' and (group=='all' or p['group']==group)]
        if not selected:continue
        result['cost_new_generated'][group]=dict(inputs=len(selected),ratios_to_dag={m:median(p['ratios_to_dag'][m] for p in selected) for m in MODES},
            staged_to_effects=median(p['staged_to_effects'] for p in selected),rules_to_staged=median(p['rules_to_staged'] for p in selected))
    result['minimum_edges']=dict(Counter(r['reference']['min_edges'] for r in records if r['reference']['status']=='PLANNED'))
    result['resolved_by_minimum']={}
    for n in [1,2]:
        ids={r['index'] for r in records if r['reference']['min_edges']==n and r['reference']['status']=='PLANNED'};selected=[p for p in paired if p['index'] in ids]
        result['resolved_by_minimum'][str(n)]=dict(inputs=len(selected),staged_to_effects=median(p['staged_to_effects'] for p in selected),rules_to_staged=median(p['rules_to_staged'] for p in selected),
            checks={m:sum(p['checks'][m] for p in selected) for m in MODES})
    by_key={key(r['query']):r for r in records};reduced_checks=[]
    for row in reduced:
        q=row['reduced'];r=search(q,'rules_staged',True);reference=exact(q)
        assert reference['status']==r['status']=='UNRESOLVED'
        proof=check_new(q,r['certificate'],r.get('necessary',[]),row['total_orders'])
        for attempt in r['attempts']:assert equal(attempt['result'],bs2.independent(dict(q,edges=q['edges']+attempt['extra_edges'])))
        for s in r.get('skipped',[]):assert bs2.independent(dict(q,edges=q['edges']+s['extra_edges']))['status']=='CONFLICT'
        original=by_key[key(row['original'])]['results']['rules_staged']
        reduced_checks.append(dict(source_index=row['source_index'],query=q,result=r,reference=reference,proof=proof,original_certificate=original['certificate']))
    save(OUT/'reduced-rule-checks.json',reduced_checks)
    result['old_25']=dict(original_kinds=dict(Counter(r['original_certificate']['kind'] for r in reduced_checks)),
        reduced_kinds=dict(Counter(r['result']['certificate']['kind'] for r in reduced_checks)))
    result['remaining_total_gate']=[dict(index=r['index'],kind=r['kind'],name=r['name'],necessary=r['results']['rules_staged'].get('necessary',[]),
        reasons=dict(Counter(t['result'].get('witness',{}).get('kind','other') if isinstance(t['result'].get('witness'),dict) else 'other' for t in r['total_orders'])))
        for r in records if r['results']['rules_staged']['certificate'] and r['results']['rules_staged']['certificate']['kind']=='all_total_orders_fail']
    result['source_overlap']=len(data['entries'])-len(records)
    save(OUT/'analysis.json',result)
    print(encode({k:result[k] for k in ['source_entries','smt','cost_new_generated','minimum_edges','resolved_by_minimum','old_25','source_overlap']}))


if __name__=='__main__':main()
