"""Capture actual calls first; compare and time planners only after capture."""
from collections import Counter
from copy import deepcopy
import argparse
import random
from statistics import median
from time import perf_counter_ns
import traceback

from po_common import ROOT, OUT, MODES, bs2, read, save, encode, decode, sha, key, exact, equal, search, freeze, check_evidence, groups, NEW_KINDS
from po_cases import corpus, ORDER_SEED, REPEATS, MEMBERS
from po_runtime import execute


def rows(path):
    return [decode(line) for line in path.read_text(encoding='utf-8').splitlines()]


def snapshot_check(folder, allow_driver_update=False):
    plan = read(folder / 'plan.lock.json')
    assert sha(folder / 'inputs.json') == plan['inputs_sha256']
    changes = []
    for relative, digest in plan['sources'].items():
        assert sha(folder / 'snapshot' / relative) == digest, relative
        current = sha(ROOT / relative)
        if current != digest:
            assert allow_driver_update and relative == 'experiments/protocol-opportunities-v1/po_run.py', relative
            changes.append(dict(path=relative, recorded=digest, current=current,
                reason='validation attribution assertion corrected; workload, protocol and algorithms unchanged'))
    return changes


def observe(stage):
    data = corpus()
    folder = freeze(stage, dict(cases=data, authority='unchanged exhaustive planner with HC2 full detector',
                               scope='in-memory logical peers; no shadow calls or real network'))
    captured = []
    with (folder / 'traces.jsonl').open('w', encoding='utf-8') as output:
        for case in data:
            try:
                trace = execute(case)
                captured.append(trace)
                output.write(encode(trace) + '\n')
                output.flush()
                if len(captured) % 8 == 0: print('captured', len(captured), '/', len(data), flush=True)
            except Exception as exc:
                save(folder / 'failure.json', dict(case=case['name'], completed=len(captured), error=repr(exc), trace=traceback.format_exc()))
                raise
    summary = dict(status='pass', traces=len(captured), workflow_traces=48, targeted_controls=4,
        rounds=sum(len(trace['rounds']) for trace in captured), plans=sum(len(trace['plans']) for trace in captured),
        classifier_calls=sum(len(trace['calls']) for trace in captured),
        call_sites=dict(Counter(call['site'] for trace in captured for call in trace['calls'])),
        phases=dict(Counter(item['phase'] for trace in captured for item in trace['rounds'])),
        logical_peer_steps=sum(len(steps) for trace in captured for item in trace['rounds'] for steps in item['applied'].values()),
        plan_unique=len({key(plan['query']) for trace in captured for plan in trace['plans']}),
        classifier_unique=len({key(call['query']) for trace in captured for call in trace['calls']}))
    save(folder / 'summary.json', summary)
    print(summary, flush=True)


