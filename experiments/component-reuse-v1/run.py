"""Independent comparison, inherited regressions, and complete growth-stream timing."""
import argparse
from collections import Counter
from copy import deepcopy
from fractions import Fraction
import platform
import random
from statistics import median
import sys
import time
import traceback

from shared import ROOT,OUT,MODES,engine,reference,EvidenceCache,PrefixCache,partition_baseline,read,save,sha,encode,decode,equal,freeze,digest
from cf_cache import ComponentCache
from fixtures import corpus

REPEATS=5
ORDER_SEED=2026112702


def caches():
    return dict(regional=EvidenceCache(),prefix=PrefixCache(),components_fresh=ComponentCache(False),components_cached=ComponentCache())


def invoke(mode,pool,initial,q):
    args=(initial,q['history'],q['proposals'],q['edges'])
    if mode=='full':return engine.assess(*args)
    if mode=='fresh_partition':return partition_baseline.assess(*args)
    return pool[mode].query(*args,epoch=q['epoch'])


def regressions():
    tasks=[];sources={}
    base=ROOT/'results/host-prefix-v1/2026-11-26'
    for path in sorted((base/'native').glob('*/summary.json')):
        sources[path.relative_to(ROOT).as_posix()]=sha(path)
        for session in read(path)['sessions']:
            for i,call in enumerate(session['calls']):
                q=deepcopy(call['query']);initial=q.pop('initial')
                tasks.append(dict(name=path.parent.name+':'+session['mode']+':'+session['name']+':'+str(i),initial=initial,query=q,reference=call['reference']))
    source=base/'extension-witness/inputs.json';sources[source.relative_to(ROOT).as_posix()]=sha(source)
    from planner import fixed_past
    for case in read(source)['cases']:
        tasks.append(dict(name='extension:'+case['name'],initial=case['initial'],
                          query=dict(history=case['history'],proposals=case['incoming'],edges=fixed_past(case['history'],case['incoming']),epoch=case['name']),
                          reference=reference.assess(case['initial'],case['history'],case['incoming'],fixed_past(case['history'],case['incoming']))))
    return tasks,sources


