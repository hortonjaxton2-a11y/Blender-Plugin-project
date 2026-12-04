"""Predeclared OS1 expectations and algorithm-blind holdout generator."""
from copy import deepcopy
from fractions import Fraction
import random
from os_support import hs,read,sha,key
from hs_cases import affine,select,state,event,query


def manual():
    rows=[]
    def add(name,q,status,minimum=None):rows.append(dict(kind='manual_new',name=name,query=q,expected=dict(status=status,min_edges=minimum)))
    s=state();a=event('p','a',x=1);b=event('q','a',expr=affine());c=event('r','b',x=2)
    add('one_edge_takeover',query(s,[],[a,b]),'PLANNED',1)
    add('two_edges_takeover_then_source',query(s,[],[a,b,c]),'PLANNED',2)
    add('reversed_input_order',query(s,[],[c,b,a]),'PLANNED',2)
    add('same_assignments',query(s,[],[a,event('q','a',x=1)]),'PLANNED',0)
    add('different_assignments',query(s,[],[a,event('q','a',x=2)]),'UNRESOLVED')
    add('explicit_freeze_binding',query(s,[],[event('p','a',x=1,expr=None),b]),'UNRESOLVED')
    add('same_value_different_definitions',query(s,[],[event('p','t',expr=affine('a',0,1)),event('q','t',expr=affine('b',0,1))]),'UNRESOLVED')
    q=query(s,[],[a,event('q','a',x=2)]);q['proposals'][1].update(client='p',parent='p')
    add('observed_value_replaced',q,'PLANNED',0)
    p=event('p','t',expr=affine('a'));q=event('q','t',expr=affine('b'));q.update(client='p',parent='p')
    add('observed_definition_replaced',query(s,[],[p,q]),'PLANNED',0)
    a=event('p','a',x=1);b=event('q','a',expr=affine());b.update(client='p',parent='p')
    add('ordinary_binding_follows_source',query(s,[],[a,b,c]),'PLANNED',0)
    add('three_way_cycle',query(s,[],[event('p','a',expr=affine('b')),event('q','b',expr=affine('c')),event('r','c',expr=affine('a'))]),'UNRESOLVED')
    d=state();d['t']['expr']=select()
    add('control_reactive',query(d,[],[event('p','a',x=2),event('q','gate',x=0),event('r','b',x=5)]),'PLANNED',0)
    h=event('h','c',x=4)
    add('stale_binding_generation',query(s,[h],[event('p','a',x=1),event('q','a',expr=affine())]),'PLANNED',1)
    add('bad_history_priority',query(s,[event('h','a',x=1),event('i','a',x=2)],[event('q','b',base=2,x=3)]),'REJECTED')
    add('future_context',query(s,[],[event('p','a',base=3,x=1)]),'REJECTED')
    add('already_constrained',query(s,[],[event('p','a',x=1),event('q','a',expr=affine()),c],[['p','q'],['q','r']]),'PLANNED',0)
    add('constraint_cycle',query(s,[],[event('p','a',x=1),event('q','b',x=1)],[['p','q'],['q','p']]),'REJECTED')
    add('outside_model',query(s,[],[event('p','a',x=0.5)]),'REJECTED')
    add('five_event_history',query(s,[event('h','c',x=4),event('i','gate',base=1,x=1)],
        [event('p','a',base=2,x=1),event('q','a',base=2,expr=affine()),event('r','b',base=2,x=2)]),'PLANNED',2)
    add('six_event_bound',query(s,[event('h','c',x=4),event('i','gate',base=1,x=1),event('j','c',base=2,x=5)],
        [event('p','a',base=3,x=1),event('q','a',base=3,expr=affine()),event('r','b',base=3,x=2)]),'REJECTED')
    return rows


def generated():
    rng=random.Random(2026113005);rows=[];values=[-2,Fraction(-1,2),0,Fraction(1,2),1,2,3]
    for family in range(6):
        for index in range(30):
            s=state()
            for row in s.values():row['x']=rng.choice(values)
            s['t']['expr']=select() if index%2 else dict(kind='affine',terms=[['a',rng.choice(values)],['b',rng.choice(values)]],bias=rng.choice(values))
            s['u']['expr']=affine('t',rng.choice(values),rng.choice(values))
            history=[]
            if index%3>=1:history.append(event('h','c',x=rng.choice(values)))
            if index%3==2:history.append(event('i','gate',base=1,x=rng.choice(values)))
            base=len(history) if index%4 else 0;third=index%2==0
            if family==0:
                proposals=[event('p','a',base,x=rng.choice(values)),event('q','b',base,x=rng.choice(values))]
                if index%5==0:proposals[0]['writes']['c']=dict(x=rng.choice(values))
                if third:proposals.append(event('r','gate',base,x=rng.choice(values)))
            elif family==1:
                proposals=[event('p','a',base,x=rng.choice(values)),event('q','a',base,x=rng.choice(values))]
                if index%3==0:proposals[1].update(client='p',parent='p')
                if third:proposals.append(event('r','b',base,x=rng.choice(values)))
            elif family==2:
                proposals=[event('p','a',base,x=s['b']['x'] if index%3 else rng.choice(values)),event('q','a',base,expr=affine())]
                if third:proposals.append(event('r','b',base,x=rng.choice(values)))
            elif family==3:
                proposals=[event('p','a',base,expr=None,x=rng.choice(values)),event('q','a',base,expr=affine())]
                if index%3==0:proposals[1].update(client='p',parent='p')
                if third:proposals.append(event('r','gate',base,x=rng.choice(values)))
            elif family==4:
                proposals=[event('p','t',base,expr=affine('a',rng.choice(values),rng.choice(values))),event('q','t',base,expr=select())]
                if index%3==0:proposals[1].update(client='p',parent='p')
                if third:proposals.append(event('r','b',base,x=rng.choice(values)))
            else:
                proposals=[event('p','a',base,expr=affine('b',rng.choice(values))),event('q','b',base,expr=affine('c',rng.choice(values)))]
                if third:proposals.append(event('r','c',base,expr=affine('a',rng.choice(values))))
            q=query(s,history,proposals)
            if index%7==0:q['edges'].append(['p','q'])
            rows.append(dict(kind='generated_new',name=f'f{family}-{index:02d}',family=family,query=q))
    return rows


def corpus():
    source=hs.OUT/'ordering/inputs.json';old=read(source)['cases']
    inherited=[dict(kind='inherited',name='hs1:'+r['name'],query=r['query'],source_index=i) for i,r in enumerate(old)]
    entries=manual()+generated()+inherited;indices={};unique=[];mapping=[]
    for r in entries:
        k=key(r['query'])
        if k not in indices:indices[k]=len(unique);unique.append(r)
        mapping.append(dict(kind=r['kind'],name=r['name'],unique_index=indices[k]))
    return dict(entries=entries,unique=unique,mapping=mapping,sources={source.relative_to(hs.ROOT).as_posix():sha(source)})