def validate(stage):
    source = OUT / 'observed'
    assert read(source / 'summary.json')['status'] == 'pass'
    observation_source_changes = snapshot_check(source, allow_driver_update=True)
    traces = rows(source / 'traces.jsonl')
    folder = freeze(stage, dict(trace_sha256=sha(source / 'traces.jsonl'), modes=MODES, observation_source_changes=observation_source_changes,
        scope='unique inputs plus all original uses; independent references run offline'))
    decisions, plans, uses = {}, {}, []
    peer_checks, complete_orders, entry_checks, reverse_orders = 0, 0, 0, 0
    for trace_index, trace in enumerate(traces):
        for call in trace['calls']:
            identity = key(call['query'])
            if identity not in decisions:
                ref = bs2.independent(call['query'])
                decisions[identity] = dict(index=len(decisions), query=call['query'], reference=ref)
            assert equal(decisions[identity]['reference'], call['result']), (trace['name'], call['index'])
        for plan in trace['plans']:
            q = plan['query']
            identity = key(q)
            if identity not in plans:
                before = deepcopy(q)
                ref = exact(q)
                results = {mode: search(q, mode, True) for mode in MODES}
                assert before == q
                for mode, result in results.items():
                    assert tuple(result[k] for k in ['status', 'min_edges', 'base_label']) == tuple(ref[k] for k in ['status', 'min_edges', 'base_label']), (trace['name'], mode)
                    if result['status'] == 'PLANNED':
                        checked = bs2.independent(dict(q, edges=q['edges'] + result['extra_edges']))
                        assert checked['status'] == 'SAFE' and checked['state'] == result['state']
                verified = check_evidence(q, results['active'])
                shape = groups(q)
                flags = dict(multiple_assignment_shape=any(len(g['assignments']) > 1 for g in shape),
                    n2_used=bool(verified['new_requirements']),
                    n2_cycle=(results['active']['certificate'] or {}).get('kind') == 'generalized_binding_order_cycle',
                    c10_exclusion=(results['active']['certificate'] or {}).get('kind') in {'live_binding_values_disagree', 'live_binding_entry_exclusion'},
                    complete_order_fallback=(results['active']['certificate'] or {}).get('kind') == 'all_total_orders_fail',
                    unknown=ref['base_label'] == 'UNKNOWN')
                plans[identity] = dict(index=len(plans), query=q, reference=ref, results=results, verified=verified, groups=shape, flags=flags)
                complete_orders += len(verified['full_orders'])
                reverse_orders += sum(bool(item['reversed']) for item in verified['full_orders'])
                entry_checks += len(verified['entry_checks'])
            row = plans[identity]
            original = plan['result']
            assert (original['status'], original.get('edge_count')) == (row['reference']['status'], row['reference']['min_edges'])
            assert original['checks'] == plan['call_count']
            actual_calls = trace['calls'][plan['first_call']:plan['first_call'] + plan['call_count']]
            assert all(call['plan_index'] == plan['index'] and call['site'] == 'planning_search' for call in actual_calls)
            assert key(actual_calls[0]['query']) == identity
            if original['status'] == 'PLANNED':
                checked = bs2.independent(dict(q, edges=original['edges']))
                assert checked['status'] == 'SAFE' and checked['state'] == original['state']
            uses.append(dict(trace_index=trace_index, name=trace['name'], task=trace['task'], group=trace['group'], nodes=trace['nodes'],
                delivery=trace['delivery'], round_id=plan['round_id'], index=row['index'], original_checks=plan['call_count']))
        # Sequential peer state is checked with the full-history reference kernel, not the receiver's evaluator.
        initial = trace['plans'][0]['query']['initial']
        work = dict(nodes_evaluated=0, state_evaluations=0, orders=0)
        state = bs2.oracle.hc.kernel.settle(initial, work)
        history = []
        expected = {}
        for room in trace['rounds']:
            for message in room['journal']:
                state = bs2.oracle.hc.step(state, message['event'], work)
                history.append(message['event'])
                expected[len(history)] = deepcopy(state)
                assert message['revision'] == len(history) and message['state'] == state
            assert room['state'] == state and room['history'] == history
            for client in MEMBERS:
                peer = room['peers'][client]
                assert peer['history'] == history and peer['state'] == state and not peer['pending']
                for step in room['applied'][client]:
                    assert step['state'] == expected[step['revision']] and step['event'] == history[step['revision'] - 1]
                    peer_checks += 1
    records = list(plans.values())
    save(folder / 'classifications.json', list(decisions.values()))
    save(folder / 'plans.json', records)
    save(folder / 'uses.json', uses)
    summaries = {}
    for group in ['scripted_workflow', 'targeted_control']:
        selected = [use for use in uses if use['group'] == group]
        unique = {use['index'] for use in selected}
        summaries[group] = dict(plan_calls=len(selected), unique_plans=len(unique),
            statuses=dict(Counter(records[use['index']]['reference']['status'] for use in selected)),
            call_flags=dict(Counter(flag for use in selected for flag, value in records[use['index']]['flags'].items() if value)),
            unique_flags=dict(Counter(flag for i in unique for flag, value in records[i]['flags'].items() if value)),
            checks={mode: sum(records[use['index']]['results'][mode]['counts']['checks'] for use in selected) for mode in MODES},
            original_search_checks=sum(use['original_checks'] for use in selected))
    control_flags = {use['task']: records[use['index']]['flags'] for use in uses if use['group'] == 'targeted_control' and use['round_id'] == 'r1'}
    assert control_flags['same_values_wrong_entry']['c10_exclusion']
    assert not control_flags['different_live_values']['c10_exclusion']
    different = next(use for use in uses if use['task'] == 'different_live_values')
    assert records[different['index']]['results']['active']['certificate']['kind'] == 'different_free_assignments_before_binding'
    bound = next(use for use in uses if use['task'] == 'six_event_bound' and use['round_id'] == 'r3')
    assert records[bound['index']]['reference']['base_label'] == 'UNKNOWN'
    summary = dict(status='pass', actual_classifier_calls=sum(len(t['calls']) for t in traces), unique_classifications=len(decisions),
        plan_calls=len(uses), unique_plans=len(records), planner_comparisons=len(records) * len(MODES),
        independent_edge_attempts=sum(len(r['reference']['attempts']) for r in records),
        complete_orders=complete_orders, reverse_orders=reverse_orders, entry_checks=entry_checks,
        logical_peer_steps=peer_checks, groups=summaries)
    save(folder / 'summary.json', summary)
    print(summary, flush=True)


