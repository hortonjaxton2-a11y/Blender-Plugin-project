"""Predeclared examples and a new, verdict-independent generator."""
from fractions import Fraction
import random
from os4_support import previous,read,sha,key
from hs_cases import affine,select,state,event,query


def manual():
    rows=[]
    def pair(v,expr=None,base=0):return [event('p','a',base,x=v),event('q','a',base,expr=expr or affine())]
    def add(name,s,h,p,status,n=None,edges=None,checks=None):
        rows.append(dict(kind='manual_new',name=name,query=query(s,h,p,edges),expected=dict(status=status,min_edges=n),domain_checks=checks or {}))
    s=state();s['b']['x']=0;h=[event('h','b',x=2)]
    add('head_removes_old_value',s,h,pair(0),'UNRESOLVED',checks=dict(head_values=True,atomic_values=False,entry_values=True))
    add('head_same_as_assignment',s,h,pair(2),'PLANNED',1)
    add('proposal_restores_old_value',s,h,pair(0)+[event('r','b',base=1,x=0)],'PLANNED',2)
    add('missing_history_edges_decline_head',s,h,pair(0),'UNRESOLVED',edges=[],checks=dict(head_used=False))
    add('causal_prefix_without_explicit_edges',s,h,pair(0,base=1),'UNRESOLVED',edges=[],checks=dict(head_used=True,entry_values=True))
    p=pair(0);p[1]['writes']['b']=dict(x=2)
    add('atomic_write_removes_old_value',s,[],p,'UNRESOLVED',checks=dict(head_values=False,atomic_values=True,entry_values=True))
    p=pair(2);p[1]['writes']['b']=dict(x=2)
    add('atomic_write_rescues',s,[],p,'PLANNED',1)
    p=pair(0);p[1]['base']=1;p[1]['writes']['b']=dict(x=4)
    add('head_and_atomic_override',s,h,p,'UNRESOLVED',checks=dict(entry_values=True))
    p=pair(4);p[1]['base']=1;p[1]['writes']['b']=dict(x=4)
    add('head_then_atomic_rescue',s,h,p,'PLANNED',1)
    d=state();d['b']['x']=3;d['c']['x']=7;p=pair(3,select('b','c'));p[1]['writes']['gate']=dict(x=0)
    add('atomic_control_threshold',d,[],p,'UNRESOLVED',checks=dict(atomic_values=True))
    p=pair(7,select('b','c'));p[1]['writes']['gate']=dict(x=0)
    add('atomic_control_rescue',d,[],p,'PLANNED',1)
    p=pair(3);p[1]['writes']['b']=dict(expr=affine('c'));p[1]['writes']['c']=dict(x=7)
    add('atomic_source_redefinition',d,[],p,'UNRESOLVED',checks=dict(atomic_values=True))
    p=pair(7);p[1]['writes']['b']=dict(expr=affine('c'));p[1]['writes']['c']=dict(x=7)
    add('atomic_redefinition_rescues',d,[],p,'PLANNED',1)
    d=state();d['b']['expr']=affine('c');p=pair(1,affine('c'))
    p[1]['writes'].update(b=dict(expr=None,x=2),c=dict(expr=affine('b')))
    add('atomic_breaks_union_cycle',d,[],p,'UNRESOLVED',checks=dict(atomic_values=True))
    p=pair(0);p[1]['writes']['b']=dict(expr=None)
    add('empty_unbind_keeps_free_value',s,[],p+[event('r','b',x=2)],'PLANNED',2)
    d=state();d['b']['expr']=affine('c');p=pair(0);p[1]['writes']['b']=dict(expr=None)
    add('uncaptured_unbind_invalid_generation',d,[],p,'REJECTED')
    d=state();d['b']['x']=0;h2=[event('h','b',expr=affine('c'))];p=pair(3);p[1]['writes']['b']=dict(x=3)
    add('stale_raw_write_bound_source',d,h2,p,'UNRESOLVED')
    p=pair(3);p[1]['base']=1;p[1]['writes']['b']=dict(expr=None,x=3)
    add('observed_atomic_unbind',d,h2,p,'PLANNED',1)
    h2=[event('h','b',x=2),event('i','a',base=1,x=0)]
    add('assignment_in_history',s,h2,[event('q','a',expr=affine())],'UNRESOLVED',checks=dict(head_used=True,entry_values=True))
    h2=[event('h','b',x=2),event('q','a',base=1,expr=affine())]
    add('binder_in_history_no_head',s,h2,[event('p','a',x=0)],'UNRESOLVED',checks=dict(head_used=False))
    p=pair(1);p[1].update(client='p',parent='p');p[1]['writes']['b']=dict(x=2)
    add('observed_assignment_replaced',s,[],p,'PLANNED',0)
    p=pair(2);p[0]['writes']['a']['expr']=None;p[1]['writes']['b']=dict(x=2)
    add('explicit_freeze_stays_protected',s,[],p,'UNRESOLVED')
    d=state();d['b']['x']=d['c']['x']=0;p=pair(2,dict(kind='affine',terms=[['b',1],['c',1]],bias=0));r=event('r','b',x=2);r['writes']['c']=dict(x=2)
    add('unrelated_atomic_correlation_still_lost',d,[],p+[r],'UNRESOLVED',checks=dict(entry_values=False))
    p=pair(0)+[event('r','a',x=2)]
    add('three_target_writes_not_n1',s,[],p,'UNRESOLVED')
    p=pair(1,affine('b',0,1));p[1]['writes']['b']=dict(x=2)
    add('zero_weight_atomic_change',s,[],p,'PLANNED',1)
    p=pair(-2,affine('b',-1));p[1]['writes']['b']=dict(x=2)
    add('negative_weight_atomic_rescue',s,[],p,'PLANNED',1)
    add('past_not_ordered_without_proposals',s,[event('h','b',x=2),event('i','b',x=0)],[],'REJECTED',edges=[])
    return rows


