"""Fresh structural histories, independent of either decision implementation."""
from fractions import Fraction
import random

SEED=2026112503
COUNT=256


def node(x=0,expr=None):
    return dict(x=x,expr=expr)


def affine(source,weight=1):
    return dict(kind='affine',terms=[[source,weight]],bias=0)


def event(name,target,base=0,client='alice',parent=None,**fields):
    return dict(id=name,client=client,base=base,parent=parent,writes={target:fields})


def generated():
    rng=random.Random(SEED)
    def number():
        return Fraction(rng.choice([-2,-1,0,1,2]),rng.choice([1,2]))
    def definition():
        if rng.randrange(2):
            return dict(kind='affine',terms=[['a',number()],['b',number()]],bias=number())
        return dict(kind='select',control='c',low='a',high='b',threshold=number())
    for index in range(COUNT):
        state={k:node(number() if k in 'abc' else 0) for k in ['a','b','c','t','u','z','w']}
        history=[event('h0','t',client='author',expr=definition()),
                 event('h1','u',base=1,client='author',expr=affine('t',number()))]
        if index%4==0:
            history.append(event('h2','t',base=2,client='author',expr=definition()))
        incoming=[]
        count=1+index%2
        for i in range(count):
            base=rng.randint(0,len(history))
            target=rng.choice(['a','b','c','t','u'])
            kind=rng.randrange(4)
            fields=dict(x=number()) if kind<2 else (dict(expr=None,x=number()) if kind==2 else dict(expr=definition()))
            parent=incoming[-1] if incoming and index%5==0 else None
            if parent:
                base=max(base,parent['base'])
            incoming.append(event(f'p{i}',target,base=base,client='alice' if i==0 or parent else 'bob',
                                  parent=parent['id'] if parent else None,**fields))
        yield dict(name=f'structural_{index:03d}',initial=state,history=history,incoming=incoming)


def coordination_cases():
    pair={'a':node(),'b':node(1),'z':node()}
    graph={'a':node(),'b':node(expr=affine('a',0)),'c':node(),'z':node()}
    return [
        dict(name='matching_binding',initial=pair,history=[],incoming=[event('p0','a',x=1),event('p1','a',client='bob',expr=affine('b'))],expected_edges=1),
        dict(name='temporary_cycle',initial=graph,history=[],incoming=[event('p0','c',expr=affine('b',0)),event('p1','a',client='bob',expr=affine('c',0)),event('p2','b',client='charlie',expr=None,x=0)],expected_edges=1),
        dict(name='incompatible_values',initial=pair,history=[],incoming=[event('p0','a',x=1),event('p1','a',client='bob',x=2)],expected_edges=None),
        dict(name='binding_different_value',initial=pair,history=[],incoming=[event('p0','a',x=2),event('p1','a',client='bob',expr=affine('b'))],expected_edges=None),
        dict(name='final_cycle',initial={k:node() for k in 'abc'},history=[],incoming=[event('p0','a',expr=affine('b',0)),event('p1','b',client='bob',expr=affine('c',0)),event('p2','c',client='charlie',expr=affine('a',0))],expected_edges=None),
    ]
