"""Fixed OS2 examples and a new generator, without decision-driven filtering."""
from fractions import Fraction
import random
from os2_support import old,read,sha,key
from hs_cases import affine,select,state,event,query


def manual():
    rows=[]
    def add(name,q,status,n=None,certificate=None):
        rows.append(dict(kind='manual_new',name=name,query=q,expected=dict(status=status,min_edges=n,new_certificate=certificate)))
    s=state()
    def pair(value=1):return [event('p','a',x=value),event('q','a',expr=affine())]
    add('fixed_entry_mismatch',query(s,[],pair(2)),'UNRESOLVED',certificate='invariant_binding_entry_mismatch')
    add('fixed_entry_equal',query(s,[],pair()),'PLANNED',1)
    add('source_rescues',query(s,[],pair(2)+[event('r','b',x=2)]),'PLANNED',2)
    add('source_destabilizes',query(s,[],pair()+[event('r','b',x=2)]),'PLANNED',2)
    p=pair(2);p[1]['writes']['b']=dict(x=2)
    add('atomic_source_rescues',query(s,[],p),'PLANNED',1)
    p=pair(2);p[1].update(client='p',parent='p')
    add('observed_assignment_replaced',query(s,[],p),'PLANNED',0)
    p=pair(2)+[event('r','a',x=1)];p[2].update(client='p',parent='p')
    add('third_target_write_replaces',query(s,[],p),'PLANNED',1)
    p=pair();p[0]['writes']['a']['expr']=None
    add('explicit_freeze_still_conflicts',query(s,[],p),'UNRESOLVED')
    d=state();d['c']['x']=2;p=pair(2);p[1]['writes']['a']['expr']=select('b','c')
    add('control_rescues',query(d,[],p+[event('r','gate',x=0)]),'PLANNED',2)
    p=pair();p[1]['writes']['a']['expr']=select('b','c')
    add('control_destabilizes',query(d,[],p+[event('r','gate',x=0)]),'PLANNED',2)
    p=pair();p[1]['writes']['a']['expr']=affine('b',0,1)
    add('zero_weight_changed_source',query(s,[],p+[event('r','b',x=2)]),'PLANNED',1)
    p=pair(-2);p[1]['writes']['a']['expr']=affine('b',-2)
    add('negative_weight_equal',query(s,[],p),'PLANNED',1)
    p=pair(2);p[1]['writes']['a']['expr']=affine('b',-2)
    add('negative_weight_mismatch',query(s,[],p),'UNRESOLVED',certificate='invariant_binding_entry_mismatch')
    p=[event('p','a',expr=affine('b')),event('q','b',expr=affine('c')),event('r','c',expr=affine('a'))]
    add('required_cycle',query(s,[],p),'UNRESOLVED',certificate='forced_definition_cycle')
    p=[event('p','a',expr=affine('b')),event('q','b',expr=affine('a')),event('r','a',expr=affine('c'))];p[2].update(client='p',parent='p')
    add('temporary_cycle_avoided',query(s,[],p),'PLANNED',1)
    add('zero_weight_cycle',query(s,[],[event('p','a',expr=affine('b',0)),event('q','b',expr=affine('a',0))]),'UNRESOLVED',certificate='forced_definition_cycle')
    add('inactive_branch_cycle',query(s,[],[event('p','a',expr=select('c','b')),event('q','b',expr=affine('a'))]),'UNRESOLVED',certificate='forced_definition_cycle')
    d=state();d['a']['expr']=affine();p=event('p','a',expr=affine('c'));p['writes']['b']=dict(expr=affine('a'))
    add('atomic_rewire_breaks_cycle',query(d,[],[p,event('q','c',x=4)]),'PLANNED',0)
    add('history_observed_assignment',query(s,[event('h','a',x=2)],[event('p','a',base=1,expr=affine())]),'PLANNED',0)
    add('stale_source_changed_in_history',query(s,[event('h','b',x=2)],pair(2)),'PLANNED',1)
    add('same_definitions',query(s,[],[event('p','a',expr=affine()),event('q','a',expr=affine('b',Fraction(1),Fraction(0)))]),'PLANNED',0)
    add('future_base',query(s,[],[event('p','a',base=4,x=1)]),'REJECTED')
    add('six_events',query(s,[event('h','c',x=4),event('i','gate',base=1,x=1),event('j','c',base=2,x=5)],
        [event('p','a',base=3,x=1),event('q','a',base=3,expr=affine()),event('r','b',base=3,x=2)]),'REJECTED')
    return rows


