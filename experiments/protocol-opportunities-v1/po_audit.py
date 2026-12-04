"""Reconstruct PO1 counts and provenance without rerunning the experiment."""
import ast
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
import re
from statistics import median
import sys

from po_common import ROOT, HERE, OUT, MODES, read, save, sha, key
from po_run import rows, snapshot_check


def main(seal=False):
    sources, snapshots = set(), 0
    changes = read(OUT / 'validated-final/inputs.json')['observation_source_changes']
    assert len(changes) == 1 and changes[0]['path'].endswith('/po_run.py')
    for stage in ['observed', 'validated', 'validated-final', 'measured']:
        folder = OUT / stage
        drift = snapshot_check(folder, allow_driver_update=stage in {'observed', 'validated'})
        assert drift == (changes if stage in {'observed', 'validated'} else [])
        lock = read(folder / 'plan.lock.json')
        sources.update(lock['sources'])
        snapshots += len(lock['sources'])
        for relative, digest in lock['dependency']['files'].items():
            assert sha(ROOT / lock['dependency_path'] / relative) == digest
    # The observation procedure is identical before/after the attribution correction.
    get_functions = lambda text: {node.name: ast.dump(node, include_attributes=False) for node in ast.parse(text).body if isinstance(node, ast.FunctionDef)}
    old = get_functions((OUT / 'observed/snapshot/experiments/protocol-opportunities-v1/po_run.py').read_text(encoding='utf-8'))
    new = get_functions((HERE / 'po_run.py').read_text(encoding='utf-8'))
    assert old['observe'] == new['observe'] and old['rows'] == new['rows']
    failed = read(OUT / 'validated/failure.json')
    assert failed['status'] == 'failed' and failed['saved_plan_inputs'] == 36
    assert failed['observed_certificate'] == 'different_free_assignments_before_binding'
    observed = read(OUT / 'observed/summary.json')
    validation = read(OUT / 'validated-final/summary.json')
    traces = rows(OUT / 'observed/traces.jsonl')
    cases = read(OUT / 'observed/inputs.json')['cases']
    plans = read(OUT / 'validated-final/plans.json')
    uses = read(OUT / 'validated-final/uses.json')
    classifications = read(OUT / 'validated-final/classifications.json')
    plan_by_key = {key(row['query']): row for row in plans}
    detector_by_key = {key(row['query']): row for row in classifications}
    assert len(traces) == len(cases) == 52 and len(plan_by_key) == len(plans) == 36
    assert len(detector_by_key) == len(classifications) == 374
    totals, sites, phases = Counter(), Counter(), Counter()
    reconstructed_uses = []
    for trace_index, (trace, case) in enumerate(zip(traces, cases)):
        assert trace['name'] == case['name'] and len(trace['rounds']) == len(case['rounds']) == len(trace['plans'])
        assert sum(a['calls'] for a in trace['actions']) == len(trace['calls'])
        assert sum(a['plans'] for a in trace['actions']) == len(trace['plans'])
        for action in trace['actions']:
            if any(tag in action['action'] for tag in ['duplicate', 'ready', 'resume', 'applied', 'late_submit', 'stale_ack']):
                assert action['calls'] == action['plans'] == 0
        for call in trace['calls']:
            ref = detector_by_key[key(call['query'])]['reference']
            assert call['result']['status'] == ref['status']
            if ref['status'] == 'SAFE': assert call['result']['state'] == ref['state']
            sites[call['site']] += 1
        past = case['history']
        previous = trace['calls'][0]['result']['state']
        for plan, room, spec in zip(trace['plans'], trace['rounds'], case['rounds']):
            assert room['phase'] == spec['expected']
            assert plan['query']['history'] == past and plan['query']['initial'] == case['initial']
            assert plan['query']['proposals'] == sorted(spec['events'], key=lambda event: event['id'])
            row = plan_by_key[key(plan['query'])]
            assert (plan['result']['status'], plan['result'].get('edge_count')) == (row['reference']['status'], row['reference']['min_edges'])
            calls = trace['calls'][plan['first_call']:plan['first_call'] + plan['call_count']]
            assert len(calls) == plan['result']['checks'] and key(calls[0]['query']) == key(plan['query'])
            assert all(call['site'] == 'planning_search' and call['plan_index'] == plan['index'] for call in calls)
            if room['phase'] == 'ABORTED':
                assert not room['journal'] and room['history'] == past and room['state'] == previous
            else:
                assert room['history'] == past + [entry['event'] for entry in room['journal']]
                assert room['state'] == plan['result']['state']
            for event in spec['events']: assert room['requests'][event['id']] == event
            if spec['late']: assert room['deferred'][spec['late']['id']] == spec['late']
            for client, peer in room['peers'].items():
                assert peer['history'] == room['history'] and peer['state'] == room['state'] and not peer['pending']
                assert [step['revision'] for step in room['applied'][client]] == [entry['revision'] for entry in room['journal']]
                for step, entry in zip(room['applied'][client], room['journal']):
                    assert step['state'] == entry['state'] and step['event'] == entry['event']
                totals['peer_steps'] += len(room['applied'][client])
                totals['peer_rounds'] += 1
            reconstructed_uses.append(dict(trace_index=trace_index, name=trace['name'], task=trace['task'], group=trace['group'],
                nodes=trace['nodes'], delivery=trace['delivery'], round_id=plan['round_id'], index=row['index'], original_checks=plan['call_count']))
            phases[room['phase']] += 1
            past, previous = room['history'], room['state']
        totals['calls'] += len(trace['calls'])
        totals['plans'] += len(trace['plans'])
    assert reconstructed_uses == uses
    assert totals == dict(peer_steps=699, peer_rounds=360, calls=831, plans=120)
    assert sites == observed['call_sites'] == dict(initialize=120, planning_search=711)
    assert phases == observed['phases'] == dict(COMMITTED=104, ABORTED=16)
    assert validation['planner_comparisons'] == 108 and validation['independent_edge_attempts'] == sum(len(p['reference']['attempts']) for p in plans) == 359
    for row in plans:
        for result in row['results'].values():
            assert all(result[k] == row['reference'][k] for k in ['status', 'min_edges', 'base_label'])
        assert row['flags']['n2_used'] == bool(row['verified']['new_requirements'])
    for group, record in validation['groups'].items():
        selected = [use for use in uses if use['group'] == group]
        unique = {use['index'] for use in selected}
        assert record['plan_calls'] == len(selected) and record['unique_plans'] == len(unique)
        assert record['call_flags'] == Counter(flag for use in selected for flag, value in plans[use['index']]['flags'].items() if value)
        assert record['unique_flags'] == Counter(flag for index in unique for flag, value in plans[index]['flags'].items() if value)
        assert record['checks'] == {mode: sum(plans[use['index']]['results'][mode]['counts']['checks'] for use in selected) for mode in MODES}
    measured = read(OUT / 'measured/summary.json')
    samples, paired = rows(OUT / 'measured/samples.jsonl'), read(OUT / 'measured/paired.json')
    assert len(samples) == measured['trace_executions'] == 720 and len(paired) == 48
    assert len({(s['name'], s['repeat'], s['mode']) for s in samples}) == len(samples)
    assert sum(s['planner_calls'] for s in samples) == measured['planner_calls'] == 1710
    for row in paired:
        for mode in MODES:
            chosen = [s['ns'] for s in samples if s['name'] == row['name'] and s['mode'] == mode]
            assert len(chosen) == 5 and median(chosen) == row['median_ns'][mode]
        times = row['median_ns']
        assert row['ratios'] == dict(n2_vs_oc1=times['n2_lean']/times['oc1'], active_vs_oc1=times['active']/times['oc1'], active_vs_n2=times['active']/times['n2_lean'])
    for name, group in measured['groups'].items():
        selected = [p for p in paired if name == 'all' or p['task'] == name or name == 'n2_used' and p['n2_used'] or name == 'no_n2' and not p['n2_used']]
        assert group['traces'] == len(selected)
        for mode, result in group['ratios'].items():
            assert result['paired_median'] == median(p['ratios'][mode] for p in selected)
            assert result['slower'] == sum(p['ratios'][mode] > 1 for p in selected)
    prior = read(ROOT / 'results/servois2-multievent-v1/2026-12-03/delivery-verification.json')
    mutable = {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}
    for relative, digest in prior['artifacts'].items():
        if relative not in mutable: assert sha(ROOT / relative) == digest, relative
    report = ROOT / 'study/research-progress-2026-12-03-protocol-opportunities.md'
    for doc in [report, HERE/'README.md', HERE/'PROTOCOL.md']:
        for link in re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if '://' in link or link.startswith('#'): continue
            destination = (doc.parent / link.split('#')[0]).resolve()
            assert destination.exists() or destination == OUT/'delivery-verification.json', destination
    state = (ROOT/'.research/STATE.md').read_text(encoding='utf-8')
    revision = int(re.search(r'- revision：(\d+)', state)[1])
    if seal:
        assert revision == 50
        backup = ROOT/'.research/verification/STATE-before-2026-12-03-po1-rev49.md'
        oldplan = ROOT/'.research/verification/progress-before-2026-12-03-po1.md'
        assert sha(backup) == prior['artifacts']['.research/STATE.md'] and sha(oldplan) == prior['artifacts']['study/research-progress-2026-11-24.md']
        branch = lambda text: [line for line in text.splitlines() if line.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
        assert len(branch(state)) == 2 and branch(state) == branch(backup.read_text(encoding='utf-8'))
        plan = (ROOT/'study/research-progress-2026-11-24.md').read_text(encoding='utf-8')
        for item in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9']: assert re.search(r'- \[ \] \*\*' + item + r'[:：]', plan)
    result = dict(status='pass', created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(), state_revision=revision,
        source_paths=len(sources), source_snapshots=snapshots, traces=52, primary_traces=48, controls=4,
        planner_uses=120, unique_planner_inputs=36, actual_detector_calls=831, unique_detector_inputs=374,
        model_comparisons=108, independent_edge_attempts=359, logical_peer_steps=699, peer_round_checks=360,
        primary=validation['groups']['scripted_workflow'], targeted=validation['groups']['targeted_control'],
        timed_trace_executions=720, timed_planner_calls=1710, paired_ratios=measured['groups']['all'],
        prior_immutable_artifacts=len(prior['artifacts'])-2, preserved_attribution_failure=True,
        limits=['scripted tasks, not user distribution', 'in-memory peers, no new host/network run', 'no C10 benefit in primary workflows', 'no novelty claim'])
    if seal:
        receipt = OUT/'delivery-verification.json'
        assert not receipt.exists()
        artifacts = {p for p in OUT.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        artifacts.update(p for p in HERE.iterdir() if p.is_file() and p.suffix in {'.py','.md'})
        artifacts.update([report, ROOT/'.research/STATE.md', ROOT/'study/research-progress-2026-11-24.md', backup, oldplan])
        result['artifacts'] = {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(artifacts)}
        save(receipt, result)
    print({k:v for k,v in result.items() if k != 'artifacts'}, flush=True)


if __name__ == '__main__': main('--seal' in sys.argv)
