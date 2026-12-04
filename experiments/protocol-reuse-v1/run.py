"""Observe, verify the isolated routing change, then time complete protocol traces."""
import argparse
from collections import Counter
import platform
import random
import sys
import traceback

from common import ROOT,OUT,HERE,MODES,reference,encode,decode,read,save,sha,digest,equal,freeze
from cases import corpus
from runtime import execute

REPEATS=5
ORDER_SEED=2026112603


def read_rows(path):
    return [decode(line) for line in path.read_text(encoding='utf-8').splitlines()]


def query_reference(query):
    return reference.assess(query['initial'],query['history'],query['proposals'],query['edges'])


def check_journals(case,outcome):
    steps=0
    for room in outcome['rooms']:
        if not room['journal']:
            continue
        prefix=room['history'][:-len(room['journal'])]
        work=dict(nodes_evaluated=0,state_evaluations=0)
        state=reference.hc.kernel.settle(case['initial'],work)
        for event in prefix:
            state=reference.hc.step(state,event,work)
        for commit in room['journal']:
            state=reference.hc.step(state,commit['event'],work)
            assert state==commit['state'],('journal state',case['name'],commit['revision'])
            steps+=1
    return steps


def record_signature(calls):
    return [dict(site=c['site'],action=c['action'],round_id=c['round_id'],query=c['query']) for c in calls]


def compact(calls):
    return [{k:v for k,v in c.items() if k not in {'query','result'}} for c in calls]


def observe(run_id):
    out=freeze(run_id,corpus());inputs=read(out/'inputs.json');rows=[];current={};steps=0
    try:
        with (out/'traces.jsonl').open('w',encoding='utf-8',newline='\n') as log:
            for group in ['main','controls']:
                for case in inputs[group]:
                    current=dict(group=group,case=case)
                    result=execute(case,'original',True)
                    for call in result['calls']:
                        call['reference']=query_reference(call['query'])
                        assert equal(call['reference'],call['result']),(case['name'],call['action'])
                    steps+=check_journals(case,result['outcome'])
                    if group=='main':
                        assert [r['phase'] for r in result['outcome']['rooms']]==['COMMITTED','COMMITTED']
                        first=result['outcome']['rooms'][0]
                        assert first['plan']['mode']==('ORDERED' if case['kind']=='ordered_binding' else 'DIRECT')
                        assert result['outcome']['rooms'][1]['history'][-1]==case['follow']
                    row=dict(name=case['name'],group=group,**result)
                    log.write(encode(row)+'\n');log.flush();rows.append(row)
                    if len(rows)%8==0:
                        print('OBSERVED',len(rows),'/44',flush=True)
        counts=Counter();actions=Counter();potential=0
        for row in rows:
            previous=None
            for call in row['calls']:
                counts[row['group']+':'+call['site']]+=1
                q=call['query']
                if row['group']=='main' and call['site']=='initialize' and previous is not None:
                    old=previous['query']
                    if (old['epoch']==q['epoch'] and old['initial']==q['initial'] and
                        sorted(old['history']+old['proposals'],key=lambda x:x['id'])==sorted(q['history'],key=lambda x:x['id'])):
                        potential+=1
                if call['site']=='planning' and call['result']['status']=='SAFE':
                    previous=call
            for action in row['outcome']['messages']:
                kind=action['action'].split('.',1)[1].split(':')[0]
                actions[kind+':actions']+=1;actions[kind+':calls']+=action['calls']
        summary=dict(status='pass',main_traces=len(inputs['main']),control_traces=len(inputs['controls']),
                     counts=dict(counts),independent_queries=sum(counts.values()),journal_steps=steps,
                     potential_main_initializations=potential,actions=dict(actions),
                     scope='Executed existing in-memory Round methods; scripted next-round creation, not live user traffic')
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc(),current=current,completed=len(rows)))
        raise


