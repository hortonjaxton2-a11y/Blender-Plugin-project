"""Summarize sources and no-solution witnesses from completed records only."""
from collections import Counter
from statistics import median
from os_support import *
from search import MODES


def main():
    records=[decode(s) for s in (OUT/'validated-initial/records.jsonl').read_text(encoding='utf-8').splitlines()]
    smt=[decode(s) for s in (OUT/'validated-initial/smt-records.jsonl').read_text(encoding='utf-8').splitlines()]
    paired=read(OUT/'measured/paired.json');result=dict(validation=read(OUT/'validated-initial/summary.json'),cost=read(OUT/'measured/summary.json'))
    result['by_source']={kind:dict(statuses=dict(Counter(r['reference']['status'] for r in records if r['kind']==kind)),
        base_labels=dict(Counter(r['reference']['base_label'] for r in records if r['kind']==kind))) for kind in sorted({r['kind'] for r in records})}
    result['smt']=dict(inputs=len(smt),entered=sum(bool(r['result']['checks']) for r in smt),
        query_results=dict(Counter(c['result'] for r in smt for c in r['result']['checks'])),
        input_labels=dict(Counter(r['result']['status'] for r in smt)))
    result['remaining_without_effect_certificate']=[]
    for r in records:
        chosen=r['results']['effects_gate']
        if chosen['status']=='UNRESOLVED' and chosen['certificate']['kind']=='all_total_orders_fail':
            reasons=Counter()
            for t in r['total_orders']:
                witness=t['result'].get('witness');reasons[witness.get('kind','other') if isinstance(witness,dict) else str(witness)]+=1
            result['remaining_without_effect_certificate'].append(dict(index=r['index'],kind=r['kind'],name=r['name'],orders=len(r['total_orders']),reasons=dict(reasons)))
    result['by_certificate']={}
    for condition in ['effect_certificate','no_effect_certificate']:
        ids={r['index'] for r in records if (r['results']['effects_gate']['certificate'] is not None and r['results']['effects_gate']['certificate']['kind']!='all_total_orders_fail')==(condition=='effect_certificate')}
        selected=[r for r in paired if r['index'] in ids]
        result['by_certificate'][condition]=dict(inputs=len(selected),effects_vs_total=median(r['effects_to_total'] for r in selected),slower=sum(r['effects_to_total']>1 for r in selected))
    result['old_unresolved']={}
    ids={r['index'] for r in records if r['kind']=='inherited' and r['reference']['status']=='UNRESOLVED'}
    for m in MODES:
        result['old_unresolved'][m]=dict(inputs=len(ids),checks=sum(r['results'][m]['counts']['checks'] for r in records if r['index'] in ids))
    result['supporting_examples']=[dict(index=r['index'],name=r['name'],minimum=r['reference']['min_edges'],extra=r['results']['effects_gate']['extra_edges'],certificate=r['results']['effects_gate']['certificate'])
        for r in records if r['kind']=='manual_new']
    save(OUT/'analysis.json',result)
    print(encode({k:result[k] for k in ['by_source','smt','old_unresolved','by_certificate']}))
    print('remaining',encode(result['remaining_without_effect_certificate']))


if __name__=='__main__':main()
