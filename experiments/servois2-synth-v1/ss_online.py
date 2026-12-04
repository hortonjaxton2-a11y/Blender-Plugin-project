"""Online evaluation, coverage/fallback accounting, structural boundary verification, and paired timing for SS1."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
import random
from statistics import median
import sys
from time import perf_counter_ns
import traceback
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/servois2-synth-v1/2026-12-03'
PRIOR = ROOT / 'results/c10-baseline-v1/2026-12-03'

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'experiments/c10-baseline-v1'))
sys.path.insert(0, str(ROOT / 'experiments/necessity-baseline-v1'))
sys.path.insert(0, str(ROOT / 'experiments/active-entry-v1'))

from ae_support import bs2, read, save, encode, sha, exact
import nb_search
import cb_rules
from ss_eval import parse_sexp, eval_ast, generate_instances, structural_boundaries, SEED

REPEATS = 5
TIMING_SEED = 2026120322
ONLINE_MODES = ['nb1_prereq', 'generic_c10', 'synth_atomic_hybrid', 'synth_domain_hybrid', 'synth_domain_pure']


def freeze_win(stage, data):
    prior_lock = read(PRIOR / 'validated/plan.lock.json')
    prior_receipt = read(PRIOR / 'delivery-verification.json')
    mutable = {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}
    for p, h in prior_receipt['artifacts'].items():
        if p not in mutable:
            assert sha(ROOT / p) == h, p
    for p, h in prior_lock['dependency']['files'].items():
        assert sha(ROOT / prior_lock['dependency_path'] / p) == h, p

    paths = {ROOT / p for p in prior_lock['sources']}
    paths.update(p for p in HERE.iterdir() if p.is_file() and p.suffix in {'.py', '.md'})
    pending = [m for m in list(sys.modules.values()) if isinstance(m, ModuleType)]
    visited = set()
    while pending:
        m = pending.pop()
        if id(m) in visited: continue
        visited.add(id(m))
        loc = getattr(m, '__file__', None)
        if not loc: continue
        p = Path(loc).resolve()
        if ROOT / 'experiments' not in p.parents or p.suffix != '.py': continue
        paths.add(p)
        pending.extend(v for v in vars(m).values() if isinstance(v, ModuleType))

    folder = OUT / stage
    folder.mkdir(parents=True, exist_ok=False)
    save(folder / 'inputs.json', data)
    sources = {}
    for p in sorted(paths):
        rel = p.relative_to(ROOT)
        dest = folder / 'snapshot' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(p.read_bytes())
        sources[rel.as_posix()] = sha(p)
    save(folder / 'plan.lock.json', dict(
        created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        stage=stage,
        sources=sources,
        inputs_sha256=sha(folder / 'inputs.json'),
        synthesized_summary_sha256=sha(OUT / 'synthesized-final/summary.json'),
        synthesized_records_sha256=sha(OUT / 'synthesized-final/records.json'),
        prior_receipt_sha256=sha(PRIOR / 'delivery-verification.json'),
        dependency_path=prior_lock['dependency_path'],
        dependency=prior_lock['dependency'],
        python=sys.version,
        executable=sys.executable,
    ))
    return folder


def main():
    synth_folder = OUT / 'synthesized-final'
    assert read(synth_folder / 'summary.json')['status'] == 'pass'
    synth_records = read(synth_folder / 'records.json')

    # Select canonical poke2 synthesized condition per (task, grammar)
    compiled = {}
    for r in synth_records:
        if r['heuristic'] == 'poke2':
            compiled[(r['task'], r['grammar'])] = dict(
                phi_str=r['phi'],
                phi_tilde_str=r['phi_tilde'],
                phi_ast=parse_sexp(r['phi']),
                phi_tilde_ast=parse_sexp(r['phi_tilde']),
                complete=r['complete_phi'],
            )

    instances = generate_instances()
    boundaries = structural_boundaries()
    folder = freeze_win('online-measured', dict(
        seed=SEED,
        timing_seed=TIMING_SEED,
        repeats=REPEATS,
        instances_count=len(instances),
        structural_boundaries_count=len(boundaries),
    ))

    try:
        def truth_bool(inst, search_result):
            if inst['target_kind'] == 'unordered_safe':
                return search_result['base_label'] == 'SAFE'
            return search_result['status'] == 'PLANNED'

        def eval_synth_pure(inst, grammar):
            entry = compiled[(inst['task'], grammar)]
            if eval_ast(entry['phi_ast'], inst['env']):
                return True, 'PHI'
            if eval_ast(entry['phi_tilde_ast'], inst['env']):
                return False, 'PHI_TILDE'
            return None, 'UNKNOWN_INCOMPLETE'

        def eval_synth_hybrid(inst, grammar):
            decided, source = eval_synth_pure(inst, grammar)
            if decided is not None:
                return decided, source
            res = cb_rules.search(inst['query'], False, 'none')
            return truth_bool(inst, res), 'FALLBACK_GENERIC_C10'

        eval_rows = []
        coverage = {g: Counter() for g in ['G_atomic', 'G_domain']}
        by_task = {}
        for inst in instances:
            q = inst['query']
            ref = exact(q)
            nb_res = nb_search.search(q, True)
            gen_res = cb_rules.search(q, True, 'none')
            assert all(nb_res[k] == ref[k] for k in ['status', 'base_label', 'min_edges'])
            assert all(gen_res[k] == ref[k] for k in ['status', 'base_label', 'min_edges'])
            expected_ok = truth_bool(inst, ref)

            outcomes = {}
            for g in ['G_atomic', 'G_domain']:
                pure_val, pure_src = eval_synth_pure(inst, g)
                if pure_val is not None:
                    # Theorem 1 soundness check on concrete rational instance: zero false decisions allowed!
                    assert pure_val == expected_ok, (inst['index'], inst['task'], g, pure_val, expected_ok)
                hyb_val, hyb_src = eval_synth_hybrid(inst, g)
                assert hyb_val == expected_ok
                coverage[g][pure_src] += 1
                by_task.setdefault((inst['task'], g), Counter())[pure_src] += 1
                outcomes[g] = dict(pure_decision=pure_val, pure_source=pure_src, hybrid_decision=hyb_val, hybrid_source=hyb_src)

            eval_rows.append(dict(
                index=inst['index'],
                task=inst['task'],
                target_kind=inst['target_kind'],
                expected_ok=expected_ok,
                reference_status=ref['status'],
                reference_base_label=ref['base_label'],
                generic_c10_checks=gen_res['counts']['checks'],
                nb1_prereq_checks=nb_res['counts']['checks'],
                synth_outcomes=outcomes,
            ))
        save(folder / 'evaluations.json', eval_rows)

        # Verify 3 structural multi-event boundary cases
        boundary_rows = []
        for b in boundaries:
            ref = exact(b['query'])
            gen = cb_rules.search(b['query'], True, 'none')
            assert ref['status'] == gen['status'] == b['expected_status'], (b['name'], ref, gen)
            pair_statuses = []
            props = b['query']['proposals']
            if not b['query']['history'] and len(props) == 3:
                for i in range(3):
                    for j in range(i + 1, 3):
                        sub_q = dict(b['query'], proposals=[props[i], props[j]], edges=[])
                        pair_statuses.append(dict(pair=[props[i]['id'], props[j]['id']], status=bs2.independent(sub_q)['status']))
            boundary_rows.append(dict(
                name=b['name'],
                reason=b['reason'],
                expected_status=b['expected_status'],
                reference_status=ref['status'],
                generic_c10_status=gen['status'],
                generic_c10_certificate=(gen['certificate'] or {}).get('kind', 'none'),
                generic_c10_checks=gen['counts']['checks'],
                pairwise_initial_statuses=pair_statuses,
            ))
        assert all(p['status'] == 'SAFE' for p in boundary_rows[0]['pairwise_initial_statuses'])
        save(folder / 'structural_boundaries.json', boundary_rows)

        # Paired timing session (5 repeats, shuffled mode order)
        def run_online_mode(inst, m):
            if m == 'nb1_prereq':
                return truth_bool(inst, nb_search.search(inst['query']))
            if m == 'generic_c10':
                return truth_bool(inst, cb_rules.search(inst['query']))
            if m == 'synth_atomic_hybrid':
                return eval_synth_hybrid(inst, 'G_atomic')[0]
            if m == 'synth_domain_hybrid':
                return eval_synth_hybrid(inst, 'G_domain')[0]
            if m == 'synth_domain_pure':
                return eval_synth_pure(inst, 'G_domain')[0]
            raise ValueError(m)

        for m in ONLINE_MODES:
            run_online_mode(instances[0], m)

        rng = random.Random(TIMING_SEED)
        times = {(inst['index'], m): [] for inst in instances for m in ONLINE_MODES}
        with (folder / 'timing_samples.jsonl').open('w', encoding='utf-8') as log:
            for rep in range(REPEATS):
                for inst in instances:
                    modes = list(ONLINE_MODES)
                    rng.shuffle(modes)
                    exp_ok = eval_rows[inst['index']]['expected_ok']
                    for m in modes:
                        t0 = perf_counter_ns()
                        ans = run_online_mode(inst, m)
                        elapsed = perf_counter_ns() - t0
                        if ans is not None:
                            assert ans == exp_ok
                        times[(inst['index'], m)].append(elapsed)
                        log.write(encode(dict(index=inst['index'], task=inst['task'], repeat=rep, mode=m, ns=elapsed)) + '\n')
                log.flush()

        paired = []
        for inst in instances:
            med = {m: median(times[(inst['index'], m)]) for m in ONLINE_MODES}
            paired.append(dict(
                index=inst['index'],
                task=inst['task'],
                median_ns=med,
                ratios=dict(
                    synth_atomic_hybrid_vs_generic=med['synth_atomic_hybrid'] / med['generic_c10'],
                    synth_domain_hybrid_vs_generic=med['synth_domain_hybrid'] / med['generic_c10'],
                    generic_vs_nb1=med['generic_c10'] / med['nb1_prereq'],
                ),
            ))
        save(folder / 'paired.json', paired)

        task_summaries = {}
        for task in sorted({inst['task'] for inst in instances}):
            sub = [p for p in paired if p['task'] == task]
            task_summaries[task] = dict(
                instances=len(sub),
                atomic_coverage=dict(by_task[(task, 'G_atomic')]),
                domain_coverage=dict(by_task[(task, 'G_domain')]),
                median_us={m: median(p['median_ns'][m] for p in sub) / 1e3 for m in ONLINE_MODES},
            )

        summary = dict(
            status='pass',
            instances=len(instances),
            structural_boundaries=len(boundary_rows),
            timing_samples=len(instances) * REPEATS * len(ONLINE_MODES),
            false_decisions=0,
            overall_coverage={
                g: dict(
                    decided_phi=coverage[g]['PHI'],
                    decided_phi_tilde=coverage[g]['PHI_TILDE'],
                    unknown_fallback=coverage[g]['UNKNOWN_INCOMPLETE'],
                    direct_coverage_rate=(coverage[g]['PHI'] + coverage[g]['PHI_TILDE']) / len(instances),
                )
                for g in ['G_atomic', 'G_domain']
            },
            overall_median_us={m: median(p['median_ns'][m] for p in paired) / 1e3 for m in ONLINE_MODES},
            overall_ratios={
                rk: median(p['ratios'][rk] for p in paired)
                for rk in ['synth_atomic_hybrid_vs_generic', 'synth_domain_hybrid_vs_generic', 'generic_vs_nb1']
            },
            by_task=task_summaries,
        )
        save(folder / 'summary.json', summary)
        print(encode(summary), flush=True)
    except Exception as exc:
        save(folder / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc()))
        raise


if __name__ == '__main__':
    main()
