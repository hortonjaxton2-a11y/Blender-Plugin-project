"""HC1 causal-mask exploration; no cross-request cache or oracle imports."""
from copy import deepcopy
import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('hc_kahn',ROOT/'experiments/semantic-v2/detector.py')
kernel=importlib.util.module_from_spec(spec)
spec.loader.exec_module(kernel)
LIMIT=5


class Rejected(Exception):
    def __init__(self,status,detail):
        self.status,self.detail=status,detail


def step(state,event,work):
    for key,patch in event['writes'].items():
        if key in state:
            if 'x' in patch and patch.get('expr',state[key]['expr']) is not None:
                raise ValueError('assignment to non-free value')
            if patch.get('expr',False) is None and state[key]['expr'] is not None and 'x' not in patch:
                raise ValueError('unbind without a captured value')
    return kernel.execute(state,dict(base=event['base'],writes=event['writes']),{},work)


def contexts(history,proposals):
    events=history+proposals
    by_id={}
    for i,event in enumerate(events):
        status='INVALID_HISTORY' if i<len(history) else 'INVALID'
        if set(event)!=set(['id','client','base','parent','writes']):
            raise Rejected(status,'unexpected envelope fields')
        if any(not isinstance(event[k],str) or not event[k] for k in ['id','client']):
            raise Rejected(status,'invalid event identity')
        if event['id'] in by_id or type(event['base']) is not int or event['base']<0 or not isinstance(event['writes'],dict):
            raise Rejected(status,'id/base/writes')
        if event['parent'] is not None and not isinstance(event['parent'],str):
            raise Rejected(status,'invalid parent')
        if i<len(history) and (event['base']>i or (event['parent'] is not None and event['parent'] not in by_id)):
            raise Rejected(status,'non-prefix history context')
        by_id[event['id']]=i
    sequences=[]
    masks=[]
    for i,event in enumerate(events):
        status='INVALID_HISTORY' if i<len(history) else 'INVALID'
        if event['base']>len(history):
            raise Rejected('WAIT','server prefix not available')
        prefix=list(range(event['base']))
        path=[]
        current=event['parent']
        visited={i}
        while current is not None:
            if current not in by_id:
                raise Rejected('WAIT','local predecessor not available: '+current)
            j=by_id[current]
            if j in visited:
                raise Rejected(status,'cyclic local predecessors')
            visited.add(j)
            if events[j]['client']!=event['client'] or events[j]['base']>event['base']:
                raise Rejected(status,'local predecessor identity/context')
            if j<event['base']:
                break
            path.insert(0,j)
            current=events[j]['parent']
        indices=prefix+path
        sequences.append(indices)
        masks.append(sum(1<<j for j in indices))
    return events,sequences,masks


def prepare_effects(initial,events,sequences,masks,history_size,work):
    active=[]
    for i,event in enumerate(events):
        try:
            state=kernel.evaluate(initial,{},work)
            for j in sequences[i]:
                state=step(state,events[j],work)
            after=step(state,event,work)
        except kernel.OutsideModel as exc:
            raise Rejected('UNKNOWN',str(exc)) from exc
        except ValueError as exc:
            raise Rejected('INVALID_HISTORY' if i<history_size else 'INVALID',dict(event=event['id'],reason=str(exc))) from exc
        for key,fields in event['writes'].items():
            for field in fields:
                removed_by=0
                for j,later in enumerate(events):
                    if masks[j]&(1<<i):
                        patch=later['writes'].get(key,{})
                        if field in patch or (field=='x' and 'expr' in patch and patch['expr'] is not None):
                            removed_by|=1<<j
                active.append((1<<i,key,field,deepcopy(after[key][field]),removed_by))
    return active


def explore(initial,events,masks,effects,count,work):
    states={0:kernel.evaluate(initial,{},work)}
    for done in range(1<<count):
        if done not in states:
            continue
        work['subsets']+=1
        for i in range(count):
            if done&(1<<i) or masks[i]&done!=masks[i]:
                continue
            work['transitions']+=1
            advanced=done|(1<<i)
            try:
                after=step(states[done],events[i],work)
            except ValueError as exc:
                return dict(status='CONFLICT',witness=dict(kind='illegal_prefix',executed_mask=done,next_id=events[i]['id'],reason=str(exc)))
            for owner,key,field,value,removed_by in effects:
                if advanced&owner and not advanced&removed_by and after[key][field]!=value:
                    return dict(status='CONFLICT',witness=dict(kind='active_effect_lost',owner_mask=owner,object=key,field=field,subset_mask=advanced))
            if advanced in states and states[advanced]!=after:
                return dict(status='CONFLICT',witness=dict(kind='subset_order_difference',subset_mask=advanced))
            states[advanced]=after
    if (1<<count)-1 not in states:
        return dict(status='INVALID',witness='no causally closed complete order')
    return dict(status='SAFE',state=states[(1<<count)-1])


def assess(initial,history,proposals):
    work=kernel.new_work()
    work.update(subsets=0,transitions=0)
    if len(history)+len(proposals)>LIMIT:
        return dict(status='UNKNOWN',witness='five-event bound exceeded',work=work)
    try:
        events,sequences,masks=contexts(history,proposals)
        kernel.evaluate(initial,{},work)
        effects=prepare_effects(initial,events,sequences,masks,len(history),work)
        old=explore(initial,events,masks,effects,len(history),work)
        if old['status']!='SAFE':
            return dict(status='INVALID_HISTORY',witness=old,work=work)
        decision=explore(initial,events,masks,effects,len(events),work)
        readable={e['id']:[events[j]['id'] for j in sequences[i]] for i,e in enumerate(events)}
        return dict(decision,contexts=readable,work=work)
    except Rejected as exc:
        return dict(status=exc.status,witness=exc.detail,work=work)
    except kernel.OutsideModel as exc:
        return dict(status='UNKNOWN',witness=str(exc),work=work)
    except ValueError as exc:
        return dict(status='INVALID_HISTORY',witness=str(exc),work=work)
