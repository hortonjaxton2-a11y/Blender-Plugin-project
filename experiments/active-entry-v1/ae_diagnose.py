"""Trace previous fallback inputs and diagnose current residuals without new rules."""
from collections import Counter
from ae_support import ROOT,OUT,bs2,read,save,decode,key,sha,freeze
from ae_verify import NEW_KINDS


def main():
    rows=[decode(s) for s in (OUT/'validated/records.jsonl').read_text(encoding='utf-8').splitlines()]
    old=read(ROOT/'results/order-constraints-v1/2026-12-02/diagnosed/remaining.json');lookup={key(r['query']):r for r in rows}
    selected=[r for r in rows if (r['results']['active']['certificate'] or {}).get('kind')=='all_total_orders_fail']
    out=freeze('diagnosed',dict(old25=old,remaining=[dict(index=r['index'],query=r['query']) for r in selected]))
    helper='experiments/fallback-gap-v1/analyze.py';source=ROOT/helper
    expected=read(ROOT/'results/fallback-gap-v1/2026-12-01/plan.lock.json')['sources'][helper];assert sha(source)==expected
    snap=out/'source-snapshot'/helper;snap.parent.mkdir(parents=True,exist_ok=True);snap.write_bytes(source.read_bytes())
    lock=read(out/'plan.lock.json');lock['sources'][helper]=expected;save(out/'plan.lock.json',lock)
    fg=bs2.load(helper,'ae1_gap_diagnostics');old_rows=[]
    for o in old:
        r=lookup[key(o['query'])];old_rows.append(dict(old_index=o['index'],index=r['index'],old_category=o['category'],
            before=(r['results']['oc1']['certificate'] or {}).get('kind'),after=(r['results']['active']['certificate'] or {}).get('kind')))
    remaining=[]
    for r in selected:
        q=r['query'];f=fg.features(q);orders=fg.full_orders(q);counts=dict(Counter(o['status'] for o in orders))
        details={}
        if not f['history_fenced'] and counts.get('SAFE') and counts.get('CONFLICT'):
            category='history_interleaving_outside_proposal_control'
        else:
            names={e['id']:e for e in q['history']+q['proposals']}
            n=next(n for n in r['results']['active']['necessary'] if n.get('entry_required',True))
            expr=names[n['after']]['writes'][n['target']]['expr'];sources=fg.s.references(expr)
            redefined=[e['id'] for e in names.values() if any('expr' in e['writes'].get(s,{}) for s in sources)]
            assert redefined
            captures=fg.binding_values(q,dict(after=n['after'],target=n['target'],sources=sources))
            actual=sorted({c['value'] for c in captures});assignment=names[n['before']]['writes'][n['target']]['x']
            assert assignment not in actual and not counts.get('SAFE')
            details=dict(redefined_by=redefined,assignment=assignment,actual_binding_values=actual,captures=captures)
            category='source_definition_change'
        assert r['reference']['status']=='UNRESOLVED'
        remaining.append(dict(index=r['index'],name=r['name'],kind=r['kind'],query=q,category=category,details=details,
            full_order_counts=counts,orders=orders))
    summary=dict(status='pass',old25=len(old_rows),old25_after=dict(Counter(r['after'] for r in old_rows)),
        explained_old25=sum(r['after'] in NEW_KINDS for r in old_rows),remaining_old25=sum(r['after']=='all_total_orders_fail' for r in old_rows),
        entire_corpus_remaining=len(remaining),remaining_categories=dict(Counter(r['category'] for r in remaining)),
        full_orders=sum(len(r['orders']) for r in remaining),safe_full_orders=sum(r['full_order_counts'].get('SAFE',0) for r in remaining))
    save(out/'old25.json',old_rows);save(out/'remaining.json',remaining);save(out/'summary.json',summary);print(summary,flush=True)


if __name__=='__main__':main()
