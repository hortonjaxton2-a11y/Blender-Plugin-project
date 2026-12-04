"""Predeclared HC1 examples and a fresh, decision-independent generator."""
from fractions import Fraction
import random

SEED=2026112502
COUNT=1200


def node(x=0,expr=None):
    return dict(x=x,expr=expr)


def affine(source,weight=1):
    return dict(kind='affine',terms=[[source,weight]],bias=0)


def event(name,target,base=0,client='alice',parent=None,**fields):
    return dict(id=name,client=client,base=base,parent=parent,writes={target:fields})


def manual():
    free={'a':node(),'b':node(3),'c':node()}
    bound={**free,'t':node(expr=affine('a'))}
    linked={**bound,'a':node(1)}
    first=event('h0','a',x=1)
    pair=[first,event('p0','a',x=2,parent='h0')]
    initial_cycle={'a':node(),'b':node(expr=affine('a',0)),'c':node()}
    rows=[
        ('stale_independent',free,[event('h0','b',x=4)],[event('p0','a',x=2)],'SAFE'),
        ('unseen_overwrite',free,[first],[event('p0','a',client='bob',x=2)],'CONFLICT'),
        ('observed_overwrite',free,[first],[event('p0','a',base=1,client='bob',x=2)],'SAFE'),
        ('unseen_same_value',free,[first],[event('p0','a',client='bob',x=1)],'SAFE'),
        ('reactive_sum',{'a':node(),'b':node(),'t':node(expr=dict(kind='affine',terms=[['a',1],['b',1]],bias=0))},
         [first],[event('p0','b',client='bob',x=1)],'SAFE'),
        ('old_freeze',linked,[event('h0','a',x=2)],[event('p0','t',client='bob',expr=None,x=1)],'SAFE'),
        ('missing_freeze',linked,[event('h0','a',x=2)],[event('p0','t',client='bob',expr=None)],'INVALID'),
        ('legal_now_illegal_generation',linked,[event('h0','t',expr=None,x=1)],[event('p0','t',x=3)],'INVALID'),
        ('free_then_concurrent_binding',free,[event('h0','a',expr=affine('b'))],[event('p0','a',client='bob',x=2)],'CONFLICT'),
        ('observed_bound_assignment',free,[event('h0','a',expr=affine('b'))],[event('p0','a',base=1,client='bob',x=2)],'INVALID'),
        ('unseen_definition_replacement',linked,[event('h0','t',expr=affine('b'))],[event('p0','t',client='bob',expr=None,x=1)],'CONFLICT'),
        ('pending_chain',free,[],pair,'SAFE'),
        ('pending_chain_reversed_array',free,[],list(reversed(pair)),'SAFE'),
        ('same_client_is_not_causality',free,[],[first,event('p0','a',x=2)],'CONFLICT'),
        ('parent_committed_ack_pending',free,[first],[event('p0','a',parent='h0',x=2)],'SAFE'),
        ('parent_in_observed_prefix',free,[first],[event('p0','a',base=1,parent='h0',x=2)],'SAFE'),
        ('foreign_parent',free,[],[first,event('p0','a',parent='h0',client='bob',x=2)],'INVALID'),
        ('regressing_parent_context',free,[event('h0','b',x=4)],
         [event('p0','a',base=1,x=1),event('p1','a',base=0,parent='p0',x=2)],'INVALID'),
        ('missing_parent',free,[],[event('p0','a',parent='not_received',x=1)],'WAIT'),
        ('future_base',free,[],[event('p0','a',base=1,x=1)],'WAIT'),
        ('parent_cycle',free,[],[event('p0','a',parent='p1',x=1),event('p1','a',parent='p0',x=2)],'INVALID'),
        ('final_cycle',free,[],[event('p0','a',expr=affine('b',0)),event('p1','b',expr=affine('c',0)),event('p2','c',expr=affine('a',0))],'CONFLICT'),
        ('temporary_cycle',initial_cycle,[],[event('p0','c',expr=affine('b',0)),event('p1','a',client='bob',expr=affine('c',0)),event('p2','b',expr=None,x=0)],'CONFLICT'),
        ('causal_removal_before_addition',initial_cycle,[],[event('p0','c',parent='p2',expr=affine('b',0)),event('p1','a',client='bob',expr=affine('c',0)),event('p2','b',expr=None,x=0)],'SAFE'),
        ('binding_releases_observed_x',free,[first],[event('p0','a',base=1,expr=affine('b')),event('p1','b',base=1,client='bob',x=4)],'SAFE'),
        ('concurrent_binding_cannot_release_x',free,[first],[event('p0','a',client='bob',expr=affine('b'))],'CONFLICT'),
        ('observed_new_free_value',free,[first],[event('p0','a',base=1,expr=None,x=7)],'SAFE'),
        ('free_definition_noop_keeps_x',free,[first],[event('p0','a',base=1,expr=None),event('p1','a',client='bob',x=2)],'CONFLICT'),
        ('invalid_committed_history',free,[first,event('h1','a',x=2)],[event('p0','b',base=2,x=4)],'INVALID_HISTORY'),
        ('duplicate_id_in_batch',free,[],[first,event('h0','a',x=2)],'INVALID'),
        ('history_future_context',free,[event('h0','a',base=1,x=1)],[event('p0','b',x=4)],'INVALID_HISTORY'),
        ('history_missing_parent',free,[event('h0','a',parent='missing',x=1)],[event('p0','b',x=4)],'INVALID_HISTORY'),
        ('outside_exact_numbers',free,[],[event('p0','a',x=0.5)],'UNKNOWN'),
        ('event_bound',free,[],[event(f'p{i}','a',x=i) for i in range(6)],'UNKNOWN'),
        ('historical_removed_edge',initial_cycle,[event('h0','b',expr=None,x=0)],
         [event('p0','a',expr=affine('b',0))],'INVALID'),
        ('observed_removed_edge',initial_cycle,[event('h0','b',expr=None,x=0)],
         [event('p0','a',base=1,expr=affine('b',0))],'SAFE'),
    ]
    return [dict(name='hc_'+name,initial=state,history=history,incoming=incoming,expected=label)
            for name,state,history,incoming,label in rows]