def generated():
    rng=random.Random(2026120101);values=[-2,Fraction(-3,2),-1,0,Fraction(1,2),1,2,3];rows=[]
    for family in range(8):
        for index in range(30):
            s=state()
            for row in s.values():row['x']=rng.choice(values)
            s['t']['expr']=select() if index%2 else dict(kind='affine',terms=[['a',rng.choice(values)],['b',rng.choice(values)]],bias=rng.choice(values))
            s['u']['expr']=affine('t',rng.choice(values),rng.choice(values))
            h=[]
            if index%3>=1:h.append(event('h','c',x=rng.choice(values)))
            if index%3==2:h.append(event('i','gate',base=1,x=rng.choice(values)))
            base=len(h) if index%5 else 0;weight=rng.choice(values);bias=rng.choice(values);initial_value=weight*s['b']['x']+bias
            p=[event('p','a',base,x=initial_value),event('q','a',base,expr=affine('b',weight,bias))]
            if family==0:
                if index%2:p[0]['writes']['a']['x']+=1
                if index%2==0:p.append(event('r','c',base,x=rng.choice(values)))
            elif family==1:
                new_b=rng.choice(values);p[0]['writes']['a']['x']=[initial_value,weight*new_b+bias,initial_value+1][index%3]
                p.append(event('r','b',base,x=new_b))
            elif family==2:
                p[0]['writes']['a']['x']=rng.choice([s['b']['x'],s['c']['x'],rng.choice(values)])
                p[1]['writes']['a']['expr']=select('b','c');p.append(event('r','gate',base,x=0 if index%2 else -1))
            elif family==3:
                new_b=rng.choice(values);p[0]['writes']['a']['x']=weight*new_b+bias+(index%3==0)
                p[1]['writes']['b']=dict(x=new_b)
                if index%2==0:p.append(event('r','gate',base,x=rng.choice(values)))
            elif family==4:
                p[0]['writes']['a']['x']=rng.choice(values);p[1].update(client='p',parent='p')
                if index%2==0:p.append(event('r','b',base,x=rng.choice(values)))
            elif family==5:
                p[0]['writes']['a']['x']=rng.choice(values);p.append(event('r','a',base,x=initial_value))
                if index%3!=0:p[2].update(client='p',parent='p')
            elif family==6:
                p=[event('p','a',base,expr=affine('b',weight,bias)),event('q','b',base,expr=affine('a' if index%3==1 else 'c',rng.choice(values)))]
                if index%3==0:p.append(event('r','c',base,expr=affine('a',rng.choice(values))))
                elif index%3==1:
                    p.append(event('r','a',base,expr=affine('c')));p[2].update(client='p',parent='p')
                else:p.append(event('r','c',base,x=rng.choice(values)))
            else:
                p=[event('p','a',base,x=rng.choice(values)),event('q','b',base,x=rng.choice(values))]
                if index%2==0:p.append(event('r','gate',base,x=rng.choice(values)))
            q=query(s,h,p)
            if index%11==0:q['edges'].append(['p','q'])
            rows.append(dict(kind='generated_new',name=f'f{family}-{index:02d}',family=family,query=q))
    return rows


def corpus():
    path=old.OUT/'validated-initial/inputs.json';previous=read(path)['unique']
    inherited=[dict(kind='inherited',name='os1:'+r['name'],query=r['query'],source_index=i) for i,r in enumerate(previous)]
    entries=manual()+generated()+inherited;unique=[];indices={};mapping=[]
    for row in entries:
        k=key(row['query'])
        if k not in indices:indices[k]=len(unique);unique.append(row)
        mapping.append(dict(name=row['name'],kind=row['kind'],unique_index=indices[k]))
    return dict(entries=entries,unique=unique,mapping=mapping,sources={path.relative_to(old.ROOT).as_posix():sha(path)})