def measure(stage):
    source = OUT / 'validated-final'
    assert read(source / 'summary.json')['status'] == 'pass'
    snapshot_check(source)
    plans, uses = read(source / 'plans.json'), read(source / 'uses.json')
    chosen = {}
    for use in uses:
        if use['group'] == 'scripted_workflow': chosen.setdefault(use['name'], []).append(use)
    folder = freeze(stage, dict(validation_sha256=sha(source / 'plans.json'), uses_sha256=sha(source / 'uses.json'),
        traces=list(chosen), modes=MODES, repeats=REPEATS, seed=ORDER_SEED,
        scope='same captured planner inputs; complete planning cost, excludes protocol/network/host and oracle'))
    first = next(iter(chosen.values()))
    for mode in MODES:
        for use in first: search(plans[use['index']]['query'], mode)
    rng = random.Random(ORDER_SEED)
    samples = []
    with (folder / 'samples.jsonl').open('w', encoding='utf-8') as log:
        for name, current in chosen.items():
            for repeat in range(REPEATS):
                modes = list(MODES)
                rng.shuffle(modes)
                for mode in modes:
                    start = perf_counter_ns()
                    results = [search(plans[use['index']]['query'], mode) for use in current]
                    elapsed = perf_counter_ns() - start
                    for use, result in zip(current, results):
                        old = plans[use['index']]['results'][mode]
                        assert all(result[k] == old[k] for k in ['status', 'min_edges', 'base_label', 'extra_edges', 'counts', 'certificate'])
                        if result['status'] == 'PLANNED': assert result['state'] == old['state']
                    row = dict(name=name, task=current[0]['task'], nodes=current[0]['nodes'], delivery=current[0]['delivery'],
                        repeat=repeat, mode=mode, ns=elapsed, planner_calls=len(current), checks=sum(r['counts']['checks'] for r in results))
                    samples.append(row)
                    log.write(encode(row) + '\n')
            log.flush()
            if len(samples) % 120 == 0: print('timed', len(samples) // (REPEATS * len(MODES)), '/', len(chosen), flush=True)
    paired = []
    for name, current in chosen.items():
        times = {mode: median(s['ns'] for s in samples if s['name'] == name and s['mode'] == mode) for mode in MODES}
        paired.append(dict(name=name, task=current[0]['task'], nodes=current[0]['nodes'], delivery=current[0]['delivery'],
            median_ns=times, n2_used=any(plans[use['index']]['flags']['n2_used'] for use in current),
            c10_used=any(plans[use['index']]['flags']['c10_exclusion'] for use in current),
            ratios=dict(n2_vs_oc1=times['n2_lean'] / times['oc1'], active_vs_oc1=times['active'] / times['oc1'], active_vs_n2=times['active'] / times['n2_lean'])))
    grouped = {}
    for name in ['all', 'n2_used', 'no_n2', *sorted({row['task'] for row in paired})]:
        selected = [row for row in paired if name == 'all' or name == row['task'] or name == 'n2_used' and row['n2_used'] or name == 'no_n2' and not row['n2_used']]
        if selected:
            grouped[name] = dict(traces=len(selected), ratios={mode: dict(paired_median=median(row['ratios'][mode] for row in selected),
                slower=sum(row['ratios'][mode] > 1 for row in selected)) for mode in paired[0]['ratios']})
    save(folder / 'paired.json', paired)
    summary = dict(status='pass', traces=len(chosen), trace_executions=len(samples), planner_calls=sum(s['planner_calls'] for s in samples),
        repeats=REPEATS, groups=grouped, scope='descriptive offline planning costs; delivery variants are correlated')
    save(folder / 'summary.json', summary)
    print(summary, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['observe', 'validate', 'measure'])
    parser.add_argument('--stage', required=True)
    args = parser.parse_args()
    {'observe': observe, 'validate': validate, 'measure': measure}[args.action](args.stage)
