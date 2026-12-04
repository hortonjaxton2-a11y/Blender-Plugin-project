"""Fixed, algorithm-blind HS1 cases. Expectations precede the first run."""
from copy import deepcopy
from fractions import Fraction
import random
from hs_support import bs2,read,sha,key


def affine(source='b',weight=1,bias=0):return dict(kind='affine',terms=[[source,weight]],bias=bias)
def select(low='a',high='b'):return dict(kind='select',control='gate',threshold=0,low=low,high=high)
def state():return {k:dict(x=v,expr=None) for k,v in [('a',0),('b',1),('c',3),('gate',-1),('t',0),('u',0)]}
def event(name,target,base=0,**patch):return dict(id=name,client=name,base=base,parent=None,writes={target:patch})
def query(s,h,p,edges=None):
    if edges is None:
        edges=[[a['id'],b['id']] for a,b in zip(h,h[1:])]
        if h:edges += [[h[-1]['id'],e['id']] for e in p]
    return dict(initial=deepcopy(s),history=deepcopy(h),proposals=deepcopy(p),edges=deepcopy(edges),epoch='hs1')


def manual():
    rows=[]
    def add(name,q,expected):rows.append(dict(kind='manual_new',name=name,query=q,expected=expected))
    s=state();a=event('set','a',x=1);b=event('bind','a',expr=affine());update=event('update','b',base=2,x=2)
    add('empty',query(s,[],[]),'SAFE')
    add('source',query(s,[],[a]),'SAFE')
    add('independent',query(s,[],[a,event('other','c',x=4)]),'SAFE')
    d=state();d['t']['expr']=dict(kind='affine',terms=[['a',1],['b',1]],bias=0)
    add('derived_sum_reactive',query(d,[],[a,event('other','b',x=2)]),'SAFE')
    add('same_value',query(s,[],[a,event('same','a',x=1)]),'SAFE')
    add('different_value',query(s,[],[a,event('other','a',x=2)]),'CONFLICT')
    add('takeover_unordered',query(s,[],[a,b]),'CONFLICT')
    add('takeover_ordered',query(s,[],[a,b],[['set','bind']]),'SAFE')
    add('takeover_wrong_value',query(s,[],[event('set','a',x=2),b],[['set','bind']]),'CONFLICT')
    freeze=event('set','a',expr=None,x=1)
    add('explicit_freeze',query(s,[],[freeze,b],[['set','bind']]),'CONFLICT')
    add('history_follows',query(s,[a,b],[update]),'SAFE')
    add('history_freeze',query(s,[freeze,b],[update]),'INVALID_HISTORY')
    add('schedule_cycle',query(s,[],[a,b],[['set','bind'],['bind','set']]),'UNSCHEDULABLE')
    p=deepcopy(a);p['parent']='missing';add('missing_parent',query(s,[],[p]),'WAIT')
    p=deepcopy(a);p['base']=1;add('future_base',query(s,[],[p]),'WAIT')
    add('unsupported_expression',query(s,[],[event('bad','a',expr=dict(kind='sine'))]),'UNKNOWN')
    add('self_cycle',query(s,[],[event('bad','a',expr=affine('a'))]),'INVALID')
    add('zero_weight_cycle',query(s,[],[event('bad','a',expr=affine('a',0))]),'INVALID')
    add('inactive_cycle',query(s,[],[event('bad','a',expr=select('b','a'))]),'INVALID')
    d=state();d['t']['expr']=select()
    add('inactive_branch_write',query(d,[],[event('other','b',x=7)]),'SAFE')
    add('threshold_equality',query(d,[],[event('switch','gate',x=0),event('other','b',x=7)]),'SAFE')
    add('three_operation_cycle',query(s,[],[event('ab','a',expr=affine('b')),event('bc','b',expr=affine('c')),event('ca','c',expr=affine('a'))]),'CONFLICT')
    add('damaged_history',query(s,[a,event('other','a',x=2)],[]),'INVALID_HISTORY')
    p=event('atomic','a',x=4);p['writes']['b']=dict(x=5)
    add('atomic_two_sources',query(d,[],[p,event('switch','gate',x=0)]),'SAFE')
    p=event('second','a',x=2);p.update(client='set',parent='set')
    add('local_parent_replaces',query(s,[],[a,p]),'SAFE')
    d=state();d['t']['expr']=affine('b',Fraction(-1,2),3)
    add('negative_affine',query(d,[],[event('other','b',x=3)]),'SAFE')
    add('bound_raw_assignment',query(d,[],[event('bad','t',x=2)]),'INVALID')
    add('six_events',query(s,[],[event(str(i),'a',x=i) for i in range(6)]),'UNKNOWN')
    add('missing_dependency',query(s,[],[event('bad','t',expr=affine('absent'))]),'INVALID')
    return rows


