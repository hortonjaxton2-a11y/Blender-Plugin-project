"""Independent randomized paired timing session for ME1 multi-event detection (k=6..32) and planning (p=4..6)."""
from pathlib import Path
import random
from statistics import median
import sys
from time import perf_counter_ns
import traceback

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'experiments/active-entry-v1'))
from ae_support import read, save, encode

import me_cases
import me_summary
import me_plan
from me_run import freeze, verify_stage_lock

REPEATS = 3
TIMING_SEED = 2026120357
DETECT_MODES = ['bitmask_2k', 'ideal_bfs', 'poly_summary', 'exact_summary']
PLAN_MODES = ['staged_enum', 'cegar_plan']


def run_detect_mode(q, mode):
    if mode == 'bitmask_2k':
        return me_summary.bitmask_2k(q, max_k=16)
    if mode == 'ideal_bfs':
        return me_summary.ideal_bfs(q, max_ideals=50000)
    if mode == 'poly_summary':
        return me_summary.poly_summary(q)
    if mode == 'exact_summary':
        return me_summary.exact_summary(q)
    raise ValueError(mode)


def run_plan_mode(q, mode):
    if mode == 'staged_enum':
        return me_plan.staged_enum_unbounded(q, max_checks=1500)
    if mode == 'cegar_plan':
        return me_plan.cegar_plan(q)
    raise ValueError(mode)


