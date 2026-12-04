"""Check saved records, source snapshots and delivery integrity, without rerunning trials."""
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import statistics
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/reuse-coordination-v1/2026-11-25'
sys.path.append(str(ROOT/'experiments/semantic-v2'))
from codec import decode,encode


def read(path):
    return decode(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def equal(a,b):
    assert a['status']==b['status'],(a,b)
    if a['status']=='SAFE':
        assert a['state']==b['state']


def verify_files(mapping):
    for name,expected in mapping.items():
        assert sha(ROOT/name)==expected,('changed file',name)


def native_matches(record,state):
    assert record['actual']=={k:float(v['x']) for k,v in state.items()}
    expected={}
    for key,row in state.items():
        expr=row['expr']
        assert expr is None or expr['kind']=='affine','Native fixtures use affine definitions only'
        expected[key]=sorted({source for source,_ in expr['terms']}) if expr else []
    assert {k:sorted(v) for k,v in record['driver_sources'].items()}==expected


def main():
    runs=['initial','protocol-initial','benchmark-isolated','host-isolated','targeted-invalidation']
    snapshots=0
    for name in runs:
        directory=OUT/name
        lock=read(directory/'plan.lock.json')
        assert sha(directory/'inputs.json')==lock['inputs_sha256']
        verify_files(lock['sources'])
        for path,expected in lock['sources'].items():
            assert sha(directory/'source-snapshot'/path)==expected
            snapshots+=1
        assert read(directory/'summary.json')['status']=='pass'
    assert not list(OUT.rglob('failure.json')) and not list(OUT.rglob('error.txt'))

    primary=OUT/'initial'
    summary=read(primary/'summary.json')
    rows=read(primary/'primary-records.json')
    counts={'regression':Counter(),'fresh':Counter()}
    inputs=read(primary/'inputs.json')
    old_path=ROOT/'results/history-v1/2026-11-25/initial/inputs.jsonl'
    assert sha(old_path)==inputs['old_inputs_sha256']
    old_labels={r['name']:r['reference']['status'] for r in map(decode,(old_path.parent/'records.jsonl').read_text(encoding='utf-8').splitlines())}
    for row in rows:
        equal(row['reference'],row['candidate'])
        counts[row['group']][row['reference']['status']]+=1
        if row['group']=='regression':
            assert row['reference']['status']==old_labels[row['name']]
    assert counts==summary['labels']
    assert sum(counts['regression'].values())==1236 and sum(counts['fresh'].values())==256
    assert counts['fresh']=={'SAFE':117,'CONFLICT':73,'INVALID':66}
    assert [r['name'] for r in rows if r['group']=='fresh']==[c['name'] for c in inputs['fresh']]
    assert all(len(c['history'])>=2 for c in inputs['fresh'])
    cache=read(primary/'cache-records.json')
    hits,reasons=Counter(),Counter()
    for row in cache:
        equal(row['reference'],row['result'])
        hits[row['query']['variant']]+=int(row['result']['cache_hit'])
        reasons[row['result']['cache_reason']]+=1
        if row['result']['cache_hit']:
            assert row['result']['status']=='SAFE'
    assert len(cache)==summary['certificate_queries']==547
    assert hits==summary['hits_by_variant'] and reasons==summary['cache_reasons']
    assert sum(hits.values())==192 and len({r['seed'] for r in cache})==48
    assert summary['wrong_contract_checks']==48 and summary['mismatches']==0
    plans=read(primary/'coordination-records.json')
    assert len(plans)==5 and all(r['independent_minimum_verified'] for r in plans)
    assert Counter(r['plan']['status'] for r in plans)=={'PLANNED':2,'UNRESOLVED':3}
    assert all(r['plan']['edge_count']==1 for r in plans if r['plan']['status']=='PLANNED')
    assert read(primary/'schedule-not-causality.json')['scheduled']['status']=='CONFLICT'

    targeted=OUT/'targeted-invalidation'
    target_inputs=read(targeted/'inputs.json');target_rows=read(targeted/'records.json')
    assert len(target_rows)==len(target_inputs)==12
    for case,row in zip(target_inputs,target_rows):
        assert case['name']==row['name'] and row['result']['status']==case['expected']
        equal(row['reference'],row['result'])
        assert row['result']['cache_hit'] is False

    protocol=OUT/'protocol-initial'
    log=(protocol/'tests.txt').read_text(encoding='utf-8')
    assert 'Ran 9 tests' in log and log.rstrip().endswith('OK')
    traces=read(protocol/'traces.json')
    assert Counter(t['phase'] for t in traces)=={'COMMITTED':2,'ABORTED':3}
    for trace,case in zip(traces,inputs['coordination']):
        assert trace['name']==case['name']
        assert trace['retained']=={e['id']:e for e in case['incoming']}
        if trace['phase']=='ABORTED':
            assert not trace['journal']
        else:
            packet=dict(trace['prepare']);token=packet.pop('digest')
            assert hashlib.sha256(encode(packet).encode()).hexdigest()==token
            assert [m['event']['id'] for m in trace['journal']]==packet['order']
            assert all(m['event'] in case['incoming'] for m in trace['journal'])

    benchmark=OUT/'benchmark-isolated'
    samples=read(benchmark/'samples.json');bench=read(benchmark/'summary.json')
    assert len(samples)==bench['timed_samples']==216
    for group in bench['groups']:
        selected=[r for r in samples if all(r[k]==group[k] for k in ['size','workload','mode'])]
        assert len(selected)==group['samples']==9
        assert sorted(r['repeat'] for r in selected)==list(range(9))
        ms=[r['ns']/1e6 for r in selected]
        quartiles=statistics.quantiles(ms,n=4,method='inclusive')
        assert statistics.median(ms)==group['median_ms']
        assert (quartiles[0],quartiles[2])==(group['q1_ms'],group['q3_ms'])
        assert sum(r['hit'] is True for r in selected)==group['hits']
        assert statistics.median(r['nodes'] for r in selected)==group['median_nodes']

    host=OUT/'host-isolated'
    host_inputs=read(host/'inputs.json');host_summary=read(host/'summary.json')
    cases={c['name']:c for c in host_inputs['scenarios']}
    clients=host_inputs['members'];client_checks=steps=committed=aborted=invalid_ready=0
    versions=[]
    for binary in host_inputs['binaries']:
        directory=host/Path(binary).parent.name
        result=read(directory/'summary.json')
        assert sha(Path(binary))==result['binary_sha256']
        assert set(result['exit_codes'])==set(clients) and set(result['exit_codes'].values())=={0}
        assert result['status']=='pass' and len(result['cases'])==8
        versions.append(result['versions'])
        client_logs={name:read(directory/name/'result.json') for name in clients}
        transport=read(directory/'trace.json')
        reconnects=[t for t in transport if t['event']=='connect' and t['hello']['resume'] is not None]
        assert len(reconnects)==1 and reconnects[0]['hello']['client']=='bob'
        assert reconnects[0]['hello']['resume']['revision']==0
        # Verify barrier ordering from the saved wire transcript, not only its final state.
        prepared={};sealed=set();ready=set()
        for item in transport:
            message=item.get('message',{});kind=message.get('type')
            if item['event']=='send' and kind=='init' and item['client']=='alice':
                prepared={};sealed=set();ready=set()
            if item['event']=='receive' and kind=='seal':
                sealed.add(item['client'])
            if item['event']=='send' and kind=='prepare':
                assert sealed==set(clients)
                unsigned=dict(message);token=unsigned.pop('digest')
                assert hashlib.sha256(encode(unsigned).encode()).hexdigest()==token
                prepared=message
            if item['event']=='receive' and kind=='ready' and message['digest']==prepared.get('digest') and message['epoch']==prepared.get('epoch'):
                ready.add(item['client'])
            if item['event']=='send' and kind in {'commit','replay'}:
                assert ready==set(clients)
        for case_result in result['cases']:
            case=cases[case_result['name']]
            assert case_result['phase']==case['expected']
            journal=case_result['journal'];plan=case_result['plan']
            accepted={m['event']['id'] for m in journal}
            original={e['id']:e for e in case['incoming']}
            assert all(case_result['retained'][name]==event for name,event in original.items())
            if case_result['phase']=='COMMITTED':
                committed+=1
                assert [m['revision'] for m in journal]==list(range(1,len(journal)+1))
                assert [m['event']['id'] for m in journal]==plan['order']
                positions={name:i for i,name in enumerate(plan['order'])}
                assert all(positions[a]<positions[b] for a,b in plan['edges'])
                assert journal[-1]['state']==plan['state'] and plan['mode']==case['mode']
                assert all(m['event']==original[m['event']['id']] for m in journal)
                final=journal[-1]['state']
            else:
                aborted+=1
                assert not journal
                # Both abort fixtures have already-settled initial states.
                final=case['initial']
            assert case_result['duplicate_proposals_ignored']==1
            invalid_ready+=case_result['invalid_ready_rejected']
            expected_deferred={'late':case['late']} if case.get('late') else {}
            assert case_result['deferred']==expected_deferred
            for client in clients:
                saved=client_logs[client]
                assert saved['version']==result['versions'][client]
                check=case_result['clients'][client]
                matching=[e for e in saved['events'] if e.get('type')=='checked' and e['case']==case['name']]
                assert matching==[check]
                native_matches(check,final)
                assert check['revision']==len(journal) and check['applied']==list(range(1,len(journal)+1))
                retained={name for name,e in case_result['retained'].items() if e['client']==client and name not in accepted}
                assert set(check['retained_ids'])==retained
                native=[e for e in saved['events'] if e.get('kind')=='native_step' and e['case']==case['name']]
                assert len(native)==len(journal)
                for step,commit in zip(native,journal):
                    assert step['event']==commit['event'] and step['revision']==commit['revision']
                    native_matches(step,commit['state'])
                if case['fault']=='reorder':
                    assert check['duplicates']==1
                blend=directory/client/(case['name']+'.blend')
                assert blend.is_file() and blend.stat().st_size>1000
                steps+=len(native);client_checks+=1
    assert (committed,aborted,client_checks,steps,invalid_ready)==(12,4,48,78,2)
    assert len(list(host.rglob('*.blend')))==48
    assert host_summary['versions']==versions and host_summary['client_checks']==client_checks
    assert host_summary['native_committed_steps']==steps

    # Preserve earlier evidence; these checks do not rerun earlier experiments.
    for name,keys in [('history-v1/2026-11-25',['sources','results']),('reactive-v1/2026-11-25',['sources','result_hashes'])]:
        previous=read(ROOT/'results'/name/'delivery-verification.json')
        for key in keys:
            verify_files(previous[key])
    old=read(ROOT/'results/semantic-v2/2026-11-24/delivery-verification.json')
    verify_files({'experiments/semantic-v2/'+name:value for name,value in old['core_sources'].items()})
    plugin=read(ROOT/'dist/CoDesign-0.1.0.manifest.json')
    assert sha(ROOT/'dist'/plugin['archive'])==plugin['sha256']
    verify_files({'plugin/co_design/'+name:value for name,value in plugin['files'].items()})

    documents=list(HERE.glob('*.md'))+[ROOT/'study/research-progress-2026-11-25-reuse-coordination.md']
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
    artifacts=[p for run in runs for p in (OUT/run).rglob('*') if p.is_file() and 'source-snapshot' not in p.parts and 'profile' not in p.parts and p.suffix in {'.json','.txt','.log','.blend'}]
    result=dict(status='pass',checked_at=datetime.now().astimezone().isoformat(timespec='seconds'),state_revision=revision,
                frozen_runs=len(runs),source_snapshots_checked=snapshots,regression_cases=1236,fresh_cases=256,
                fresh_valid_compatibility_groups=190,certificate_queries=547,certificate_hits=192,targeted_invalidations=12,
                protocol_test_methods=9,coordination_fixtures=5,benchmark_samples=216,host_client_checks=client_checks,
                native_committed_steps=steps,blend_files=48,host_committed=committed,host_expected_aborts=aborted,
                local_links_checked=links,previous_hc1_rr1_sr2_plugin_preserved=True,
                scope='Saved bounded experiment and native trace integrity; no general correctness, novelty or production readiness claim',
                sources={p.relative_to(ROOT).as_posix():sha(p) for p in documents+list(HERE.glob('*.py'))},
                results={p.relative_to(ROOT).as_posix():sha(p) for p in artifacts})
    (OUT/'delivery-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in {'sources','results'}},ensure_ascii=False))


if __name__=='__main__':
    main()
