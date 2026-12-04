"""Post-main attribution control: ordinary typed whole-query memoization."""
import argparse
from collections import OrderedDict,Counter
from copy import deepcopy
from fractions import Fraction
import random
from statistics import median
import time
import traceback

from ib_support import OUT,ROOT,HERE,read,save,decode,encode,typed,equal,sha,digest,freeze,engine,ComponentCache

MODES=['components_fresh','cf1','exact_memo'];REPEATS=5;SEED=2026112713


class ExactQueryMemo:
    def __init__(self):self.entries=OrderedDict();self.base=ComponentCache(False)

    def query(self,initial,history,proposals,edges=(),epoch='experiment',contract=engine.CONTRACT):
        if contract!=engine.CONTRACT:
            self.entries.clear()
            return dict(status='UNKNOWN',cache_hit=False,work=engine.new_work())
        key=typed((contract,epoch,initial,history,proposals,edges))
        if key in self.entries:
            return dict(status='SAFE',state=deepcopy(self.entries[key]),cache_hit=True,work=engine.new_work())
        result=self.base.query(initial,history,proposals,edges,epoch,contract)
        if result['status']=='SAFE':
            self.entries[key]=deepcopy(result['state'])
            if len(self.entries)>8:self.entries.popitem(last=False)
        return result


def factory(mode):return ExactQueryMemo() if mode=='exact_memo' else ComponentCache(mode=='cf1')
def invoke(instance,initial,q):return instance.query(initial,q['history'],q['proposals'],q['edges'],q['epoch'])


def main(run_id):
    source=OUT/'validated';data=read(source/'inputs.json')
    refs={(r['kind'],r['name']):r['reference'] for r in [decode(s) for s in (source/'records.jsonl').read_text(encoding='utf-8').splitlines()]}
    config=dict(source='validated',inputs_sha256=sha(source/'inputs.json'),records_sha256=sha(source/'records.jsonl'),
                posthoc=True,modes=MODES,repeats=REPEATS,order_seed=SEED,protocol=(HERE/'MEMO_CONTROL.md').read_text(encoding='utf-8'))
    out=freeze(run_id,config);current={};checks=[];samples=[]
    try:
        def check(kind,name,initial,q,instance):
            nonlocal current
            before=deepcopy((initial,q));ref=refs[(kind,name)];result=invoke(instance,initial,q)
            current=dict(kind=kind,name=name,result=result,reference=ref)
            assert equal(result,ref) and before==(initial,q),(kind,name,result,ref)
            checks.append(current)
        for stream in data['streams']:
            instance=ExactQueryMemo()
            for i,q in enumerate(stream['queries']):check('main',stream['name']+':'+str(i),stream['initial'],q,instance)
        for case in data['negative']:
            instance=ExactQueryMemo();invoke(instance,case['initial'],case['warm'])
            check('negative',case['name'],case['changed_initial'],case['query'],instance)
        for case in data['regression']:
            if case['reset']:instance=ExactQueryMemo()
            if case['warm']:invoke(instance,case['warm']['initial'],case['warm']['query'])
            check('regression',case['name'],case['initial'],case['query'],instance)
        save(out/'checks.json',checks)
        guards=[]
        for kind in ['initial_marker','proposal_marker','returned_mutation','wrong_contract']:
            instance=ExactQueryMemo();s=deepcopy(data['streams'][0]['initial']);q=deepcopy(data['streams'][0]['queries'][0])
            s['g0_a']['x']=Fraction(1,2);q['proposals'][0]['writes']['g0_a']['x']=Fraction(2,3)
            warm=invoke(instance,s,q);assert warm['status']=='SAFE'
            if kind=='initial_marker':s['g0_a']['x']={'$q':[1,2]}
            if kind=='proposal_marker':q['proposals'][0]['writes']['g0_a']['x']={'$q':[2,3]}
            if kind=='returned_mutation':warm['state']['g0_a']['x']=999
            if kind=='wrong_contract':result=instance.query(s,q['history'],q['proposals'],q['edges'],q['epoch'],'bad');expected='UNKNOWN'
            else:
                result=invoke(instance,s,q);expected='SAFE' if kind=='returned_mutation' else 'UNKNOWN'
            assert result['status']==expected
            if expected=='SAFE':assert result['state']['g0_a']['x']==Fraction(2,3)
            guards.append(dict(kind=kind,result=result,input_repr=repr((s,q))))
        save(out/'guards.json',guards)
        for mode in MODES:
            instance=factory(mode)
            for q in data['streams'][0]['queries']:invoke(instance,data['streams'][0]['initial'],q)
        rng=random.Random(SEED)
        with (out/'samples.jsonl').open('w',encoding='utf-8',newline='\n') as log:
            for index,stream in enumerate(data['streams']):
                for repeat in range(REPEATS):
                    modes=list(MODES);rng.shuffle(modes)
                    for mode in modes:
                        instance=factory(mode);calls=[]
                        for i,q in enumerate(stream['queries']):
                            start=time.perf_counter_ns();result=invoke(instance,stream['initial'],q);elapsed=time.perf_counter_ns()-start
                            assert equal(result,refs[('main',stream['name']+':'+str(i))])
                            calls.append(dict(ns=elapsed,status=result['status'],hit=result.get('cache_hit',False),
                                              state_sha256=digest(result['state']) if result['status']=='SAFE' else None))
                        row=dict(stream=stream['name'],repeat=repeat,mode=mode,calls=calls,growth_ns=sum(c['ns'] for c in calls[:3]),ns=sum(c['ns'] for c in calls))
                        log.write(encode(row)+'\n');samples.append(row)
                log.flush()
                if (index+1)%12==0:print('MEMO_CONTROL_STREAMS',index+1,'/72',flush=True)
        lookup={(r['stream'],r['repeat'],r['mode']):r for r in samples};analysis=[]
        for stream in data['streams']:
            row={k:stream[k] for k in ['name','profile','groups','nodes']};row['ratios']={}
            for scope,field in [('growth','growth_ns'),('all','ns'),('last',None)]:
                def cost(i,m):
                    item=lookup[(stream['name'],i,m)];return item[field] if field else item['calls'][3]['ns']
                row['ratios'][scope]={a+'/'+b:median(cost(i,a)/cost(i,b) for i in range(REPEATS)) for a,b in
                                      [('exact_memo','components_fresh'),('cf1','exact_memo'),('cf1','components_fresh')]}
            analysis.append(row)
        result=dict(status='pass',streams=analysis,medians={},slower={},samples_sha256=sha(out/'samples.jsonl'))
        for scope in ['growth','all','last']:
            result['medians'][scope]={p:median(r['ratios'][scope][p] for r in analysis) for p in analysis[0]['ratios'][scope]}
            result['slower'][scope]={p:sum(r['ratios'][scope][p]>1 for r in analysis) for p in analysis[0]['ratios'][scope]}
        save(out/'analysis.json',result)
        summary=dict(status='pass',comparisons=len(checks),guards=len(guards),timed_flows=len(samples),timed_queries=len(samples)*4,
                     labels=dict(Counter(r['reference']['status'] for r in checks)),posthoc=True,new_independent_inputs=0)
        save(out/'summary.json',summary);print(encode({k:v for k,v in result.items() if k!='streams'}),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc(),completed_checks=len(checks),completed_samples=len(samples),current=current));raise


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run-id',required=True);a=p.parse_args();main(a.run_id)
