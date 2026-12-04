"""Freeze HC2 inputs, independently validate, and replay actual query lifecycles."""
import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime,timezone,timedelta
import platform
import random
from statistics import median
import sys
import time
import traceback
from runtime import ROOT,HERE,OUT,MODES,read,save,encode,decode,sha,equal,digest,typed,factory,invoke,independent,model
from bs_cases import corpus


def freeze(run_id,inputs):
    out=OUT/run_id;out.mkdir(parents=True,exist_ok=False);save(out/'inputs.json',inputs)
    old=read(ROOT/'results/incremental-baselines-v1/2026-11-27/validated/plan.lock.json')
    paths=[ROOT/name for name in old['sources']]+list(HERE.glob('*.py'))+list(HERE.glob('*.md'))
    sources={}
    for p in paths:
        relative=p.relative_to(ROOT);target=out/'source-snapshot'/relative
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(p.read_bytes());sources[relative.as_posix()]=sha(p)
    save(out/'plan.lock.json',dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
                                  sources=sources,inputs_sha256=sha(out/'inputs.json')))
    return out


def pools():return {mode:factory(mode) for mode in MODES}


def validate(run_id):
    out=freeze(run_id,corpus());data=read(out/'inputs.json');counts=Counter();changes=[];current={}
    try:
        with (out/'records.jsonl').open('w',encoding='utf-8',newline='\n') as log:
            def check(kind,name,q,pool,expected=None,old=None):
                nonlocal current
                before=deepcopy(q);ref=independent(q)
                current=dict(kind=kind,name=name,query=q,reference=ref,results={})
                if expected is not None:assert ref['status']==expected,(name,expected,ref)
                for mode in MODES:
                    answer=invoke(mode,pool[mode],q);current['results'][mode]=answer
                    assert equal(ref,answer),(kind,name,mode,ref,answer)
                    counts[kind+':'+mode+':hits']+=bool(answer.get('cache_hit'))
                assert q==before
                if old and (old['status']!=ref['status'] or ('state' in old and not equal(old,ref))):
                    changes.append(dict(kind=kind,name=name,old=old['status'],new=ref['status']))
                counts[kind+':queries']+=1;counts[kind+':'+ref['status']]+=1
                log.write(encode(current)+'\n');log.flush()
            from bs_guards import verify
            guards=verify();save(out/'guards.json',guards)
            for kind in ['manual','generated']:
                for c in data[kind]:check(kind,c['name'],c['query'],pools(),c.get('expected'))
                print(kind,'OK',len(data[kind]),flush=True)
            pool=None
            for i,c in enumerate(data['inherited']):
                if c['reset'] or pool is None:pool=pools()
                if c['warm']:check('inherited_warm',c['name'],c['warm'],pool)
                check('inherited',c['name'],c['query'],pool,old=c['old_reference'])
                if (i+1)%100==0:print('inherited',i+1,flush=True)
            for c in data['witnesses']:
                check('witness',c['name'],c['query'],pools(),old=dict(status=c['old_label']))
            for t in data['traces']:
                pool=None
                for i,c in enumerate(t['calls']):
                    if c['reset_before']:pool=pools()
                    check('actual',t['name']+':'+str(i),c['query'],pool,old=c['old_reference'])
        total=sum(v for k,v in counts.items() if k.endswith(':queries'))
        result=dict(status='pass',contract=model.CONTRACT,counts=dict(counts),queries=total,comparisons=total*len(MODES),
                    label_changes=changes,guards=len(guards),scope='HC2 reinterprets old queries; no old score is overwritten')
        save(out/'summary.json',result);print(encode({k:v for k,v in result.items() if k not in ['counts','label_changes']}),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc(),current=current,counts=dict(counts)));raise


def measure(run_id,validation):
    source=OUT/validation;assert read(source/'summary.json')['status']=='pass'
    for name,value in read(source/'plan.lock.json')['sources'].items():assert sha(ROOT/name)==value,('source changed',name)
    data=read(source/'inputs.json');traces=[t for t in data['traces'] if t['canonical']]
    refs={r['name']:r['reference'] for r in [decode(s) for s in (source/'records.jsonl').read_text(encoding='utf-8').splitlines()] if r['kind']=='actual'}
    out=freeze(run_id,dict(validation=validation,inputs_sha256=sha(source/'inputs.json'),records_sha256=sha(source/'records.jsonl'),
                           modes=MODES,repeats=5,order_seed=2026113002,python=sys.executable,version=platform.python_version()))
    rng=random.Random(2026113002);rows=[];current={}
    try:
        for mode in MODES:
            for c in traces[0]['calls']:
                if c['reset_before']:instance=factory(mode)
                invoke(mode,instance,c['query'])
        with (out/'samples.jsonl').open('w',encoding='utf-8',newline='\n') as log:
            for index,t in enumerate(traces):
                for repeat in range(5):
                    modes=list(MODES);rng.shuffle(modes)
                    for mode in modes:
                        current=dict(trace=t['name'],group=t['group'],mode=mode,repeat=repeat,calls=[])
                        for i,c in enumerate(t['calls']):
                            if i==0:instance=factory(mode)
                            start=time.perf_counter_ns()
                            if i and c['reset_before']:instance=factory(mode)
                            result=invoke(mode,instance,c['query']);elapsed=time.perf_counter_ns()-start
                            assert equal(result,refs[t['name']+':'+str(i)])
                            current['calls'].append(dict(ns=elapsed,site=c['site'],status=result['status'],hit=result.get('cache_hit',False)))
                        current['ns']=sum(c['ns'] for c in current['calls']);rows.append(current)
                        log.write(encode(current)+'\n');log.flush()
                if (index+1)%10==0:print('REPLAY_TIMED',index+1,'/',len(traces),flush=True)
        pairs={(r['trace'],r['repeat'],r['mode']):r for r in rows};per_trace=[]
        for t in traces:
            ratios={m:median(pairs[t['name'],r,m]['ns']/pairs[t['name'],r,'components_fresh']['ns'] for r in range(5)) for m in MODES}
            per_trace.append(dict(trace=t['name'],group=t['group'],queries=len(t['calls']),ratios=ratios))
        groups={}
        for group in ['protocol_main','protocol_control','native']:
            selected=[r for r in per_trace if r['group']==group]
            groups[group]={m:dict(median_ratio=median(r['ratios'][m] for r in selected),slower=sum(r['ratios'][m]>1 for r in selected),traces=len(selected)) for m in MODES}
        save(out/'analysis.json',dict(per_trace=per_trace,groups=groups))
        result=dict(status='pass',traces=len(traces),flows=len(rows),queries=sum(len(r['calls']) for r in rows),repeats=5,
                    scope='Offline classifier replay only; not network or Blender end-to-end timing')
        save(out/'summary.json',result);print(encode(result),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc(),current=current));raise


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['validate','measure']);p.add_argument('--run-id',required=True);p.add_argument('--validation',default='validated')
    a=p.parse_args();validate(a.run_id) if a.action=='validate' else measure(a.run_id,a.validation)
