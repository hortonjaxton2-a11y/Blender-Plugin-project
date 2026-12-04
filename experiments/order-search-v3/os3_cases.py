"""Fixed manual cases and new generation; no verdict-based case selection."""
from fractions import Fraction
import random
from os3_support import previous,read,sha,key
from hs_cases import affine,select,state,event,query


def manual():
    rows=[]
    def pair(value,expr=None):return [event('p','a',x=value),event('q','a',expr=expr or affine())]
    def add(name,s,p,status,n=None,h=None,domain=None):
        rows.append(dict(kind='manual_new',name=name,query=query(s,h or [],p),expected=dict(status=status,min_edges=n),domain_expected=domain))
    s=state();s['b']['x']=0
    add('same_value_write_cannot_rescue',s,pair(1)+[event('r','b',x=0)],'UNRESOLVED',domain='both_exclude')
    add('interval_hole',s,pair(1)+[event('r','b',x=2)],'UNRESOLVED',domain='values_only')
    add('outside_hull',s,pair(3)+[event('r','b',x=2)],'UNRESOLVED',domain='both_exclude')
    add('source_rescues',s,pair(2)+[event('r','b',x=2)],'PLANNED',2,domain='both_include')
    add('source_moves_after_entry',s,pair(0)+[event('r','b',x=2)],'PLANNED',2,domain='both_include')
    add('source_same_value_matches',s,pair(0)+[event('r','b',x=0)],'PLANNED',1,domain='both_include')
    p=pair(2);p[1]['writes']['b']=dict(x=2)
    add('atomic_binder_rescues',s,p,'PLANNED',1,domain='both_include')
    p=pair(1);p[1]['writes']['b']=dict(x=2)
    add('atomic_binder_hole',s,p,'UNRESOLVED',domain='values_only')
    d=state();d['b']['x']=3;d['c']['x']=7
    add('control_branch_hole',d,pair(5,select('b','c'))+[event('r','gate',x=0)],'UNRESOLVED',domain='values_only')
    add('control_threshold_rescues',d,pair(7,select('b','c'))+[event('r','gate',x=0)],'PLANNED',2,domain='both_include')
    add('negative_affine_hole',s,pair(-1,affine('b',-2,1))+[event('r','b',x=2)],'UNRESOLVED',domain='values_only')
    add('zero_weight_changes',s,pair(1,affine('b',0,1))+[event('r','b',x=2)],'PLANNED',1,domain='both_include')
    d=state();d['b']['x']=d['c']['x']=0
    p=pair(2,dict(kind='affine',terms=[['b',1],['c',1]],bias=0));r=event('r','b',x=2);r['writes']['c']=dict(x=2)
    add('correlation_overapproximation',d,p+[r],'UNRESOLVED',domain='both_include')
    p=pair(2);p[1].update(client='p',parent='p')
    add('observed_assignment_replaced',s,p,'PLANNED',0)
    p=pair(1);p[0]['writes']['a']['expr']=None
    add('explicit_freeze',s,p+[event('r','b',x=2)],'UNRESOLVED')
    add('committed_source_no_longer_rescuable',s,pair(0),'UNRESOLVED',h=[event('h','b',x=2)],domain='both_include')
    add('committed_source_rescues',s,pair(2),'PLANNED',1,h=[event('h','b',x=2)],domain='both_include')
    d=state();d['b']['x']=0;d['c']['x']=1
    h=[event('h','c',expr=affine('b')),event('i','b',base=1,expr=affine('c'))];h[1]['writes']['c']=dict(expr=None,x=1)
    add('union_cycle_declines',d,pair(2),'UNRESOLVED',h=h,domain='decline')
    d={k:dict(x=0,expr=None) for k in ['a','b','c','d','e','t','u','v']}
    d['t']['expr']=dict(kind='affine',terms=[['b',1],['c',4]],bias=0)
    d['u']['expr']=dict(kind='affine',terms=[['d',1],['e',4]],bias=0)
    d['v']['expr']=dict(kind='affine',terms=[['t',1],['u',16]],bias=0)
    h=[dict(id=f'h{i}',client=f'h{i}',base=i-1,parent=None,writes={k:dict(x=i) for k in ['b','c','d','e']}) for i in [1,2,3]]
    add('finite_domain_cap_declines',d,pair(128,affine('v')),'UNRESOLVED',h=h,domain='value_cap')
    return rows