def main():
    val_folder, _ = verify_stage_lock('validated')
    assert read(val_folder / 'summary.json')['status'] == 'pass'

    suite_c = me_cases.generate_detection_suite()
    suite_d = me_cases.generate_planning_suite()
    val_c = read(val_folder / 'detection_records.json')
    val_d = read(val_folder / 'planning_records.json')

    folder = freeze('measured', dict(
        repeats=REPEATS,
        timing_seed=TIMING_SEED,
        detect_modes=DETECT_MODES,
        plan_modes=PLAN_MODES,
        detect_queries=len(suite_c),
        plan_queries=len(suite_d),
    ))

    try:
        # Warmup
        for m in DETECT_MODES:
            run_detect_mode(suite_c[0]['query'], m)
        for m in PLAN_MODES:
            run_plan_mode(suite_d[0]['query'], m)

        rng = random.Random(TIMING_SEED)

        # 1. Detection paired timing (240 queries x 3 repeats x runnable modes)
        det_times = {(i, m): [] for i in range(len(suite_c)) for m in DETECT_MODES}
        det_statuses = {}
        det_samples = 0
        with (folder / 'detect_samples.jsonl').open('w', encoding='utf-8') as log:
            for rep in range(REPEATS):
                for idx, item in enumerate(suite_c):
                    q = item['query']
                    k = item['tier_k']
                    # Skip repeating guaranteed 50k-budget-exceeded BFS or k>16 bitmask?
                    # For bitmask_2k, k>16 returns immediately (<1us) with BUDGET_EXCEEDED; for ideal_bfs, skip re-running >50k blowups on repeats >0?
                    # Better: run k<=16 on all 4 modes; for k>=24, run poly_summary, exact_summary, and ideal_bfs with max_ideals=50000 on rep 0, and if rep 0 hit BUDGET_EXCEEDED record budget_exceeded cleanly so total wall time stays bounded!
                    modes = list(DETECT_MODES)
                    rng.shuffle(modes)
                    for m in modes:
                        if m == 'bitmask_2k' and k > 16:
                            det_statuses[(idx, m)] = 'BUDGET_EXCEEDED'
                            continue
                        if m == 'ideal_bfs' and rep > 0 and det_statuses.get((idx, m)) == 'BUDGET_EXCEEDED':
                            continue
                        t0 = perf_counter_ns()
                        res = run_detect_mode(q, m)
                        elapsed = perf_counter_ns() - t0
                        st = res['status']
                        det_statuses[(idx, m)] = st
                        if st not in {'BUDGET_EXCEEDED', 'UNKNOWN_GUARD'}:
                            assert st == val_c[idx]['status']
                        det_times[(idx, m)].append(elapsed)
                        det_samples += 1
                        log.write(encode(dict(index=idx, tier_k=k, regime=item['regime'], repeat=rep, mode=m, status=st, ns=elapsed)) + '\n')
                log.flush()
                print(f'ME1 detect timing repeat {rep + 1}/{REPEATS} done', flush=True)

        det_paired = []
        for idx, item in enumerate(suite_c):
            meds = {
                m: (median(det_times[(idx, m)]) if det_statuses[(idx, m)] != 'BUDGET_EXCEEDED' else None)
                for m in DETECT_MODES
            }
            budget_ns = {
                m: (det_times[(idx, m)][0] if det_statuses[(idx, m)] == 'BUDGET_EXCEEDED' and det_times[(idx, m)] else None)
                for m in DETECT_MODES
            }
            ratios = dict(
                poly_vs_exact=meds['poly_summary'] / meds['exact_summary'],
                exact_vs_bfs=(meds['exact_summary'] / meds['ideal_bfs']) if meds['ideal_bfs'] else None,
                exact_vs_bitmask=(meds['exact_summary'] / meds['bitmask_2k']) if meds['bitmask_2k'] else None,
                bfs_vs_bitmask=(meds['ideal_bfs'] / meds['bitmask_2k']) if (meds['ideal_bfs'] and meds['bitmask_2k']) else None,
            )
            det_paired.append(dict(
                index=idx,
                name=item['name'],
                tier_k=item['tier_k'],
                regime=item['regime'],
                statuses={m: det_statuses[(idx, m)] for m in DETECT_MODES},
                median_ns=meds,
                budget_exceeded_ns=budget_ns,
                ratios=ratios,
            ))
        save(folder / 'detect_paired.json', det_paired)

        det_by_tier = {}
        for k in [6, 8, 12, 16, 24, 32]:
            for reg in ['R_session', 'R_concurrent']:
                sub = [p for p in det_paired if p['tier_k'] == k and p['regime'] == reg]
                completed_bfs = [p for p in sub if p['median_ns']['ideal_bfs'] is not None]
                completed_b2k = [p for p in sub if p['median_ns']['bitmask_2k'] is not None]
                det_by_tier[f'k{k}_{reg}'] = dict(
                    queries=len(sub),
                    bfs_completed=len(completed_bfs),
                    bfs_budget_exceeded=len(sub) - len(completed_bfs),
                    median_us=dict(
                        poly_summary=median(p['median_ns']['poly_summary'] for p in sub) / 1e3,
                        exact_summary=median(p['median_ns']['exact_summary'] for p in sub) / 1e3,
                        ideal_bfs=(median(p['median_ns']['ideal_bfs'] for p in completed_bfs) / 1e3) if completed_bfs else None,
                        bitmask_2k=(median(p['median_ns']['bitmask_2k'] for p in completed_b2k) / 1e3) if completed_b2k else None,
                    ),
                    median_ratios=dict(
                        exact_vs_bfs=median(p['ratios']['exact_vs_bfs'] for p in completed_bfs) if completed_bfs else None,
                        exact_vs_bitmask=median(p['ratios']['exact_vs_bitmask'] for p in completed_b2k) if completed_b2k else None,
                    ),
                )

        # 2. Planning paired timing (90 queries x 3 repeats x 2 modes)
        plan_times = {(i, m): [] for i in range(len(suite_d)) for m in PLAN_MODES}
        plan_statuses = {}
        plan_samples = 0
        with (folder / 'plan_samples.jsonl').open('w', encoding='utf-8') as log:
            for rep in range(REPEATS):
                for idx, item in enumerate(suite_d):
                    q = item['query']
                    modes = list(PLAN_MODES)
                    rng.shuffle(modes)
                    for m in modes:
                        if m == 'staged_enum' and rep > 0 and plan_statuses.get((idx, m)) == 'BUDGET_EXCEEDED':
                            continue
                        t0 = perf_counter_ns()
                        res = run_plan_mode(q, m)
                        elapsed = perf_counter_ns() - t0
                        st = res['status']
                        plan_statuses[(idx, m)] = st
                        if st != 'BUDGET_EXCEEDED':
                            assert st == val_d[idx]['cegar_status'] and res['min_edges'] == val_d[idx]['min_edges']
                        plan_times[(idx, m)].append(elapsed)
                        plan_samples += 1
                        log.write(encode(dict(index=idx, proposals_count=item['proposals_count'], repeat=rep, mode=m, status=st, ns=elapsed)) + '\n')
                log.flush()
                print(f'ME1 plan timing repeat {rep + 1}/{REPEATS} done', flush=True)

        plan_paired = []
        for idx, item in enumerate(suite_d):
            c_med = median(plan_times[(idx, 'cegar_plan')])
            s_done = (plan_statuses[(idx, 'staged_enum')] != 'BUDGET_EXCEEDED')
            s_med = median(plan_times[(idx, 'staged_enum')]) if s_done else None
            s_bns = plan_times[(idx, 'staged_enum')][0] if not s_done else None
            plan_paired.append(dict(
                index=idx,
                name=item['name'],
                proposals_count=item['proposals_count'],
                cegar_status=val_d[idx]['cegar_status'],
                staged_status=plan_statuses[(idx, 'staged_enum')],
                median_ns=dict(cegar_plan=c_med, staged_enum=s_med),
                staged_budget_exceeded_ns=s_bns,
                ratio_cegar_vs_staged=(c_med / s_med) if s_med else None,
            ))
        save(folder / 'plan_paired.json', plan_paired)

        plan_by_p = {}
        for p_cnt in [4, 5, 6]:
            sub = [p for p in plan_paired if p['proposals_count'] == p_cnt]
            s_comp = [p for p in sub if p['median_ns']['staged_enum'] is not None]
            # Also compute median ratio on non-trivial CONFLICT base queries (where search actually occurs!)
            nontriv = [p for idx_p, p in enumerate(sub) if val_d[p['index']]['base_label'] == 'CONFLICT' and p['median_ns']['staged_enum'] is not None]
            plan_by_p[f'p{p_cnt}'] = dict(
                queries=len(sub),
                staged_completed=len(s_comp),
                staged_budget_exceeded=len(sub) - len(s_comp),
                cegar_median_us=median(p['median_ns']['cegar_plan'] for p in sub) / 1e3,
                staged_completed_median_us=(median(p['median_ns']['staged_enum'] for p in s_comp) / 1e3) if s_comp else None,
                ratio_all_completed=median(p['ratio_cegar_vs_staged'] for p in s_comp) if s_comp else None,
                ratio_conflict_base_completed=median(p['ratio_cegar_vs_staged'] for p in nontriv) if nontriv else None,
            )

        summary = dict(
            status='pass',
            detect_samples=det_samples,
            plan_samples=plan_samples,
            detect_by_tier_regime=det_by_tier,
            plan_by_proposals=plan_by_p,
        )
        save(folder / 'summary.json', summary)
        print('ME1_MEASURED_OK', encode(summary), flush=True)
    except Exception as exc:
        save(folder / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc()))
        raise


if __name__ == '__main__':
    main()
