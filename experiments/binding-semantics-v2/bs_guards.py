"""Meaningful type/contract/cache guards, separated from primary case counts."""
from copy import deepcopy
from fractions import Fraction
from runtime import MODES,factory,invoke,independent,equal,model
from bs_cases import initial,event,query


def verify():
    records=[]
    for mode in MODES[1:]:
        for kind in ['contract','epoch','returned_mutation','proposal_type']:
            q=query(initial(),[],[event('value','a',x=Fraction(1,2))]);instance=factory(mode)
            warm=invoke(mode,instance,q);assert warm['status']=='SAFE'
            if kind=='contract':
                answer=invoke(mode,instance,q,'HC1-S1-closed-components-v1');assert answer['status']=='UNKNOWN'
            else:
                changed=deepcopy(q)
                if kind=='epoch':changed['epoch']='other-room'
                if kind=='returned_mutation':warm['state']['a']['x']=99
                if kind=='proposal_type':changed['proposals'][0]['writes']['a']['x']={'$q':[1,2]}
                answer=invoke(mode,instance,changed);ref=independent(changed)
                assert equal(answer,ref),(mode,kind,answer,ref)
                if kind=='epoch':assert not answer.get('cache_hit')
            records.append(dict(mode=mode,kind=kind,status=answer['status']))
    return records