def generated():
    rng=random.Random(2026120103);values=[-3,Fraction(-3,2),-1,0,Fraction(1,2),1,2,4];rows=[]
    for family in range(8):
        for index in range(30):
            s=state()
            for row in s.values():row['x']=rng.choice(values)
            b0=s['b']['x'];b1=rng.choice(values);w=rng.choice([-2,-1,0,1,2]);bias=rng.choice(values)
            expr=affine('b',w,bias);v0=w*b0+bias;v1=w*b1+bias
            target=[v0,v1,(v0+v1)/Fraction(2),max(v0,v1)+1][index%4]
            h=[];p=[event('p','a',x=target),event('q','a',expr=expr)]
            if family==0:p.append(event('r','b',x=b1))
            elif family==1:
                p[1]['writes']['a']['expr']=select('b','c');lo=b0;hi=s['c']['x']
                p[0]['writes']['a']['x']=[lo,hi,(lo+hi)/Fraction(2),max(lo,hi)+1][index%4]
                p.append(event('r','gate',x=rng.choice([-1,0,1])))
            elif family==2:
                p[1]['writes']['b']=dict(x=b1)
                if index%2:p.append(event('r','c',x=rng.choice(values)))
            elif family==3:
                p[1]['writes']['a']['expr']=dict(kind='affine',terms=[['b',1],['c',-1 if index%2 else 1]],bias=0)
                p[0]['writes']['a']['x']=rng.choice(values);r=event('r','b',x=b1);r['writes']['c']=dict(x=rng.choice(values));p.append(r)
            elif family==4:
                p.append(event('r','b',expr=affine('c',w,bias)))
                p[0]['writes']['a']['x']=rng.choice([v0,w*(w*s['c']['x']+bias)+bias,target])
            elif family==5:
                h=[event('h','b',x=b1),event('i','b',base=1,x=rng.choice(values))]
                if index%2:
                    for e in p:e['base']=2
                p.append(event('r','gate',base=2,x=rng.choice(values)))
            elif family==6:
                if index%3==0:p[1].update(client='p',parent='p')
                elif index%3==1:p[0]['writes']['a']['expr']=None
                else:
                    p.append(event('r','a',x=v0));p[2].update(client='p',parent='p')
            else:
                s['t']['expr']=dict(kind='affine',terms=[['b',w],['c',-1]],bias=bias)
                s['u']['expr']=select('t','c');p[1]['writes']['a']['expr']=affine('u',w,bias)
                p[0]['writes']['a']['x']=rng.choice(values)
                r=event('r','b',x=b1);r['writes']['gate']=dict(x=rng.choice([-1,0,1]));p.append(r)
            q=query(s,h,p)
            if index%13==0:q['edges'].append(['p','q'])
            rows.append(dict(kind='generated_new',name=f'v{family}-{index:02d}',family=family,query=q))
    return rows


def corpus():
    path=previous.OUT/'validated-initial/inputs.json';prior=read(path)['unique']
    entries=manual()+generated()+[dict(kind='inherited',name='os2:'+r['name'],query=r['query'],source_index=i) for i,r in enumerate(prior)]
    unique=[];indices={};mapping=[]
    for row in entries:
        k=key(row['query'])
        if k not in indices:indices[k]=len(unique);unique.append(row)
        mapping.append(dict(name=row['name'],kind=row['kind'],unique_index=indices[k]))
    return dict(entries=entries,unique=unique,mapping=mapping,sources={path.relative_to(previous.ROOT).as_posix():sha(path)})
