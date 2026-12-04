"""Freeze, compare independently, measure complete calls, and analyze paired flows."""
import argparse
from collections import Counter
from copy import deepcopy
import platform
import random
from statistics import median
import sys
import time
import traceback

from ib_support import ROOT,OUT,MODES,engine,reference,ComponentCache,read,save,encode,decode,equal,digest,sha,freeze
from fixtures import corpus
from trace_eval import TraceDetector
from gated import GatedCache

REPEATS=5;ORDER_SEED=2026112712


def factory(mode):
    if mode=='full':return None
    if mode=='components_fresh':return ComponentCache(False)
    if mode=='cf1':return ComponentCache()
    if mode=='gated':return GatedCache()
    return TraceDetector(partitioned=mode!='trace_full',values=mode!='topology_components')


def invoke(mode,instance,initial,q):
    args=(initial,q['history'],q['proposals'],q['edges'])
    return engine.assess(*args) if mode=='full' else instance.query(*args,epoch=q['epoch'])


def pools():return {m:factory(m) for m in MODES}


def validate(run_id):
    out=freeze(run_id,corpus());data=read(out/'inputs.json');counts=Counter();labels=Counter();current={};completed=0
    try:
        with (out/'records.jsonl').open('w',encoding='utf-8',newline='\n') as log:
            def check(kind,name,initial,q,pool,expected=None):
                nonlocal current,completed
                before=deepcopy((initial,q));ref=reference.assess(initial,q['history'],q['proposals'],q['edges'])
                if expected is not None:assert equal(ref,expected)
                current=dict(kind=kind,name=name,initial=initial,query=q,reference=ref,results={})
                for mode in MODES:
                    result=invoke(mode,pool[mode],initial,q);current['results'][mode]=result
                    assert equal(ref,result),(kind,name,mode,ref,result)
                    key=kind+':'+mode;counts[key+':comparisons']+=1
                    counts[key+':hits']+=int(result.get('cache_hit',False))
                    for stat,value in result['work'].items():counts[key+':'+stat]+=value
                assert (initial,q)==before
                labels[kind+':'+ref['status']]+=1;log.write(encode(current)+'\n');log.flush();completed+=1
            for index,stream in enumerate(data['streams']):
                pool=pools()
                for i,q in enumerate(stream['queries']):check('main',stream['name']+':'+str(i),stream['initial'],q,pool)
                if (index+1)%12==0:print('VALIDATED_STREAMS',index+1,'/',len(data['streams']),flush=True)
            for case in data['negative']:
                pool=pools()
                for mode in MODES:invoke(mode,pool[mode],case['initial'],case['warm'])
                check('negative',case['name'],case['changed_initial'],case['query'],pool)
            for case in data['regression']:
                if case['reset']:pool=pools()
                if case['warm']:
                    for mode in MODES:invoke(mode,pool[mode],case['warm']['initial'],case['warm']['query'])
                check('regression',case['name'],case['initial'],case['query'],pool,case['reference'])
        from guards import validate_guards
        guards=validate_guards(data['streams'][0]);save(out/'guards.json',guards)
        result=dict(status='pass',streams=len(data['streams']),main_queries=4*len(data['streams']),negative_queries=len(data['negative']),
                    inherited_queries=len(data['regression']),queries=completed,comparisons=completed*len(MODES),mismatches=0,
                    guards=len(guards),labels=dict(labels),counts=dict(counts))
        save(out/'summary.json',result);print(encode({k:v for k,v in result.items() if k!='counts'}),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc(),completed=completed,current=current));raise


