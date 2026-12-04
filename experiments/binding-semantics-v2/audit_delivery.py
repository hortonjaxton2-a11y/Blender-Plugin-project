"""Recompute delivery accounting and hashes without rewriting prior experiment evidence."""
from collections import Counter
from datetime import datetime,timezone,timedelta
import json
import math
from pathlib import Path
import re
from statistics import median
import subprocess
from runtime import ROOT,HERE,OUT,read,save,sha,decode,equal
from bs_cases import actual_traces


def json_read(path):return json.loads(path.read_text(encoding='utf-8-sig'))


def main():
    snapshots=0;hashes={};sources={};links=0
    def remember(path):
        relative=path.relative_to(ROOT).as_posix();hashes[relative]=sha(path)
        return hashes[relative]
    for name in ['validated-initial','guards-initial','validated-fixed','measured','native-prepared','native','reopened']:
        folder=OUT/name;lock=read(folder/'plan.lock.json')
        assert sha(folder/'inputs.json')==lock['inputs_sha256']
        for path,expected in lock['sources'].items():
            assert sha(folder/'source-snapshot'/path)==expected,(name,path)
            snapshots+=1
        for p in folder.rglob('*'):
            if p.is_file() and 'source-snapshot' not in p.parts and (p.suffix in {'.json','.jsonl','.blend','.log'}):remember(p)
    assert (OUT/'guards-initial/failure.json').is_file()
    assert read(OUT/'validated-initial/interrupted.json')['not_a_completed_validation']
    for name in ['validated-fixed','measured','native-prepared','native','reopened']:
        assert read(OUT/name/'summary.json')['status']=='pass'
    for path,expected in read(OUT/'validated-fixed/inputs.json')['source_files'].items():assert sha(ROOT/path)==expected,path

    data=read(OUT/'validated-fixed/inputs.json');rows=[decode(l) for l in (OUT/'validated-fixed/records.jsonl').read_text(encoding='utf-8').splitlines()]
    counts=Counter();changes=[]
    for row in rows:
        counts[row['kind']]+=1
        assert set(row['results'])=={'full','components_fresh','exact_memo','cf1','prefix'}
        for result in row['results'].values():assert equal(row['reference'],result),(row['kind'],row['name'])
    assert dict(counts)==dict(manual=17,generated=480,inherited=803,inherited_warm=252,witness=3,actual=300)
    assert len(rows)==1855 and sum(len(r['results']) for r in rows)==9275
    summary=read(OUT/'validated-fixed/summary.json');assert summary['queries']==len(rows) and summary['comparisons']==9275
    assert len(read(OUT/'validated-fixed/guards.json'))==summary['guards']==16
    manual={c['name']:c for c in data['manual']}
    for row in rows:
        if row['kind']=='manual':assert row['reference']['status']==manual[row['name']]['expected']
    originals={c['name']:c['old_reference'] for c in data['inherited']}
    for row in rows:
        if row['kind']=='inherited' and not equal(row['reference'],originals[row['name']]):changes.append(row['name'])
    assert changes==['regression:regression:extension:unobserved_binding']
    extracted,_=actual_traces();assert extracted==data['traces']
    refs={r['name']:r['reference'] for r in rows if r['kind']=='actual'}
    for t in extracted:
        for i,c in enumerate(t['calls']):assert equal(c['old_reference'],refs[t['name']+':'+str(i)])

    samples=[decode(l) for l in (OUT/'measured/samples.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(samples)==1275 and sum(len(r['calls']) for r in samples)==5325
    pairs={(r['trace'],r['repeat'],r['mode']):r for r in samples};assert len(pairs)==len(samples)
    analysis=read(OUT/'measured/analysis.json');traces={t['name']:t for t in extracted if t['canonical']}
    for row in samples:
        assert row['ns']==sum(c['ns'] for c in row['calls']) and all(c['ns']>0 for c in row['calls'])
        assert len(row['calls'])==len(traces[row['trace']]['calls'])
        for i,c in enumerate(row['calls']):assert c['status']==refs[row['trace']+':'+str(i)]['status']
    for row in analysis['per_trace']:
        for mode,ratio in row['ratios'].items():
            expected=median(pairs[row['trace'],i,mode]['ns']/pairs[row['trace'],i,'components_fresh']['ns'] for i in range(5))
            assert math.isclose(expected,ratio,rel_tol=1e-12)
    for group,values in analysis['groups'].items():
        selected=[r for r in analysis['per_trace'] if r['group']==group]
        for mode,v in values.items():
            assert v['traces']==len(selected) and v['slower']==sum(r['ratios'][mode]>1 for r in selected)
            assert math.isclose(v['median_ratio'],median(r['ratios'][mode] for r in selected),rel_tol=1e-12)
    opportunities=read(OUT/'opportunities.json');assert len(opportunities['records'])==300
    assert opportunities['groups']['protocol_main']['exact_repeat']==0
    assert opportunities['groups']['protocol_main']['cf_event_components']==6
    assert opportunities['groups']['protocol_main']['cf_static_components']==58

    sessions=[];native_calls=shadow_calls=hits=0
    for p in (OUT/'native').glob('*/summary.json'):
        result=read(p);assert result['status']=='pass' and set(result['exit_codes'].values())=={0};sessions.extend(result['sessions'])
        cleanup=read(p.parent/'cleanup.json');assert not cleanup['forced_terminations']
        for s in result['sessions']:
            for c in s['calls']:
                assert c['authority']=='components_fresh' and equal(c['reference'],c['result']);native_calls+=1
                if c['shadow'] is not None:
                    assert equal(c['reference'],c['shadow']);shadow_calls+=1;hits+=c['reuse']=='prefix'
            last=s['rounds'][-1]['room']['state'];expected=(2,2,4,8) if s['name']=='binding_follow' else (1,2,3,6)
            assert tuple(last[k]['x'] for k in ['a','b','t','u'])==expected
    assert len(sessions)==8 and native_calls==40 and shadow_calls==20 and hits==4
    assert sum(len(s['rounds']) for s in sessions)==16
    assert sum(len(r['checks']) for s in sessions for r in s['rounds'])==48
    assert sum(len(v) for s in sessions for r in s['rounds'] for v in r['native_steps'].values())==72
    reopened=[]
    for p in (OUT/'reopened').glob('*/summary.json'):
        r=read(p);assert r['status']=='pass' and read(p.parent/'execution.json')['exit_code']==0;reopened+=r['records']
    assert len(reopened)==48
    for row in reopened:assert sha(ROOT/row['path'])==row['sha256']
    network=json_read(OUT/'native/resource-check.json');assert network['query_succeeded'] and network['no_listeners']

    manifest=json_read(ROOT/'dist/CoDesign-0.1.0.manifest.json')
    assert sha(ROOT/'dist/CoDesign-0.1.0.zip')==manifest['sha256']
    for name,expected in manifest['files'].items():assert sha(ROOT/'plugin/co_design'/name)==expected
    prior={
        'results/incremental-baselines-v1/2026-11-27/delivery-verification.json':'b4a2f6580da19d975beb8baeaad10433309b6ba38b7b3178ab80be3abbc59dbe',
        'results/component-reuse-v1/2026-11-27/delivery-verification.json':'25b90b54f1cf4a575253ddec76aa011c0253990cf5d2bb241a42a134577d514f',
        'results/host-prefix-v1/2026-11-26/delivery-verification.json':'22d7949c06ac8a7b82c5002d2239dfd42a034f1d98c69ad83d5bff72f7e53de4'}
    for path,expected in prior.items():assert sha(ROOT/path)==expected
    # Earlier experiment dependencies remain byte-identical, even though adapters load them in isolated modules.
    for path,expected in read(OUT/'validated-fixed/plan.lock.json')['sources'].items():
        if not path.startswith('experiments/binding-semantics-v2/') and path.endswith('.py'):assert sha(ROOT/path)==expected

    literature=json_read(ROOT/'study/literature-review-2026-11-30/sources.json')
    for record in literature['local_evidence']:
        assert sha(ROOT/record['path'])==record['sha256'];remember(ROOT/record['path'])
    repo=ROOT/'references/research-baselines/LoRe'
    head=subprocess.run(['git','-C',str(repo),'rev-parse','HEAD'],capture_output=True,text=True,check=True).stdout.strip()
    assert head==literature['repository']['commit']
    assert not subprocess.run(['git','-C',str(repo),'status','--porcelain'],capture_output=True,text=True,check=True).stdout.strip()
    documents=list(HERE.glob('*.md'))+[ROOT/'study/research-progress-2026-11-30.md',ROOT/'study/literature-review-2026-11-30/README.md']
    for p in documents:
        for target in re.findall(r'\]\(([^)]+)\)',p.read_text(encoding='utf-8-sig')):
            if re.match(r'^[a-zA-Z]+://',target) or target.startswith('#'):continue
            target=target.split('#',1)[0].strip('<>');resolved=(p.parent/target).resolve()
            if resolved!=(OUT/'delivery-verification.json').resolve():assert resolved.exists(),(p,target)
            links+=1
        remember(p)
    for p in HERE.glob('*.py'):sources[p.relative_to(ROOT).as_posix()]=sha(p)
    for p in [OUT/'opportunities.json',OUT/'original-hc1-counterexample.json',OUT/'summary.json',ROOT/'study/literature-review-2026-11-30/sources.json',ROOT/'study/literature-review-2026-11-30/retrieval.json']:remember(p)
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8-sig');revision=int(re.search(r'revision：(\d+)',state).group(1))
    result=dict(status='pass',checked_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),state_revision=revision,
                source_snapshots_checked=snapshots,links_checked=links,comparisons=9275,guards=16,actual_source_queries=300,
                timed_flows=1275,timed_queries=5325,native_calls=40,native_shadow_calls=20,blend_files=48,
                plugin_preserved=True,prior_receipts=prior,current_sources=sources,results=hashes,
                scope='Artifact integrity, accounting, paired statistics, source traceability and saved host readback; not general correctness or novelty proof')
    save(OUT/'delivery-verification.json',result)
    assert read(OUT/'delivery-verification.json')['status']=='pass'
    print(encode_short(result),flush=True)


def encode_short(result):return json.dumps({k:v for k,v in result.items() if k not in ['current_sources','results','prior_receipts']},ensure_ascii=False)


if __name__=='__main__':main()