def validate(run_id,source):
    observed=OUT/source;summary=read(observed/'summary.json')
    assert summary['status']=='pass' and summary['potential_main_initializations']>0
    inputs=read(observed/'inputs.json');prior={r['name']:r for r in read_rows(observed/'traces.jsonl')}
    modes=MODES[1:]+['prefix_planner_only']
    out=freeze(run_id,dict(observed=source,input_sha256=sha(observed/'inputs.json'),trace_sha256=sha(observed/'traces.jsonl'),modes=modes))
    rows=[];current={};counts=Counter();control_hits={}
    try:
        with (out/'traces.jsonl').open('w',encoding='utf-8',newline='\n') as log:
            for group in ['main','controls']:
                for case in inputs[group]:
                    baseline=prior[case['name']]
                    for mode in modes:
                        current=dict(case=case,mode=mode)
                        actual=execute(case,mode,True)
                        # Saved edge tuples are JSON arrays; compare the actual wire representation.
                        assert encode(record_signature(actual['calls']))==encode(record_signature(baseline['calls'])),'changed classifier call sequence'
                        assert encode(actual['outcome'])==encode(baseline['outcome']),'changed protocol behavior'
                        for call,old in zip(actual['calls'],baseline['calls']):
                            assert equal(old['reference'],call['result']),(case['name'],mode,call['action'])
                            counts[group+':'+mode+':comparisons']+=1
                            counts[group+':'+mode+':hits']+=int(call['hit'])
                            counts[group+':'+mode+':prefix_hits']+=int(call['reuse']=='prefix')
                            if call['reuse']=='prefix':
                                assert call['site']=='initialize' and call['round_id']=='r2'
                        if group=='main':
                            expected=1 if mode=='prefix' else 0
                            assert sum(c['reuse']=='prefix' for c in actual['calls'])==expected
                        elif mode=='prefix':
                            control_hits[case['name']]=[dict(action=c['action'],status=c['status'],reuse=c['reuse']) for c in actual['calls'] if c['site']=='initialize']
                            expected=1 if case['control']=='event_bound' else 0
                            assert sum(c['reuse']=='prefix' for c in actual['calls'])==expected
                        row=dict(name=case['name'],group=group,mode=mode,**actual)
                        log.write(encode(row)+'\n');log.flush();rows.append(row)
                    if (len(rows)//len(modes))%8==0:
                        print('VERIFIED_TRACES',len(rows)//len(modes),'/44',flush=True)
        result=dict(status='pass',trace_mode_pairs=len(rows),modes=modes,counts=dict(counts),control_initializations=control_hits,
                    mismatches=0,scope='Same actual call sites, responses, packets, journals and state; no added classifiers or network')
        save(out/'summary.json',result);print(encode(result),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc(),current=current,completed=len(rows)))
        raise


def measure(run_id,observed_run,validated_run):
    observed=OUT/observed_run;validated=OUT/validated_run
    assert read(observed/'summary.json')['status']==read(validated/'summary.json')['status']=='pass'
    assert read(validated/'inputs.json')['trace_sha256']==sha(observed/'traces.jsonl')
    inputs=read(observed/'inputs.json');expected={}
    for row in read_rows(observed/'traces.jsonl'):
        expected[(row['name'],'original')]=row
    for row in read_rows(validated/'traces.jsonl'):
        expected[(row['name'],row['mode'])]=row
    # Fail before measurement if any implementation changed since validation.
    for source in [observed,validated]:
        for name,value in read(source/'plan.lock.json')['sources'].items():
            assert sha(ROOT/name)==value,('changed since validation',name)
    config=dict(observed=observed_run,validated=validated_run,input_sha256=sha(observed/'inputs.json'),
                validation_trace_sha256=sha(validated/'traces.jsonl'),modes=MODES,repeats=REPEATS,order_seed=ORDER_SEED,
                python=sys.executable,python_version=platform.python_version(),platform=platform.platform(),
                protocol_sha256=sha(HERE/'PROTOCOL.md'),warmup='One complete run per mode, discarded cache',
                scope='In-memory protocol wall cost; no network waiting or Blender; cold caches per trace')
    out=freeze(run_id,config);rng=random.Random(ORDER_SEED);rows=[];current={}
    try:
        for mode in MODES:
            warm=execute(inputs['main'][0],mode)
            assert encode(warm['outcome'])==encode(expected[(inputs['main'][0]['name'],mode)]['outcome'])
        with (out/'samples.jsonl').open('w',encoding='utf-8',newline='\n') as log:
            for index,case in enumerate(inputs['main']):
                for repeat in range(REPEATS):
                    modes=list(MODES);rng.shuffle(modes)
                    for mode in modes:
                        current=dict(name=case['name'],repeat=repeat,mode=mode)
                        result=execute(case,mode)
                        old=expected[(case['name'],mode)]
                        assert encode(result['outcome'])==encode(old['outcome']),'timed protocol outcome'
                        assert [{k:v for k,v in c.items() if k!='ns'} for c in result['calls']]==[
                            {k:v for k,v in c.items() if k!='ns'} for c in compact(old['calls'])],'timed classification behavior'
                        row=dict(current,ns=result['ns'],calls=result['calls'],detector_ns=sum(c['ns'] for c in result['calls']),
                                 outcome_sha256=digest(result['outcome']))
                        log.write(encode(row)+'\n');rows.append(row)
                log.flush()
                if (index+1)%4==0:
                    print('TIMED_TRACES',index+1,'/36',flush=True)
        summary=dict(status='pass',traces=len(inputs['main']),modes=MODES,repeats=REPEATS,trace_executions=len(rows),
                     classifier_calls=sum(len(r['calls']) for r in rows),measurement_sessions=1,
                     scope='Paired whole-trace descriptive timing; no independent-user distribution or significance claim')
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc(),current=current,completed=len(rows)))
        raise


def main():
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['observe','validate','measure'])
    parser.add_argument('--run-id',required=True);parser.add_argument('--observed',default='observed');parser.add_argument('--validated',default='validated')
    args=parser.parse_args()
    if args.stage=='observe':
        observe(args.run_id)
    elif args.stage=='validate':
        validate(args.run_id,args.observed)
    else:
        measure(args.run_id,args.observed,args.validated)


if __name__=='__main__':
    main()
