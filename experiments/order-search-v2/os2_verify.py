"""Reconstruct new evidence with the independent full replay interpreter."""
from os2_support import bs2,check_certificate


def check_new(q,certificate,necessary,totals):
    hc=bs2.oracle.hc;names,views=hc.context_views(q['history'],q['proposals']);events=q['history']+q['proposals']
    work=dict(nodes_evaluated=0,state_evaluations=0,orders=0)
    count=0
    def sole_pair(target,before,after):
        assert q['initial'][target]['expr'] is None
        touched=[e['id'] for e in events if target in e['writes']];assert set(touched)=={before,after} and len(touched)==2
        a,b=names[before],names[after]
        assert set(a['writes'][target])=={'x'} and set(b['writes'][target])=={'expr'} and b['writes'][target]['expr'] is not None
        assert before not in views[after] and after not in views[before]
    for r in necessary:
        sole_pair(r['target'],r['before'],r['after'])
        for t in totals:
            reversed_query=dict(q,edges=q['edges']+t['extra_edges']+[[r['after'],r['before']]])
            decision=bs2.independent(reversed_query);assert decision['status']!='SAFE';count+=1
    if not certificate or certificate['kind']=='all_total_orders_fail':return dict(necessary_reverse_checks=count)
    if certificate['kind'] in {'final_definition_contradiction','final_value_contradiction'}:
        return dict(necessary_reverse_checks=count,certificate=check_certificate(q,certificate))
    assert totals and all(t['result']['status']=='CONFLICT' for t in totals)
    def refs(expr):
        if expr is None:return set()
        return {term[0] for term in expr['terms']} if expr['kind']=='affine' else {expr['control'],expr['low'],expr['high']}
    if certificate['kind']=='forced_definition_cycle':
        effects=hc.generation(q['initial'],events,names,views,work,{e['id'] for e in q['history']});active={}
        initial=hc.kernel.settle(q['initial'],work)
        for owner,fields in effects.items():
            for target,field,value in fields:
                if field=='expr' and not any(owner in views[e['id']] and 'expr' in e['writes'].get(target,{}) for e in events):active.setdefault(target,[]).append(value)
        chain=certificate['cycle'];assert len(chain)>1 and chain[0]==chain[-1]
        for target,source in zip(chain,chain[1:]):
            if any('expr' in e['writes'].get(target,{}) for e in events):
                choices=active[target];assert choices and all(c==choices[0] for c in choices);definition=choices[0]
            else:definition=initial[target]['expr']
            assert definition==certificate['definitions'][target] and source in refs(definition)
    else:
        assert certificate['kind']=='invariant_binding_entry_mismatch'
        target=certificate['target'];a=certificate['assign_id'];b=certificate['bind_id'];sole_pair(target,a,b)
        expr=names[b]['writes'][target]['expr'];sources=refs(expr)
        while True:
            expanded=sources|{p for n in sources for p in refs(q['initial'][n]['expr'])}
            if expanded==sources:break
            sources=expanded
        assert target not in sources and sorted(sources)==certificate['sources']
        assert all(not set(e['writes'])&sources for e in events)
        snapshot=hc.kernel.settle(q['initial'],work)
        for observed in views[b]:snapshot=hc.step(snapshot,names[observed],work)
        after=hc.step(snapshot,names[b],work)
        assert after[target]['x']==certificate['entry'] and names[a]['writes'][target]['x']==certificate['assignment']
        assert certificate['entry']!=certificate['assignment']
    return dict(necessary_reverse_checks=count,certificate=dict(status='pass',kind=certificate['kind'],reference_work=work))