def validate(run_id):
    inputs=corpus();inputs['regression'],inputs['regression_sources']=regressions()
    inputs['typed_guards']=['initial_fraction_as_marker_dict','proposal_fraction_as_marker_dict','wrong_contract','mutated_return_state']
    out=freeze(run_id,inputs);data=read(out/'inputs.json');current={};rows=[];counts=Counter();labels=Counter()
    try:
        with (out/'records.jsonl').open('w',encoding='utf-8',newline='\n') as log:
            def check(kind,name,initial,q,pool):
                nonlocal current
                current=dict(kind=kind,name=name,initial=initial,query=q)
                original=deepcopy(current);ref=reference.assess(initial,q['history'],q['proposals'],q['edges'])
                results={mode:invoke(mode,pool,initial,q) for mode in MODES};current.update(reference=ref,results=results)
                for mode,result in results.items():
                    assert equal(ref,result),(name,mode,ref,result)
                    counts[kind+':'+mode+':comparisons']+=1
                    counts[kind+':'+mode+':hits']+=int(result.get('cache_hit',False))
                    if result['status']=='SAFE':
                        counts[kind+':'+mode+':reused_components']+=sum(row['reused'] for row in result.get('components',[]))
                    counts[kind+':'+mode+':nodes']+=result['work']['nodes_evaluated']
                assert dict(kind=kind,name=name,initial=initial,query=q)==original
                labels[kind+':'+ref['status']]+=1
                log.write(encode(current)+'\n');log.flush();rows.append(current)
                return results
            for stream in data['streams']:
                pool=caches()
                for index,q in enumerate(stream['queries']):
                    results=check('main',stream['name']+':'+str(index),stream['initial'],q,pool)
                    if index==0:assert not results['components_cached']['cache_hit']
                    if stream['profile']=='connected':assert not results['components_cached']['cache_hit']
                if len(rows)%36==0:print('MAIN_QUERIES',len(rows),'/144',flush=True)
            for case in data['negative']:
                pool=caches()
                for mode in MODES:invoke(mode,pool,case['initial'],case['warm'])
                results=check('negative',case['name'],case['changed_initial'],case['query'],pool)
                if case['kind'] in {'epoch','parent','future_base','duplicate_id','schedule_cycle','invalid_history','empty_event','unknown_field','unknown_number','event_bound'}:
                    assert not results['components_cached']['cache_hit']
            pool=caches()
            for case in data['regression']:
                result=check('regression',case['name'],case['initial'],case['query'],pool)
                assert equal(case['reference'],result['components_cached'])
        guards=[]
        for kind in data['typed_guards']:
            stream=deepcopy(data['streams'][0]);initial=stream['initial'];q=stream['queries'][0]
            initial['d']['x']=Fraction(1,2);q['proposals'][0]['writes']['a']['x']=Fraction(1,2)
            cache=ComponentCache();warm=cache.query(initial,q['history'],q['proposals'],q['edges'],q['epoch'])
            assert warm['status']=='SAFE'
            if kind=='mutated_return_state':warm['state']['d']['x']=99
            changed=deepcopy(initial);target=deepcopy(q)
            if kind=='initial_fraction_as_marker_dict':changed['d']['x']={'$q':[1,2]}
            if kind=='proposal_fraction_as_marker_dict':target['proposals'][0]['writes']['a']['x']={'$q':[1,2]}
            ref=None if kind=='wrong_contract' else reference.assess(changed,target['history'],target['proposals'],target['edges'])
            result=cache.query(changed,target['history'],target['proposals'],target['edges'],target['epoch'],
                               contract='wrong' if kind=='wrong_contract' else engine.CONTRACT)
            expected='SAFE' if kind=='mutated_return_state' else 'UNKNOWN'
            assert result['status']==expected
            if ref is not None:assert equal(ref,result)
            if expected=='UNKNOWN':assert not result['cache_hit']
            guards.append(dict(name=kind,changed_initial_repr=repr(changed),query_repr=repr(target),result=result,reference=ref))
        save(out/'guards.json',guards)
        summary=dict(status='pass',streams=48,main_queries=144,negative_queries=len(data['negative']),regression_queries=len(data['regression']),
                     semantic_queries=len(rows),mode_comparisons=len(rows)*len(MODES),typed_guards=len(guards),counts=dict(counts),labels=dict(labels),mismatches=0,
                     scope='CF1 under unchanged HC1-S1; inherited queries are regressions, not new samples; decomposition is not a novelty claim')
        save(out/'summary.json',summary);print(encode({k:v for k,v in summary.items() if k not in {'counts'}}),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc(),completed=len(rows),current=current));raise


