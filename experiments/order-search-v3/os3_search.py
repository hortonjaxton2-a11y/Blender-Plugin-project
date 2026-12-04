"""OS2 minimum-edge search with three fixed placements of the OS3 domain check."""
from itertools import combinations,permutations
from os3_support import bs2,invoke,previous_search,closure,final_contradiction,previous_evidence as evidence
from os3_domains import domains

MODES=['rules_staged','interval_staged','values_staged','late_values']


def search(q,mode,capture=False):
    if mode=='rules_staged':return previous_search(q,mode,capture)
    assert mode in MODES
    counts=dict(checks=0,cycles_skipped=0,equivalent_hits=0,total_orders=0,candidate_sets=0,necessary_prunes=0,domain_nodes=0,domain_expressions=0,domain_products=0)
    attempts=[];skipped=[];necessary=[];memo={};analyses=[]
    def call(extra,relation=None,stage='edges'):
        if relation is not None and relation in memo:counts['equivalent_hits']+=1;return memo[relation]
        result=invoke('full',dict(q,edges=q['edges']+extra));counts['checks']+=1
        if relation is not None:memo[relation]=result
        if capture:attempts.append(dict(extra_edges=extra,stage=stage,result=result))
        return result
    base=call([],stage='base')
    def finish(status,extra=None,decision=None,certificate=None):
        result=dict(status=status,base_label=base['status'],extra_edges=extra or [],min_edges=len(extra or []) if status=='PLANNED' else None,
                    counts=counts,certificate=certificate,necessary=necessary)
        if status=='PLANNED':result['state']=(decision or base)['state']
        if capture:result.update(attempts=attempts,skipped=skipped,domains=analyses)
        return result
    def domain_check():
        certificate,rows,work=domains(q,necessary,'interval' if mode=='interval_staged' else 'values')
        analyses.extend(rows)
        for k,v in work.items():counts['domain_'+k]+=v
        return finish('UNRESOLVED',certificate=certificate) if certificate else None
    if base['status']=='SAFE':return finish('PLANNED')
    if base['status']!='CONFLICT':return finish('REJECTED')
    if len(q['proposals'])>3:return finish('UNKNOWN')
    plan=bs2.model.plan_context(q['history'],q['proposals'],q['edges']);base_relation=closure(plan,[]);memo[base_relation]=base
    certificate=final_contradiction(q,plan)
    if certificate:return finish('UNRESOLVED',certificate=certificate)
    certificate,necessary=evidence(q,plan)
    if certificate:return finish('UNRESOLVED',certificate=certificate)
    if mode!='late_values':
        result=domain_check()
        if result is not None:return result
    ids=[e['id'] for e in q['proposals']];positions={e['id']:i for i,e in enumerate(plan['events'])}
    options=[[a,b] for a in ids for b in ids if a!=b and not base_relation[positions[b]]&(1<<positions[a])]
    def relation_for(extra):
        relation=closure(plan,extra)
        if relation is None:counts['cycles_skipped']+=1;return None
        missing=[r for r in necessary if not relation[positions[r['after']]]&(1<<positions[r['before']])]
        if missing:
            counts['necessary_prunes']+=1
            if capture:skipped.append(dict(extra_edges=extra,missing=missing))
            return None
        return relation
    def edge_stage(sizes):
        for size in sizes:
            for chosen in combinations(options,size):
                extra=list(chosen);counts['candidate_sets']+=1;relation=relation_for(extra)
                if relation is None:continue
                r=call(extra,relation)
                if r['status']=='SAFE':return finish('PLANNED',extra,r)
                if r['status']!='CONFLICT':return finish('UNKNOWN')
        return None
    result=edge_stage([1])
    if result is not None:return result
    if mode=='late_values':
        result=domain_check()
        if result is not None:return result
    feasible=False
    for order in permutations(ids):
        extra=[list(e) for e in zip(order,order[1:])];relation=relation_for(extra)
        if relation is None:continue
        counts['total_orders']+=1;r=call(extra,relation,'total_gate')
        if r['status']=='SAFE':feasible=True;break
        if r['status']!='CONFLICT':return finish('UNKNOWN')
    if not feasible:return finish('UNRESOLVED',certificate=dict(kind='all_total_orders_fail',orders=counts['total_orders'],necessary_filtered=bool(necessary)))
    result=edge_stage(range(2,len(options)+1))
    return result if result is not None else finish('UNRESOLVED')
