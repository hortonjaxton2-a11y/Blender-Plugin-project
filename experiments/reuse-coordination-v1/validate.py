import argparse
from collections import Counter
from copy import deepcopy
import hashlib
from itertools import combinations

from records import ROOT,decode,encode,freeze,save
import engine
import reference
from evidence_cache import EvidenceCache
from corpus import generated,coordination_cases,event,node,affine,SEED
from planner import make_plan,fixed_past


def equal(ref,candidate):
    return ref['status']==candidate['status'] and (ref['status']!='SAFE' or ref['state']==candidate['state'])


def variations(seed):
    def copied(name):
        return dict(deepcopy(seed),variant=name,epoch='room-1',edges=[])
    yield copied('identical')
    item=copied('outside_initial');item['initial']['z']['x']=17;yield item
    item=copied('outside_history_value');item['history'].append(event('outside','z',base=len(item['history']),client='outer',x=7));yield item
    item=copied('outside_history_definition');item['history'].append(event('outside','w',base=len(item['history']),client='outer',expr=affine('z')));yield item
    target=next(iter(seed['incoming'][0]['writes']))
    item=copied('new_zero_cross_edge');item['initial']['z']['expr']=affine(target,0);yield item
    item=copied('outside_initial_cycle');item['initial']['z']['expr']=affine('w');item['initial']['w']['expr']=affine('z');yield item
    item=copied('changed_region_value');item['initial'][target]['x']=99;yield item
    item=copied('changed_base');item['incoming'][0]['base']=len(item['history'])+1;yield item
    item=copied('changed_parent');item['incoming'][0]['parent']='missing';yield item
    item=copied('changed_epoch');item['epoch']='room-2';yield item
    item=copied('changed_definition');item['incoming'][0]['writes'][target]=dict(expr=affine('z',0));yield item
    if len(seed['incoming'])>1:
        item=copied('changed_schedule');item['edges']=[(seed['incoming'][1]['id'],seed['incoming'][0]['id'])];yield item


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);args=parser.parse_args()
    old_path=ROOT/'results/history-v1/2026-11-25/initial/inputs.jsonl'
    old=[decode(line) for line in old_path.read_text(encoding='utf-8').splitlines()]
    old_labels={r['name']:r['reference']['status'] for r in [decode(line) for line in (old_path.parent/'records.jsonl').read_text(encoding='utf-8').splitlines()]}
    fresh=list(generated());fixtures=coordination_cases()
    out=freeze(args.run_id,dict(old_inputs_sha256=hashlib.sha256(old_path.read_bytes()).hexdigest(),fresh=fresh,coordination=fixtures,
                               seed=SEED,cache_selection='First up to 48 fresh SAFE cases with total events <=4; all source cases retained',
                               mutations=['identical','outside_initial','outside_history_value','outside_history_definition','new_zero_cross_edge',
                                          'outside_initial_cycle','changed_region_value','changed_base','changed_parent','changed_epoch','changed_definition','changed_schedule']))
    rows=[];status={'regression':Counter(),'fresh':Counter()};eligible=[]
    try:
        for group,items in [('regression',old),('fresh',fresh)]:
            for item in items:
                ref=reference.assess(item['initial'],item['history'],item['incoming'])
                result=engine.assess(item['initial'],item['history'],item['incoming'])
                assert equal(ref,result),(item,ref,result)
                if group=='regression':
                    assert ref['status']==old_labels[item['name']]
                status[group][ref['status']]+=1
                rows.append(dict(name=item['name'],group=group,reference=ref,candidate=result))
                if group=='fresh' and ref['status']=='SAFE' and len(item['history'])+len(item['incoming'])<=4 and len(eligible)<48:
                    eligible.append(item)
            print(group,len(items),'comparisons OK',flush=True)
        save(out/'primary-records.json',rows)
        cache_rows=[];hits=Counter();reasons=Counter()
        for seed in eligible:
            for item in variations(seed):
                cache=EvidenceCache()
                warm=cache.query(seed['initial'],seed['history'],seed['incoming'],epoch='room-1')
                assert warm['status']=='SAFE' and not warm['cache_hit']
                before=encode(item)
                result=cache.query(item['initial'],item['history'],item['incoming'],item['edges'],item['epoch'])
                ref=reference.assess(item['initial'],item['history'],item['incoming'],item['edges'])
                plain=engine.assess(item['initial'],item['history'],item['incoming'],item['edges'])
                assert equal(ref,result) and equal(ref,plain) and encode(item)==before,(item,ref,result,plain)
                expected_hit=item['variant'] in {'identical','outside_initial','outside_history_value','outside_history_definition'}
                # A scheduling edge already implied by causal order need not invalidate an identical execution closure.
                if item['variant']!='changed_schedule':
                    assert result['cache_hit']==expected_hit,(item,result)
                hits[item['variant']]+=int(result['cache_hit']);reasons[result['cache_reason']]+=1
                cache_rows.append(dict(seed=seed['name'],query=item,reference=ref,result=result))
            wrong=cache.query(seed['initial'],seed['history'],seed['incoming'],contract='SR2')
            assert wrong['status']=='UNKNOWN' and not wrong['cache_hit']
        save(out/'cache-records.json',cache_rows)
        plans=[]
        for item in fixtures:
            before=encode(item)
            result=make_plan(item['initial'],item['history'],item['incoming'])
            expected=item['expected_edges']
            names=[e['id'] for e in item['incoming']]
            options=[(a,b) for a in names for b in names if a!=b]
            if expected is not None:
                assert result['status']=='PLANNED' and result['edge_count']==expected,(item,result)
                proof=reference.assess(item['initial'],item['history'],item['incoming'],result['edges'])
                assert proof['status']=='SAFE' and proof['state']==result['state']
                upto=expected-1
            else:
                assert result['status']=='UNRESOLVED',(item,result)
                upto=len(options)
            for count in range(upto+1):
                for edges in combinations(options,count):
                    assert reference.assess(item['initial'],item['history'],item['incoming'],fixed_past(item['history'],item['incoming'])+list(edges))['status']!='SAFE'
            assert encode(item)==before
            plans.append(dict(name=item['name'],plan=result,independent_minimum_verified=True))
        save(out/'coordination-records.json',plans)
        # The same two writes remain conflicting under execution order; a declared local parent is a different message.
        conflict=fixtures[2]
        scheduled=engine.assess(conflict['initial'],[],conflict['incoming'],[('p0','p1')])
        observed=deepcopy(conflict['incoming']);observed[1]['client']='alice';observed[1]['parent']='p0'
        assert scheduled['status']=='CONFLICT' and engine.assess(conflict['initial'],[],observed)['status']=='SAFE'
        save(out/'schedule-not-causality.json',dict(original=conflict,scheduled=scheduled,observed_different_message=observed))
        summary=dict(status='pass',regression=len(old),fresh=len(fresh),labels={k:dict(v) for k,v in status.items()},mismatches=0,
                     certificate_seed_count=len(eligible),certificate_queries=len(cache_rows),certificate_hits=sum(hits.values()),
                     hits_by_variant=dict(hits),cache_reasons=dict(reasons),coordinated=sum(p['plan']['status']=='PLANNED' for p in plans),
                     unresolved=sum(p['plan']['status']=='UNRESOLVED' for p in plans),wrong_contract_checks=len(eligible),
                     schedule_edges_do_not_release_effects=True)
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),completed_primary=len(rows),detail=str(exc)))
        raise


if __name__=='__main__':
    main()
