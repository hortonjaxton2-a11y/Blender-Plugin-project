"""Reconstruct AE1 evidence without rerunning experiments; seal the receipt once."""
from collections import Counter
from datetime import datetime,timezone,timedelta
from pathlib import Path
import re
from statistics import median
import sys

from ae_support import ROOT,OUT,HERE,read,save,decode,sha,key


def jsonl(path):return [decode(s) for s in path.read_text(encoding='utf-8').splitlines()]


def timing_check(stage,rows,modes,expected_samples):
    folder=OUT/stage;summary=read(folder/'summary.json');samples=jsonl(folder/'samples.jsonl');paired=read(folder/'paired.json')
    assert len(samples)==summary['samples']==expected_samples and len(paired)==summary['inputs']==len(rows)
    assert len({(s['index'],s['mode'],s['repeat']) for s in samples})==len(samples)
    by={}
    for s in samples:by.setdefault((s['index'],s['mode']),[]).append(s['elapsed_ns'])
    for p in paired:
        for m in modes:assert len(by[p['index'],m])==3 and median(by[p['index'],m])==p['median_ns'][m]
        for m in modes[1:]:assert p['ratios'][m]==p['median_ns'][m]/p['median_ns']['oc1']
        if stage=='measured-strong':assert p['ratios']['active_vs_n2']==p['median_ns']['active']/p['median_ns']['n2_lean']
    kinds={'generalized_binding_order_cycle','live_binding_entry_exclusion','live_binding_values_disagree'}
    for name,g in summary['groups'].items():
        scope,status=name.split('/')
        selected=[p for p in paired if (scope=='all' or scope=='new' and p['kind']!='inherited' or scope=='inherited' and p['kind']=='inherited' or scope=='new_order' and p['new_order'] or scope=='new_excluded' and p['certificate'] in kinds or p['certificate']==scope) and (status=='all' or p['status']==status)]
        assert len(selected)==g['inputs']
        for m,v in g['ratios'].items():
            assert v['paired_median']==median(p['ratios'][m] for p in selected)
            assert v['slower']==sum(p['ratios'][m]>1 for p in selected)
        for m in modes:assert g['median_ms'][m]==median(p['median_ns'][m] for p in selected)/1e6
    return summary


