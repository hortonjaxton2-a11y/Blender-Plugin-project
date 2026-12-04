"""Audit frozen inputs, saved comparisons and paired timing calculations."""
from collections import Counter,defaultdict
from datetime import datetime
import json
import re
import statistics

from support import ROOT,HERE,OUT,read,decode,digest,sha


def records(path):
    return [decode(line) for line in path.read_text(encoding='utf-8').splitlines()]


def same(ref,result):
    assert ref['status']==result['status']
    if ref['status']=='SAFE':
        assert ref['state_sha256']==result['state_sha256']


def main():
    run_names=['validation-initial','partition-validation','benchmark-with-partition','exterior-negative-fixed']
    snapshot_count=0
    helper_changes=[]
    for name in run_names:
        directory=OUT/name;lock=read(directory/'plan.lock.json')
        assert sha(directory/'inputs.json')==lock['inputs_sha256']
        for path,expected in lock['sources'].items():
            assert sha(directory/'source-snapshot'/path)==expected,(name,path)
            current=sha(ROOT/path)
            if current!=expected:
                assert path in {'experiments/reuse-workloads-v1/exterior_negative.py','experiments/reuse-workloads-v1/audit_delivery.py'},(name,path)
                helper_changes.append(dict(run=name,file=path,run_sha256=expected,current_sha256=current))
            snapshot_count+=1
        assert read(directory/'summary.json')['status']=='pass'
        assert not list(directory.rglob('failure.json'))
    initial_failure=read(OUT/'exterior-negative/failure.json')
    assert initial_failure['completed']==0
    assert initial_failure['current']['reference']['status']=='INVALID_HISTORY'
    assert all(r['status']=='INVALID_HISTORY' for r in initial_failure['current']['results'].values())
    assert initial_failure['current']['results']['certificate']['cache_hit'] is False
    primary=OUT/'validation-initial';data=read(primary/'inputs.json');summary=read(primary/'summary.json')
    fixtures={f['id']:f for f in data['fixtures']};streams={s['id']:s for s in data['streams']}
    assert len(fixtures)==32 and len(streams)==192
    cold=read(primary/'cold-records.json');rows=records(primary/'records.jsonl')
    expected={};hits=defaultdict(Counter);lookup={}
    assert len(cold)==32 and len(rows)==2304
    for row in cold:
        expected[row['fixture']+'-cold']=row['reference']
        for result in row['results'].values():
            same(row['reference'],result)
    for row in rows:
        stream=streams[row['stream']];f=fixtures[stream['fixture']];step=row['step'];q=stream['queries'][step]
        assert digest([f['initial'],q])==row['query_sha256']
        assert q['proposals']==f['seed']['proposals']
        assert row['reference']['status']=='SAFE'
        assert (row['stream'],step) not in lookup
        lookup[row['stream'],step]=row
        expected[row['stream']+':'+str(step)]=row['reference']
        region=f['nominal_region_size']
        if stream['profile']=='bridge_toggle' and step%2==0:
            region=f['axes']['size']-2 if f['axes']['region']=='all' else f['axes']['size']
        assert row['region_size']==region
        for mode,result in row['results'].items():
            same(row['reference'],result)
            if 'cache_hit' in result:
                hits[stream['profile']][mode]+=int(result['cache_hit'])
    assert hits==summary['hits_by_profile']
    assert sum(v['certificate'] for v in hits.values())==1032
    assert sum(v['exact_memo'] for v in hits.values())==384
    traces=read(primary/'lifecycle-records.json');negative_counts=Counter();forward_hits=0
    assert len(traces)==len(data['lifecycle'])==12
    for case,trace in zip(data['lifecycle'],traces):
        assert case['id']==trace['id'] and len(trace['stages'])==4 and len(trace['negative'])==5
        previous=[];original={}
        for index,(q,row) in enumerate(zip(case['stages'],trace['stages'])):
            assert q['history'][:len(previous)]==previous and row['stage']==index
            for event in q['history']+q['proposals']:
                assert original.setdefault(event['id'],event)==event
            assert row['reference']['status']=='SAFE'
            same(row['reference'],row['result'])
            expected[case['id']+':stage'+str(index)]=row['reference']
            forward_hits+=row['result']['cache_hit']
            previous=q['history']
        assert len(previous)==5
        for fault,row in zip(case['negative'],trace['negative']):
            assert fault['name']==row['name'] and row['result']['status']==fault['expected']
            same(row['reference'],row['result'])
            assert row['result']['cache_hit'] is False
            expected[case['id']+':'+fault['name']]=row['reference']
            negative_counts[row['result']['status']]+=1
    assert forward_hits==summary['lifecycle_forward_hits']==4 and negative_counts==summary['negative_labels']
    assert len(expected)==2444

    exterior=OUT/'exterior-negative-fixed';extra_input=read(exterior/'inputs.json');extra=read(exterior/'records.json')
    assert extra_input['source_inputs_sha256']==sha(primary/'inputs.json')
    assert extra_input['run_notes']==(HERE/'RUN_NOTES.md').read_text(encoding='utf-8')
    assert len(extra)==len(extra_input['cases'])==24
    for case,row in zip(extra_input['cases'],extra):
        assert case['id']==row['id'] and row['reference']['status']=='INVALID_HISTORY'
        assert case['query']['history'][2]['writes']=={'w':{'x':20}}
        assert '-all-' not in case['id']
        for result in row['results'].values():
            same(row['reference'],result)
        assert row['regional_key_unchanged'] is True
        assert row['results']['certificate']['cache_reason'] in {'exterior_not_safe','context_or_structure_not_reusable'}
        assert row['results']['certificate']['cache_hit'] is False

    partition=OUT/'partition-validation';part_input=read(partition/'inputs.json')
    assert part_input['inputs_sha256']==sha(primary/'inputs.json')
    assert part_input['attribution_protocol']==(HERE/'ATTRIBUTION_PROTOCOL.md').read_text(encoding='utf-8')
    for filename,value in part_input['reference_hashes'].items():
        assert sha(primary/filename)==value
    part_rows=read(partition/'records.json');part_results={r['name']:r['result'] for r in part_rows}
    assert len(part_results)==len(part_rows)==2444 and part_results.keys()==expected.keys()
    for name,result in part_results.items():
        same(expected[name],result)

    measured=OUT/'benchmark-with-partition';config=read(measured/'inputs.json')
    continuation=config['continuation'];interrupted=OUT/continuation['source_run']
    assert sha(interrupted/'samples.jsonl')==continuation['samples_sha256']
    assert sha(interrupted/'plan.lock.json')==continuation['original_plan_sha256']
    assert (measured/'samples.jsonl').read_bytes().startswith((interrupted/'samples.jsonl').read_bytes())
    assert continuation['completed_calls']==24192 and continuation['completed_streams']==168
    assert len(records(interrupted/'samples.jsonl'))==24192
    assert config['validation_inputs_sha256']==sha(primary/'inputs.json')
    assert config['validation_records_sha256']==sha(primary/'records.jsonl')
    assert config['partition_records_sha256']==sha(partition/'records.json')
    assert config['attribution_protocol']==part_input['attribution_protocol']
    samples=records(measured/'samples.jsonl');groups=read(measured/'groups.json');totals=read(measured/'stream-repeats.json')
    assert len(samples)==27648 and len(groups)==768 and len(totals)==2304
    unique=set();buckets=defaultdict(list)
    for row in samples:
        key=(row['stream'],row['repeat'],row['step'],row['mode'])
        assert key not in unique and row['ns']>0 and 0<=row['repeat']<3 and 0<=row['step']<12
        unique.add(key);buckets[row['stream'],row['mode'],row['repeat']].append(row)
        result=part_results[row['stream']+':'+str(row['step'])] if row['mode']=='fresh_partition' else lookup[row['stream'],row['step']]['results'][row['mode']]
        assert row['hit']==result.get('cache_hit') and row['nodes']==result['work']['nodes_evaluated']
    total_lookup={}
    for row in totals:
        key=(row['stream'],row['mode'],row['repeat']);selected=buckets[key]
        assert len(selected)==12 and sorted(r['step'] for r in selected)==list(range(12))
        assert sum(r['ns'] for r in selected)/1e6==row['total_ms']
        assert sum(r['hit'] is True for r in selected)==row['hits']
        total_lookup[key]=row['total_ms']
    for group in groups:
        costs=[total_lookup[group['stream'],group['mode'],repeat] for repeat in range(3)]
        q=statistics.quantiles(costs,n=4,method='inclusive')
        assert statistics.median(costs)==group['median_total_ms']
        assert (q[0],q[2])==(group['q1_total_ms'],group['q3_total_ms'])
    analysis=read(OUT/'analysis.json')
    assert len(analysis['streams'])==192 and len(analysis['groups'])==12
    for row in analysis['streams']:
        for repeat,pair in enumerate(row['paired_ratios']):
            costs={m:total_lookup[row['stream'],m,repeat] for m in config['modes']}
            assert pair['certificate_over_full']==costs['certificate']/costs['full']
            assert pair['certificate_over_partition']==costs['certificate']/costs['fresh_partition']
            assert pair['partition_over_full']==costs['fresh_partition']/costs['full']
            assert pair['memo_over_full']==costs['exact_memo']/costs['full']
        assert row['median_paired_ratios']=={k:statistics.median(p[k] for p in row['paired_ratios']) for k in row['paired_ratios'][0]}
    result_summary=analysis['summary']
    assert result_summary['certificate_hits']==1032 and result_summary['memo_hits']==384
    for field,ratio in [('certificate_slower_than_full_streams','certificate_over_full'),
                        ('certificate_slower_than_partition_streams','certificate_over_partition'),
                        ('partition_slower_than_full_streams','partition_over_full')]:
        assert result_summary[field]==sum(row['median_paired_ratios'][ratio]>1 for row in analysis['streams'])

    prior=read(ROOT/'results/reuse-coordination-v1/2026-11-25/delivery-verification.json')
    for section in ['sources','results']:
        for name,value in prior[section].items():
            assert sha(ROOT/name)==value,('previous evidence changed',name)
    plugin=read(ROOT/'dist/CoDesign-0.1.0.manifest.json')
    assert sha(ROOT/'dist'/plugin['archive'])==plugin['sha256']
    for name,value in plugin['files'].items():
        assert sha(ROOT/'plugin/co_design'/name)==value
    documents=list(HERE.glob('*.md'))+[ROOT/'study/research-progress-2026-11-25-reuse-workloads.md']
    links=0
    for doc in documents:
        for target in re.findall(r'\[[^\]]+\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            if '://' in target or target.startswith('#'):
                continue
            path=(doc.parent/target.split('#')[0]).resolve()
            assert path.exists() or path==OUT/'delivery-verification.json',(doc,target)
            links+=1
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8')
    revision=int(re.search(r'^- revision：(\d+)$',state,re.M).group(1))
    result=dict(status='pass',checked_at=datetime.now().astimezone().isoformat(timespec='seconds'),state_revision=revision,
                frozen_runs=4,source_snapshots_checked=snapshot_count,cold_checks=32,matrix_queries=2304,
                certificate_hits=1032,memo_hits=384,forward_history_checks=48,negative_checks=60,
                supplementary_exterior_negative_checks=24,
                timing_sessions=2,reused_complete_streams=168,newly_measured_streams=24,
                preserved_initial_assertion_failure='exterior-negative/failure.json',postrun_helper_changes=helper_changes,
                attribution_comparisons=2444,timed_calls=27648,whole_stream_mode_repeats=2304,
                local_links_checked=links,previous_experiment_and_plugin_preserved=True,
                scope='Frozen-input, saved-result and arithmetic integrity; no new host execution or general correctness/novelty proof',
                sources={p.relative_to(ROOT).as_posix():sha(p) for p in list(HERE.glob('*.py'))+documents},
                results={p.relative_to(ROOT).as_posix():sha(p) for name in run_names for p in (OUT/name).glob('*') if p.is_file()},
                analysis_sha256=sha(OUT/'analysis.json'))
    (OUT/'delivery-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in {'sources','results'}},ensure_ascii=False))


if __name__=='__main__':
    main()
