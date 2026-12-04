"""Read-only reconstruction of OC1 delivery; --seal writes its receipt once."""
from collections import Counter
from datetime import datetime,timezone,timedelta
from pathlib import Path
import re
from statistics import median
import sys

from oc_support import ROOT,OUT,HERE,read,save,decode,sha,key
from oc_rules import MODES


def run(seal=False):
    checked=set();snapshots=0
    for stage in ['validated','observed','measured','native','diagnosed']:
        folder=OUT/stage;lock=read(folder/'plan.lock.json')
        assert read(folder/'summary.json')['status']=='pass'
        assert sha(folder/'inputs.json')==lock['inputs_sha256']
        for p,h in lock['sources'].items():
            assert sha(ROOT/p)==h,(stage,p,'current')
            assert sha(folder/'source-snapshot'/p)==h,(stage,p,'snapshot')
            checked.add(p);snapshots+=1
        for p,h in lock['preserved'].items():assert sha(ROOT/p)==h,p
        for p,h in lock['dependency']['files'].items():assert sha(ROOT/lock['dependency_path']/p)==h,p
        wheel=ROOT/'tools/research-smt/wheels/z3_solver-4.15.4.0-py3-none-win_amd64.whl'
        assert sha(wheel)==lock['dependency']['wheel_sha256']

    # Diagnosis imports the existing FG1 helper, already frozen in its own stage.
    # It was not copied into OC1's stage snapshots; verify that original explicitly.
    helper='experiments/fallback-gap-v1/analyze.py';fg=ROOT/'results/fallback-gap-v1/2026-12-01'
    helper_hash=read(fg/'plan.lock.json')['sources'][helper]
    assert sha(ROOT/helper)==sha(fg/'snapshot'/helper)==helper_hash

    source=OUT/'validated';inputs=read(source/'inputs.json');summary=read(source/'summary.json')
    rows=[decode(s) for s in (source/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(rows)==len(inputs['unique'])==summary['unique']==1389
    assert len(inputs['entries'])==summary['source_entries']==1390
    assert len({key(r['query']) for r in rows})==len(rows)
    inherited={key(r['query']) for r in inputs['entries'] if r['kind']=='inherited'}
    assert len(inherited)==1212 and sum(key(r['query']) not in inherited for r in rows)==summary['new_distinct']==177
    assert summary['source_kinds']==dict(Counter(r['kind'] for r in inputs['entries']))
    assert summary['unique_kinds']==dict(Counter(r['kind'] for r in rows))
    for entry,i in zip(inputs['entries'],inputs['mapping']):
        assert key(entry['query'])==key(rows[i]['query'])
        if 'expected' in entry:
            assert entry['expected']==rows[i]['reference']['status']
            if entry['expected_rule']:assert rows[i]['results']['combined']['certificate']['kind']==entry['expected_rule']
    assert summary['statuses']==dict(Counter(r['reference']['status'] for r in rows))
    assert summary['independent_edge_attempts']==sum(len(r['reference']['attempts']) for r in rows)==30893
    for m in MODES:
        assert summary['checks'][m]==sum(r['results'][m]['counts']['checks'] for r in rows)
        assert summary['certificates'][m]==dict(Counter((r['results'][m]['certificate'] or {}).get('kind','none') for r in rows))
        for r in rows:
            a,b=r['results'][m],r['reference']
            assert (a['status'],a['min_edges'],a['base_label'])==(b['status'],b['min_edges'],b['base_label'])
    verified=[v for r in rows for v in r['certificates_verified'].values()]
    assert len(verified)==116
    assert sum(len(v['orders']) for v in verified)==summary['certificate_full_orders']==444
    assert all(o['result']['status']=='CONFLICT' for v in verified for o in v['orders'])
    smt=[decode(s) for s in (source/'smt.jsonl').read_text(encoding='utf-8').splitlines()];uses=read(source/'smt-uses.json')
    assert len(smt)==summary['smt_unique']==881 and len(uses)==summary['smt_uses']==885
    assert len({key(r['query']) for r in smt})==len(smt)
    assert all(0<=u['smt']<len(smt) and 0<=u['case']<len(rows) for u in uses)
    smt_checks=dict(Counter(c['result'] for r in smt for c in r['result']['checks']))
    assert smt_checks==dict(sat=1671,unsat=900)
    assert sum(bool(r['result']['checks']) for r in smt)==857

    observed=read(OUT/'observed/records.json');obs=read(OUT/'observed/summary.json');obs_inputs=read(OUT/'observed/inputs.json')
    assert len(observed)==obs['unique']==123 and len(obs_inputs['uses'])==obs['calls']==340
    for r in observed:
        for m in MODES:
            assert tuple(r['results'][m][k] for k in ('status','min_edges','base_label'))==tuple(r['reference'][k] for k in ('status','min_edges','base_label'))
    assert obs['mode_comparisons']==492
    assert not obs['groups']['all']['call_flags'].get('new_exclusion',0)
    diagnosis=read(OUT/'diagnosed/summary.json');remaining=read(OUT/'diagnosed/remaining.json');old42=read(OUT/'diagnosed/old42.json')
    assert diagnosis['old42_after']==dict(Counter(r['after'] for r in old42))
    assert diagnosis['remaining_categories']==dict(Counter(r['category'] for r in remaining))
    assert diagnosis['still_fallback_old42']==4 and diagnosis['newly_explained_old42']==19
    assert len(remaining)==diagnosis['entire_corpus_remaining']==25
    assert sum(len(r['orders']) for r in remaining)==diagnosis['diagnostic_full_orders']==116
    assert diagnosis['eligible_new_rule_inputs']==diagnosis['eligible_new_rule_calls']==0

    timing=read(OUT/'measured/summary.json');paired=read(OUT/'measured/paired.json')
    samples=[decode(s) for s in (OUT/'measured/samples.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(samples)==timing['samples']==16668 and len(paired)==timing['inputs']==len(rows)
    assert len({(s['index'],s['mode'],s['repeat']) for s in samples})==len(samples)
    by={}
    for s in samples:by.setdefault((s['index'],s['mode']),[]).append(s['elapsed_ns'])
    for p in paired:
        for m in MODES:assert len(by[p['index'],m])==3 and p['median_ns'][m]==median(by[p['index'],m])
        for m in MODES[1:]:assert p['ratios'][m]==p['median_ns'][m]/p['median_ns']['c7']
    kinds={'necessary_order_cycle','different_free_assignments_before_binding'}
    for name,g in timing['groups'].items():
        scope,status=name.split('/')
        chosen=[p for p in paired if (scope=='all' or scope=='new' and p['kind']!='inherited' or scope=='inherited' and p['kind']=='inherited' or scope=='new_excluded' and p['certificate'] in kinds or p['certificate']==scope) and (status=='all' or status==p['status'])]
        assert len(chosen)==g['inputs']
        for m in MODES[1:]:
            assert g['ratios'][m]['paired_median']==median(p['ratios'][m] for p in chosen)
            assert g['ratios'][m]['slower']==sum(p['ratios'][m]>1 for p in chosen)
        for m in MODES:assert g['median_ms'][m]==median(p['median_ns'][m] for p in chosen)/1e6

    native=read(OUT/'native/summary.json');cases=[];calls=[];reopened=[]
    for binary in read(OUT/'native/inputs.json')['binaries']:
        b=Path(binary['path']);assert sha(b)==binary['sha256']
        folder=OUT/'native'/b.parent.name;v=read(folder/'summary.json');rp=read(folder/'reopen.json')
        assert v['status']==rp['status']=='pass' and len(v['cases'])==7
        assert all(code==0 for code in v['exit_codes'].values()) and read(folder/'reopen-execution.json')['exit_code']==0
        for case in v['cases']:
            assert len(case['clients'])==3
            assert len({key(dict(initial=client['actual'],history=[],proposals=[],edges=[])) for client in case['clients'].values()})==1
        cases.extend(v['cases']);calls.extend(read(folder/'planner-calls.json'));reopened.extend(rp['records'])
    hashes=read(OUT/'native/blend-hashes.json')
    assert len(hashes)==len(reopened)==native['reopened_files']==42
    for p,h in hashes.items():assert sha(ROOT/p)==h,p
    assert len(cases)==native['scenario_version_pairs']==14 and len(calls)==native['planner_calls']==14
    assert sum(c['phase']=='COMMITTED' for c in cases)==native['committed']==6
    assert sum(c['phase']=='ABORTED' for c in cases)==native['aborted']==8
    assert sum(len(c['journal'])*3 for c in cases)==native['native_steps']==48
    assert native['certificates']==dict(Counter((c['candidate']['certificate'] or {}).get('kind','none') for c in calls))

    prior=read(OUT/'prior-delivery-check.json');prior_matches=0
    for check in prior['checks']:
        receipt=read(ROOT/check['receipt']);differences={r['path']:r for r in check['different']};count=0
        for p,h in receipt['artifacts'].items():
            if p in check['mutable']:continue
            if p in differences:
                assert h==differences[p]['recorded_sha256'] and sha(ROOT/p)==differences[p]['current_sha256']
            else:assert sha(ROOT/p)==h,p;count+=1
        assert count==check['matched'];prior_matches+=count
    assert prior_matches==1921

    report=ROOT/'study/research-progress-2026-12-02-order-constraints.md';links=[]
    for doc in [report,*HERE.glob('*.md')]:
        for destination in re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            if '://' in destination or destination.startswith('#'):continue
            target=(doc.parent/destination.split('#')[0]).resolve()
            assert target.is_file() or target==OUT/'delivery-verification.json',target
            links.append(str(target))
    text=(ROOT/'.research/STATE.md').read_text(encoding='utf-8');revision=int(re.search(r'- revision：(\d+)',text)[1])
    if seal:
        assert revision==47
        before=(ROOT/'.research/verification/STATE-before-2026-12-02-oc1-rev46.md').read_text(encoding='utf-8')
        branch=lambda s:[line for line in s.splitlines() if line.startswith(('- 比较支线状态：','- 本对话的比较学习支线：'))]
        assert len(branch(before))==2 and branch(text)==branch(before)
        plan=(ROOT/'study/research-progress-2026-11-24.md').read_text(encoding='utf-8')
        for task in ['P4b','P5','P6','P7','P8','P9']:assert re.search(r'- \[ \] \*\*'+task+r'[:：]',plan),task
    result=dict(status='pass',created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),state_revision=revision,
        current_source_paths=len(checked),source_snapshots=snapshots,prior_frozen_diagnostic_helper=dict(path=helper,sha256=helper_hash),
        unique_inputs=1389,new_distinct_inputs=177,mode_comparisons=5556,
        reference_edge_attempts=30893,certificate_full_orders=444,smt_unique=881,smt_uses=885,smt_executed=857,smt_checks=smt_checks,
        observed_calls=340,eligible_observed_calls=0,timing_samples=16668,old42_remaining=4,entire_corpus_remaining=25,
        host=native,prior_matched_artifacts=prior_matches,known_prior_delivery_drift=prior['checks'][1]['different'],verified_links=len(links),
        limits=['finite HC2 scope','old observed calls have no new rule opportunity','no demonstrated overall speedup','no novelty claim','SV1 closeout.py prior hash differs; original receipt retained'])
    if seal:
        receipt=OUT/'delivery-verification.json';assert not receipt.exists()
        paths={p for p in OUT.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        paths.update(p for p in HERE.iterdir() if p.is_file() and p.suffix in {'.py','.md'})
        paths.update([report,ROOT/helper,ROOT/'.research/STATE.md',ROOT/'study/research-progress-2026-11-24.md',
            ROOT/'.research/verification/STATE-before-2026-12-02-oc1-rev46.md',ROOT/'.research/verification/progress-before-2026-12-02-oc1.md'])
        result['artifacts']={p.relative_to(ROOT).as_posix():sha(p) for p in sorted(paths)}
        save(receipt,result)
    print({k:v for k,v in result.items() if k!='artifacts'},flush=True)


if __name__=='__main__':run('--seal' in sys.argv)
