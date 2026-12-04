"""Descriptive diagnostics, kept separate from predeclared validation and timing."""
from collections import Counter
from os3_support import *
from os3_search import search,MODES
from os3_verify import committed


def run():
    records=[decode(s) for s in (OUT/'validated-initial/records.jsonl').read_text(encoding='utf-8').splitlines()]
    prior=[decode(s) for s in (previous.OUT/'reduced/records.jsonl').read_text(encoding='utf-8').splitlines()]
    reduced=[decode(s) for s in (OUT/'reduced-protected/records.jsonl').read_text(encoding='utf-8').splitlines()];diagnostic=[]
    for row,old in zip(reduced,prior):
        assert row['source_index']==old['source_index'];original=search(row['original'],'values_staged');current=search(row['reduced'],'values_staged')
        assert original['status']==current['status']=='UNRESOLVED'
        diagnostic.append(dict(source_index=row['source_index'],old_committed=committed(old['reduced']),protected_committed=committed(row['reduced']),
            original_certificate=original['certificate'],reduced_certificate=current['certificate'],changed_reduction=key(old['reduced'])!=key(row['reduced'])))
    save(OUT/'reduction-comparison.json',diagnostic)
    groups={}
    for kind in ['all','manual_new','generated_new','inherited']:
        selected=[r for r in records if kind=='all' or r['kind']==kind]
        groups[kind]=dict(inputs=len(selected),statuses=dict(Counter(r['reference']['status'] for r in selected)),
            min_edges=dict(Counter(str(r['reference']['min_edges']) for r in selected if r['reference']['status']=='PLANNED')),
            certificates={m:dict(Counter((r['results'][m]['certificate'] or {}).get('kind','none') for r in selected)) for m in MODES})
    remaining=[dict(index=r['index'],kind=r['kind'],name=r['name'],query=r['query'],domains=r['results']['values_staged']['domains']) for r in records
               if (r['results']['values_staged']['certificate'] or {}).get('kind')=='all_total_orders_fail']
    smt=[decode(s) for s in (OUT/'validated-initial/smt-records.jsonl').read_text(encoding='utf-8').splitlines()]
    result=dict(validation=read(OUT/'validated-initial/summary.json'),cost=read(OUT/'measured/summary.json'),reduction=read(OUT/'reduced-protected/summary.json'),
        observed=read(OUT/'observed/summary.json'),groups=groups,remaining=remaining,
        domain_declines=dict(Counter(a['decline'] for r in records for a in r['results']['values_staged']['domains'] if 'decline' in a)),
        smt_actual=sum(bool(s['result'].get('checks')) for s in smt),smt_checks=dict(Counter(c['result'] for s in smt for c in s['result'].get('checks',[]))),
        reduced_changed=sum(d['changed_reduction'] for d in diagnostic),old_prefix_not_preserved=sum(not d['old_committed'] for d in diagnostic),
        original25_certificates=dict(Counter(d['original_certificate']['kind'] for d in diagnostic)))
    save(OUT/'analysis.json',result)
    print(encode({k:v for k,v in result.items() if k not in {'validation','cost','remaining','observed','groups'}}))
    print('remaining',len(remaining),'generated',encode(groups['generated_new']))


if __name__=='__main__':run()
