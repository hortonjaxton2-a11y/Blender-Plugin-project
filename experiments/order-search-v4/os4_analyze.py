"""Post-run analysis; no changes to frozen strategy, cases, or timings."""
from collections import Counter
from os4_support import *
from os4_search import MODES


def run():
    rows=[decode(s) for s in (OUT/'validated-initial/records.jsonl').read_text(encoding='utf-8').splitlines()]
    lookup={key(r['query']):r for r in rows};old=read(previous.OUT/'analysis.json')['remaining'];development=[]
    for item in old:
        r=lookup[key(item['query'])];q=r['query'];domains=item['domains']
        if not domains:reason='outside_n1'
        elif q['history']:reason='historical_values_or_definitions'
        elif any(len(e['writes'])>1 for e in q['proposals'] if e['id']==domains[0]['necessary']['after']):reason='binder_atomic_fields'
        else:reason='cross_source_correlation'
        certificates={m:r['results'][m]['certificate'] for m in MODES}
        assert r['reference']['status']=='UNRESOLVED'
        development.append(dict(old_index=item['index'],index=r['index'],name=item['name'],reason=reason,query=q,certificates=certificates))
    save(OUT/'development37.json',development)
    groups={}
    for kind in ['all','manual_new','generated_new','inherited']:
        selected=[r for r in rows if kind=='all' or r['kind']==kind]
        groups[kind]=dict(inputs=len(selected),statuses=dict(Counter(r['reference']['status'] for r in selected)),
            min_edges=dict(Counter(str(r['reference']['min_edges']) for r in selected if r['reference']['status']=='PLANNED')),
            certificates={m:dict(Counter((r['results'][m]['certificate'] or {}).get('kind','none') for r in selected)) for m in MODES})
    remaining=[dict(index=r['index'],kind=r['kind'],name=r['name'],query=r['query'],domains=r['results']['entry_values']['domains']) for r in rows
               if (r['results']['entry_values']['certificate'] or {}).get('kind')=='all_total_orders_fail']
    base_excludes={r['index'] for r in rows if (r['results']['values_staged']['certificate'] or {}).get('kind')=='variable_binding_entry_exclusion'}
    per={m:{r['index'] for r in rows if (r['results'][m]['certificate'] or {}).get('kind')=='conditioned_binding_entry_exclusion'} for m in MODES[1:]}
    smt=[decode(s) for s in (OUT/'validated-initial/smt-records.jsonl').read_text(encoding='utf-8').splitlines()]
    result=dict(validation=read(OUT/'validated-initial/summary.json'),cost=read(OUT/'measured/summary.json'),observed=read(OUT/'observed/summary.json'),groups=groups,remaining=remaining,
        additional_exclusions={m:sorted(v-base_excludes) for m,v in per.items()},lost_exclusions={m:sorted(base_excludes-v) for m,v in per.items()},
        development37_groups=dict(Counter(d['reason'] for d in development)),
        development37_explained={m:sum((d['certificates'][m] or {}).get('kind')=='conditioned_binding_entry_exclusion' for d in development) for m in MODES[1:]},
        domain_declines={m:dict(Counter(a['decline'] for r in rows for a in r['results'][m]['domains'] if 'decline' in a)) for m in MODES},
        smt_actual=sum(bool(s['result'].get('checks')) for s in smt),smt_checks=dict(Counter(c['result'] for s in smt for c in s['result'].get('checks',[]))))
    save(OUT/'analysis.json',result)
    print(encode({k:v for k,v in result.items() if k not in {'validation','cost','remaining','observed','groups','additional_exclusions'}}))
    print('additional',{m:len(v) for m,v in result['additional_exclusions'].items()},'remaining',len(remaining))
    print('generated',encode(groups['generated_new']))


if __name__=='__main__':run()
