"""Reference edge enumeration and witness checking, separate from search pruning."""
from itertools import combinations,permutations
from os_support import bs2,equal


def exact(q):
    original=bs2.independent(q);attempts=[dict(extra_edges=[],result=original)]
    if original['status']=='SAFE':return dict(status='PLANNED',min_edges=0,extra_edges=[],state=original['state'],base_label=original['status'],attempts=attempts)
    if original['status']!='CONFLICT':return dict(status='REJECTED',min_edges=None,base_label=original['status'],attempts=attempts)
    if len(q['proposals'])>3:return dict(status='UNKNOWN',min_edges=None,base_label=original['status'],attempts=attempts)
    ids=[e['id'] for e in q['proposals']];options=[[a,b] for a in ids for b in ids if a!=b and [a,b] not in q['edges']]
    for n in range(1,len(options)+1):
        for trial in combinations(options,n):
            result=bs2.independent(dict(q,edges=q['edges']+list(trial)));attempts.append(dict(extra_edges=list(trial),result=result))
            if result['status']=='SAFE':return dict(status='PLANNED',min_edges=n,extra_edges=list(trial),state=result['state'],base_label=original['status'],attempts=attempts)
    return dict(status='UNRESOLVED',min_edges=None,base_label=original['status'],attempts=attempts)


def check_certificate(q,certificate):
    """Rebuild generated effects with the independent full-state interpreter."""
    if not certificate or certificate['kind']=='all_total_orders_fail':return None
    hc=bs2.oracle.hc;names,views=hc.context_views(q['history'],q['proposals']);events=q['history']+q['proposals']
    work=dict(nodes_evaluated=0,state_evaluations=0,orders=0)
    effects=hc.generation(q['initial'],events,names,views,work,{e['id'] for e in q['history']})
    active={}
    for owner,fields in effects.items():
        for target,field,value in fields:
            if any(owner in views[e['id']] and (field in e['writes'].get(target,{}) or (field=='x' and e['writes'].get(target,{}).get('expr') is not None)) for e in events):continue
            active[owner,target,field]=value
    target=certificate['target'];a,b=certificate['effects']
    for r in [a,b]:assert active[r['owner'],target,r['field']]==r['value']
    assert a['value']!=b['value']
    if certificate['kind']=='final_definition_contradiction':assert a['field']==b['field']=='expr'
    else:
        assert a['field']==b['field']=='x'
        final_free=any(k[1:]==(target,'expr') and value is None for k,value in active.items())
        never_bound=q['initial'][target]['expr'] is None and not any(e['writes'].get(target,{}).get('expr') is not None for e in events)
        for r in [a,b]:assert 'expr' in names[r['owner']]['writes'][target] or final_free or never_bound
    return dict(status='pass',kind=certificate['kind'],target=target,reference_work=work)


def total_orders(q):
    """Enumerate with reference labels; no candidate closure or pruning imports."""
    ids=[e['id'] for e in q['proposals']];rows=[]
    for order in permutations(ids):
        edges=[list(e) for e in zip(order,order[1:])];result=bs2.independent(dict(q,edges=q['edges']+edges))
        if result['status']=='UNSCHEDULABLE':continue
        rows.append(dict(order=list(order),extra_edges=edges,result=result))
    return rows
