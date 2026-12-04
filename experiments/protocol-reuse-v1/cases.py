"""Prespecified protocol workloads, without result-driven selection."""
from copy import deepcopy
from fractions import Fraction
import random

SEED=2026112602
MEMBERS=['alice','bob','charlie']


def node(x=0,expr=None):
    return dict(x=x,expr=expr)


def affine(source,weight=1):
    return dict(kind='affine',terms=[[source,weight]],bias=0)


def event(name,target,base=2,client='alice',parent=None,**fields):
    return dict(id=name,client=client,base=base,parent=parent,writes={target:fields})


def corpus():
    rng=random.Random(SEED);rows=[]
    for kind in ['independent','local_chain','ordered_binding']:
        for nodes in [8,32,128]:
            for shape in ['split','connected']:
                a,b,c=[Fraction(rng.choice([-2,-1,1,2]),2) for _ in range(3)]
                if kind=='ordered_binding':
                    a=b-1
                initial=dict(a=node(a),b=node(b),c=node(c),t=node(),u=node(),z=node(3),w=node(expr=affine('z')),v=node(expr=affine('u')))
                for i in range(nodes-8):
                    source='u' if shape=='connected' or i<(nodes-8)//2 else 'w'
                    initial[f'n{i:03d}']=node(expr=affine(source,-1 if i%3==0 else 1))
                expr=(dict(kind='affine',terms=[['a',1],['b',-1]],bias=0) if nodes==8 else
                      dict(kind='select',control='c',low='a',high='b',threshold=0))
                if shape=='connected':
                    initial['z']['expr']=affine('c')
                    initial['w']['expr']=dict(kind='affine',terms=[['z',1],['u',1]],bias=0)
                history=[event('h0','t',base=0,client='author',expr=expr),event('h1','u',base=1,client='author',expr=affine('t'))]
                p0=event('p0','a',x=b if kind=='ordered_binding' else a+1)
                if kind=='independent':
                    p1=event('p1','b',client='bob',x=b-1)
                elif kind=='local_chain':
                    p1=event('p1','a',parent='p0',x=a+2)
                else:
                    p1=event('p1','a',client='bob',expr=affine('b'))
                for delivery in ['normal','mixed']:
                    name=f'{kind}-{nodes}-{shape}-{delivery}'
                    # c is free in both shapes; late edits retain their true old base.
                    follow=event('next','c',base=4 if delivery=='normal' else 2,client='charlie',x=c+1)
                    rows.append(dict(name=name,kind=kind,nodes=nodes,shape=shape,delivery=delivery,control=None,
                                     initial=deepcopy(initial),history=deepcopy(history),proposals=[deepcopy(p0),deepcopy(p1)],
                                     follow=follow,epoch='room:'+name))
    controls=[]
    base=next(row for row in rows if row['name']=='independent-8-split-normal')
    for kind in ['epoch_change','root_change','cache_loss','timeout','conflicting_values','changed_history','invalid_history','event_bound']:
        case=deepcopy(base);case.update(name='control-'+kind,control=kind,epoch='control:'+kind)
        if kind=='conflicting_values':
            case['proposals']=[event('p0','a',x=1),event('p1','a',client='bob',x=2)]
        controls.append(case)
    return dict(seed=SEED,main=rows,controls=controls)