def generated():
    rng=random.Random(2026113003);rows=[];values=[Fraction(-3,2),-1,0,Fraction(1,2),1,2,3]
    for family in range(6):
        for index in range(20):
            s=state()
            for row in s.values():row['x']=rng.choice(values)
            shape=rng.randrange(3)
            if shape==1:s['t']['expr']=dict(kind='affine',terms=[['a',rng.choice(values)],['b',rng.choice(values)]],bias=rng.choice(values))
            if shape==2:s['t']['expr']=select()
            s['u']['expr']=affine('t',rng.choice(values),rng.choice(values))
            h=[]
            if index%4==0:h=[event('h','c',x=rng.choice(values))]
            base=len(h);third=index%2==0
            if family==0:
                p=[event('p','a',base,x=rng.choice(values)),event('q','b',base,x=rng.choice(values))]
                if third:p.append(event('r','gate',base,x=rng.choice(values)))
            elif family==1:
                p=[event('p','t',base,expr=affine('a',rng.choice(values),rng.choice(values))),event('q','t',base,expr=select())]
                if third:p.append(event('r','gate',base,x=rng.choice(values)))
            elif family==2:
                p=[event('p','t',base,expr=None,x=rng.choice(values)),event('q','b',base,x=rng.choice(values))]
                if third:p.append(event('r','t',base,expr=affine('b')))
            elif family==3:
                p=[event('p','a',base,x=rng.choice(values)),event('q','t',base,expr=select())]
                p[0]['writes']['b']=dict(x=rng.choice(values))
                if third:p.append(event('r','gate',base,x=rng.choice(values)))
            elif family==4:
                p=[event('p','a',base,x=rng.choice(values)),event('q','a',base,x=rng.choice(values))]
                p[1].update(client='p',parent='p')
                if third:p.append(event('r','b',base,x=rng.choice(values)))
            else:
                p=[event('p','a',base,x=rng.choice(values)),event('q','a',base,expr=affine('b'))]
                if third:p.append(event('r','b',base,x=rng.choice(values)))
            rows.append(dict(kind='generated_new',name=f'mixed-{family}-{index:02d}',family=family,query=query(s,h,p)))
    return rows


def corpus():
    path=bs2.OUT/'validated-fixed/inputs.json';old=read(path);inherited=[]
    for group in ['manual','generated','inherited','witnesses']:
        for i,c in enumerate(old[group]):
            inherited.append(dict(kind='inherited',name=group+':'+c['name'],query=c['query'],provenance=dict(file=path.as_posix(),pointer=f'/{group}/{i}')))
    first=[]
    for i,t in enumerate(old['traces']):
        for j,c in enumerate(t['calls']):
            row=dict(kind='inherited',name=f"trace:{t['name']}:{j}",query=c['query'],provenance=dict(file=path.as_posix(),pointer=f'/traces/{i}/calls/{j}'))
            inherited.append(row)
            if j==0 and t['canonical']:first.append(dict(row,kind='canonical_first',group=t['group']))
    assert len(inherited)==1603 and len(first)==51
    new_manual,new_generated=manual(),generated();entries=new_manual+new_generated+inherited
    unique=[];index={};mapping=[]
    for row in entries:
        k=key(row['query'])
        if k not in index:index[k]=len(unique);unique.append(row)
        mapping.append(dict(kind=row['kind'],name=row['name'],unique_index=index[k],provenance=row.get('provenance')))
    return dict(manual=new_manual,generated=new_generated,inherited=inherited,unique=unique,mapping=mapping,
                cost=new_manual+new_generated+first,ordering=new_manual+new_generated[:48],
                sources={path.as_posix():sha(path)})
