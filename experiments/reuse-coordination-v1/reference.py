"""Independent full replay with extra execution order, not invented observation."""
from copy import deepcopy
import importlib.util
from itertools import permutations
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('sc_reference_hc',ROOT/'experiments/history-v1/oracle.py')
hc=importlib.util.module_from_spec(spec)
spec.loader.exec_module(hc)


def replay(initial,events,views,effects,edges,work):
    seen={}
    final=None
    for order in permutations(events):
        position={e['id']:i for i,e in enumerate(order)}
        if any(position[p]>=position[e['id']] for e in order for p in views[e['id']]):
            continue
        if any(position[a]>=position[b] for a,b in edges):
            continue
        work['orders']+=1
        state=hc.kernel.settle(initial,work)
        done=[]
        for event in order:
            try:
                state=hc.step(state,event,work)
            except ValueError as exc:
                return dict(status='CONFLICT',witness=dict(kind='illegal_prefix',at=event['id'],reason=str(exc)))
            done.append(event)
            for owner in done:
                for key,field,value in effects[owner['id']]:
                    replaced=any(owner['id'] in views[later['id']] and
                                 (field in later['writes'].get(key,{}) or
                                  (field=='x' and later['writes'].get(key,{}).get('expr') is not None)) for later in done)
                    if not replaced and state[key][field]!=value:
                        return dict(status='CONFLICT',witness=dict(kind='active_effect_lost',owner=owner['id'],object=key,field=field))
            subset=frozenset(e['id'] for e in done)
            if subset in seen and seen[subset]!=state:
                return dict(status='CONFLICT',witness='inconsistent subset')
            seen[subset]=deepcopy(state)
        final=state
    return dict(status='SAFE',state=final) if final is not None else dict(status='UNSCHEDULABLE')


def assess(initial,history,proposals,edges=()):
    work=dict(nodes_evaluated=0,state_evaluations=0,orders=0)
    if len(history)+len(proposals)>hc.LIMIT:
        return dict(status='UNKNOWN',work=work)
    try:
        names,views=hc.context_views(history,proposals)
        predecessors={key:set(value) for key,value in views.items()}
        historical={e['id'] for e in history}
        for edge in edges:
            if len(edge)!=2 or edge[0] not in names or edge[1] not in names:
                return dict(status='INVALID_SCHEDULE',work=work)
            a,b=edge
            if a not in historical and b in historical:
                return dict(status='INVALID_SCHEDULE',work=work)
            predecessors[b].add(a)
        visiting,visited=set(),set()
        def visit(key):
            if key in visiting:
                return False
            if key in visited:
                return True
            visiting.add(key)
            if any(not visit(parent) for parent in predecessors[key]):
                return False
            visiting.remove(key);visited.add(key)
            return True
        if any(not visit(key) for key in names):
            return dict(status='UNSCHEDULABLE',work=work)
        hc.kernel.settle(initial,work)
        events=history+proposals
        effects=hc.generation(initial,events,names,views,work,historical)
        old=replay(initial,history,views,effects,[(a,b) for a,b in edges if a in historical and b in historical],work)
        if old['status']!='SAFE':
            return dict(status='INVALID_HISTORY',witness=old,work=work)
        return dict(replay(initial,events,views,effects,edges,work),contexts=views,work=work)
    except hc.ContextError as exc:
        return dict(status=exc.status,witness=exc.detail,work=work)
    except hc.kernel.Unsupported as exc:
        return dict(status='UNKNOWN',witness=str(exc),work=work)
    except ValueError as exc:
        return dict(status='INVALID_HISTORY',witness=str(exc),work=work)
