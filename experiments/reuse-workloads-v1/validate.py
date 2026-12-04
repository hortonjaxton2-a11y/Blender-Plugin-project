import argparse
from collections import Counter

from support import engine,reference,EvidenceCache,ExactMemo,arguments,compact,digest,equal,freeze,save,encode,region_size
from workloads import matrix,lifecycle,PROFILES


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);args=parser.parse_args()
    inputs=matrix();inputs['lifecycle']=lifecycle();out=freeze(args.run_id,inputs)
    fixtures={f['id']:f for f in inputs['fixtures']}
    rows=[];cold=[];traces=[];counts=Counter();hits={p:Counter() for p in PROFILES}
    current={}
    try:
        for f in inputs['fixtures']:
            current=dict(fixture=f)
            q=f['seed'];initial=f['initial'];before=digest([initial,q])
            ref=reference.assess(*arguments(initial,q))
            candidates={'full':engine.assess(*arguments(initial,q)),
                        'exact_memo':ExactMemo().query(*arguments(initial,q),epoch=q['epoch']),
                        'certificate':EvidenceCache().query(*arguments(initial,q),epoch=q['epoch'])}
            current.update(reference=ref,candidates=candidates)
            assert ref['status']=='SAFE' and all(equal(ref,r) for r in candidates.values())
            assert digest([initial,q])==before and region_size(initial,q)==f['nominal_region_size']
            cold.append(dict(fixture=f['id'],reference=compact(ref),results={k:compact(v) for k,v in candidates.items()}))
        print('COLD',len(cold),'OK',flush=True)
        save(out/'cold-records.json',cold)
        with (out/'records.jsonl').open('w',encoding='utf-8',newline='\n') as log:
            for stream in inputs['streams']:
                f=fixtures[stream['fixture']];initial=f['initial'];seed=f['seed']
                caches={'exact_memo':ExactMemo(),'certificate':EvidenceCache()}
                for cache in caches.values():
                    assert cache.query(*arguments(initial,seed),epoch=seed['epoch'])['status']=='SAFE'
                for index,q in enumerate(stream['queries']):
                    current=dict(stream=stream['id'],step=index,initial=initial,query=q)
                    before=digest([initial,q]);ref=reference.assess(*arguments(initial,q))
                    results={'full':engine.assess(*arguments(initial,q))}
                    results.update({name:cache.query(*arguments(initial,q),epoch=q['epoch']) for name,cache in caches.items()})
                    current.update(reference=ref,results=results)
                    assert ref['status']=='SAFE' and all(equal(ref,r) for r in results.values()),current
                    assert digest([initial,q])==before
                    row=dict(stream=stream['id'],step=index,axes=f['axes'],profile=stream['profile'],
                             region_size=region_size(initial,q),query_sha256=before,reference=compact(ref),
                             results={k:compact(v) for k,v in results.items()})
                    counts[ref['status']]+=1
                    for mode in caches:
                        hits[stream['profile']][mode]+=int(results[mode]['cache_hit'])
                    log.write(encode(row)+'\n');rows.append(row)
                log.flush()
                if len(rows)%144==0:
                    print('MATRIX',len(rows),'/',2304,'OK',flush=True)
        for case in inputs['lifecycle']:
            cache=EvidenceCache();records=[];negative=[]
            original={e['id']:e for q in case['stages'] for e in q['history']+q['proposals']}
            previous=[]
            for index,q in enumerate(case['stages']):
                current=dict(lifecycle=case['id'],stage=index,initial=case['initial'],query=q)
                assert q['history'][:len(previous)]==previous
                assert all(original[e['id']]==e for e in q['history']+q['proposals'])
                ref=reference.assess(*arguments(case['initial'],q))
                result=cache.query(*arguments(case['initial'],q),epoch=q['epoch'])
                current.update(reference=ref,result=result)
                assert ref['status']=='SAFE' and equal(ref,result)
                expected_hit=index==2 and not case['atomic'] and '-all-' not in case['id']
                assert result['cache_hit']==expected_hit
                records.append(dict(stage=index,reference=compact(ref),result=compact(result)))
                previous=q['history']
            for fault in case['negative']:
                cache=EvidenceCache();warm=case['stages'][1]
                assert cache.query(*arguments(case['initial'],warm),epoch=warm['epoch'])['status']=='SAFE'
                q=fault['query'];current=dict(lifecycle=case['id'],fault=fault,initial=case['initial'])
                ref=reference.assess(*arguments(case['initial'],q))
                result=cache.query(*arguments(case['initial'],q),epoch=q['epoch'])
                full=engine.assess(*arguments(case['initial'],q))
                current.update(reference=ref,result=result,full=full)
                assert ref['status']==fault['expected'] and equal(ref,result) and equal(ref,full)
                assert not result['cache_hit']
                negative.append(dict(name=fault['name'],reference=compact(ref),result=compact(result)))
            traces.append(dict(id=case['id'],stages=records,negative=negative))
        save(out/'lifecycle-records.json',traces)
        summary=dict(status='pass',fixtures=len(cold),streams=len(inputs['streams']),queries=len(rows),
                     labels=counts,hits_by_profile=hits,mismatches=0,lifecycle_traces=len(traces),
                     lifecycle_forward_checks=sum(len(t['stages']) for t in traces),
                     lifecycle_negative_checks=sum(len(t['negative']) for t in traces),
                     lifecycle_forward_hits=sum(s['result']['cache_hit'] for t in traces for s in t['stages']),
                     negative_labels=Counter(s['result']['status'] for t in traces for s in t['negative']),
                     scope='Prespecified synthetic matrix plus bounded forward-history traces; no general proof or new host test')
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),completed_matrix=len(rows),current=current));raise


if __name__=='__main__':
    main()
