"""Verify JE1 delivery from frozen records without rerunning benchmark or hosts."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
import re
from statistics import median
import sys

from joint import ROOT
from os4_support import read, save, decode, sha, key

OUT=ROOT/'results/joint-entry-v1/2026-12-01'
HERE=Path(__file__).resolve().parent


def run():
    checked=set(); snapshots=0
    for stage in ['validated-final','observed','measured','native']:
        folder=OUT/stage; lock=read(folder/'plan.lock.json')
        assert sha(folder/'inputs.json')==lock['inputs_sha256']
        for p,h in lock['sources'].items():
            assert sha(ROOT/p)==h,(stage,p,'current')
            assert sha(folder/'source-snapshot'/p)==h,(stage,p,'snapshot')
            checked.add(p);snapshots+=1
        for p,h in lock['preserved'].items():assert sha(ROOT/p)==h,p
        assert sha(ROOT/lock['dependency']['path'])==lock['dependency']['sha256']
        assert read(folder/'summary.json')['status']=='pass'
    prior=ROOT/'results/fallback-gap-v1/2026-12-01'
    fg=read(prior/'plan.lock.json');mutable=[]
    for p,h in fg['sources'].items():
        assert sha(prior/'snapshot'/p)==h,p
        if p=='.research/STATE.md' and sha(ROOT/p)!=h:mutable.append(p)
        else:assert sha(ROOT/p)==h,p
    for p,h in read(prior/'verification.json')['artifacts'].items():assert sha(prior/p)==h,p
    base=ROOT/'references/algorithm-baselines/servois2-atva2023-v1';bl=read(base/'source.lock.json')
    assert sha(base/bl['archive_file'])==bl['sha256']
    for p,h in bl['files'].items():assert sha(base/'source'/p)==h,p

    folder=OUT/'validated-final';inputs=read(folder/'inputs.json')
    rows=[decode(s) for s in (folder/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    summary=read(folder/'summary.json');assert len(rows)==len(inputs['unique'])==summary['unique']==1212
    assert len(inputs['entries'])==1213 and len({key(r['query']) for r in rows})==1212
    for source,i in zip(inputs['entries'],inputs['mapping']):
        assert key(source['query'])==key(rows[i]['query'])
        if 'expected' in source:
            assert rows[i]['reference']['status']==source['expected']
            cert=rows[i]['results']['c7']['certificate']
            assert ((cert or {}).get('kind')=='joint_atomic_entry_exclusion')==source['expected_c7']
    assert summary['statuses']==dict(Counter(r['reference']['status'] for r in rows))
    for m in ['c6','c7']:
        assert summary['certificates'][m]==dict(Counter((r['results'][m]['certificate'] or {}).get('kind','none') for r in rows))
        assert summary['checks'][m]==sum(r['results'][m]['counts']['checks'] for r in rows)
        for r in rows:
            a=r['results'][m];b=r['reference']
            assert (a['status'],a['min_edges'],a['base_label'])==(b['status'],b['min_edges'],b['base_label'])
    assert summary['joint_entry_checks']==sum(r['coverage']['entries'] for r in rows)==441
    assert summary['joint_domain_inputs']==sum(bool(r['coverage']['orders']) for r in rows)==78
    smt=[decode(s) for s in (folder/'smt.jsonl').read_text(encoding='utf-8').splitlines()]
    uses=read(folder/'smt-uses.json')
    assert len(smt)==summary['smt_unique']==1005 and len(uses)==summary['smt_uses']==1005
    assert len({key(r['query']) for r in smt})==1005
    assert all(0<=u['smt']<len(smt) for u in uses)
    smt_checks=dict(Counter(c['result'] for r in smt for c in r['result']['checks']))
    assert smt_checks==dict(sat=1903,unsat=1112)
    old=read(prior/'classification.json');lookup={key(r['query']):r for r in rows}
    explained=[r['index'] for r in old if (lookup[key(r['query'])]['results']['c7']['certificate'] or {}).get('kind')=='joint_atomic_entry_exclusion']
    assert len(explained)==19 and {r['category'] for r in old if r['index'] in explained}=={'cross_source_atomic_correlation'}
    remaining=[r for r in old if r['index'] not in explained]
    assert len(remaining)==23

    obs=read(OUT/'observed/summary.json');obs_rows=read(OUT/'observed/records.json');obs_in=read(OUT/'observed/inputs.json')
    assert obs['unique']==len(obs_rows)==123 and obs['calls']==len(obs_in['uses'])==340
    assert obs['joint_domain_calls']==sum(bool(obs_rows[u['index']]['domains']) for u in obs_in['uses'])==0
    paired=read(OUT/'measured/paired.json');timing=read(OUT/'measured/summary.json')
    samples=[decode(s) for s in (OUT/'measured/samples.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(samples)==timing['samples']==7272 and len(paired)==timing['inputs']==1212
    assert len({(s['index'],s['mode'],s['repeat']) for s in samples})==7272
    by={}
    for s in samples:by.setdefault((s['index'],s['mode']),[]).append(s['elapsed_ns'])
    for p in paired:
        for m in ['c6','c7']:assert len(by[p['index'],m])==3 and median(by[p['index'],m])==p['median_ns'][m]
        assert p['ratio']==p['median_ns']['c7']/p['median_ns']['c6']
    for name,g in timing['groups'].items():
        scope,status=name.split('/')
        selected=[p for p in paired if (scope=='all' or scope=='new' and p['kind']!='inherited' or scope=='inherited' and p['kind']=='inherited' or scope=='joint_excluded' and p['joint']) and (status=='all' or p['status']==status)]
        assert g['inputs']==len(selected) and g['paired_ratio']==median(p['ratio'] for p in selected)
        assert g['slower']==sum(p['ratio']>1 for p in selected)
        for m in ['c6','c7']:assert g['median_ms'][m]==median(p['median_ns'][m] for p in selected)/1e6

    native=read(OUT/'native/summary.json');native_in=read(OUT/'native/inputs.json');host_rows=[];calls=[];files=0
    for b in native_in['binaries']:
        assert sha(Path(b['path']))==b['sha256']
        folder=OUT/'native'/Path(b['path']).parent.name
        result=read(folder/'summary.json');assert set(result['exit_codes'].values())=={0}
        assert read(folder/'reopen-execution.json')['exit_code']==0
        reopen=read(folder/'reopen.json');assert reopen['status']=='pass';files+=reopen['files']
        host_rows.extend(result['cases']);calls.extend(read(folder/'planner-calls.json'))
        for client in ['alice','bob','charlie']:assert read(folder/client/'result.json')['client']==client
    hashes=read(OUT/'native/blend-hashes.json')
    assert files==native['reopened_files']==len(hashes)==36
    assert all(sha(ROOT/p)==h for p,h in hashes.items())
    assert len(host_rows)==native['scenario_version_pairs']==12 and len(calls)==native['planner_calls']==12
    assert sum(len(r['journal'])*3 for r in host_rows)==native['native_steps']==54
    assert sum((c['candidate']['certificate'] or {}).get('kind')=='joint_atomic_entry_exclusion' for c in calls)==native['joint_exclusions']==4
    assert native['committed']==sum(r['phase']=='COMMITTED' for r in host_rows)==6
    assert native['aborted']==sum(r['phase']=='ABORTED' for r in host_rows)==6
    for c in calls:assert all(c['baseline'][k]==c['candidate'][k] for k in ['status','min_edges','extra_edges'])

    docs=[ROOT/'study/research-progress-2026-12-01-joint-entry.md',HERE/'README.md',HERE/'PROOF_NOTES.md',HERE/'RUN_NOTES.md',ROOT/'.research/STATE.md',ROOT/'study/research-progress-2026-11-24.md']
    artifacts={p.relative_to(ROOT).as_posix():sha(p) for stage in ['validated-final','observed','measured','native']
               for p in (OUT/stage).rglob('*') if p.is_file() and 'source-snapshot' not in p.parts and 'profile' not in '/'.join(p.parts)}
    artifacts.update({p.relative_to(ROOT).as_posix():sha(p) for p in docs})
    artifacts['experiments/joint-entry-v1/audit.py']=sha(Path(__file__))
    links=[]
    for doc in docs[:4]:
        for raw in re.findall(r'\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            if '://' in raw or raw.startswith('#'):continue
            p=(doc.parent/raw.split('#')[0]).resolve()
            if p==OUT/'delivery-verification.json':continue
            assert p.exists(),(doc,raw);links.append(str(p.relative_to(ROOT)))
    result=dict(status='pass',created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
        state_revision=re.search(r'- revision：(\d+)',docs[4].read_text(encoding='utf-8')).group(1),
        checked_source_paths=len(checked),source_snapshots=snapshots,fg1_sources=len(fg['sources']),mutable_fg1_refs=mutable,
        author_archive_files=len(bl['files']),mode_comparisons=2424,unique_inputs=1212,old_remaining=23,old_explained=19,
        old_remaining_categories=dict(Counter(r['category'] for r in remaining)),smt_checks=smt_checks,timing_samples=7272,
        observed_calls=340,observed_joint_calls=0,host=native,artifacts=artifacts,links=links,
        excluded_attempts=['validated: wrong imported corpus','validated-fixed: incorrect manual trigger annotation'],
        limits='Bounded HC2 mechanism evidence; Servois2 author execution and final novelty review remain open.')
    save(OUT/'delivery-verification.json',result)
    assert read(OUT/'delivery-verification.json')==result
    print({k:v for k,v in result.items() if k not in ['artifacts','links','host']})


if __name__=='__main__':run()