def generated():
    rng=random.Random(2026120105);values=[-3,Fraction(-3,2),-1,0,Fraction(1,2),1,2,4];rows=[]
    for family in range(8):
        for index in range(30):
            s=state()
            for row in s.values():row['x']=rng.choice(values)
            w=rng.choice([-2,-1,0,1,2]);bias=rng.choice(values);b1=rng.choice(values);b2=rng.choice(values)
            h=[];p=[event('p','a',x=w*s['b']['x']+bias),event('q','a',expr=affine('b',w,bias))]
            if family==0:
                h=[event('h','b',x=b1),event('i','b',base=1,x=b2)]
                p[0]['writes']['a']['x']=[w*s['b']['x']+bias,w*b1+bias,w*b2+bias][index%3]
            elif family==1:
                h=[event('h','b',x=b1)] if index%2 else []
                p[1]['writes']['b']=dict(x=b2);p[0]['writes']['a']['x']=[w*s['b']['x']+bias,w*b1+bias,w*b2+bias][index%3]
            elif family==2:
                h=[event('h','b',x=b1)];p.append(event('r','b',base=1,x=b2))
                p[0]['writes']['a']['x']=[w*b1+bias,w*b2+bias,w*s['b']['x']+bias][index%3]
            elif family==3:
                h=[event('h','gate',x=rng.choice([-1,0,1]))] if index%2 else []
                p[1]['writes']['a']['expr']=select('b','c');p[1]['writes']['gate']=dict(x=rng.choice([-1,0,1]))
                p[0]['writes']['a']['x']=rng.choice([s['b']['x'],s['c']['x'],rng.choice(values)])
                if index%3==0:p[1]['writes']['c']=dict(x=b2)
            elif family==4:
                p[1]['writes']['b']=dict(expr=affine('c',w,bias));p[1]['writes']['c']=dict(x=b2)
                p[0]['writes']['a']['x']=rng.choice([w*(w*b2+bias)+bias,w*s['b']['x']+bias,rng.choice(values)])
            elif family==5:
                s['b']['expr']=affine('c',w,bias)
                p[1]['writes']['b']=dict(expr=None,x=b2)
                p[0]['writes']['a']['x']=rng.choice([w*b2+bias,rng.choice(values)])
                if index%3==0:p[1]['writes']['c']=dict(expr=affine('b',w))
            elif family==6:
                h=[event('h','b',x=b1)]
                if index%3==0:p[1].update(client='p',parent='p')
                elif index%3==1:p[0]['writes']['a']['expr']=None
                else:p.append(event('r','a',x=w*b1+bias))
            else:
                p[1]['writes']['a']['expr']=dict(kind='affine',terms=[['b',w],['c',-1]],bias=bias)
                r=event('r','b',x=b1);r['writes']['c']=dict(x=b2);p.append(r)
                p[0]['writes']['a']['x']=rng.choice([w*b1-s['c']['x']+bias,w*s['b']['x']-b2+bias,w*b1-b2+bias])
            if index%2:
                for e in p:e['base']=len(h)
            q=query(s,h,p)
            if index%11==0:q['edges']=[[a['id'],b['id']] for a,b in zip(h,h[1:])]
            if index%13==0:q['edges'].append(['p','q'])
            rows.append(dict(kind='generated_new',name=f'h{family}-{index:02d}',family=family,query=q))
    return rows


def corpus():
    path=previous.OUT/'validated-initial/inputs.json';old=read(path)['unique']
    entries=manual()+generated()+[dict(kind='inherited',name='os3:'+r['name'],query=r['query'],source_index=i) for i,r in enumerate(old)]
    unique=[];indices={};mapping=[]
    for row in entries:
        k=key(row['query'])
        if k not in indices:indices[k]=len(unique);unique.append(row)
        mapping.append(dict(name=row['name'],kind=row['kind'],unique_index=indices[k]))
    return dict(entries=entries,unique=unique,mapping=mapping,sources={path.relative_to(previous.ROOT).as_posix():sha(path)})
