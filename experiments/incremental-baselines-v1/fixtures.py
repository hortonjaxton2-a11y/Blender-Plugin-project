"""New fixed inputs; generation never consults any classifier or timing."""
from copy import deepcopy
from fractions import Fraction
import random

from ib_support import ROOT,read,sha,decode

SEED=2026112711


def node(x=0,expr=None):return dict(x=x,expr=expr)
def affine(source,weight=1,bias=0):return dict(kind='affine',terms=[[source,weight]],bias=bias)
def event(name,writes,client='author',base=1,parent=None):return dict(id=name,client=client,base=base,parent=parent,writes=writes)


def corpus():
    rng=random.Random(SEED);streams=[];guards=[]
    for seed in range(2):
        for size in [32,80,160]:
            for count in [1,2,4]:
                for profile in ['append','chain','bridge','revisit']:
                    initial={}
                    for g in range(count):
                        a,b,c,gate,t,u,v,z=[f'g{g}_{n}' for n in ['a','b','c','gate','t','u','v','z']]
                        initial.update({a:node(Fraction(rng.randint(-5,5),3)),b:node(Fraction(rng.randint(-5,5),2)),
                                        c:node(seed+2),gate:node(-1),
                                        t:node(expr=dict(kind='select',control=gate,threshold=0,low=a,high=b)),
                                        u:node(expr=affine(t,-3,Fraction(1,2))),
                                        v:node(expr=dict(kind='affine',terms=[[u,1],[c,-1]],bias=0)),z:node(expr=affine(v,2))})
                    for i in range(size-8*count):
                        source=f'g{i%count}_z' if i<2*count or i%3 else f'f{i-2*count:03d}'
                        initial[f'f{i:03d}']=node(expr=affine(source,0 if i%7==0 else Fraction(-1,2),i%3))
                    history=[event('h0',{'g0_gate':{'x':1}},base=0)]
                    p0=event('p0',{'g0_a':{'x':initial['g0_a']['x']+1}},client='alice')
                    if profile=='chain':
                        p1=event('p1',{'g0_a':{'x':initial['g0_a']['x']+2}},client='alice',parent='p0')
                        p2=event('p2',{'g0_a':{'x':initial['g0_a']['x']+3}},client='alice',parent='p1')
                    elif profile=='bridge':
                        other=1%count
                        p1=event('p1',{f'g{other}_u':{'expr':affine('g0_z')}},client='bob')
                        p2=event('p2',{'g0_u':{'expr':affine(f'g{other}_z')}},client='charlie')
                    else:
                        one=1%count;two=2%count
                        p1=event('p1',{f'g{one}_b':{'x':initial[f'g{one}_b']['x']+2}},client='bob')
                        p2=event('p2',{f'g{two}_c':{'x':initial[f'g{two}_c']['x']+3}},client='charlie')
                    name=f'{profile}-{count}-{size}-{seed}';queries=[]
                    for n in [1,2,3]:
                        ps=[p0,p1,p2][:n]
                        queries.append(dict(history=deepcopy(history),proposals=deepcopy(ps),edges=[['h0',p['id']] for p in ps],epoch=name))
                    queries.append(deepcopy(queries[0 if profile=='revisit' else 2]))
                    stream=dict(name=name,seed=seed,nodes=size,groups=count,profile=profile,initial=initial,queries=queries)
                    streams.append(stream)
                    if profile!='append':continue
                    def guard(label,changed,q):
                        guards.append(dict(name=name+':'+label,kind=label,initial=deepcopy(initial),warm=deepcopy(queries[0]),changed_initial=changed,query=q))
                    state=deepcopy(initial);state['g0_t']['expr']['low']='missing';guard('unselected_missing',state,deepcopy(queries[1]))
                    state=deepcopy(initial);state['g0_u']['expr']=affine('g0_z',0);guard('zero_cycle',state,deepcopy(queries[1]))
                    q=deepcopy(queries[1]);q['proposals'][-1]['writes']={'g0_gate':{'x':-2}};guard('control_switch',deepcopy(initial),q)
                    q=deepcopy(queries[1]);q['proposals'][-1]['parent']='absent';guard('missing_parent',deepcopy(initial),q)
                    q=deepcopy(queries[1]);next(iter(q['proposals'][-1]['writes'].values()))['alien']=1;guard('unknown_field',deepcopy(initial),q)
                    q=deepcopy(queries[1]);q['epoch']='new';guard('epoch',deepcopy(initial),q)
    old=ROOT/'results/component-reuse-v1/2026-11-27/validated-fair'
    prior=read(old/'inputs.json');regression=[]
    saved=[decode(line) for line in (old/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    references={(r['kind'],r['name']):r['reference'] for r in saved}
    for stream in prior['streams']:
        for i,q in enumerate(stream['queries']):
            name=stream['name']+':'+str(i)
            regression.append(dict(name='main:'+name,initial=stream['initial'],query=q,reset=i==0,warm=None,
                                   reference=references[('main',name)]))
    for case in prior['negative']:
        regression.append(dict(name='negative:'+case['name'],initial=case['changed_initial'],query=case['query'],reset=True,
                               warm=dict(initial=case['initial'],query=case['warm']),reference=references[('negative',case['name'])]))
    for i,case in enumerate(prior['regression']):
        regression.append(dict(name='regression:'+case['name'],initial=case['initial'],query=case['query'],reset=i==0,warm=None,
                               reference=references[('regression',case['name'])]))
    return dict(seed=SEED,streams=streams,negative=guards,regression=regression,
                inherited_sources={p.relative_to(ROOT).as_posix():sha(p) for p in [old/'inputs.json',old/'records.jsonl']})
