"""Audit native steps, persistent pending data, classifier evidence and prior files."""
from collections import Counter
from datetime import datetime,timezone,timedelta
import json
from pathlib import Path
import re

from evidence import ROOT,HERE,OUT,encode,read,save,sha


def main():
    snapshots=0
    reopened=OUT/'reopened-host';reopen_lock=read(reopened/'plan.lock.json')
    assert read(reopened/'summary.json')['status']=='pass' and read(reopened/'summary.json')['files']==168
    for name,value in reopen_lock['sources'].items():
        assert sha(ROOT/name)==sha(reopened/'source-snapshot'/name)==value
        snapshots+=1
    reopened_files={}
    for summary_path in reopened.glob('*/summary.json'):
        check=read(summary_path)
        assert check['status']=='pass' and check['files']==84
        assert read(summary_path.parent/'execution.json')['exit_code']==0
        for row in check['records']:
            assert row['path'] not in reopened_files
            reopened_files[row['path']]=row
    assert len(reopened_files)==168
    for name in ['prepared','native','extension-witness']:
        directory=OUT/name;lock=read(directory/'plan.lock.json')
        assert read(directory/'summary.json')['status']=='pass' and not (directory/'failure.json').exists()
        assert sha(directory/'inputs.json')==lock['inputs_sha256']
        for source,value in lock['sources'].items():
            assert sha(directory/'source-snapshot'/source)==sha(ROOT/source)==value,(name,source)
            snapshots+=1
    fixtures={f['case']['name']:f for f in read(OUT/'prepared/fixtures.json')}
    config=read(OUT/'native/inputs.json')
    assert config['fixtures_sha256']==sha(OUT/'prepared/fixtures.json')
    counts=Counter();blends={};ports=[];versions={}
    for binary in config['binaries']:
        executable=Path(binary['path']);assert sha(executable)==binary['sha256']
        directory=OUT/'native'/executable.parent.name;result=read(directory/'summary.json');clean=read(directory/'cleanup.json')
        assert result['status']=='pass' and result['binary_sha256']==binary['sha256']
        assert set(result['exit_codes'].values())==set(clean['exit_codes'].values())=={0}
        assert not clean['forced_terminations'];ports.append(clean['port'])
        versions[directory.name]=result['versions']
        peers={client:read(directory/client/'result.json') for client in ['alice','bob','charlie']}
        for client,peer in peers.items():
            assert peer['status']=='pass' and peer['client']==client
            assert binary['version_output'].startswith('Blender '+peer['version'])
            assert peer['version']==result['versions'][client]
            assert not (directory/client/'failure.json').exists()
            command=result['commands'][client]
            assert '--background' in command['argv'] and '--factory-startup' in command['argv']
            for path in command['profiles'].values():
                assert Path(path).resolve().is_relative_to((directory/client).resolve())
            counts['processes']+=1
        assert len(result['sessions'])==14
        for session in result['sessions']:
            name,mode=session['name'],session['mode'];fixture=fixtures[name];case=fixture['case'];label=mode+'-'+name
            counts['scenario_mode_version_pairs']+=1
            assert len(session['rounds'])==2
            original=fixture['models'][mode]
            assert len(session['calls'])==len(original['calls'])
            for call,old in zip(session['calls'],original['calls']):
                counts['classifier_calls']+=1
                assert encode(call['query'])==encode(old['query']) and call['site']==old['site']
                assert call['result']['status']==call['reference']['status']==old['reference']['status']
                if call['result']['status']=='SAFE':assert call['result']['state']==call['reference']['state']==old['reference']['state']
                if call['reuse']=='prefix':
                    assert mode=='prefix' and call['site']=='initialize' and len(call['query']['history'])==4
                    assert not call['query']['proposals'] and call['nodes']==0
                    counts['prefix_hits']+=1
            assert sum(c['reuse']=='prefix' for c in session['calls'])==(case['expected_prefix'] if mode=='prefix' else 0)
            for client,started in session['started'].items():
                assert started['history']==case['history'] and len(started['steps'])==2
                identities=started['steps'][0]['object_ids']
                for actual,expected in zip(started['steps'],fixture['bootstrap']):
                    assert actual['event']==expected['event'] and actual['revision']==expected['revision']
                    assert actual['actual']=={k:float(row['x']) for k,row in expected['state'].items()}
                    assert actual['object_ids']==identities;counts['bootstrap_native_steps']+=1
                events=[e for e in peers[client]['events'] if e['session']==label]
                for row in events:
                    if 'object_ids' in row:assert row['object_ids']==identities
                boundaries=[e for e in events if e['kind']=='round_boundary'];assert len(boundaries)==2
                assert boundaries[0]['carried']=={}
                first_pending=session['rounds'][0]['checks'][client]['record']['pending']
                assert boundaries[1]['carried']==first_pending
                captures=[e for e in events if e['kind']=='capture']
                expected_events={e['id']:e for e in case['first']+case['second'] if e['client']==client}
                assert len(captures)==len(expected_events)
                assert {e['event']['id']:e['event'] for e in captures}==expected_events
                counts['native_captures']+=len(captures)
                native=[e for e in events if e['kind']=='native_step']
                server_native=[n for r in session['rounds'] for n in r['native_steps'][client]]
                assert native==server_native
                checked=[e for e in events if e['kind']=='round_checked']
                assert checked==[r['checks'][client]['record'] for r in session['rounds']]
                if name=='frozen_late' and client=='charlie':
                    assert len(captures)==1 and captures[0]['revision']==2 and captures[0]['before']['t']==0
                    assert checked[0]['actual']['t']==3 and checked[1]['actual']['t']==0
                    retained=first_pending['next'];assert retained==case['follow'] and retained['base']==2 and retained['writes']['t']['x']==0
                    reconnect=[e for e in events if e['kind']=='reconnected']
                    assert len(reconnect)==1 and reconnect[0]['pending']==first_pending and reconnect[0]['revision']==4
                    counts['frozen_late_continuity_checks']+=1
                for row in checked:
                    path=directory/client/row['blend']
                    relative=path.relative_to(ROOT).as_posix();opened=reopened_files[relative]
                    assert sha(path)==opened['sha256']==reopen_lock['blend_inputs'][relative]
                    for field in ['actual','driver_sources','driver_expressions']:assert opened[field]==row[field]
                    blends[relative]=sha(path)
            for index,round_result in enumerate(session['rounds'],1):
                counts['rounds']+=1;room=round_result['room']
                expected=original['rooms'][index-1]
                for key in ['history','state','packet','journal','requests','deferred','ready','phase']:
                    assert encode(room[key])==encode(expected[key])
                counts['committed_rounds']+=room['phase']=='COMMITTED'
                counts['aborted_rounds']+=room['phase']=='ABORTED'
                counts['invalid_ready_rejected']+=round_result['invalid_ready']
                counts['duplicate_proposals_ignored']+=round_result['duplicate_proposals']
                if round_result['reconnection'] is not None:
                    counts['reconnects']+=1
                    recon=round_result['reconnection'];assert recon['result']['status']=='REPLAY'
                    if name=='local_chain_reconnect':
                        assert recon['hello']['resume']['revision']==3
                        assert [m['revision'] for m in recon['result']['commits']]==[4]
                    else:
                        assert name=='frozen_late' and not recon['result']['commits']
                for client,checked in round_result['checks'].items():
                    counts['client_round_checks']+=1;check=checked['record']
                    counts['duplicate_commits_ignored']+=check['duplicates']
                    assert check['actual']=={k:float(row['x']) for k,row in room['state'].items()}
                    commits=round_result['native_steps'][client]
                    assert len(commits)==len(room['journal'])
                    for observed,published in zip(commits,room['journal']):
                        assert observed['event']==published['event'] and observed['revision']==published['revision']
                        assert observed['actual']=={k:float(row['x']) for k,row in published['state'].items()}
                        counts['committed_native_steps']+=1
    # connect_ex returned WSAEWOULDBLOCK, not definitive proof of absent listeners.
    # Supplement the owned-process exits with the recorded Windows listening-table query.
    resources=json.loads((OUT/'native/resource-check.json').read_text(encoding='utf-8-sig'))
    assert resources['query_succeeded'] and resources['no_listeners'] and resources['listeners']==[]
    assert sorted(resources['ports'])==sorted(ports)
    summary=read(OUT/'native/summary.json')
    for name in ['scenario_mode_version_pairs','rounds','client_round_checks','bootstrap_native_steps','committed_native_steps','classifier_calls','prefix_hits','reconnects','processes']:
        assert counts[name]==summary[name],name
    assert len(blends)==168 and counts['native_captures']==80 and counts['frozen_late_continuity_checks']==4
    assert counts['committed_rounds']==52 and counts['aborted_rounds']==4

    probe=OUT/'extension-witness';records=read(probe/'records.json');inputs=read(probe/'inputs.json')
    assert inputs['fixtures_sha256']==sha(OUT/'prepared/fixtures.json')
    assert inputs['protocol']==(HERE/'EXTENSION_PROBE.md').read_text(encoding='utf-8')
    assert len(records)==3 and records[0]['old_reference']['state']==records[1]['old_reference']['state']
    assert inputs['cases'][0]['initial']==inputs['cases'][1]['initial'] and inputs['cases'][0]['incoming']==inputs['cases'][1]['incoming']
    for row in records:
        assert row['old_reference']['status']==row['old_full']['status']==row['cold']['status']=='SAFE'
        assert row['old_reference']['state']==row['old_full']['state']==row['cold']['state']
        assert row['new_reference']['status']==row['new_full']['status']==row['extended_cache']['status']
        assert not row['extended_cache']['cache_hit']
        if row['new_reference']['status']=='SAFE':assert row['new_reference']['state']==row['new_full']['state']==row['extended_cache']['state']
    assert [records[i]['new_reference']['status'] for i in [0,1]]==['CONFLICT','SAFE']
    assert (records[2]['old_reference']['state']['t']['x'],records[2]['new_reference']['state']['t']['x'])==(3,5)

    previous_path=ROOT/'results/protocol-reuse-v1/2026-11-26/delivery-verification.json';previous=read(previous_path)
    for section in ['current_sources','results']:
        for name,value in previous[section].items():assert sha(ROOT/name)==value,('previous delivery changed',name)
    plugin=read(ROOT/'dist/CoDesign-0.1.0.manifest.json')
    assert sha(ROOT/'dist'/plugin['archive'])==plugin['sha256']
    for name,value in plugin['files'].items():assert sha(ROOT/'plugin/co_design'/name)==value
    docs=list(HERE.glob('*.md'))+[ROOT/'study/research-progress-2026-11-26-native-prefix.md'];links=0
    for doc in docs:
        for target in re.findall(r'\[[^\]]+\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            if '://' in target or target.startswith('#'):continue
            path=(doc.parent/target.split('#')[0]).resolve()
            assert path.exists() or path==OUT/'delivery-verification.json',(doc,target)
            links+=1
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8')
    result=dict(status='pass',checked_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
                state_revision=int(re.search(r'^- revision：(\d+)$',state,re.M).group(1)),counts=dict(counts),
                sources_checked=snapshots,local_links_checked=links,blend_files=len(blends),reopened_blend_files=len(reopened_files),versions=versions,
                resource_query=resources,extension_witnesses=3,previous_delivery_sha256=sha(previous_path),plugin_preserved=True,
                scope='Bounded native cross-round correctness and separate HC1-S1 extension witnesses; no speed/novelty claim',
                current_sources={p.relative_to(ROOT).as_posix():sha(p) for p in list(HERE.glob('*.py'))+docs},
                results={p.relative_to(ROOT).as_posix():sha(p) for run in ['prepared','native','extension-witness','reopened','reopened-host','audit-before-compressed-check'] for p in (OUT/run).rglob('*.json') if 'source-snapshot' not in p.parts},
                blends=blends)
    save(OUT/'delivery-verification.json',result)
    print(encode({k:v for k,v in result.items() if k not in {'current_sources','results','blends'}}))


if __name__=='__main__':main()
