"""Predeclared counterconditions and unfiltered fixed-seed AE1 inputs."""
from fractions import Fraction
import random
from ae_support import ROOT,decode,key
from hs_cases import state,event,query,affine,select


def twins(value=1,source=1):
    s=state();s['b']['x']=source
    return query(s,[],[event('p','a',x=value),event('q','a',expr=affine()),event('r','a',x=value)])


def replacement(value=1):
    return query(state(),[event('h','a',x=0)],[event('p','a',base=1,x=value),event('q','a',base=1,expr=affine())])


def retired(see=True,source=1):
    s=state();s['b']['x']=source
    return query(s,[event('h','a',x=0)],[event('p','a',base=int(see),x=1),event('r','a',x=1),event('q','a',expr=affine())])


def manual():
    rows=[]
    def add(name,q,status,certificate=None):rows.append(dict(kind='manual_new',name=name,query=q,expected=status,certificate=certificate))
    add('equal_values_wrong_entry',twins(0),'UNRESOLVED','live_binding_entry_exclusion')
    add('equal_values_matching_entry',twins(),'PLANNED')
    add('replacement_wrong_entry',replacement(2),'UNRESOLVED','live_binding_entry_exclusion')
    add('replacement_matching_entry',replacement(),'PLANNED')
    add('third_write_retires_old_unequal_value',retired(),'PLANNED')
    add('three_live_values_disagree',retired(False),'UNRESOLVED','live_binding_values_disagree')
    q=retired();q['initial']['b']['x']=2;q['initial']['c']['x']=1
    q['proposals']=[event('r','a',x=1),event('q','a',expr=affine()),event('w','b',expr=affine('c'))]
    q['history'][0]['writes']['a']['x']=1;q['edges']=[['h',e['id']] for e in q['proposals']]
    add('source_definition_change_can_coordinate',q,'PLANNED')
    q=retired(False);q['history'][0]['writes']['a']['x']=2
    for e in q['proposals'][:2]:e['writes']['a']['x']=2
    add('three_equal_wrong_entry',q,'UNRESOLVED','live_binding_entry_exclusion')
    q=retired(False);q['history'][0]['writes']['a']['x']=1;add('three_equal_matching_entry',q,'PLANNED')
    h=[event('h','a',x=0),event('i','a',base=1,x=1)]
    p=event('p','a',base=2,x=2);b=event('q','a',base=2,expr=affine());b.update(client='p',parent='p')
    add('binder_observes_every_assignment',query(state(),h,[p,b]),'PLANNED')
    q=retired(False);q['edges']=[['h','p'],['p','r'],['r','q']]
    add('execution_order_is_not_retirement',q,'UNRESOLVED','live_binding_values_disagree')
    q=twins();q['proposals'][0]['writes']['a']['expr']=None;add('explicit_freeze_declined',q,'UNRESOLVED')
    h=[event('h','a',x=1)];b=event('q','a',base=1,expr=affine());u=event('u','a',base=1,expr=None,x=1);u.update(client='q',parent='q')
    add('additional_unbind_declined',query(state(),h,[event('p','a',base=1,x=1),b,u]),'PLANNED')
    add('two_bindings_declined',query(state(),h,[b,event('r','a',base=1,expr=affine())]),'PLANNED')
    q=twins();q['initial']['a']['expr']=affine();add('initial_bound_invalid',q,'REJECTED')
    q=twins();q['proposals'][0]['parent']='missing';add('missing_parent_wait',q,'REJECTED')
    h=[event('h','a',x=1),event('b','a',base=1,expr=affine())]
    add('historical_binding_blocks_stale_raw',query(state(),h,[event('p','a',x=1)]),'UNRESOLVED','generalized_binding_order_cycle')
    q=twins();q['proposals'][1]['writes']['b']=dict(x=2);add('binder_atomic_source_wrong',q,'UNRESOLVED','live_binding_entry_exclusion')
    q=twins(2);q['proposals'][1]['writes']['b']=dict(x=2);add('binder_atomic_source_matching',q,'PLANNED')
    q=twins(2);q['proposals'][1]['writes']['a']['expr']=affine('b',-2,1);add('negative_affine_wrong',q,'UNRESOLVED','live_binding_entry_exclusion')
    q=twins();q['initial']['gate']['x']=0;q['proposals'][1]['writes']['a']['expr']=select('b','c')
    add('select_threshold_equal_high',q,'UNRESOLVED','live_binding_entry_exclusion')
    q=twins(Fraction(1,2));q['proposals'][1]['writes']['a']['expr']=affine('b',Fraction(1,2))
    add('rational_matching',q,'PLANNED')
    q=twins(0,0);q['history']=[event('h','b',x=2)];add('unfenced_history_stays_fallback',q,'UNRESOLVED')
    s=state();s['b']['x']=2
    h=[event('h','a',x=0),event('i','a',base=1,x=1)]
    p=[event('p','a',base=2,x=2),event('r','a',x=2),event('q','a',base=2,expr=affine())]
    add('five_event_causal_replacement',query(s,h,p),'PLANNED')
    assert len(rows)==24
    return rows


