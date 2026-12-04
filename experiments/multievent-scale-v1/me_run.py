"""Freeze ME1, validate CB1 1,797 regression + 4 lifted controls, 24 manual witnesses, 4 ablations, 240 detection & 90 planning benchmarks."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
import traceback
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/multievent-scale-v1/2026-12-03'
PRIOR_SS1 = ROOT / 'results/servois2-synth-v1/2026-12-03'
PRIOR_CB1 = ROOT / 'results/c10-baseline-v1/2026-12-03'

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'experiments/active-entry-v1'))
from ae_support import read, save, encode, decode, key, sha

import me_cases
import me_oracle
import me_summary
import me_plan


def query_key(q):
    return key({k: q[k] for k in ('initial', 'history', 'proposals', 'edges')})


def collect_sources():
    prior_lock = read(PRIOR_SS1 / 'online-measured/plan.lock.json')
    paths = {ROOT / p for p in prior_lock['sources']}
    paths.update(p for p in HERE.iterdir() if p.is_file() and p.suffix in {'.py', '.md'})
    pending = [m for m in list(sys.modules.values()) if isinstance(m, ModuleType)]
    visited = set()
    while pending:
        m = pending.pop()
        if id(m) in visited:
            continue
        visited.add(id(m))
        loc = getattr(m, '__file__', None)
        if not loc:
            continue
        p = Path(loc).resolve()
        if ROOT / 'experiments' not in p.parents or p.suffix != '.py':
            continue
        paths.add(p)
        pending.extend(v for v in vars(m).values() if isinstance(v, ModuleType))
    return prior_lock, sorted(paths)


def freeze(stage, data):
    prior_lock, paths = collect_sources()
    receipt_path = PRIOR_SS1 / 'delivery-verification.json'
    receipt = read(receipt_path)
    mutable = {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}
    preserved = {p: h for p, h in receipt['artifacts'].items() if p not in mutable}
    preserved[receipt_path.relative_to(ROOT).as_posix()] = sha(receipt_path)
    for p, h in preserved.items():
        assert sha(ROOT / p) == h, p
    for p, h in prior_lock['dependency']['files'].items():
        assert sha(ROOT / prior_lock['dependency_path'] / p) == h, p

    folder = OUT / stage
    folder.mkdir(parents=True, exist_ok=False)
    save(folder / 'inputs.json', data)
    sources = {}
    for p in paths:
        rel = p.relative_to(ROOT)
        dest = folder / 'snapshot' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(p.read_bytes())
        sources[rel.as_posix()] = sha(p)

    save(folder / 'plan.lock.json', dict(
        created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        stage=stage,
        contract='HC2-M1-unbounded-same-value-binding-v1',
        sources=sources,
        preserved_count=len(preserved),
        prior_receipt_sha256=sha(receipt_path),
        inputs_sha256=sha(folder / 'inputs.json'),
        dependency_path=prior_lock['dependency_path'],
        dependency=prior_lock['dependency'],
        python=sys.version,
        executable=sys.executable,
    ))
    return folder


def verify_stage_lock(stage):
    folder = OUT / stage
    lock = read(folder / 'plan.lock.json')
    assert sha(folder / 'inputs.json') == lock['inputs_sha256']
    for p, h in lock['sources'].items():
        assert sha(ROOT / p) == sha(folder / 'snapshot' / p) == h, p
    for p, h in lock['dependency']['files'].items():
        assert sha(ROOT / lock['dependency_path'] / p) == h, p
    return folder, lock


def main():
    cb_inputs_path = PRIOR_CB1 / 'validated/inputs.json'
    cb_records_path = PRIOR_CB1 / 'validated/records.jsonl'
    cb_unique = read(cb_inputs_path)['unique']
    manual = me_cases.manual_cases()
    suite_c = me_cases.generate_detection_suite()
    suite_d = me_cases.generate_planning_suite()

    folder = freeze('validated', dict(
        cb1_inherited_count=len(cb_unique),
        cb1_inputs_sha256=sha(cb_inputs_path),
        cb1_records_sha256=sha(cb_records_path),
        manual_cases=manual,
        detection_suite_seed=me_cases.DETECT_SEED,
        detection_suite_count=len(suite_c),
        planning_suite_seed=me_cases.PLAN_SEED,
        planning_suite_count=len(suite_d),
    ))

    try:
        # 1. Cohort A: All 1,797 inherited CB1 queries (partitioned into A1 in-scope HC2-S1 vs A2 lifted k>5/p>3 controls)
        cb_rows = [decode(line) for line in cb_records_path.read_text(encoding='utf-8').splitlines()]
        assert len(cb_rows) == len(cb_unique) == 1797
        a1_count = 0
        a2_lifted = []
        a1_detector_calls = 0
        with (folder / 'cb1_regression.jsonl').open('w', encoding='utf-8') as log:
            for idx, (inp, row) in enumerate(zip(cb_unique, cb_rows)):
                q = inp['query']
                ref = row['reference']
                k = len(q['history']) + len(q['proposals'])
                p = len(q['proposals'])
                pl = me_plan.cegar_plan(q)
                det = me_summary.exact_summary(q)

                is_capped_control = (ref['base_label'] == 'UNKNOWN' and k > 5) or (ref['status'] == 'UNKNOWN' and p > 3)
                if is_capped_control:
                    bfs = me_summary.ideal_bfs(q)
                    smt = me_oracle.trace_smt_oracle(q, check_confluence=(k <= 8))
                    assert det['status'] == bfs['status'] == smt['status'], (idx, inp['name'], det['status'], bfs['status'], smt['status'])
                    if det['status'] == 'SAFE':
                        assert det['state'] == bfs['state'] == smt['state']
                    ver = me_oracle.verify_plan_optimality_independent(q, pl, oracle_fn=me_summary.ideal_bfs)
                    assert ver['verified']
                    lifted_entry = dict(
                        index=idx,
                        name=inp['name'],
                        origin=inp['origin'],
                        k=k,
                        p=p,
                        hc2_s1_base_label=ref['base_label'],
                        hc2_s1_plan_status=ref['status'],
                        hc2_m1_base_label=det['status'],
                        hc2_m1_plan_status=pl['status'],
                        hc2_m1_min_edges=pl['min_edges'],
                        verified_by=['exact_summary', 'ideal_bfs', 'trace_smt_oracle'],
                    )
                    a2_lifted.append(lifted_entry)
                    log.write(encode(dict(index=idx, cohort='A2_lifted', result=lifted_entry)) + '\n')
                else:
                    a1_count += 1
                    a1_detector_calls += pl['counts']['checks']
                    assert det['status'] == ref['base_label'], (idx, inp['name'], det['status'], ref['base_label'])
                    assert pl['status'] == ref['status'] and pl['min_edges'] == ref['min_edges'], (idx, inp['name'], pl, ref)
                    if pl['status'] == 'PLANNED':
                        chk = me_oracle.topo_replay_oracle(dict(q, edges=list(q['edges']) + pl['extra_edges']), max_orders=500)
                        assert chk['status'] == 'SAFE' and chk['state'] == pl['state']
                    log.write(encode(dict(index=idx, cohort='A1_in_scope', status=pl['status'],
                                          base_label=pl['base_label'], min_edges=pl['min_edges'],
                                          checks=pl['counts']['checks'])) + '\n')
        save(folder / 'a2_lifted_controls.json', a2_lifted)
        print(f'ME1 Cohort A done: A1={a1_count}, A2_lifted={len(a2_lifted)}', flush=True)

        # 2. Cohort B: 24 hand-crafted witnesses (B1-B5)
        manual_rows = []
        for idx, c in enumerate(manual):
            q = c['query']
            k = len(q['history']) + len(q['proposals'])
            re_res = me_summary.exact_summary(q)
            rp_res = me_summary.poly_summary(q)
            rb_res = me_summary.ideal_bfs(q)
            rs_res = me_oracle.trace_smt_oracle(q, check_confluence=(k <= 8))
            rt_res = me_oracle.topo_replay_oracle(q, max_orders=5000) if k <= 7 else dict(status='SKIPPED_K_GT_7')

            assert re_res['status'] == rb_res['status'] == rs_res['status'] == c['expected_detect'], (
                c['name'], re_res['status'], rb_res['status'], rs_res['status'], c['expected_detect']
            )
            if rt_res['status'] not in {'SKIPPED_K_GT_7', 'BUDGET_EXCEEDED'}:
                assert rt_res['status'] == c['expected_detect']
            if re_res['status'] == 'SAFE':
                assert re_res['state'] == rb_res['state'] == rs_res['state']
            assert rp_res['status'] == c['expected_poly'], (c['name'], rp_res['status'], c['expected_poly'])

            plan_out = None
            if 'expected_plan' in c:
                pl = me_plan.cegar_plan(q, capture=True)
                assert pl['status'] == c['expected_plan'] and pl['min_edges'] == c['expected_min_edges'], (c['name'], pl)
                ver = me_oracle.verify_plan_optimality_independent(
                    q, pl, oracle_fn=lambda qq: me_oracle.trace_smt_oracle(qq, check_confluence=False)
                )
                assert ver['verified']
                plan_out = dict(
                    status=pl['status'],
                    min_edges=pl['min_edges'],
                    extra_edges=pl['extra_edges'],
                    counts=pl['counts'],
                    certificate=pl['certificate'],
                    independent_verification=ver,
                )

            manual_rows.append(dict(
                index=idx,
                name=c['name'],
                group=c['group'],
                k=k,
                p=len(q['proposals']),
                exact_summary_status=re_res['status'],
                poly_summary_status=rp_res['status'],
                ideal_bfs_status=rb_res['status'],
                ideal_bfs_subsets=rb_res['work']['subsets'],
                trace_smt_status=rs_res['status'],
                trace_smt_calls=rs_res['smt_calls'],
                topo_replay_status=rt_res['status'],
                summary_stats=re_res['stats'],
                planning=plan_out,
            ))
        save(folder / 'manual_records.json', manual_rows)
        print(f'ME1 Cohort B done: {len(manual_rows)} manual witnesses verified', flush=True)

        # 3. Pre-declared 4 necessity ablations
        by_name = {c['name']: c['query'] for c in manual}
        ablation_specs = [
            ('ablate_drop_scheduled_overwrite_in_O_expr', 'b4_scheduled_noncausal_expr_overwrite_conflict', 'CONFLICT', 'SAFE'),
            ('ablate_min_ideal_only_in_O_step_free', 'b4_concurrent_binder_before_raw_conflict', 'CONFLICT', 'SAFE'),
            ('ablate_single_probe_only_in_O_takeover', 'b2_multiwrite_overlap_cancel_conflict', 'CONFLICT', 'SAFE'),
        ]
        ablation_rows = []
        for ab_name, w_name, exp_true, exp_ab in ablation_specs:
            wq = by_name[w_name]
            true_r = me_summary.exact_summary(wq)
            ab_r = me_summary.summary_assess(wq, True, ab_name)
            assert true_r['status'] == exp_true and ab_r['status'] == exp_ab, (ab_name, true_r['status'], ab_r['status'])
            ablation_rows.append(dict(
                ablation=ab_name,
                declared_witness=w_name,
                true_status=true_r['status'],
                ablated_status=ab_r['status'],
                defect_kind='unsound_false_safe',
            ))
        w_comp = by_name['b5_cross_component_parent_shortcut']
        global_pl = me_plan.cegar_plan(w_comp)
        split_pl = me_plan.naive_component_split_plan(w_comp)
        assert global_pl['status'] == split_pl['status'] == 'PLANNED'
        assert global_pl['min_edges'] == 1 and split_pl['min_edges'] == 2
        ablation_rows.append(dict(
            ablation='ablate_naive_component_split_in_plan',
            declared_witness='b5_cross_component_parent_shortcut',
            true_min_edges=global_pl['min_edges'],
            true_extra_edges=global_pl['extra_edges'],
            ablated_min_edges=split_pl['min_edges'],
            ablated_extra_edges=split_pl['extra_edges'],
            defect_kind='suboptimal_extra_edges',
        ))
        save(folder / 'ablations.json', ablation_rows)
        print('ME1 4 ablations verified', flush=True)

        # 4. Cohort C: 240 Stratified Multi-Event Detection Queries (k in {6, 8, 12, 16, 24, 32})
        c_rows = []
        c_counts = Counter()
        tier_stats = {}
        for idx, item in enumerate(suite_c):
            q = item['query']
            k = item['tier_k']
            regime = item['regime']
            re_res = me_summary.exact_summary(q)
            rp_res = me_summary.poly_summary(q)
            b2k_res = me_summary.bitmask_2k(q, max_k=16)
            bfs_res = me_summary.ideal_bfs(q, max_ideals=50000)

            # Independent non-factorial trace_smt_oracle on ALL 240 queries across k in {6, 8, 12, 16, 24, 32}!
            smt_res = me_oracle.trace_smt_oracle(q, check_confluence=(k <= 8))

            assert re_res['status'] in {'SAFE', 'CONFLICT'}
            if rp_res['status'] != 'UNKNOWN_GUARD':
                assert rp_res['status'] == re_res['status']
                c_counts['poly_direct_decided'] += 1
            else:
                c_counts['poly_unknown_guard'] += 1

            if b2k_res['status'] != 'BUDGET_EXCEEDED':
                assert b2k_res['status'] == re_res['status']
                if re_res['status'] == 'SAFE':
                    assert b2k_res['state'] == re_res['state']
                c_counts['bitmask_2k_completed'] += 1
            else:
                c_counts['bitmask_2k_budget_exceeded'] += 1

            if bfs_res['status'] != 'BUDGET_EXCEEDED':
                assert bfs_res['status'] == re_res['status']
                if re_res['status'] == 'SAFE':
                    assert bfs_res['state'] == re_res['state']
                c_counts['ideal_bfs_completed'] += 1
            else:
                c_counts['ideal_bfs_budget_exceeded'] += 1

            if smt_res['status'] != 'STRATIFIED_SKIP':
                assert smt_res['status'] == re_res['status'], (item['name'], smt_res['status'], re_res['status'])
                if re_res['status'] == 'SAFE':
                    assert smt_res['state'] == re_res['state']
                c_counts['trace_smt_verified'] += 1

            tkey = f'k{k}_{regime}'
            ts = tier_stats.setdefault(tkey, Counter())
            ts['total'] += 1
            ts['status_' + re_res['status']] += 1
            ts['poly_decided'] += int(rp_res['status'] != 'UNKNOWN_GUARD')
            ts['bfs_completed'] += int(bfs_res['status'] != 'BUDGET_EXCEEDED')
            ts['bfs_budget_exceeded'] += int(bfs_res['status'] == 'BUDGET_EXCEEDED')
            ts['max_bfs_subsets'] = max(ts['max_bfs_subsets'], bfs_res['work']['subsets'])

            c_rows.append(dict(
                index=idx,
                name=item['name'],
                tier_k=k,
                regime=regime,
                status=re_res['status'],
                poly_status=rp_res['status'],
                bitmask_2k_status=b2k_res['status'],
                bitmask_2k_subsets=b2k_res['work']['subsets'],
                ideal_bfs_status=bfs_res['status'],
                ideal_bfs_subsets=bfs_res['work']['subsets'],
                trace_smt_status=smt_res['status'],
                summary_stats=re_res['stats'],
            ))
            if (idx + 1) % 40 == 0:
                print(f'ME1 Cohort C [{idx + 1}/240] tier k={k} done', flush=True)
        save(folder / 'detection_records.json', c_rows)

        # 5. Cohort D: 90 Multi-Proposal Planning Queries (p in {4, 5, 6})
        d_rows = []
        d_counts = Counter()
        d_by_p = {}
        for idx, item in enumerate(suite_d):
            q = item['query']
            p_cnt = item['proposals_count']
            cegar_res = me_plan.cegar_plan(q)
            staged_res = me_plan.staged_enum_unbounded(q, max_checks=1500)

            # Zero-trust independent verification on ALL 90 queries
            ver = me_oracle.verify_plan_optimality_independent(q, cegar_res, oracle_fn=me_summary.ideal_bfs)
            assert ver['verified']
            if cegar_res['status'] == 'PLANNED':
                smt_acc = me_oracle.trace_smt_oracle(dict(q, edges=list(q['edges']) + cegar_res['extra_edges']), check_confluence=False)
                assert smt_acc['status'] == 'SAFE' and smt_acc['state'] == cegar_res['state']

            # Full reference edge-subset enumeration cross-check on all p = 4 queries
            ref_enum_out = None
            if p_cnt == 4:
                ref4 = me_oracle.ref_edge_enum_unbounded(q, oracle_fn=me_summary.ideal_bfs)
                assert ref4['status'] == cegar_res['status'] and ref4['min_edges'] == cegar_res['min_edges']
                ref_enum_out = dict(status=ref4['status'], min_edges=ref4['min_edges'], posets_checked=ref4['posets_checked'])
                d_counts['p4_full_ref_enum_verified'] += 1

            if staged_res['status'] != 'BUDGET_EXCEEDED':
                assert staged_res['status'] == cegar_res['status'] and staged_res['min_edges'] == cegar_res['min_edges']
                d_counts['staged_completed'] += 1
            else:
                d_counts['staged_budget_exceeded'] += 1

            ps = d_by_p.setdefault(f'p{p_cnt}', Counter())
            ps['total'] += 1
            ps['status_' + cegar_res['status']] += 1
            ps['cegar_checks'] += cegar_res['counts']['checks']
            ps['staged_checks'] += staged_res['counts']['checks']
            ps['staged_budget_exceeded'] += int(staged_res['status'] == 'BUDGET_EXCEEDED')

            d_rows.append(dict(
                index=idx,
                name=item['name'],
                proposals_count=p_cnt,
                total_events=item['total_events'],
                cegar_status=cegar_res['status'],
                base_label=cegar_res['base_label'],
                min_edges=cegar_res['min_edges'],
                extra_edges=cegar_res['extra_edges'],
                cegar_counts=cegar_res['counts'],
                cegar_certificate=cegar_res['certificate'],
                staged_status=staged_res['status'],
                staged_counts=staged_res['counts'],
                independent_verification=ver,
                p4_ref_enum=ref_enum_out,
            ))
            if (idx + 1) % 30 == 0:
                print(f'ME1 Cohort D [{idx + 1}/90] p={p_cnt} done', flush=True)
        save(folder / 'planning_records.json', d_rows)

        summary = dict(
            status='pass',
            contract='HC2-M1-unbounded-same-value-binding-v1',
            cohort_a_cb1=dict(
                total=len(cb_unique),
                a1_in_scope_exact_match=a1_count,
                a1_cegar_detector_calls=a1_detector_calls,
                a2_lifted_controls=len(a2_lifted),
            ),
            cohort_b_manual=dict(
                total=len(manual_rows),
                all_matched_oracles=True,
                poly_direct_decided=sum(r['poly_summary_status'] != 'UNKNOWN_GUARD' for r in manual_rows),
                poly_unknown_guard=sum(r['poly_summary_status'] == 'UNKNOWN_GUARD' for r in manual_rows),
                b5_planning_verified=sum(r['planning'] is not None for r in manual_rows),
            ),
            ablations_verified=len(ablation_rows),
            cohort_c_detection=dict(
                total=len(c_rows),
                counts=dict(c_counts),
                by_tier_regime={k: dict(v) for k, v in tier_stats.items()},
            ),
            cohort_d_planning=dict(
                total=len(d_rows),
                counts=dict(d_counts),
                by_proposals={k: dict(v) for k, v in d_by_p.items()},
            ),
        )
        save(folder / 'summary.json', summary)
        print('ME1_VALIDATED_OK', encode(summary), flush=True)
    except Exception as exc:
        save(folder / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc()))
        raise


if __name__ == '__main__':
    main()