def run(seal=False):
    paths=set();snapshots=0
    stages=['validated','observed','measured','native','diagnosed','baseline-validated','measured-strong']
    for stage in stages:
        folder=OUT/stage;lock=read(folder/'plan.lock.json')
        assert read(folder/'summary.json')['status']=='pass' and sha(folder/'inputs.json')==lock['inputs_sha256']
        for p,h in lock['sources'].items():
            assert sha(ROOT/p)==h and sha(folder/'source-snapshot'/p)==h,(stage,p)
            paths.add(p);snapshots+=1
        for p,h in lock['preserved'].items():assert sha(ROOT/p)==h,p
        for p,h in lock['dependency']['files'].items():assert sha(ROOT/lock['dependency_path']/p)==h,p
        assert sha(ROOT/'tools/research-smt/wheels/z3_solver-4.15.4.0-py3-none-win_amd64.whl')==lock['dependency']['wheel_sha256']
    prior=read(OUT/'prior-delivery-check.json');old_receipt=read(ROOT/prior['receipt']);old_count=0
    for p,h in old_receipt['artifacts'].items():
        if p in prior['mutable']:continue
        assert sha(ROOT/p)==h,p;old_count+=1
    assert old_count==prior['matched']==597
    for r in prior['known_older_drift']:assert sha(ROOT/r['path'])==r['current_sha256']

    source=OUT/'validated';data=read(source/'inputs.json');rows=jsonl(source/'records.jsonl');summary=read(source/'summary.json')
    assert len(rows)==len(data['unique'])==len(data['entries'])==summary['unique']==1653
    assert len({key(r['query']) for r in rows})==1653
    inherited={key(r['query']) for r in data['entries'] if r['kind']=='inherited'}
    assert len(inherited)==1389 and sum(key(r['query']) not in inherited for r in rows)==summary['new_distinct']==264
    assert summary['source_kinds']==summary['unique_kinds']==dict(Counter(r['kind'] for r in rows))
    for e,i in zip(data['entries'],data['mapping']):
        assert key(e['query'])==key(rows[i]['query'])
        if 'expected' in e:
            assert e['expected']==rows[i]['reference']['status']
            if e['certificate']:assert e['certificate']==rows[i]['results']['active']['certificate']['kind']
    assert summary['statuses']==dict(Counter(r['reference']['status'] for r in rows))
    assert summary['independent_edge_attempts']==sum(len(r['reference']['attempts']) for r in rows)==42939
    for m in ['oc1','orders','active']:
        assert summary['checks'][m]==sum(r['results'][m]['counts']['checks'] for r in rows)
        assert summary['certificates'][m]==dict(Counter((r['results'][m]['certificate'] or {}).get('kind','none') for r in rows))
        for r in rows:assert tuple(r['results'][m][k] for k in ('status','min_edges','base_label'))==tuple(r['reference'][k] for k in ('status','min_edges','base_label'))
    assert sum(bool(r['verified']['new_requirements']) for r in rows)==summary['new_requirement_inputs']==291
    assert sum(len(r['verified']['full_orders']) for r in rows)==summary['full_orders']==1759
    reverse=[o for r in rows for o in r['verified']['full_orders'] if o['reversed']]
    assert len(reverse)==summary['reverse_orders']==1130 and all(o['result']['status']=='CONFLICT' for o in reverse)
    entries=[e for r in rows for e in r['verified']['entry_checks']]
    assert len(entries)==summary['entry_checks']==594 and all(e['value'] in e['domain'] for e in entries)
    smt=jsonl(source/'smt.jsonl');uses=read(source/'smt-uses.json')
    assert len(smt)==summary['smt_unique']==1876 and len(uses)==summary['smt_uses']==1877
    assert len({key(r['query']) for r in smt})==1876 and sum(bool(r['result']['checks']) for r in smt)==1864
    assert all(0<=u['smt']<len(smt) and 0<=u['case']<len(rows) for u in uses)
    smt_checks=dict(Counter(c['result'] for r in smt for c in r['result']['checks']));assert smt_checks==dict(sat=3605,unsat=1987)

    lean=read(OUT/'baseline-validated/records.json');bsummary=read(OUT/'baseline-validated/summary.json')
    assert len(lean)==bsummary['inputs']==bsummary['new_comparisons']==1653 and bsummary['new_independent_inputs']==0
    assert sha(source/'records.jsonl')==read(OUT/'baseline-validated/inputs.json')['reference_sha256']
    for r in lean:
        previous=rows[r['index']]['results']['orders'];assert all(r['result'][k]==previous[k] for k in ['status','min_edges','base_label','extra_edges','counts'])
    assert bsummary['checks']==sum(r['result']['counts']['checks'] for r in lean)==2988
    assert bsummary['independently_rechecked_accepts']==sum(r['result']['status']=='PLANNED' for r in lean)==693
    timing_check('measured',rows,['oc1','orders','active'],14877)
    final_timing=timing_check('measured-strong',rows,['oc1','n2_lean','active'],14877)

    obs=read(OUT/'observed/summary.json');obs_rows=read(OUT/'observed/records.json');obs_input=read(OUT/'observed/inputs.json')
    assert obs['calls']==len(obs_input['uses'])==340 and obs['unique']==len(obs_rows)==123 and obs['mode_comparisons']==369
    assert obs['groups']['all']['call_flags']=={}
    for r in obs_rows:
        for m in ['oc1','orders','active']:assert tuple(r['results'][m][k] for k in ('status','min_edges','base_label'))==tuple(r['reference'][k] for k in ('status','min_edges','base_label'))
    remaining=read(OUT/'diagnosed/remaining.json');diagnosis=read(OUT/'diagnosed/summary.json');old25=read(OUT/'diagnosed/old25.json')
    assert len(remaining)==diagnosis['entire_corpus_remaining']==11 and len(old25)==25
    assert diagnosis['old25_after']==dict(Counter(r['after'] for r in old25))==dict(live_binding_entry_exclusion=19,all_total_orders_fail=6)
    assert diagnosis['remaining_categories']==dict(Counter(r['category'] for r in remaining))==dict(source_definition_change=3,history_interleaving_outside_proposal_control=8)
    assert sum(len(r['orders']) for r in remaining)==diagnosis['full_orders']==144
    assert sum(r['full_order_counts'].get('SAFE',0) for r in remaining)==diagnosis['safe_full_orders']==19

    native=read(OUT/'native/summary.json');cases=[];calls=[];reopens=[]
    for binary in read(OUT/'native/inputs.json')['binaries']:
        b=Path(binary['path']);assert sha(b)==binary['sha256'];folder=OUT/'native'/b.parent.name
        v=read(folder/'summary.json');rp=read(folder/'reopen.json')
        assert v['status']==rp['status']=='pass' and len(v['cases'])==9
        assert set(v['exit_codes'].values())=={0} and read(folder/'reopen-execution.json')['exit_code']==0
        for c in v['cases']:
            assert len(c['clients'])==3
            actual=[p['actual'] for p in c['clients'].values()];assert all(a==actual[0] for a in actual)
        cases+=v['cases'];calls+=read(folder/'planner-calls.json');reopens+=rp['records']
    hashes=read(OUT/'native/blend-hashes.json');assert len(hashes)==len(reopens)==native['reopened_files']==54
    for p,h in hashes.items():assert sha(ROOT/p)==h,p
    assert len(cases)==native['scenario_version_pairs']==18 and len(calls)==native['planner_calls']==18
    assert sum(c['phase']=='COMMITTED' for c in cases)==native['committed']==6
    assert sum(c['phase']=='ABORTED' for c in cases)==native['aborted']==12
    assert sum(len(c['journal'])*3 for c in cases)==native['native_steps']==54
    assert native['certificates']==dict(Counter((c['candidate']['certificate'] or {}).get('kind','none') for c in calls))

    external=OUT/'external/author-health';health=read(external/'summary.json');recovery=read(external/'recovery.json');records=read(external/'records.json')
    assert health['status']==recovery['status']=='pass' and len(records)==health['author_calls']==4
    assert all(r['exit_code']==0 and not r['timeout'] for r in records)
    for r in records:assert (external/(r['name']+'.stdout.txt')).read_text().strip()==r['stdout']
    assert 'phi =' in records[1]['stdout'] and [r['stdout'] for r in records[2:]]==['true','false']
    for p,h in recovery['verified'].items():assert sha(ROOT/p)==h,p
    assert recovery['wrapper_sha256']==sha(HERE/'ae_external.py')
    assert recovery['executable_and_linked_hashes']==read(ROOT/'results/servois2-bridge-v1/2026-12-02/runtime-verification.json')['executable_and_linked_hashes']
    author=ROOT/'references/algorithm-baselines/servois2-atva2023-v1';author_lock=read(author/'source.lock.json')
    counter='servois2/yamls/counter.yml';assert sha(author/'source'/counter)==author_lock['files'][counter]
    failure=read(OUT/'external/health-setup-1/failure.json');assert failure['author_calls']==0 and failure['exit_code']==1

    report=ROOT/'study/research-progress-2026-12-03-active-entry.md';links=[]
    for doc in [report,*HERE.glob('*.md')]:
        for dest in re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            if '://' in dest or dest.startswith('#'):continue
            p=(doc.parent/dest.split('#')[0]).resolve();assert p.is_file() or p==OUT/'delivery-verification.json',p;links.append(str(p))
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8');revision=int(re.search(r'- revision：(\d+)',state)[1])
    if seal:
        assert revision==48
        before=(ROOT/'.research/verification/STATE-before-2026-12-03-ae1-rev47.md').read_text(encoding='utf-8')
        branch=lambda s:[line for line in s.splitlines() if line.startswith(('- 比较支线状态：','- 本对话的比较学习支线：'))]
        assert len(branch(before))==2 and branch(before)==branch(state)
        plan=(ROOT/'study/research-progress-2026-11-24.md').read_text(encoding='utf-8')
        for task in ['P4b','P5','P6','P7','P8','P9']:assert re.search(r'- \[ \] \*\*'+task+r'[:：]',plan),task
    result=dict(status='pass',created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),state_revision=revision,
        source_paths=len(paths),source_snapshots=snapshots,unique_inputs=1653,new_inputs=264,main_comparisons=4959,baseline_supplement_comparisons=1653,
        independent_edge_attempts=42939,new_requirement_inputs=291,full_orders=1759,reverse_orders=1130,entry_checks=594,
        smt_unique=1876,smt_uses=1877,smt_executed=1864,smt_checks=smt_checks,observed_calls=340,observed_new_opportunities=0,
        final_timing_samples=14877,retained_original_timing_samples=14877,timing_sessions_pooled=False,
        final_ratios=final_timing['groups']['all/all']['ratios'],remaining_old25=6,remaining_whole_corpus=11,remaining_categories=diagnosis['remaining_categories'],
        host=native,external_repeated_author_checks=4,external_new_hc2_inputs=0,retained_setup_failures=1,prior_artifacts_preserved=597,
        known_prior_drift=prior['known_older_drift'],verified_links=len(links),
        limits=['bounded HC2 model','no overall advantage over lean N2 established','old observed calls have no new opportunity','external multievent mapping pending','no novelty claim'])
    if seal:
        receipt=OUT/'delivery-verification.json';assert not receipt.exists()
        artifacts={p for p in OUT.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        artifacts.update(p for p in HERE.iterdir() if p.is_file() and p.suffix in {'.py','.md'})
        artifacts.update([report,ROOT/'.research/STATE.md',ROOT/'study/research-progress-2026-11-24.md',
            ROOT/'.research/verification/STATE-before-2026-12-03-ae1-rev47.md',ROOT/'.research/verification/progress-before-2026-12-03-ae1.md'])
        result['artifacts']={p.relative_to(ROOT).as_posix():sha(p) for p in sorted(artifacts)};save(receipt,result)
    print({k:v for k,v in result.items() if k!='artifacts'},flush=True)


if __name__=='__main__':run('--seal' in sys.argv)
