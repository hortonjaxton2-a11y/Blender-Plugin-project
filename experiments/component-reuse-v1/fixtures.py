"""Fresh deterministic growth streams and structural/context guard variants."""
from copy import deepcopy
from fractions import Fraction
import random

SEED=2026112701


def event(name,writes,client='alice',base=2,parent=None):
    return dict(id=name,client=client,base=base,parent=parent,writes=writes)


def affine(source,weight=1):return dict(kind='affine',terms=[[source,weight]],bias=0)
def node(x=0,expr=None):return dict(x=x,expr=expr)
def query(history,proposals,epoch):
    edges=[['h0','h1']]+[['h1',p['id']] for p in proposals]
    return dict(history=deepcopy(history),proposals=deepcopy(proposals),edges=edges,epoch=epoch)


def corpus():
    rng=random.Random(SEED);streams=[];negatives=[]
    for seed in range(4):
        for size in [24,64,128]:
            for profile in ['independent','local_chain','merge','connected']:
                initial={}
                for g in 'abcd':
                    initial[g]=node(Fraction(rng.choice([-2,-1,1,2]),2))
                    initial['alt'+g]=node(3);initial['gate'+g]=node(-1)
                    initial['t'+g]=node(expr=dict(kind='select',control='gate'+g,low=g,high='alt'+g,threshold=0))
                    initial['u'+g]=node(expr=affine('t'+g,2));initial['v'+g]=node(expr=affine('u'+g))
                for i in range(size-24):initial[f'n{i:03d}']=node(expr=affine('v'+'abcd'[i%4],-1 if i%3==0 else 1))
                if profile=='connected':
                    for g,next_g in [('a','b'),('b','c'),('c','d')]:
                        initial['u'+g]['expr']=dict(kind='affine',terms=[['t'+g,1],['t'+next_g,1]],bias=0)
                history=[event('h0',{'ta':{'expr':dict(kind='affine',terms=[['a',1],['alta',-1]],bias=seed)}},client='author',base=0),
                         event('h1',{'tb':{'expr':dict(kind='select',control='gateb',low='b',high='altb',threshold=1)}},client='author',base=1)]
                p0=event('p0',{'a':{'x':initial['a']['x']+1}})
                if profile=='local_chain':
                    p1=event('p1',{'a':{'x':initial['a']['x']+2}},parent='p0')
                    p2=event('p2',{'a':{'x':initial['a']['x']+3}},parent='p1')
                elif profile=='merge':
                    p1=event('p1',{'b':{'x':initial['b']['x']+1},'c':{'x':initial['c']['x']+1}},client='bob')
                    p2=event('p2',{'tb':{'expr':affine('a')}},client='charlie')
                else:
                    p1=event('p1',{'b':{'x':initial['b']['x']+1}},client='bob')
                    p2=event('p2',{'c':{'x':initial['c']['x']+1}},client='charlie')
                name=f'{profile}-{size}-{seed}';queries=[query(history,[p0,p1,p2][:n],name) for n in [1,2,3]]
                streams.append(dict(name=name,nodes=size,profile=profile,initial=initial,queries=queries))
                if profile!='independent':continue
                def add(label,q,state=None):
                    negatives.append(dict(name=name+':'+label,kind=label,initial=deepcopy(initial),warm=deepcopy(queries[0]),
                                          changed_initial=deepcopy(initial if state is None else state),query=q))
                q=deepcopy(queries[1]);q['epoch']='other';add('epoch',q)
                q=deepcopy(queries[1]);q['proposals'][-1]['parent']='missing';add('parent',q)
                q=deepcopy(queries[1]);q['proposals'][-1]['base']=99;add('future_base',q)
                q=deepcopy(queries[1]);q['proposals'][-1]['id']='p0';q['edges']=[['h0','h1']];add('duplicate_id',q)
                q=deepcopy(queries[1]);q['edges'] += [['p0','p1'],['p1','p0']];add('schedule_cycle',q)
                q=deepcopy(queries[1]);q['history'][1]['base']=99;add('invalid_history',q)
                q=deepcopy(queries[1]);q['proposals'][-1]['writes']={};add('empty_event',q)
                q=deepcopy(queries[1]);q['proposals'][-1]['writes']['b']['unsupported']=1;add('unknown_field',q)
                q=deepcopy(queries[1]);q['proposals'][-1]['writes']['b']['x']='bad-number';add('unknown_number',q)
                q=deepcopy(queries[2]);q['proposals'].append(event('overflow',{'d':{'x':8}},client='fourth'));add('event_bound',q)
                q=deepcopy(queries[1]);state=deepcopy(initial);state['d']['x']+=1;add('changed_root',q,state)
                q=deepcopy(queries[1]);q['proposals'][-1]['writes']={'ta':{'expr':dict(kind='select',control='d',low='b',high='a',threshold=0)}};add('control_bridge',q)
    return dict(seed=SEED,streams=streams,negative=negatives)