def measure(run_id,validation):
    source=OUT/validation;assert read(source/'summary.json')['status']=='pass'
    for name,value in read(source/'plan.lock.json')['sources'].items():assert sha(ROOT/name)==value,('source changed',name)
    data=read(source/'inputs.json');expected={}
    for line in (source/'records.jsonl').read_text(encoding='utf-8').splitlines():
        row=decode(line)
        if row['kind']=='main':expected[row['name']]=row
    config=dict(validation=validation,inputs_sha256=sha(source/'inputs.json'),records_sha256=sha(source/'records.jsonl'),
                repeats=REPEATS,modes=MODES,order_seed=ORDER_SEED,python=sys.executable,python_version=platform.python_version())
    out=freeze(run_id,config);rng=random.Random(ORDER_SEED);completed=0;current={}
    try:
        for mode in MODES:
            instance=factory(mode)
            for q in data['streams'][0]['queries']:invoke(mode,instance,data['streams'][0]['initial'],q)
        with (out/'samples.jsonl').open('w',encoding='utf-8',newline='\n') as log:
            for index,stream in enumerate(data['streams']):
                for repeat in range(REPEATS):
                    modes=list(MODES);rng.shuffle(modes)
                    for mode in modes:
                        current=dict(stream=stream['name'],repeat=repeat,mode=mode);instance=factory(mode);calls=[]
                        for i,q in enumerate(stream['queries']):
                            start=time.perf_counter_ns();result=invoke(mode,instance,stream['initial'],q);elapsed=time.perf_counter_ns()-start
                            old=expected[stream['name']+':'+str(i)]
                            assert equal(result,old['reference'])
                            assert result['work']==old['results'][mode]['work']
                            assert result.get('cache_hit',False)==old['results'][mode].get('cache_hit',False)
                            calls.append(dict(step=i,ns=elapsed,status=result['status'],work=result['work'],hit=result.get('cache_hit',False),
                                              state_sha256=digest(result['state']) if result['status']=='SAFE' else None,gate=result.get('gate')))
                        log.write(encode(dict(current,calls=calls,ns=sum(c['ns'] for c in calls),growth_ns=sum(c['ns'] for c in calls[:3])))+'\n')
                        completed+=1
                log.flush()
                if (index+1)%12==0:print('TIMED_STREAMS',index+1,'/',len(data['streams']),flush=True)
        save(out/'summary.json',dict(status='pass',streams=len(data['streams']),flow_repeats=completed,queries=completed*4,repeats=REPEATS))
        print('TIMING_PASS',completed,flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc(),completed=completed,current=current));raise


def analyze(run_id):
    folder=OUT/run_id;assert read(folder/'summary.json')['status']=='pass'
    config=read(folder/'inputs.json');streams=read(OUT/config['validation']/'inputs.json')['streams']
    rows=[decode(line) for line in (folder/'samples.jsonl').read_text(encoding='utf-8').splitlines()]
    lookup={(r['stream'],r['repeat'],r['mode']):r for r in rows};records=[]
    pairs=[('cf1','components_fresh'),('gated','components_fresh'),('gated','cf1'),('trace_components','components_fresh'),
           ('trace_components','topology_components'),('trace_full','full'),('cf1','trace_components'),('gated','trace_components')]
    for s in streams:
        row={k:s[k] for k in ['name','nodes','groups','profile']};row['ratios']={};row['median_ms']={}
        for scope,field in [('growth','growth_ns'),('all','ns'),('last',None)]:
            def cost(repeat,mode):
                r=lookup[(s['name'],repeat,mode)]
                return r[field] if field else r['calls'][3]['ns']
            row['ratios'][scope]={a+'/'+b:median(cost(i,a)/cost(i,b) for i in range(REPEATS)) for a,b in pairs}
            row['median_ms'][scope]={m:median(cost(i,m) for i in range(REPEATS))/1e6 for m in MODES}
        records.append(row)
    groups=[]
    for field,choices in [('all',['all']),('groups',[1,2,4]),('profile',['append','chain','bridge','revisit'])]:
        for value in choices:
            selected=records if field=='all' else [r for r in records if r[field]==value]
            group=dict(by=field,value=value,streams=len(selected),ratios={},slower={})
            for scope in ['growth','all','last']:
                group['ratios'][scope]={p:median(r['ratios'][scope][p] for r in selected) for p in records[0]['ratios'][scope]}
                group['slower'][scope]={p:sum(r['ratios'][scope][p]>1 for r in selected) for p in records[0]['ratios'][scope]}
            groups.append(group)
    result=dict(status='pass',samples_sha256=sha(folder/'samples.jsonl'),streams=records,groups=groups,
                scope='One session, paired within each stream then median across streams; descriptive, not significance')
    save(folder/'analysis.json',result)
    print(encode(groups[0]),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['validate','measure','analyze']);parser.add_argument('--run-id',required=True)
    parser.add_argument('--validation',default='validated');args=parser.parse_args()
    if args.stage=='validate':validate(args.run_id)
    elif args.stage=='measure':measure(args.run_id,args.validation)
    else:analyze(args.run_id)
