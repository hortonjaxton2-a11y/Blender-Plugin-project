"""Post-validation diagnosis; these labels do not change any search decision."""
from collections import Counter
from oc_support import ROOT,OUT,bs2,read,save,decode,key,freeze
from oc_verify import NEW_KINDS


def main():
    rows=[decode(s) for s in (OUT/'validated/records.jsonl').read_text(encoding='utf-8').splitlines()]
    old=read(ROOT/'results/fallback-gap-v1/2026-12-01/classification.json');lookup={key(r['query']):r for r in rows}
    selected=[r for r in rows if (r['results']['combined']['certificate'] or {}).get('kind')=='all_total_orders_fail']
    out=freeze('diagnosed',dict(old42=old,remaining=[dict(index=r['index'],query=r['query']) for r in selected]))
    fg=bs2.load('experiments/fallback-gap-v1/analyze.py','oc1_gap_reference')
    old_rows=[]
    for old_row in old:
        r=lookup[key(old_row['query'])]
        old_rows.append(dict(old_index=old_row['index'],index=r['index'],category=old_row['category'],
            before=(r['results']['c7']['certificate'] or {}).get('kind'),after=(r['results']['combined']['certificate'] or {}).get('kind')))
    remaining=[]
    for r in selected:
        q=r['query'];events=q['history']+q['proposals'];f=fg.features(q);orders=fg.full_orders(q)
        counts=dict(Counter(o['status'] for o in orders));category=None;detail={}
        if not f['history_fenced'] and counts.get('SAFE') and counts.get('CONFLICT'):
            category='history_interleaving_outside_proposal_control'
        else:
            names,views=bs2.oracle.hc.context_views(q['history'],q['proposals'])
            for target,initial in q['initial'].items():
                if initial['expr'] is not None:continue
                touching=[e for e in events if target in e['writes']]
                raw=[e for e in touching if set(e['writes'][target])=={'x'}]
                binders=[e for e in touching if set(e['writes'][target])=={'expr'} and e['writes'][target]['expr'] is not None]
                if len(touching)!=3 or len(raw)!=2 or len(binders)!=1:continue
                a,b=raw;binder=binders[0];expr=binder['writes'][target]['expr']
                refs=fg.s.references(expr)
                assert not any(set(e['writes'])&set(refs) for e in events)
                captures=fg.binding_values(q,dict(after=binder['id'],target=target,sources=refs))
                values=sorted({c['value'] for c in captures});assert len(values)==1
                if a['writes'][target]['x']==b['writes'][target]['x'] and a['id'] not in views[b['id']] and b['id'] not in views[a['id']]:
                    assert a['id'] not in views[binder['id']] and b['id'] not in views[binder['id']]
                    assert a['writes'][target]['x']!=values[0]
                    category='equal_assignments_binding_entry_mismatch';detail=dict(value=a['writes'][target]['x'],entry=values[0],captures=captures)
                else:
                    if b['id'] in views[a['id']]:a,b=b,a
                    assert a['id'] in views[b['id']] and a['id'] in views[binder['id']] and b['id'] not in views[binder['id']]
                    assert b['writes'][target]['x']!=values[0]
                    category='causal_replacement_binding_entry_mismatch';detail=dict(replaced=a['id'],active=b['id'],value=b['writes'][target]['x'],entry=values[0],captures=captures)
                break
            if category is None:
                pairs=f['n1_pairs'];assert len(pairs)==1
                n=pairs[0];binder=names[n['after']];refs=fg.s.references(binder['writes'][n['target']]['expr'])
                redefined=[e['id'] for e in events if any(s in e['writes'] and 'expr' in e['writes'][s] for s in refs)]
                assert redefined
                captures=fg.binding_values(q,dict(after=n['after'],target=n['target'],sources=refs))
                values=sorted({c['value'] for c in captures});assignment=names[n['before']]['writes'][n['target']]['x']
                assert assignment not in values
                category='source_definition_change';detail=dict(events=redefined,assignment=assignment,entries=values,captures=captures)
            assert not counts.get('SAFE')
        assert r['reference']['status']=='UNRESOLVED'
        remaining.append(dict(index=r['index'],name=r['name'],kind=r['kind'],category=category,query=q,details=detail,full_order_counts=counts,orders=orders))
    observed=read(OUT/'observed/records.json');obs_input=read(OUT/'observed/inputs.json');uses=obs_input['uses']
    # The raw union-cycle feature includes an already cyclic original schedule.
    # Only valid CONFLICT queries can enter C8/C9.
    cycle_rows=[dict(index=r['index'],base_label=r['reference']['base_label'],features=r['features']) for r in observed if r['features'].get('cycle_nodes')]
    eligible=[r for r in observed if r['reference']['base_label']=='CONFLICT' and (r['features'].get('cycle_nodes') or r['features'].get('free_pairs'))]
    summary=dict(status='pass',old42=len(old_rows),newly_explained_old42=sum(r['after'] in NEW_KINDS for r in old_rows),
        still_fallback_old42=sum(r['after']=='all_total_orders_fail' for r in old_rows),old42_after=dict(Counter(r['after'] for r in old_rows)),
        entire_corpus_remaining=len(remaining),remaining_categories=dict(Counter(r['category'] for r in remaining)),
        diagnostic_full_orders=sum(len(r['orders']) for r in remaining),safe_full_orders=sum(r['full_order_counts'].get('SAFE',0) for r in remaining),
        observed_calls=len(uses),observed_unique=len(observed),raw_cycle_features=cycle_rows,eligible_new_rule_inputs=len(eligible),
        eligible_new_rule_calls=sum(u['index'] in {r['index'] for r in eligible} for u in uses))
    save(out/'old42.json',old_rows);save(out/'remaining.json',remaining);save(out/'summary.json',summary)
    print(summary,flush=True)


if __name__=='__main__':main()
