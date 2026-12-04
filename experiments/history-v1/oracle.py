"""HC1 complete generation-view and permutation reference, without subset reuse."""
from copy import deepcopy
import importlib.util
from itertools import permutations
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('hc_full',ROOT/'experiments/semantic-v2/reference.py')
kernel=importlib.util.module_from_spec(spec)
spec.loader.exec_module(kernel)
LIMIT=5


class ContextError(Exception):
    def __init__(self,status,detail):
        self.status,self.detail=status,detail


def step(state,event,work):
    for target,fields in event['writes'].items():
        if target not in state:
            continue
        definition=fields.get('expr',state[target]['expr'])
        if 'expr' in fields and definition is None and state[target]['expr'] is not None and 'x' not in fields:
            raise ValueError('missing captured unbind value')
        if 'x' in fields and definition is not None:
            raise ValueError('value needs free target')
    return kernel.apply(state,dict(base=event['base'],writes=event['writes']),work)


def context_views(history,incoming):
    events=history+incoming
    names={}
    for i,event in enumerate(events):
        error='INVALID_HISTORY' if i<len(history) else 'INVALID'
        if set(event)!={'id','client','base','parent','writes'}:
            raise ContextError(error,'event schema')
        if not isinstance(event['id'],str) or not event['id'] or not isinstance(event['client'],str) or not event['client']:
            raise ContextError(error,'empty identity')
        if event['id'] in names:
            raise ContextError(error,'duplicate event id inside batch')
        if type(event['base']) is not int or event['base']<0 or not isinstance(event['writes'],dict):
            raise ContextError(error,'base or writes')
        if event['parent'] is not None and not isinstance(event['parent'],str):
            raise ContextError(error,'parent schema')
        if i<len(history) and (event['base']>i or (event['parent'] is not None and event['parent'] not in names)):
            raise ContextError(error,'history does not contain its context')
        names[event['id']]=event
    views={}
    for event in events:
        error='INVALID_HISTORY' if event in history else 'INVALID'
        if event['base']>len(history):
            raise ContextError('WAIT','future server prefix')
        prefix=[e['id'] for e in history[:event['base']]]
        chain=[]
        visited={event['id']}
        parent=event['parent']
        while parent is not None:
            if parent in visited:
                raise ContextError(error,'local parent cycle')
            if parent not in names:
                raise ContextError('WAIT','missing parent: '+parent)
            before=names[parent]
            if before['client']!=event['client'] or before['base']>event['base']:
                raise ContextError(error,'invalid local predecessor')
            visited.add(parent)
            if parent in prefix:
                break
            chain.append(parent)
            parent=before['parent']
        views[event['id']]=prefix+list(reversed(chain))
    return names,views


def generation(initial,events,names,views,work,history_ids):
    effects={}
    for event in events:
        try:
            state=kernel.settle(initial,work)
            for name in views[event['id']]:
                state=step(state,names[name],work)
            after=step(state,event,work)
            effects[event['id']]=[(key,field,deepcopy(after[key][field]))
                                 for key,fields in event['writes'].items() for field in fields]
        except kernel.Unsupported as exc:
            raise ContextError('UNKNOWN',str(exc)) from exc
        except ValueError as exc:
            status='INVALID_HISTORY' if event['id'] in history_ids else 'INVALID'
            raise ContextError(status,dict(event=event['id'],generation=views[event['id']],reason=str(exc))) from exc
    return effects


def replay(initial,events,views,effects,work):
    seen_states={}
    final=None
    for order in permutations(events):
        positions={e['id']:i for i,e in enumerate(order)}
        if any(positions[p]>=positions[e['id']] for e in order for p in views[e['id']]):
            continue
        work['orders']+=1
        state=kernel.settle(initial,work)
        done=[]
        for event in order:
            try:
                state=step(state,event,work)
            except ValueError as exc:
                return dict(status='CONFLICT',witness=dict(kind='illegal_prefix',order=[e['id'] for e in done]+[event['id']],reason=str(exc)))
            done.append(event)
            for owner in done:
                for key,field,value in effects[owner['id']]:
                    replaced=False
                    for later in done:
                        if owner['id'] not in views[later['id']]:
                            continue
                        patch=later['writes'].get(key,{})
                        if field in patch or (field=='x' and patch.get('expr') is not None):
                            replaced=True
                            break
                    if not replaced and state[key][field]!=value:
                        return dict(status='CONFLICT',witness=dict(kind='active_effect_lost',owner=owner['id'],object=key,field=field,prefix=[e['id'] for e in done]))
            subset=frozenset(e['id'] for e in done)
            if subset in seen_states and seen_states[subset]!=state:
                return dict(status='CONFLICT',witness=dict(kind='subset_order_difference',subset=sorted(subset)))
            seen_states[subset]=deepcopy(state)  # Compare observations only, never reuse as a replay start.
        final=state
    if final is None:
        return dict(status='INVALID',witness='cyclic causal context')
    return dict(status='SAFE',state=final)


def assess(initial,history,incoming):
    work=dict(nodes_evaluated=0,state_evaluations=0,orders=0)
    if len(history)+len(incoming)>LIMIT:
        return dict(status='UNKNOWN',witness='bounded five-event model',work=work)
    try:
        names,views=context_views(history,incoming)
        kernel.settle(initial,work)
        effects=generation(initial,history+incoming,names,views,work,{e['id'] for e in history})
        old=replay(initial,history,views,effects,work)
        if old['status']!='SAFE':
            return dict(status='INVALID_HISTORY',witness=old,work=work)
        result=replay(initial,history+incoming,views,effects,work)
        return dict(result,contexts=views,work=work)
    except ContextError as exc:
        return dict(status=exc.status,witness=exc.detail,work=work)
    except kernel.Unsupported as exc:
        return dict(status='UNKNOWN',witness=str(exc),work=work)
    except ValueError as exc:
        return dict(status='INVALID_HISTORY',witness=str(exc),work=work)
