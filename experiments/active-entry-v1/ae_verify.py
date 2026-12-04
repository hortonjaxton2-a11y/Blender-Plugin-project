"""Independent view/retirement reconstruction and complete-order diagnostics."""
from itertools import permutations
from ae_support import bs2

NEW_KINDS={'generalized_binding_order_cycle','live_binding_values_disagree','live_binding_entry_exclusion'}


def groups(q):
    names,views=bs2.oracle.hc.context_views(q['history'],q['proposals']);out=[]
    for target,s in q['initial'].items():
        if s['expr'] is not None:continue
        writes={name:e['writes'][target] for name,e in names.items() if target in e['writes']}
        raw=[name for name,patch in writes.items() if set(patch)=={'x'}]
        bind=[name for name,patch in writes.items() if set(patch)=={'expr'} and patch['expr'] is not None]
        if not raw or len(bind)!=1 or len(writes)!=len(raw)+1:continue
        retired={a for a in raw if any(a in views[b] for b in raw+[bind[0]])}
        out.append(dict(target=target,binder=bind[0],assignments=raw,live=[a for a in raw if a not in retired],values={a:writes[a]['x'] for a in raw}))
    return out


def check(q,result):
    new=[n for n in result['necessary'] if n['kind']=='raw_assignment_before_sole_binding']
    cert=result['certificate'] or {};is_new=cert.get('kind') in NEW_KINDS
    if not new and not is_new:return dict(new_requirements=0,full_orders=[],entry_checks=[],groups=[])
    independently=groups(q);by={g['target']:g for g in independently}
    for n in new:
        g=by[n['target']];assert n['active_group']==g
        assert n['before'] in g['assignments'] and n['after']==g['binder']
        assert n['entry_required']==(n['before'] in g['live'])
    if cert.get('kind')=='live_binding_values_disagree':
        g=by[cert['group']['target']];assert g==cert['group'] and len({g['values'][n] for n in g['live']})>1
    hc=bs2.oracle.hc;events=q['history']+q['proposals'];names,views=hc.context_views(q['history'],q['proposals'])
    work=dict(nodes_evaluated=0,state_evaluations=0,orders=0)
    effects=hc.generation(q['initial'],events,names,views,work,{e['id'] for e in q['history']})
    rows=[];entries=[]
    domains=[r for r in result['domains'] if 'domain' in r and r.get('necessary',{}).get('kind')=='raw_assignment_before_sole_binding']
    for order in permutations(events):
        ids=[e['id'] for e in order];pos={n:i for i,n in enumerate(ids)}
        if any(pos[a]>=pos[n] for n in views for a in views[n]):continue
        if any(pos[a]>=pos[b] for a,b in q['edges']):continue
        edges=q['edges']+[list(e) for e in zip(ids,ids[1:])]
        ref=bs2.oracle.replay(q['initial'],events,views,effects,edges,work)
        reversed_requirements=[dict(before=n['before'],after=n['after']) for n in new if pos[n['before']]>=pos[n['after']]]
        if reversed_requirements or is_new:assert ref['status']=='CONFLICT',(ids,cert,ref)
        rows.append(dict(order=ids,reversed=reversed_requirements,result=ref))
        if domains:
            state=hc.kernel.settle(q['initial'],work)
            for event in order:
                try:state=hc.step(state,event,work)
                except ValueError:break
                for domain in domains:
                    n=domain['necessary'];g=by[n['target']]
                    if event['id']!=g['binder'] or any(pos[a]>=pos[g['binder']] for a in g['assignments']):continue
                    value=state[g['target']]['x'];assert value in domain['domain'],(ids,value,domain)
                    entries.append(dict(order=ids,target=g['target'],binder=g['binder'],value=value,domain=domain['domain'],live=g['live']))
    assert rows
    return dict(new_requirements=len(new),groups=independently,full_orders=rows,entry_checks=entries)
