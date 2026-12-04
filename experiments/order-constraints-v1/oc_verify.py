"""Certificate diagnostics using reference views and set relations, not search closure."""
from itertools import permutations
from oc_support import bs2

NEW_KINDS={'necessary_order_cycle','different_free_assignments_before_binding'}


def features(q):
    events=q['history']+q['proposals']
    names,views=bs2.oracle.hc.context_views(q['history'],q['proposals'])
    requirements=[];free_pairs=[]
    for target,initial in q['initial'].items():
        if initial['expr'] is not None:continue
        writes={e['id']:e['writes'][target] for e in events if target in e['writes']}
        raw=[n for n,p in writes.items() if list(p)==['x']]
        bindings=[n for n,p in writes.items() if list(p)==['expr'] and p['expr'] is not None]
        if len(writes)==2 and len(raw)==1 and len(bindings)==1:
            a,b=raw[0],bindings[0]
            if a not in views[b] and b not in views[a]:requirements.append(dict(target=target,before=a,after=b))
        if len(writes)==3 and len(raw)==2 and len(bindings)==1:
            a,b=raw
            if a not in views[b] and b not in views[a] and writes[a]['x']!=writes[b]['x']:
                free_pairs.append(dict(target=target,assignments=[a,b],values=[writes[a]['x'],writes[b]['x']],binder=bindings[0]))
    pred={n:set(v) for n,v in views.items()}
    for a,b in q['edges']:pred[b].add(a)
    for r in requirements:pred[r['after']].add(r['before'])
    for _ in names:
        for b in names:pred[b].update(p for a in list(pred[b]) for p in pred[a])
    return dict(requirements=requirements,cycle_nodes=sorted(n for n in names if n in pred[n]),free_pairs=free_pairs)


def check(q,certificate):
    if not certificate or certificate['kind'] not in NEW_KINDS:return None
    f=features(q)
    if certificate['kind']=='necessary_order_cycle':
        assert f['cycle_nodes']
        assert [{k:r[k] for k in ('target','before','after')} for r in certificate['requirements']]==f['requirements']
    else:
        wanted={k:certificate[k] for k in ('target','assignments','values','binder')}
        assert wanted in f['free_pairs']
    # Enumerate every allowed FULL event order, including historical interleavings.
    hc=bs2.oracle.hc;events=q['history']+q['proposals'];names,views=hc.context_views(q['history'],q['proposals'])
    work=dict(nodes_evaluated=0,state_evaluations=0,orders=0)
    effects=hc.generation(q['initial'],events,names,views,work,{e['id'] for e in q['history']});orders=[]
    for order in permutations(events):
        ids=[e['id'] for e in order];pos={n:i for i,n in enumerate(ids)}
        if any(pos[p]>=pos[n] for n in views for p in views[n]):continue
        if any(pos[a]>=pos[b] for a,b in q['edges']):continue
        edges=q['edges']+[list(e) for e in zip(ids,ids[1:])]
        result=bs2.oracle.replay(q['initial'],events,views,effects,edges,work)
        assert result['status']=='CONFLICT',(certificate,ids,result)
        orders.append(dict(order=ids,result=result))
    assert orders
    return dict(status='pass',kind=certificate['kind'],features=f,orders=orders)
