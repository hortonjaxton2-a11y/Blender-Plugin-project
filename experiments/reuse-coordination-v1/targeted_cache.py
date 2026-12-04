"""Checklist-specific invalidation cases: deletion, activation, ACK role and schedule."""
import argparse
from copy import deepcopy

from corpus import node,event,affine,coordination_cases
from records import encode,freeze,save
from evidence_cache import EvidenceCache
import engine
import reference


def fixtures():
    select=dict(kind='select',control='c',threshold=0,low='a',high='b')
    seed=dict(initial={'a':node(1),'b':node(2),'c':node(-1),'t':node(expr=select),'u':node(),'z':node(),'w':node()},
              history=[event('h0','u',client='author',expr=affine('t')),event('h1','t',base=1,client='author',expr=select)],
              incoming=[event('p0','a',base=2,x=3),event('p1','b',base=2,client='bob',x=4)],edges=[],epoch='room')
    rows=[]
    def add(name,query,expected,**extra):
        rows.append(dict(name=name,seed=deepcopy(seed),query=query,expected=expected,**extra))
    q=deepcopy(seed);q['initial']['t']['expr']=None
    add('removed_initial_edge',q,'SAFE')
    q=deepcopy(seed);q['history'][1]['writes']['t']=dict(expr=None,x=7)
    add('removed_history_edge',q,'SAFE')
    q=deepcopy(seed);q['initial']['c']['x']=1
    add('control_activated_other_branch',q,'SAFE',expected_t=4)
    q=deepcopy(seed);q['history'][1]['writes']['t']['expr']=affine('a')
    add('same_number_different_definition',q,'SAFE',same_numeric_final=True)
    q=deepcopy(seed);q['history'].append(dict(id='outer-cycle',client='outer',base=2,parent=None,writes={'z':dict(expr=affine('w')),'w':dict(expr=affine('z'))}))
    add('exterior_history_creates_cycle',q,'INVALID_HISTORY')
    q=deepcopy(seed);q['initial']['z']['expr']=affine('w');q['history'].append(event('outer-invalid','z',base=2,client='outer',x=9))
    add('exterior_history_illegal_assignment',q,'INVALID_HISTORY')
    q=deepcopy(seed);q['epoch']='other-lineage'
    add('different_history_lineage',q,'SAFE')
    chain=dict(initial={'a':node(),'z':node()},history=[],incoming=[event('p0','a',x=1),event('p1','a',parent='p0',x=2)],edges=[],epoch='room')
    q=deepcopy(chain);q['history']=[q['incoming'].pop(0)]
    rows.append(dict(name='parent_committed_ack_race',seed=chain,query=q,expected='SAFE'))
    q=deepcopy(chain);q['incoming'][1]['parent']=None
    rows.append(dict(name='lost_local_parent',seed=chain,query=q,expected='CONFLICT'))
    binding=coordination_cases()[0]
    ordered={k:deepcopy(binding[k]) for k in ['initial','history','incoming']}
    ordered.update(edges=[('p0','p1')],epoch='room')
    q=deepcopy(ordered);q['edges']=[]
    rows.append(dict(name='removed_execution_guard',seed=ordered,query=q,expected='CONFLICT'))
    q=deepcopy(ordered);q['edges']=[('p1','p0')]
    rows.append(dict(name='reversed_execution_guard',seed=ordered,query=q,expected='CONFLICT'))
    q=deepcopy(ordered);q['edges'].append(('p1','p0'))
    rows.append(dict(name='cyclic_execution_guards',seed=ordered,query=q,expected='UNSCHEDULABLE'))
    return rows


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);args=parser.parse_args()
    items=fixtures();out=freeze(args.run_id,items);records=[]
    try:
        for item in items:
            cache=EvidenceCache();seed=item['seed'];q=item['query']
            warm=cache.query(seed['initial'],seed['history'],seed['incoming'],seed['edges'],seed['epoch'])
            assert warm['status']=='SAFE'
            before=encode(q)
            result=cache.query(q['initial'],q['history'],q['incoming'],q['edges'],q['epoch'])
            ref=reference.assess(q['initial'],q['history'],q['incoming'],q['edges'])
            full=engine.assess(q['initial'],q['history'],q['incoming'],q['edges'])
            assert result['status']==ref['status']==full['status']==item['expected'],(item,result,ref,full)
            assert not result['cache_hit'] and encode(q)==before
            if result['status']=='SAFE':
                assert result['state']==ref['state']==full['state']
            if 'expected_t' in item:
                assert result['state']['t']['x']==item['expected_t'] and warm['state']['t']['x']!=item['expected_t']
            if item.get('same_numeric_final'):
                assert {k:v['x'] for k,v in warm['state'].items()}=={k:v['x'] for k,v in result['state'].items()}
                assert warm['state']!=result['state']
            records.append(dict(name=item['name'],result=result,reference=ref))
        save(out/'records.json',records)
        summary=dict(status='pass',cases=len(records),mismatches=0,required_invalidations=len(records),cache_hits=0,
                     scope='Predeclared targeted regressions; separate from 547 metamorphic queries')
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),completed=len(records)));raise


if __name__=='__main__':
    main()
