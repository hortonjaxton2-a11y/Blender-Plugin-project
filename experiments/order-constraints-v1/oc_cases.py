"""Predeclared causal/execution contrasts and an unfiltered seeded corpus."""
from copy import deepcopy
from fractions import Fraction
import random
from oc_support import ROOT,read,decode,key
from hs_cases import state,event,query,affine,select


def pair(v=1):
    return query(state(),[],[event('p','a',x=v),event('q','a',expr=affine())])


def triple(v=0,w=2):
    q=pair(v);q['proposals'].append(event('r','a',x=w));q['initial']['b']['x']=w
    return q


def manual():
    rows=[]
    def add(name,q,status,rule=None):rows.append(dict(kind='manual_new',name=name,query=q,expected=status,expected_rule=rule))
    q=pair();q['edges']=[['q','p']];add('reverse_same_value',q,'UNRESOLVED','necessary_order_cycle')
    q=pair();q['proposals'].append(event('r','c',x=5));q['edges']=[['q','r'],['r','p']]
    add('reverse_transitive',q,'UNRESOLVED','necessary_order_cycle')
    q=pair();q['proposals'][0]['writes']['c']=dict(expr=affine('b'));q['proposals'][1]['writes']['c']=dict(x=1)
    add('two_necessary_edges_cycle',q,'UNRESOLVED','necessary_order_cycle')
    q=pair();q=query(q['initial'],[q['proposals'][1]],[q['proposals'][0]])
    add('history_binding_stale_assignment',q,'UNRESOLVED','necessary_order_cycle')
    add('pair_can_coordinate',pair(),'PLANNED')
    q=pair();q['edges']=[['p','q']];add('pair_already_safe',q,'PLANNED')
    add('two_different_assignments',triple(),'UNRESOLVED','different_free_assignments_before_binding')
    q=triple();q['edges']=[['p','r']];add('execution_is_not_observation',q,'UNRESOLVED','different_free_assignments_before_binding')
    q=triple();q['proposals'][1].update(client='p',parent='p')
    add('binder_observation_cannot_repair_prefix',q,'UNRESOLVED','different_free_assignments_before_binding')
    q=triple();q['proposals'][2].update(client='p',parent='p');add('causal_assignment_replaces',q,'PLANNED')
    add('same_assignments',triple(2,2),'PLANNED')
    q=triple();q['proposals'][0]['writes']['a']['expr']=None;add('explicit_freeze_not_c9',q,'UNRESOLVED')
    q=triple();q['initial']['a']['expr']=affine();add('initial_bound_invalid_generation',q,'REJECTED')
    q=triple();q['edges']=[['p','r'],['r','p']];add('execution_cycle_rejected',q,'REJECTED')
    q=triple();q['proposals'][2]['parent']='absent';add('missing_parent_rejected',q,'REJECTED')
    q=triple();q['proposals'][1]['writes']['a']['expr']=affine('a',0);add('zero_weight_self_reference_invalid',q,'REJECTED')
    q=triple(Fraction(1,2),Fraction(-1,2));add('rational_different_values',q,'UNRESOLVED','different_free_assignments_before_binding')
    q=pair();h=event('h','a',x=0);q=query(q['initial'],[h],[event('r','a',base=1,x=1),q['proposals'][1]])
    add('observed_historical_assignment_replaced',q,'PLANNED')
    assert len(rows)==18
    return rows


def generated():
    rng=random.Random(2026120201);values=[-3,Fraction(-3,2),-1,0,Fraction(1,2),1,2,4];rows=[]
    for family in range(8):
        for i in range(20):
            x,y=rng.choice(values),rng.choice(values);s=state()
            for row in s.values():row['x']=rng.choice(values)
            weight=rng.choice([-2,-1,0,1,2]);bias=rng.choice(values)
            expr=affine('b',weight,bias)
            if family==4:expr=select('b','c')
            entry=(weight*s['b']['x']+bias if family!=4 else s['b' if s['gate']['x']<0 else 'c']['x'])
            p=[event('p','a',x=x),event('q','a',expr=expr),event('r','a',x=y)];h=[];edges=[]
            if family==0: # Different and equal raw writes, varying values.
                p[2]['writes']['a']['x']=x if i%4==0 else y
            elif family==1: # Observation replacement vs mere execution order.
                p[2]['writes']['a']['x']=entry
                if i%2:p[2].update(client='p',parent='p')
                else:edges=[['p','r']]
            elif family==2: # N1 reverse/no reverse, including transitive edges.
                p[0]['writes']['a']['x']=entry;p[2]=event('r','u',x=y)
                edges=[['q','p']] if i%3==0 else ([['q','r'],['r','p']] if i%3==1 else [])
            elif family==3: # Observation by binder does not retire past failed prefixes.
                p[1].update(client='p',parent='p');p[2]['writes']['a']['x']=entry
            elif family==4: # Select binding; no branch reference pruning.
                p[2]['writes']['a']['x']=entry
            elif family==5: # Counterconditions: explicit freeze or initial binding.
                if i%2:p[0]['writes']['a']['expr']=None
                else:s['a']['expr']=expr
            elif family==6: # One historical assignment, seen or stale proposals.
                h=[p.pop(0)]
                if i%2:
                    for e in p:e['base']=1
                edges=[[h[0]['id'],e['id']] for e in p]
            else: # Cross-target N1 cycle or a compatible direction.
                p=p[:2];p[0]['writes']['a']['x']=entry
                p[0]['writes']['c']=dict(expr=affine('b'))
                p[1]['writes']['c']=dict(x=s['b']['x'])
                if i%2:p[1].update(client='p',parent='p')
            q=query(s,h,p,edges)
            rows.append(dict(kind='generated_new',name=f'oc{family}-{i:02d}',query=q))
    return rows


def corpus():
    path=ROOT/'results/joint-entry-v1/2026-12-01/validated-final/records.jsonl'
    old=[decode(s) for s in path.read_text(encoding='utf-8').splitlines()]
    entries=manual()+generated()+[dict(kind='inherited',name=r['name'],query=r['query'],old_index=r['index']) for r in old]
    unique=[];lookup={};mapping=[]
    for row in entries:
        k=key(row['query'])
        if k not in lookup:lookup[k]=len(unique);unique.append(row)
        mapping.append(lookup[k])
    assert len(entries)==1390 and len(old)==1212
    return dict(entries=entries,unique=unique,mapping=mapping)
