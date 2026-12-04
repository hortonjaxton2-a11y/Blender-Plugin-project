"""Continue only complete-stream boundaries; retain and identify both timing sessions."""
import argparse
from collections import Counter,defaultdict
import random
import statistics
import time

from support import OUT,HERE,engine,EvidenceCache,ExactMemo,arguments,digest,encode,decode,freeze,read,save,sha
from measure import MODES,REPEATS
import partition_baseline


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source-run',required=True);parser.add_argument('--run-id',required=True);args=parser.parse_args()
    source=OUT/args.source_run;config=read(source/'inputs.json')
    checked=OUT/config['validation_run'];inputs=read(checked/'inputs.json')
    assert sha(checked/'inputs.json')==config['validation_inputs_sha256']
    assert sha(checked/'records.jsonl')==config['validation_records_sha256']
    assert not (source/'summary.json').exists(),'This continuation is only for the incomplete run'
    for path,value in read(source/'plan.lock.json')['sources'].items():
        assert sha(source/'source-snapshot'/path)==value and sha(HERE.parents[1]/path)==value
    prefix=(source/'samples.jsonl').read_text(encoding='utf-8')
    rows=[decode(line) for line in prefix.splitlines()]
    counts=Counter(r['stream'] for r in rows)
    assert set(counts.values())=={len(MODES)*REPEATS*12}
    finished=len(counts)
    assert set(counts)=={s['id'] for s in inputs['streams'][:finished]}
    rng=random.Random(config['mode_seed']);sequence=[]
    for stream in inputs['streams'][:finished]:
        for repeat in range(REPEATS):
            for step in range(12):
                modes=list(MODES);rng.shuffle(modes)
                sequence.extend((stream['id'],repeat,step,m) for m in modes)
    assert sequence==[(r['stream'],r['repeat'],r['step'],r['mode']) for r in rows]
    config.update(continuation=dict(source_run=args.source_run,samples_sha256=sha(source/'samples.jsonl'),
                                   original_plan_sha256=sha(source/'plan.lock.json'),completed_streams=finished,
                                   completed_calls=len(rows),timing_sessions=2,
                                   interpretation='Within-stream paired costs; absolute timings across sessions are not homogeneous'),
                  run_notes=(HERE/'RUN_NOTES.md').read_text(encoding='utf-8'))
    out=freeze(args.run_id,config)
    fixtures={f['id']:f for f in inputs['fixtures']};expected={}
    for line in (checked/'records.jsonl').read_text(encoding='utf-8').splitlines():
        row=decode(line);expected[row['stream'],row['step']]=row
    current={}
    try:
        with (out/'samples.jsonl').open('w',encoding='utf-8',newline='\n') as log:
            log.write(prefix);log.flush()
            for stream_index,stream in enumerate(inputs['streams'][finished:],finished):
                f=fixtures[stream['fixture']];initial=f['initial'];seed=f['seed']
                for repeat in range(REPEATS):
                    caches={'exact_memo':ExactMemo(),'certificate':EvidenceCache()}
                    def invoke(mode,q):
                        if mode=='full':
                            return engine.assess(*arguments(initial,q))
                        if mode=='fresh_partition':
                            return partition_baseline.assess(*arguments(initial,q))
                        return caches[mode].query(*arguments(initial,q),epoch=q['epoch'])
                    for mode in MODES:
                        for _ in range(2):
                            assert invoke(mode,seed)['status']=='SAFE'
                    for step,q in enumerate(stream['queries']):
                        modes=list(MODES);rng.shuffle(modes)
                        for mode in modes:
                            current=dict(stream=stream['id'],repeat=repeat,step=step,mode=mode)
                            start=time.perf_counter_ns();result=invoke(mode,q);elapsed=time.perf_counter_ns()-start
                            reference=expected[stream['id'],step]['reference']
                            assert result['status']==reference['status']=='SAFE' and digest(result['state'])==reference['state_sha256']
                            hit=result.get('cache_hit')
                            if mode!='fresh_partition':
                                assert hit==expected[stream['id'],step]['results'][mode].get('cache_hit')
                            row=dict(current,ns=elapsed,hit=hit,nodes=result['work']['nodes_evaluated'])
                            log.write(encode(row)+'\n');rows.append(row)
                log.flush();print('COMPLETE_STREAMS',stream_index+1,'/',len(inputs['streams']),flush=True)
        grouped=defaultdict(list)
        for row in rows:
            grouped[row['stream'],row['mode'],row['repeat']].append(row)
        repeats=[]
        for (name,mode,repeat),selected in grouped.items():
            assert len(selected)==12
            repeats.append(dict(stream=name,mode=mode,repeat=repeat,total_ms=sum(r['ns'] for r in selected)/1e6,
                                hits=sum(r['hit'] is True for r in selected),queries=12))
        groups=[]
        for stream in inputs['streams']:
            f=fixtures[stream['fixture']]
            for mode in MODES:
                selected=[r for r in repeats if r['stream']==stream['id'] and r['mode']==mode]
                totals=[r['total_ms'] for r in selected];q=statistics.quantiles(totals,n=4,method='inclusive')
                groups.append(dict(stream=stream['id'],axes=f['axes'],profile=stream['profile'],mode=mode,repeats=REPEATS,
                                   median_total_ms=statistics.median(totals),q1_total_ms=q[0],q3_total_ms=q[2],hits_per_repeat=selected[0]['hits']))
        assert (out/'samples.jsonl').read_bytes().startswith((source/'samples.jsonl').read_bytes())
        save(out/'stream-repeats.json',repeats);save(out/'groups.json',groups)
        summary=dict(status='pass',streams=len(inputs['streams']),timed_calls=len(rows),stream_mode_repeats=len(repeats),
                     repeats=REPEATS,groups=len(groups),timing_sessions=2,reused_complete_streams=finished,
                     newly_measured_streams=len(inputs['streams'])-finished,
                     scope='Two sessions, complete-stream boundaries, paired within-stream costs; no homogeneous absolute-time or significance claim')
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),completed=len(rows),current=current));raise


if __name__=='__main__':
    main()