def generated():
    rng=random.Random(SEED)
    def number():
        return Fraction(rng.choice([-2,-1,0,1,2]),rng.choice([1,2]))
    def expression(keys):
        if rng.randrange(3)==0:
            return dict(kind='select',control=rng.choice(keys),low=rng.choice(keys),high=rng.choice(keys),threshold=number())
        chosen=rng.sample(keys,rng.randint(1,min(2,len(keys))))
        return dict(kind='affine',terms=[[k,number()] for k in chosen],bias=number())
    for index in range(COUNT):
        keys=list('abc')+[f't{i}' for i in range(1 if index%2 else 3)]
        state={k:node(number()) for k in 'abc'}
        for k in keys[3:]:
            state[k]=node(expr=expression(list(state)))
        history=[event(f'h{i}',rng.choice(list('abc')),base=i,client='server_observer',x=number()) for i in range(index%3)]
        incoming=[]
        for i in range(1+(index//3)%3):
            client=rng.choice(['alice','bob'])
            predecessors=[e for e in incoming if e['client']==client]
            parent=predecessors[-1] if predecessors and rng.randrange(2)==0 else None
            base=rng.randint(parent['base'] if parent else 0,len(history))
            kind=rng.randrange(4)
            target=rng.choice(keys if kind else list('abc'))
            if kind<2:
                patch=dict(x=number())
            elif kind==2:
                patch=dict(expr=None,x=number())
            else:
                patch=dict(expr=expression([k for k in keys if k!=target]))
            incoming.append(event(f'p{i}',target,base=base,client=client,parent=parent['id'] if parent else None,**patch))
        if index%53==0:
            incoming[-1]['parent']='unreceived'
        elif index%79==0:
            incoming[-1]['base']=len(history)+1
        if index%2:
            incoming.reverse()
        yield dict(name=f'hc_generated_{index:04d}',initial=state,history=history,incoming=incoming,expected=None)
