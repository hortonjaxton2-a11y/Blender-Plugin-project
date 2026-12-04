"""Reconcile call traces, validation, paired samples and preserved earlier evidence."""
from collections import Counter
from datetime import datetime,timezone,timedelta
import random
import re
from statistics import median

from common import ROOT,HERE,OUT,MODES,read,save,sha,digest,encode,equal
from run import read_rows,record_signature
from measure import compact_calls


def main():
    active=['observed-active','validated-active','measured-fixed']
    archived=['observed','validated','observed-wire','validated-wire','measured']
    snapshots=0
    changed={'experiments/protocol-reuse-v1/run.py','experiments/protocol-reuse-v1/runtime.py','experiments/protocol-reuse-v1/PROTOCOL.md'}
    for run in active+archived:
        directory=OUT/run;lock=read(directory/'plan.lock.json')
        assert sha(directory/'inputs.json')==lock['inputs_sha256']
        for name,value in lock['sources'].items():
            assert sha(directory/'source-snapshot'/name)==value
            if run in active or name not in changed:
                assert sha(ROOT/name)==value,(run,name)
            snapshots+=1
        if run in {'validated','measured'}:
            assert (directory/'failure.json').exists() and not (directory/'summary.json').exists()
        else:
            assert read(directory/'summary.json')['status']=='pass' and not (directory/'failure.json').exists()
    diagnostic=read(OUT/'validated/diagnostic.json')
    assert diagnostic['wire_query_equal'] and diagnostic['wire_outcome_equal']
    assert diagnostic['first_difference']['path']=='calls[0].query.edges[0]'
    assert len(read_rows(OUT/'measured/samples.jsonl'))==2
    assert read(OUT/'measured/failure.json')['completed']==2
    assert read(OUT/'observed/inputs.json')==read(OUT/'observed-active/inputs.json')

    inputs=read(OUT/'observed-active/inputs.json');observed=read_rows(OUT/'observed-active/traces.jsonl')
    verified=read_rows(OUT/'validated-active/traces.jsonl')
    cases={c['name']:c for group in ['main','controls'] for c in inputs[group]}
    baseline={r['name']:r for r in observed};expected={(r['name'],'original'):r for r in observed}
    assert len(cases)==len(baseline)==44 and len(inputs['main'])==36 and len(inputs['controls'])==8
    counts=Counter();journal_steps=0;actions=Counter()
    for row in observed:
        for call in row['calls']:
            assert equal(call['reference'],call['result'])
            counts[row['group']+':'+call['site']]+=1
        for room in row['outcome']['rooms']:
            journal_steps+=len(room['journal'])
        if row['group']=='main':
            assert len(row['outcome']['rooms'])==2
            assert [r['phase'] for r in row['outcome']['rooms']]==['COMMITTED','COMMITTED']
            last=row['outcome']['rooms'][-1]['history'][-1]
            assert last==cases[row['name']]['follow']
            assert last['base']==(2 if cases[row['name']]['delivery']=='mixed' else 4)
        for action in row['outcome']['messages']:
            kind=action['action'].split('.',1)[1].split(':')[0]
            actions[kind+':actions']+=1;actions[kind+':calls']+=action['calls']
    observation=read(OUT/'observed-active/summary.json')
    assert dict(counts)==observation['counts'] and sum(counts.values())==184 and journal_steps==120
    assert dict(actions)==observation['actions']
    for name in ['duplicate_submit','duplicate_ready','duplicate_applied','resume_committed','resume_prepared','ready']:
        assert actions[name+':actions']>0 and actions[name+':calls']==0

    checks=Counter();seen=set()
    for row in verified:
        name,mode=row['name'],row['mode'];key=(name,mode)
        assert key not in seen;seen.add(key);expected[key]=row
        old=baseline[name]
        assert encode(record_signature(row['calls']))==encode(record_signature(old['calls']))
        assert encode(row['outcome'])==encode(old['outcome'])
        for call,prior in zip(row['calls'],old['calls']):
            assert equal(prior['reference'],call['result'])
            prefix=row['group']+':'+mode
            checks[prefix+':comparisons']+=1;checks[prefix+':hits']+=int(call['hit'])
            checks[prefix+':prefix_hits']+=int(call['reuse']=='prefix')
            if call['reuse']=='prefix':
                assert mode=='prefix' and call['site']=='initialize' and call['round_id']=='r2'
                assert call['nodes']==0 and call['status']=='SAFE'
    validation=read(OUT/'validated-active/summary.json')
    assert len(seen)==264 and dict(checks)==validation['counts']
    assert sum(v for k,v in checks.items() if k.endswith(':comparisons'))==1104
    assert checks['main:prefix:prefix_hits']==36 and checks['main:prefix_planner_only:prefix_hits']==0
    assert checks['controls:prefix:prefix_hits']==1

    measured=OUT/'measured-fixed';config=read(measured/'inputs.json');samples=read_rows(measured/'samples.jsonl')
    assert config['input_sha256']==sha(OUT/'observed-active/inputs.json')
    assert config['validation_trace_sha256']==sha(OUT/'validated-active/traces.jsonl')
    assert config['repeats']==5 and config['modes']==MODES
    order=[];rng=random.Random(config['order_seed'])
    for case in inputs['main']:
        for repeat in range(5):
            modes=list(MODES);rng.shuffle(modes)
            order.extend((case['name'],repeat,mode) for mode in modes)
    assert [(s['name'],s['repeat'],s['mode']) for s in samples]==order and len(samples)==1080
    for row in samples:
        old=expected[(row['name'],row['mode'])]
        assert [{k:v for k,v in c.items() if k!='ns'} for c in row['calls']]==[
            {k:v for k,v in c.items() if k!='ns'} for c in compact_calls(old['calls'])]
        assert row['outcome_sha256']==digest(old['outcome'])
        assert row['ns']>=row['detector_ns']>0 and row['detector_ns']==sum(c['ns'] for c in row['calls'])
    assert sum(len(r['calls']) for r in samples)==4680
    analysis=read(measured/'analysis.json')
    assert analysis['samples_sha256']==sha(measured/'samples.jsonl')
    lookup={(r['name'],r['repeat'],r['mode']):r for r in samples}
    for trace in analysis['traces']:
        for key,value in trace['paired_ratios'].items():
            pair,metric=key.split(':');first,second=pair.split('/')
            actual=median(lookup[(trace['name'],r,first)][metric]/lookup[(trace['name'],r,second)][metric] for r in range(5))
            assert actual==value
    for key,value in analysis['medians'].items():
        assert value==median(r['paired_ratios'][key] for r in analysis['traces'])
        assert analysis['slower_trace_counts'][key]==sum(r['paired_ratios'][key]>1 for r in analysis['traces'])

    previous_paths=['results/prefix-reuse-v1/2026-11-26/delivery-verification.json','results/reuse-workloads-v1/2026-11-25/delivery-verification.json']
    for name in previous_paths:
        old=read(ROOT/name)
        for section in ['current_sources','sources','results']:
            for file,value in old.get(section,{}).items():
                assert sha(ROOT/file)==value,('previous artifact changed',file)
    plugin=read(ROOT/'dist/CoDesign-0.1.0.manifest.json')
    assert sha(ROOT/'dist'/plugin['archive'])==plugin['sha256']
    for name,value in plugin['files'].items():
        assert sha(ROOT/'plugin/co_design'/name)==value

    documents=list(HERE.glob('*.md'))+[ROOT/'study/research-progress-2026-11-26-protocol-reuse.md']
    links=0
    for doc in documents:
        for target in re.findall(r'\[[^\]]+\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            if '://' in target or target.startswith('#'):
                continue
            path=(doc.parent/target.split('#')[0]).resolve()
            assert path.exists() or path==OUT/'delivery-verification.json',(doc,target)
            links+=1
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8')
    result=dict(status='pass',checked_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
                state_revision=int(re.search(r'^- revision：(\d+)$',state,re.M).group(1)),
                active_runs=active,archived_runs=archived,source_snapshots_checked=snapshots,local_links_checked=links,
                main_traces=36,control_traces=8,independent_queries=184,journal_steps=120,adapter_comparisons=1104,
                trace_executions=1080,timed_classifier_calls=4680,main_prefix_hits=36,planner_only_prefix_hits=0,
                prior_deliveries={n:sha(ROOT/n) for n in previous_paths},plugin_preserved=True,
                scope='Two actual editing rounds; in-memory protocol only; no new host/network/novelty evidence',
                current_sources={p.relative_to(ROOT).as_posix():sha(p) for p in list(HERE.glob('*.py'))+documents},
                results={p.relative_to(ROOT).as_posix():sha(p) for run in active+archived for p in (OUT/run).glob('*.json*')})
    save(OUT/'delivery-verification.json',result)
    print(encode({k:v for k,v in result.items() if k not in {'current_sources','results'}}))


if __name__=='__main__':
    main()