def measure(run_id,validation):
    source=OUT/validation;assert read(source/'summary.json')['status']=='pass'
    for name,value in read(source/'plan.lock.json')['sources'].items():assert sha(ROOT/name)==value,('source changed',name)
    inputs=read(source/'inputs.json');expected={}
    for line in (source/'records.jsonl').read_text(encoding='utf-8').splitlines():
        row=decode(line)
        if row['kind']=='main':expected[row['name']]=row
    config=dict(validation=validation,inputs_sha256=sha(source/'inputs.json'),records_sha256=sha(source/'records.jsonl'),
                repeats=REPEATS,modes=MODES,order_seed=ORDER_SEED,python=sys.executable,python_version=platform.python_version(),
                unit='Complete three-query stream, cold cache per repeat',warmup='One separate stream per mode then discard')
    out=freeze(run_id,config);rng=random.Random(ORDER_SEED);rows=[];current={}
    try:
        first=inputs['streams'][0]
        for mode in MODES:
            pool=caches()
            for q in first['queries']:invoke(mode,pool,first['initial'],q)
        with (out/'samples.jsonl').open('w',encoding='utf-8',newline='\n') as log:
            for index,stream in enumerate(inputs['streams']):
                for repeat in range(REPEATS):
                    modes=list(MODES);rng.shuffle(modes)
                    for mode in modes:
                        current=dict(stream=stream['name'],repeat=repeat,mode=mode);pool=caches();calls=[]
                        for step,q in enumerate(stream['queries']):
                            start=time.perf_counter_ns();result=invoke(mode,pool,stream['initial'],q);elapsed=time.perf_counter_ns()-start
                            old=expected[stream['name']+':'+str(step)]
                            assert equal(old['reference'],result)
                            assert result.get('cache_hit')==old['results'][mode].get('cache_hit')
                            assert result.get('components')==old['results'][mode].get('components')
                            calls.append(dict(step=step,ns=elapsed,status=result['status'],hit=result.get('cache_hit',False),
                                              reused_components=sum(c['reused'] for c in result.get('components',[])) if result['status']=='SAFE' else 0,
                                              nodes=result['work']['nodes_evaluated'],state_sha256=digest(result['state']) if result['status']=='SAFE' else None))
                        row=dict(current,ns=sum(c['ns'] for c in calls),calls=calls);log.write(encode(row)+'\n');rows.append(row)
                log.flush()
                if (index+1)%8==0:print('TIMED_STREAMS',index+1,'/48',flush=True)
        summary=dict(status='pass',streams=48,stream_mode_repeats=len(rows),queries=sum(len(r['calls']) for r in rows),repeats=REPEATS,
                     scope='One-session descriptive complete-query costs; cache allocation outside timer; no network or native latency')
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc(),completed=len(rows),current=current));raise


def analyze(run_id):
    directory=OUT/run_id;config=read(directory/'inputs.json');assert read(directory/'summary.json')['status']=='pass'
    streams=read(OUT/config['validation']/'inputs.json')['streams']
    rows=[decode(line) for line in (directory/'samples.jsonl').read_text(encoding='utf-8').splitlines()]
    lookup={(r['stream'],r['repeat'],r['mode']):r for r in rows};records=[]
    for stream in streams:
        ratios={mode:median(lookup[(stream['name'],r,'components_cached')]['ns']/lookup[(stream['name'],r,mode)]['ns'] for r in range(REPEATS)) for mode in MODES[:-1]}
        records.append(dict(name=stream['name'],profile=stream['profile'],nodes=stream['nodes'],ratios=ratios,
                            median_ms={mode:median(lookup[(stream['name'],r,mode)]['ns'] for r in range(REPEATS))/1e6 for mode in MODES}))
    groups=[]
    for profile in ['independent','local_chain','merge','connected']:
        selected=[r for r in records if r['profile']==profile]
        groups.append(dict(profile=profile,streams=len(selected),ratios={m:median(r['ratios'][m] for r in selected) for m in MODES[:-1]},
                           slower_counts={m:sum(r['ratios'][m]>1 for r in selected) for m in MODES[:-1]}))
    result=dict(status='pass',samples_sha256=sha(directory/'samples.jsonl'),groups=groups,streams=records,
                medians={m:median(r['ratios'][m] for r in records) for m in MODES[:-1]},
                slower_counts={m:sum(r['ratios'][m]>1 for r in records) for m in MODES[:-1]},
                scope='Median of five paired whole-stream ratios; descriptive, no significance or general speed claim')
    save(directory/'analysis.json',result);print(encode({k:v for k,v in result.items() if k!='streams'}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['validate','measure','analyze']);parser.add_argument('--run-id',required=True)
    parser.add_argument('--validation',default='validated');args=parser.parse_args()
    if args.stage=='validate':validate(args.run_id)
    elif args.stage=='measure':measure(args.run_id,args.validation)
    else:analyze(args.run_id)
