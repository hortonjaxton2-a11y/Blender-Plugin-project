"""Frozen TA1 finite model checks, planning counterexamples, and budget injection."""
from collections import Counter
from copy import deepcopy
import importlib.util
from itertools import product
import json
import sys
from time import perf_counter
from types import SimpleNamespace

from common import ROOT, HERE, OUT, freeze, save, codec
import cases
import reference as ref
import guarded
import me_cases
import me_summary as detector
import me_plan as planner
import me_oracle


def compact(result):
    return {key: val for key, val in result.items() if key not in {'work', 'stats'}}


def clone(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def detector_checks(folder, rows):
    counts, totals, errors = Counter(), Counter(), []
    records = []
    for i, row in enumerate(rows):
        q = row['query']
        r = ref.explore(q)
        exact = detector.exact_summary(q)
        poly = detector.poly_summary(q)
        counts[(row['group'], r['status'], exact['status'], poly['status'])] += 1
        same = exact['status'] == r['status'] and (r['status'] != 'SAFE' or exact['state'] == r['state'])
        poly_ok = poly['status'] == 'UNKNOWN_GUARD' or (poly['status'] == r['status'] and
                  (r['status'] != 'SAFE' or poly['state'] == r['state']))
        for key in ['successful_prefixes', 'checked_transitions', 'complete_orders', 'unique_ideals']:
            totals[key] += r.get(key, 0)
        unique = not r.get('state_differences')
        necessary = not r.get('obligation_violations') or r['status'] == 'CONFLICT'
        if not (same and poly_ok and unique and necessary):
            errors.append(dict(name=row['name'], exact_match=same, poly_sound=poly_ok,
                               unique=unique, obligations_necessary=necessary))
        records.append(dict(name=row['name'], reference=r, exact=compact(exact), poly=compact(poly)))
        if (i + 1) % 256 == 0:
            print(f'detection {i+1}/{len(rows)}; mismatches={len(errors)}', flush=True)
    save(folder / 'detection.json', records)
    result = dict(inputs=len(rows), counts=[dict(group=g, reference=r, exact=e, poly=p, count=n)
                  for (g, r, e, p), n in sorted(counts.items())], totals=dict(totals), errors=errors)
    save(folder / 'detection-summary.json', result)
    assert not errors, errors[:3]
    return result


def planning_checks(folder, rows):
    summaries, details = [], []
    non_sufficient_example = None
    for row in rows:
        q = row['query']
        options, groups, cycles = ref.edge_domains(q)
        failures, safe_masks, results = {}, [], []
        minimum = None
        for group in groups.values():
            query = dict(q, edges=q['edges'] + group['edges'])
            r = ref.explore(query)
            exact = detector.exact_summary(query)
            assert r['status'] == exact['status'], (row['name'], group, r, exact)
            assert not r.get('state_differences'), (row['name'], group)
            if r['status'] == 'SAFE':
                assert r['state'] == exact['state']
                safe_masks.extend(group['masks'])
                minimum = group['min_edges'] if minimum is None else min(minimum, group['min_edges'])
            for f in r.get('failures', []):
                failures[(tuple(f['ideal']), f['next'])] = f
            if exact['status'] == 'CONFLICT':
                wit = exact['witness']
                ids = [e['id'] for e in q['history'] + q['proposals']]
                key = (tuple(sorted(eid for j, eid in enumerate(ids) if wit['ideal_mask'] & (1 << j))), ids[wit['next_idx']])
                assert any((tuple(f['ideal']), f['next']) == key for f in r['failures']), (row['name'], 'unverified candidate witness', key)
            results.append(dict(**group, status=r['status'], failures=r.get('failures', []),
                                successful_prefixes=r.get('successful_prefixes', 0)))
        clauses = []
        checked_pairs = 0
        for f in failures.values():
            c = ref.clause(f, [e['id'] for e in q['proposals']])
            bits = sum(1 << i for i, edge in enumerate(options) if edge in c)
            assert all(mask & bits for mask in safe_masks), (row['name'], f, 'invalid global clause')
            checked_pairs += len(safe_masks)
            clauses.append(dict(failure=f, edges=sorted(c), mask=bits))
        if row['name'] == 'plan_two_components_0':
            base = detector.exact_summary(q)['witness']
            ids = [e['id'] for e in q['proposals']]
            f = dict(ideal=[eid for j, eid in enumerate(ids) if base['ideal_mask'] & (1 << j)], next=ids[base['next_idx']])
            c = ref.clause(f, ids)
            for edge in sorted(c):
                r = ref.explore(dict(q, edges=q['edges'] + [edge]))
                if r['status'] == 'CONFLICT':
                    non_sufficient_example = dict(name=row['name'], base_witness=base,
                                                  clause=sorted(c), hit=[edge], remains=r)
                    break
        plan = planner.cegar_plan(q, capture=True)
        assert (plan['status'], plan.get('min_edges')) == (
            ('UNRESOLVED', None) if minimum is None else ('PLANNED', minimum)), (row['name'], plan, minimum)
        summaries.append(dict(name=row['name'], edge_subsets=1 << len(options), cyclic_subsets=cycles,
                              unique_orders=len(groups), safe_direct_edge_sets=len(safe_masks),
                              global_clauses=len(clauses), clause_safe_set_pairs=checked_pairs,
                              independent_min_edges=minimum, candidate=plan))
        details.append(dict(name=row['name'], options=options, groups=results, clauses=clauses))
        print(f"planning {row['name']}: {len(groups)} orders, min={minimum}", flush=True)
    assert non_sufficient_example
    save(folder / 'planning.json', details)
    save(folder / 'planning-summary.json', summaries)
    save(folder / 'clause-not-sufficient.json', non_sufficient_example)
    return summaries


def reduction_checks(folder, rows, arithmetic):
    results = []
    for row in rows:
        sums = [sum(a * take for a, take in zip(row['weights'], bits))
                for bits in product([0, 1], repeat=len(row['weights']))]
        witnesses = [i for i, value in enumerate(sums) if value == row['target']]
        expected = 'CONFLICT' if witnesses else 'SAFE'
        actual = detector.exact_summary(row['query'])
        assert actual['status'] == expected, row['name']
        prep = ref.prepare(row['query'])
        assert not ref.basic_obligations(prep), row['name']
        results.append(dict(name=row['name'], expected=expected, subset_count=len(sums),
                            witness_masks=witnesses, candidate=compact(actual)))
    bit_results = []
    for row in arithmetic:
        r = ref.explore(row['query'])
        actual = detector.exact_summary(row['query'])
        assert r['status'] == actual['status'] == 'SAFE' and r['state'] == actual['state']
        nums = [v['x'] for v in r['state'].values()]
        bit_results.append(dict(name=row['name'], depth=row['depth'],
                                max_numerator_bits=max(x.numerator.bit_length() for x in nums),
                                max_denominator_bits=max(x.denominator.bit_length() for x in nums)))
    save(folder / 'reductions.json', results)
    save(folder / 'arithmetic.json', bit_results)
    return dict(reductions=len(results), integer_subsets=sum(x['subset_count'] for x in results), arithmetic=bit_results)


def unknown_checks(folder, inherited_manual, plan_rows):
    solver_records = []
    for name in ['b1_subset_sum_m6_unsat', 'b4_ordered_unbind_prevents_cycle_safe']:
        query = next(r['query'] for r in inherited_manual if r['name'] == name)
        module = clone(ROOT / 'experiments/multievent-scale-v1/me_summary.py', 'ta1_unknown_summary')
        called = []

        class UnknownSolver:
            def __init__(self):
                self.real = detector.z3.Solver()
            def __getattr__(self, attr):
                return getattr(self.real, attr)
            def check(self):
                called.append('injected_unknown')
                return detector.z3.unknown

        module.z3 = SimpleNamespace(**vars(detector.z3))
        module.z3.Solver = UnknownSolver
        result = module.exact_summary(query)
        assert result['status'] == 'UNKNOWN' and called
        solver_records.append(dict(name=name, injected_solver_calls=len(called), result=compact(result)))

    # A real two-event query with an independently verified one-edge repair.
    q = cases.q(cases.free(s=0, t=0), [cases.ev('r', {'t': {'x': 0}}), cases.ev('b', {'t': {'expr': cases.aff('s')}})])
    repair = dict(q, edges=[['r', 'b']])
    assert ref.explore(q)['status'] == 'CONFLICT' and ref.explore(repair)['status'] == 'SAFE'

    def all_extensions_unknown(query):
        return dict(status='UNKNOWN', reason='TA1 deterministic detector-boundary injection') if query['edges'] else detector.exact_summary(query)

    old = clone(ROOT / 'experiments/multievent-scale-v1/me_plan.py', 'ta1_legacy_injected')
    old.exact_summary = all_extensions_unknown
    legacy = old.staged_enum_unbounded(q)
    assert legacy['status'] == 'UNRESOLVED' and legacy['certificate']['kind'] == 'all_total_orders_fail'
    repaired = {mode: guarded.plan(q, mode, all_extensions_unknown) for mode in ['cegar', 'staged']}
    assert all(r['status'] == 'UNKNOWN' and r['min_edges'] is None and r['certificate'] is None for r in repaired.values())
    counterexample = dict(query=q, independently_safe_repair=repair['edges'], legacy=legacy, guarded=repaired)

    injections = []
    for row in plan_rows:
        for mode in ['cegar', 'staged']:
            trace = []
            def traced(query):
                trace.append(deepcopy(query['edges']))
                return detector.exact_summary(query)
            normal = guarded.plan(row['query'], mode, traced)
            for index in range(1, len(trace) + 1):
                calls = []
                def injected(query):
                    calls.append(deepcopy(query['edges']))
                    if len(calls) == index:
                        return dict(status='UNKNOWN', reason='TA1 injected call', call=index)
                    return detector.exact_summary(query)
                result = guarded.plan(row['query'], mode, injected)
                assert len(calls) >= index and result['status'] == 'UNKNOWN' and result['min_edges'] is None and result['certificate'] is None
                injections.append(dict(name=row['name'], mode=mode, at_call=index,
                                       nominal=normal['status'], injected_edges=calls[index-1], result=result))
    save(folder / 'unknown-solvers.json', solver_records)
    save(folder / 'unknown-counterexample.json', counterexample)
    save(folder / 'unknown-injections.json', injections)
    print(f'unknown boundary: {len(injections)} injected call positions passed', flush=True)
    return dict(solver_sites=len(solver_records), injected_positions=len(injections), counterexample='unknown-counterexample.json')


def regression_checks(folder, rows):
    records = []
    for i, row in enumerate(rows):
        outputs = {}
        for mode, fn in [('cegar', planner.cegar_plan), ('staged', planner.staged_enum_unbounded)]:
            old = fn(row['query'])
            new = guarded.plan(row['query'], mode)
            for key in ['status', 'min_edges', 'state']:
                assert old.get(key) == new.get(key), (row['name'], mode, key)
            if new['status'] == 'PLANNED':
                q = dict(row['query'], edges=row['query']['edges'] + new['extra_edges'])
                independent = me_oracle.topo_replay_oracle(q, max_orders=10000)
                assert independent['status'] == 'SAFE' and independent['state'] == new['state']
            else:
                independent = None
            outputs[mode] = dict(legacy=old, guarded=new, independent_returned_plan=independent)
        records.append(dict(name=row['name'], modes=outputs))
        if (i + 1) % 10 == 0:
            print(f'inherited planning regression {i+1}/{len(rows)}', flush=True)
    save(folder / 'regression.json', records)
    return dict(inherited_inputs=len(rows), mode_pairs=2 * len(rows), status_minimum_state_equal=True)


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else 'primary'
    inputs = dict(detection=cases.grammar() + cases.manual(), planning=cases.planning(),
                  reductions=cases.reductions(me_cases.make_subset_sum_query), arithmetic=cases.arithmetic(),
                  inherited_manual=me_cases.manual_cases(), inherited_planning=me_cases.generate_planning_suite())
    folder = freeze(stage, inputs)
    start = perf_counter()
    try:
        result = dict(detection=detector_checks(folder, inputs['detection']),
                      planning=planning_checks(folder, inputs['planning']),
                      reductions=reduction_checks(folder, inputs['reductions'], inputs['arithmetic']),
                      unknown=unknown_checks(folder, inputs['inherited_manual'], inputs['planning']),
                      regression=regression_checks(folder, inputs['inherited_planning']))
        result.update(status='pass', elapsed_seconds=perf_counter()-start)
        save(folder / 'summary.json', result)
        print(json.dumps(dict(status='pass', seconds=result['elapsed_seconds'])), flush=True)
    except Exception as exc:
        import traceback
        save(folder / 'failure.json', dict(type=type(exc).__name__, detail=str(exc), traceback=traceback.format_exc()))
        raise


if __name__ == '__main__':
    main()
