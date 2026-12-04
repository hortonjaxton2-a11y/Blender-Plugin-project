"""Exact finite edge search; general pruning with optional final-effect witnesses."""
from fractions import Fraction
from itertools import combinations,permutations
from os_support import bs2,invoke

MODES=['naive','dag_unique','total_gate','effects_gate']


def closure(plan,extra):
    masks=plan['execution'].copy();ids={e['id']:i for i,e in enumerate(plan['events'])}
    for a,b in extra:masks[ids[b]]|=1<<ids[a]
    for k in range(len(masks)):
        for i in range(len(masks)):
            if masks[i]&(1<<k):masks[i]|=masks[k]
    if any(m&(1<<i) for i,m in enumerate(masks)):return None
    return tuple(masks)


def normalize(expr):
    if expr is None:return None
    if expr['kind']=='affine':return dict(kind='affine',terms=[[s,Fraction(w)] for s,w in expr['terms']],bias=Fraction(expr['bias']))
    return dict(kind='select',control=expr['control'],threshold=Fraction(expr['threshold']),low=expr['low'],high=expr['high'])


def final_contradiction(q,plan):
    """Only after a valid-generation CONFLICT result; never a SAFE fast path."""
    events=plan['events'];by_target={}
    for i,event in enumerate(events):
        for target,patch in event['writes'].items():
            for field,value in patch.items():
                removed=any(i in plan['sequences'][j] and
                    (field in later['writes'].get(target,{}) or (field=='x' and later['writes'].get(target,{}).get('expr') is not None))
                    for j,later in enumerate(events))
                if not removed:
                    by_target.setdefault(target,[]).append(dict(owner=event['id'],field=field,
                        value=normalize(value) if field=='expr' else Fraction(value),ordinary=field=='x' and 'expr' not in patch))
    for target,rows in sorted(by_target.items()):
        definitions=[r for r in rows if r['field']=='expr']
        for a,b in combinations(definitions,2):
            if a['value']!=b['value']:return dict(kind='final_definition_contradiction',target=target,effects=[a,b])
        forced_free=any(r['value'] is None for r in definitions)
        never_bound=q['initial'][target]['expr'] is None and all(e['writes'].get(target,{}).get('expr') is None for e in events)
        hard=[r for r in rows if r['field']=='x' and (not r['ordinary'] or forced_free or never_bound)]
        for a,b in combinations(hard,2):
            if a['value']!=b['value']:return dict(kind='final_value_contradiction',target=target,effects=[a,b],
                free_basis='active_unbind' if forced_free else ('never_bound' if never_bound else 'explicit_values'))
    return None


def search(q,mode,capture=False):
    assert mode in MODES
    counts=dict(checks=0,cycles_skipped=0,equivalent_hits=0,total_orders=0,candidate_sets=0)
    attempts=[];memo={};plan=None
    def call(extra,relation=None,stage='edge_search'):
        if mode!='naive' and relation is not None and relation in memo:
            counts['equivalent_hits']+=1;return memo[relation]
        result=invoke('full',dict(q,edges=q['edges']+extra));counts['checks']+=1
        if mode!='naive' and relation is not None:memo[relation]=result
        if capture:attempts.append(dict(extra_edges=extra,stage=stage,result=result))
        return result
    base=call([],stage='base')
    def finish(status,extra=None,decision=None,certificate=None):
        result=dict(status=status,base_label=base['status'],extra_edges=extra or [],min_edges=len(extra or []) if status=='PLANNED' else None,
                    counts=counts,certificate=certificate)
        if status=='PLANNED':result['state']=(decision or base)['state']
        if capture:result['attempts']=attempts
        return result
    if base['status']=='SAFE':return finish('PLANNED')
    if base['status']!='CONFLICT':return finish('REJECTED')
    if len(q['proposals'])>3:return finish('UNKNOWN')
    plan=bs2.model.plan_context(q['history'],q['proposals'],q['edges']);base_closure=closure(plan,[]);memo[base_closure]=base
    if mode=='effects_gate':
        certificate=final_contradiction(q,plan)
        if certificate:return finish('UNRESOLVED',certificate=certificate)
    ids=[e['id'] for e in q['proposals']]
    if mode in {'total_gate','effects_gate'}:
        any_safe=False
        for order in permutations(ids):
            extra=[list(e) for e in zip(order,order[1:])];relation=closure(plan,extra)
            if relation is None:counts['cycles_skipped']+=1;continue
            counts['total_orders']+=1;r=call(extra,relation,'total_gate')
            if r['status'] not in {'SAFE','CONFLICT'}:return finish('UNKNOWN')
            any_safe|=r['status']=='SAFE'
        if not any_safe:return finish('UNRESOLVED',certificate=dict(kind='all_total_orders_fail',orders=counts['total_orders']))
    options=[[a,b] for a in ids for b in ids if a!=b and [a,b] not in q['edges']]
    if mode!='naive':
        positions={e['id']:i for i,e in enumerate(plan['events'])}
        options=[e for e in options if not base_closure[positions[e[1]]]&(1<<positions[e[0]])]
    for size in range(1,len(options)+1):
        for selected in combinations(options,size):
            extra=list(selected);counts['candidate_sets']+=1;relation=None
            if mode!='naive':
                relation=closure(plan,extra)
                if relation is None:counts['cycles_skipped']+=1;continue
            r=call(extra,relation)
            if r['status']=='SAFE':return finish('PLANNED',extra,r)
            if r['status'] not in {'CONFLICT','UNSCHEDULABLE'}:return finish('UNKNOWN')
    return finish('UNRESOLVED')
