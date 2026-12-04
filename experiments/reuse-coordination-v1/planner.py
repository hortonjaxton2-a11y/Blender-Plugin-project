"""Bounded minimum extra-order search; execution constraints do not change events."""
from itertools import combinations

import engine
from evidence_cache import EvidenceCache


def fixed_past(history,proposals):
    edges=[(a['id'],b['id']) for a,b in zip(history,history[1:])]
    if history:
        edges.extend((history[-1]['id'],p['id']) for p in proposals)
    return edges


def choose_order(history,proposals,edges):
    plan=engine.plan_context(history,proposals,edges)
    done=(1<<len(history))-1
    ordered=[]
    while len(ordered)<len(proposals):
        eligible=[i for i in range(len(history),len(plan['events']))
                  if not done&(1<<i) and plan['execution'][i]&done==plan['execution'][i]]
        if not eligible:
            raise ValueError('no permitted execution order')
        chosen=min(eligible,key=lambda i:plan['events'][i]['id'])
        ordered.append(plan['events'][chosen]['id'])
        done|=1<<chosen
    return ordered


def make_plan(initial,history,proposals,cache=None,epoch='experiment'):
    if not 1<=len(proposals)<=3:
        return dict(status='REJECTED',reason='one-to-three proposal bound')
    cache=cache if cache is not None else EvidenceCache()
    base_edges=fixed_past(history,proposals)
    baseline=cache.query(initial,history,proposals,base_edges,epoch)
    checks=1
    hits=int(baseline.get('cache_hit',False))
    if baseline['status'] not in {'SAFE','CONFLICT'}:
        return dict(status='REJECTED',reason=baseline['status'],witness=baseline.get('witness'),checks=checks,cache_hits=hits)
    selected=[]
    decision=baseline
    if baseline['status']=='CONFLICT':
        ids=[e['id'] for e in proposals]
        options=[(a,b) for a in ids for b in ids if a!=b]
        found=False
        for count in range(1,len(options)+1):
            for extra in combinations(options,count):
                decision=cache.query(initial,history,proposals,base_edges+list(extra),epoch)
                checks+=1;hits+=int(decision.get('cache_hit',False))
                if decision['status']=='SAFE':
                    selected=list(extra);found=True;break
            if found:
                break
        if not found:
            return dict(status='UNRESOLVED',reason=baseline.get('witness'),checks=checks,cache_hits=hits)
    edges=base_edges+selected
    return dict(status='PLANNED',mode='ORDERED' if selected else 'DIRECT',extra_edges=selected,
                edges=edges,edge_count=len(selected),order=choose_order(history,proposals,edges),state=decision['state'],
                checks=checks,cache_hits=hits)
