"""Typed-input counterexample and its correction check, with reconstructible descriptors."""
import argparse
from copy import deepcopy
from fractions import Fraction

from artifacts import args,reference,EvidenceCache,freeze,save,encode
from cache import PrefixCache


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);parser.add_argument('--expect',choices=['counterexample','fixed'],required=True);options=parser.parse_args()
    descriptors=[dict(name='initial_number_tag',location='initial.a.x'),dict(name='event_number_tag',location='history.p0.writes.a.x')]
    out=freeze(options.run_id,dict(cases=descriptors,warm_value=dict(type='Fraction',numerator=1,denominator=2),
                changed_value=dict(type='dict',entries=[['$q',[1,2]]]),expected_phase=options.expect))
    rows=[]
    for item in descriptors:
        initial={'a':dict(x=Fraction(1,2) if item['name']=='initial_number_tag' else 0,expr=None),'b':dict(x=0,expr=None)}
        target='b' if item['name']=='initial_number_tag' else 'a'
        p0=dict(id='p0',client='alice',base=0,parent=None,writes={target:dict(x=1 if target=='b' else Fraction(1,2))})
        p1=dict(id='p1',client='alice',base=0,parent='p0' if target=='b' else None,writes={'b':dict(x=2)})
        seed=dict(history=[],proposals=[p0,p1],edges=[],epoch='typed-room')
        changed=deepcopy(initial);q=dict(history=[deepcopy(p0)],proposals=[deepcopy(p1)],edges=[],epoch=seed['epoch'])
        if item['name']=='initial_number_tag':
            changed['a']['x']={'$q':[1,2]}
        else:
            q['history'][0]['writes']['a']['x']={'$q':[1,2]}
        candidate,baseline=PrefixCache(),EvidenceCache()
        assert candidate.query(*args(initial,seed),epoch=seed['epoch'])['status']=='SAFE'
        assert baseline.query(*args(initial,seed),epoch=seed['epoch'])['status']=='SAFE'
        ref=reference.assess(*args(changed,q));result=candidate.query(*args(changed,q),epoch=q['epoch'])
        old=baseline.query(*args(changed,q),epoch=q['epoch'])
        assert ref['status']==old['status']=='UNKNOWN'
        assert result['status']==('SAFE' if options.expect=='counterexample' else 'UNKNOWN')
        assert result['cache_hit']==(options.expect=='counterexample')
        rows.append(dict(name=item['name'],reference=ref,baseline=old,result=result,changed_query_repr=repr((changed,q))))
    save(out/'records.json',rows)
    summary=dict(status='counterexamples_confirmed' if options.expect=='counterexample' else 'pass',cases=2,
                 mismatches=2 if options.expect=='counterexample' else 0,
                 scope='Python API malformed-number boundary; descriptors distinguish a numeric Fraction from a raw mapping')
    save(out/'summary.json',summary);print(encode(summary),flush=True)


if __name__=='__main__':
    main()