def generated():
    rng=random.Random(2026120301);values=[-3,Fraction(-3,2),-1,0,Fraction(1,2),1,2,4];rows=[]
    for family in range(12):
        for i in range(20):
            s=state()
            for node in s.values():node['x']=rng.choice(values)
            x,y,z=[rng.choice(values) for _ in range(3)];w=rng.choice([-2,-1,0,1,2]);bias=rng.choice(values)
            expr=affine('b',w,bias);entry=w*s['b']['x']+bias
            h=[];p=[event('p','a',x=x),event('q','a',expr=expr),event('r','a',x=x)];edges=None
            if family==1:
                for a in [p[0],p[2]]:a['writes']['a']['x']=entry if i%2 else y
            elif family==2:
                h=[event('h','a',x=x)];p=[event('p','a',base=1,x=y),event('q','a',base=1,expr=expr)]
            elif family in {3,4}:
                h=[event('h','a',x=x)];p=[event('p','a',base=1,x=y),event('r','a',x=y if family==3 else z),event('q','a',expr=expr)]
                if family==4 and i%2:p[0]['base']=0
            elif family==5:
                h=[event('h','a',x=x),event('i','a',base=1,x=y)]
                p=[event('p','a',base=2,x=z),event('r','a',x=z),event('q','a',base=2,expr=expr)]
            elif family==6:
                h=[event('h','a',x=x)];p=[event('p','a',x=x),event('q','a',expr=select('b','c')),event('w','gate' if i%2 else 'b',x=y)]
            elif family==7:
                if i%2:p[0]['writes']['a']['expr']=None
                else:s['a']['expr']=expr
            elif family==8:
                h=[event('h','a',x=x)];p=[event('p','a',x=x),event('q','a',base=1,expr=expr),event('r','a',base=1,expr=affine('c'))]
                if i%2:p[2]['writes']['a']=dict(expr=None,x=y);p[2].update(client='q',parent='q')
            elif family==9:
                h=[event('h','a',x=x)];p=[event('p','a',x=x),event('q','a',expr=expr),event('w','b',expr=affine('c',w,bias))]
                p[2]['writes']['c']=dict(x=y)
            elif family==10:edges=[['q','p']] if i%2 else [['q','r'],['r','p']]
            elif family==11:h=[event('h','b',x=y)];edges=[]
            rows.append(dict(kind='generated_new',name=f'ae{family}-{i:02d}',query=query(s,h,p,edges)))
    return rows


def corpus():
    path=ROOT/'results/order-constraints-v1/2026-12-02/validated/records.jsonl'
    old=[decode(s) for s in path.read_text(encoding='utf-8').splitlines()]
    entries=manual()+generated()+[dict(kind='inherited',name=r['name'],query=r['query'],old_index=r['index']) for r in old]
    lookup={};unique=[];mapping=[]
    for row in entries:
        k=key(row['query'])
        if k not in lookup:lookup[k]=len(unique);unique.append(row)
        mapping.append(lookup[k])
    assert len(entries)==1653 and len(old)==1389
    return dict(entries=entries,unique=unique,mapping=mapping)
