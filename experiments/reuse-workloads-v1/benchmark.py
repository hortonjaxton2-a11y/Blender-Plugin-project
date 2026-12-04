import argparse
from collections import defaultdict
import json
import platform
import random
import statistics
import time

from support import OUT,engine,EvidenceCache,ExactMemo,arguments,digest,encode,freeze,read,save,sha

MODES=['full','exact_memo','certificate']
REPEATS=3


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);parser.add_argument('--validation-run',required=True);args=parser.parse_args()
    checked=OUT/args.validation_run
    assert read(checked/'summary.json')['status']=='pass'
    inputs=read(checked/'inputs.json')
    expected={}
    for line in (checked/'records.jsonl').read_text(encoding='utf-8').splitlines():
        row=json.loads(line);expected[(row['stream'],row['step'])]=row
    config=dict(validation_run=args.validation_run,validation_inputs_sha256=sha(checked/'inputs.json'),
                validation_records_sha256=sha(checked/'records.jsonl'),repeats=REPEATS,warmup=2,
                mode_seed=2026112504,modes=MODES,python=platform.python_version(),
                units='Whole-stream repeat is statistical unit; per-query timings are correlated',
                includes='Key, current checks, fallback and result construction; independent comparisons after timed interval')
    out=freeze(args.run_id,config);rng=random.Random(config['mode_seed'])
    fixtures={f['id']:f for f in inputs['fixtures']};rows=[];current={}
    try:
        with (out/'samples.jsonl').open('w',encoding='utf-8',newline='\n') as log:
            for stream_index,stream in enumerate(inputs['streams']):
                f=fixtures[stream['fixture']];initial=f['initial'];seed=f['seed']
                for repeat in range(REPEATS):
                    caches={'exact_memo':ExactMemo(),'certificate':EvidenceCache()}
                    def invoke(mode,q):
                        return engine.assess(*arguments(initial,q)) if mode=='full' else caches[mode].query(*arguments(initial,q),epoch=q['epoch'])
                    for mode in MODES:
                        for _ in range(2):
                            assert invoke(mode,seed)['status']=='SAFE'
                    for step,q in enumerate(stream['queries']):
                        modes=list(MODES);rng.shuffle(modes)
                        for mode in modes:
                            current=dict(stream=stream['id'],repeat=repeat,step=step,mode=mode)
                            start=time.perf_counter_ns();result=invoke(mode,q);elapsed=time.perf_counter_ns()-start
                            reference=expected[(stream['id'],step)]['reference']
                            assert result['status']==reference['status']=='SAFE'
                            assert digest(result['state'])==reference['state_sha256']
                            hit=result.get('cache_hit')
                            assert hit==expected[(stream['id'],step)]['results'][mode].get('cache_hit')
                            row=dict(current,ns=elapsed,hit=hit,nodes=result['work']['nodes_evaluated'])
                            log.write(encode(row)+'\n');rows.append(row)
                log.flush()
                if (stream_index+1)%8==0:
                    print('TIMED_STREAMS',stream_index+1,'/',len(inputs['streams']),flush=True)
        sums=defaultdict(list)
        for row in rows:
            sums[(row['stream'],row['mode'],row['repeat'])].append(row)
        repeats=[]
        for (name,mode,repeat),selected in sums.items():
            assert len(selected)==12
            repeats.append(dict(stream=name,mode=mode,repeat=repeat,total_ms=sum(r['ns'] for r in selected)/1e6,
                                hits=sum(r['hit'] is True for r in selected),queries=12))
        groups=[]
        for stream in inputs['streams']:
            f=fixtures[stream['fixture']]
            for mode in MODES:
                selected=[r for r in repeats if r['stream']==stream['id'] and r['mode']==mode]
                totals=[r['total_ms'] for r in selected];quartiles=statistics.quantiles(totals,n=4,method='inclusive')
                groups.append(dict(stream=stream['id'],axes=f['axes'],profile=stream['profile'],mode=mode,repeats=REPEATS,
                                   median_total_ms=statistics.median(totals),q1_total_ms=quartiles[0],q3_total_ms=quartiles[2],
                                   hits_per_repeat=selected[0]['hits']))
        assert sha(checked/'inputs.json')==config['validation_inputs_sha256'] and sha(checked/'records.jsonl')==config['validation_records_sha256']
        save(out/'stream-repeats.json',repeats);save(out/'groups.json',groups)
        summary=dict(status='pass',streams=len(inputs['streams']),timed_calls=len(rows),stream_mode_repeats=len(repeats),
                     repeats=REPEATS,groups=len(groups),scope='Local synthetic query cost; no external baseline, significance claim or host latency')
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),completed=len(rows),current=current));raise


if __name__=='__main__':
    main()
