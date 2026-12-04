"""HC1 extension: scheduling masks restrict execution, never effect replacement."""
import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('sc_hc',ROOT/'experiments/history-v1/admission.py')
hc=importlib.util.module_from_spec(spec)
spec.loader.exec_module(hc)
CONTRACT='HC1-S1-closed-components-v1'


def new_work():
    work=hc.kernel.new_work()
    work.update(subsets=0,transitions=0)
    return work


def plan_context(history,proposals,edges=()):
    if len(history)+len(proposals)>hc.LIMIT:
        raise hc.Rejected('UNKNOWN','five-event bound exceeded')
    events,sequences,causal=hc.contexts(history,proposals)
    lookup={e['id']:i for i,e in enumerate(events)}
    execution=list(causal)
    for edge in edges:
        if len(edge)!=2 or edge[0] not in lookup or edge[1] not in lookup:
            raise hc.Rejected('INVALID_SCHEDULE','unknown scheduling endpoint')
        a,b=(lookup[name] for name in edge)
        if a>=len(history) and b<len(history):
            raise hc.Rejected('INVALID_SCHEDULE','cannot execute before committed history')
        execution[b]|=1<<a
    for _ in events:
        for i in range(len(events)):
            for j in range(len(events)):
                if execution[i]&(1<<j):
                    execution[i]|=execution[j]
    if any(mask&(1<<i) for i,mask in enumerate(execution)):
        raise hc.Rejected('UNSCHEDULABLE','cyclic causal/scheduling constraints')
    return dict(events=events,sequences=sequences,causal=causal,execution=execution,history_size=len(history))


def readable(plan):
    events=plan['events']
    return {e['id']:[events[j]['id'] for j in plan['sequences'][i]] for i,e in enumerate(events)}


def projected_check(initial,plan,indices,nodes,work):
    """A closed component, after global context validation; no base rewriting."""
    indices=sorted(indices)
    mapping={old:new for new,old in enumerate(indices)}
    events=[plan['events'][i] for i in indices]
    sequences=[[mapping[j] for j in plan['sequences'][i] if j in mapping] for i in indices]
    def masks(key):
        return [sum(1<<mapping[j] for j in indices if plan[key][i]&(1<<j)) for i in indices]
    rows={key:initial[key] for key in nodes}
    count=sum(i<plan['history_size'] for i in indices)
    effects=hc.prepare_effects(rows,events,sequences,masks('causal'),count,work)
    old=hc.explore(rows,events,masks('execution'),effects,count,work)
    if old['status']!='SAFE':
        return dict(status='INVALID_HISTORY',witness=old)
    return hc.explore(rows,events,masks('execution'),effects,len(events),work)


def assess(initial,history,proposals,edges=()):
    work=new_work()
    try:
        plan=plan_context(history,proposals,edges)
        hc.kernel.evaluate(initial,{},work)
        result=projected_check(initial,plan,range(len(plan['events'])),initial.keys(),work)
        return dict(result,contexts=readable(plan),work=work)
    except hc.Rejected as exc:
        return dict(status=exc.status,witness=exc.detail,work=work)
    except hc.kernel.OutsideModel as exc:
        return dict(status='UNKNOWN',witness=str(exc),work=work)
    except ValueError as exc:
        return dict(status='INVALID_HISTORY',witness=str(exc),work=work)
