"""Independent paired full-query timing session for CB1 across full corpus and PO1 main trajectories."""
import random
from statistics import median
import sys
from time import perf_counter_ns
import traceback

from cb_run import ROOT, OUT, MODES, read, save, encode, decode, sha, run_mode, freeze, verify_stage_lock

CORPUS_REPEATS = 3
CORPUS_SEED = 2026120311
PO1_REPEATS = 5
PO1_SEED = 2026120312


def measure():
    val_folder, _ = verify_stage_lock('validated')
    assert read(val_folder / 'summary.json')['status'] == 'pass'
    rows = [decode(s) for s in (val_folder / 'records.jsonl').read_text(encoding='utf-8').splitlines()]

    po_plans_path = ROOT / 'results/protocol-opportunities-v1/2026-12-03/validated-final/plans.json'
    po_uses_path = ROOT / 'results/protocol-opportunities-v1/2026-12-03/validated-final/uses.json'
    po_plans = read(po_plans_path)
    po_uses = read(po_uses_path)
    trajectories = {}
    for u in po_uses:
        if u['group'] == 'scripted_workflow':
            trajectories.setdefault(u['name'], []).append(u)
    assert len(trajectories) == 48

    folder = freeze('measured', dict(
        validated_summary_sha256=sha(val_folder / 'summary.json'),
        validated_records_sha256=sha(val_folder / 'records.jsonl'),
        po1_plans_sha256=sha(po_plans_path),
        po1_uses_sha256=sha(po_uses_path),
        modes=MODES,
        corpus_repeats=CORPUS_REPEATS,
        corpus_seed=CORPUS_SEED,
        po1_repeats=PO1_REPEATS,
        po1_seed=PO1_SEED,
        scope='Full planning cost per query/trajectory; excludes reference oracle and disk I/O',
    ))

    try:
        # Warmup
        for m in MODES:
            run_mode(rows[0]['source']['query'], m)

        rng = random.Random(CORPUS_SEED)
        corpus_times = {(r['index'], m): [] for r in rows for m in MODES}
        with (folder / 'corpus_samples.jsonl').open('w', encoding='utf-8') as log:
            for rep in range(CORPUS_REPEATS):
                for r in rows:
                    q = r['source']['query']
                    modes = list(MODES)
                    rng.shuffle(modes)
                    for m in modes:
                        t0 = perf_counter_ns()
                        res = run_mode(q, m)
                        elapsed = perf_counter_ns() - t0
                        exp = r['results'][m]
                        assert all(res[k] == exp[k] for k in ['status', 'min_edges', 'base_label', 'extra_edges', 'counts'])
                        assert (res['certificate'] or {}).get('kind') == (exp['certificate'] or {}).get('kind')
                        corpus_times[(r['index'], m)].append(elapsed)
                        log.write(encode(dict(index=r['index'], repeat=rep, mode=m, ns=elapsed)) + '\n')
                    if r['index'] % 300 == 0:
                        log.flush()
                        print(f'CB1 corpus timing rep {rep + 1}: {r["index"] + 1}/{len(rows)}', flush=True)
                log.flush()

        paired_corpus = []
        for r in rows:
            med = {m: median(corpus_times[(r['index'], m)]) for m in MODES}
            ae_ck = (r['results']['ae1_c10']['certificate'] or {}).get('kind', 'none')
            gen_ck = (r['results']['generic_c10']['certificate'] or {}).get('kind', 'none')
            paired_corpus.append(dict(
                index=r['index'],
                origin=r['source']['origin'],
                status=r['reference']['status'],
                ae1_certificate=ae_ck,
                generic_certificate=gen_ck,
                median_ns=med,
                ratios=dict(
                    generic_vs_ae1=med['generic_c10'] / med['ae1_c10'],
                    generic_vs_nb1=med['generic_c10'] / med['nb1_prereq'],
                    ae1_vs_nb1=med['ae1_c10'] / med['nb1_prereq'],
                    generic_vs_oc1=med['generic_c10'] / med['oc1'],
                ),
            ))
        save(folder / 'corpus_paired.json', paired_corpus)

        def summarize_group(items):
            return dict(
                inputs=len(items),
                median_ms={m: median(p['median_ns'][m] for p in items) / 1e6 for m in MODES},
                ratios={
                    rk: dict(
                        paired_median=median(p['ratios'][rk] for p in items),
                        slower=sum(p['ratios'][rk] > 1.0 for p in items),
                    )
                    for rk in ['generic_vs_ae1', 'generic_vs_nb1', 'ae1_vs_nb1', 'generic_vs_oc1']
                },
            )

        corpus_groups = {
            'all': summarize_group(paired_corpus),
            'PLANNED': summarize_group([p for p in paired_corpus if p['status'] == 'PLANNED']),
            'UNRESOLVED': summarize_group([p for p in paired_corpus if p['status'] == 'UNRESOLVED']),
            'c10_excluded_in_ae1': summarize_group([p for p in paired_corpus if p['ae1_certificate'] in {'live_binding_values_disagree', 'live_binding_entry_exclusion'}]),
            'o3_disagree_in_generic': summarize_group([p for p in paired_corpus if p['generic_certificate'] == 'free_frontier_values_disagree']),
            'o4_entry_in_generic': summarize_group([p for p in paired_corpus if p['generic_certificate'] == 'transition_entry_exclusion']),
            'cb1_manual_new': summarize_group([p for p in paired_corpus if p['origin'] == 'CB1_manual']),
        }

        # PO1 48 main workflow trajectories
        rng_po = random.Random(PO1_SEED)
        po_expected = {}
        for idx, p in enumerate(po_plans):
            po_expected[idx] = {m: run_mode(p['query'], m) for m in MODES}

        po_times = {(name, m): [] for name in trajectories for m in MODES}
        with (folder / 'po1_samples.jsonl').open('w', encoding='utf-8') as log:
            for name, current in trajectories.items():
                for rep in range(PO1_REPEATS):
                    modes = list(MODES)
                    rng_po.shuffle(modes)
                    for m in modes:
                        t0 = perf_counter_ns()
                        res_list = [run_mode(po_plans[u['index']]['query'], m) for u in current]
                        elapsed = perf_counter_ns() - t0
                        for u, res in zip(current, res_list):
                            exp = po_expected[u['index']][m]
                            assert all(res[k] == exp[k] for k in ['status', 'min_edges', 'base_label', 'extra_edges', 'counts'])
                        po_times[(name, m)].append(elapsed)
                        log.write(encode(dict(name=name, task=current[0]['task'], repeat=rep, mode=m, ns=elapsed)) + '\n')
                log.flush()

        paired_po1 = []
        for name, current in trajectories.items():
            med = {m: median(po_times[(name, m)]) for m in MODES}
            paired_po1.append(dict(
                name=name,
                task=current[0]['task'],
                median_ns=med,
                ratios=dict(
                    generic_vs_ae1=med['generic_c10'] / med['ae1_c10'],
                    generic_vs_nb1=med['generic_c10'] / med['nb1_prereq'],
                    ae1_vs_nb1=med['ae1_c10'] / med['nb1_prereq'],
                    generic_vs_oc1=med['generic_c10'] / med['oc1'],
                ),
            ))
        save(folder / 'po1_paired.json', paired_po1)

        po1_groups = {
            'all_48_workflows': summarize_group(paired_po1),
            'local_revisions_then_link_6': summarize_group([p for p in paired_po1 if p['task'] == 'local_revisions_then_link']),
        }

        summary = dict(
            status='pass',
            corpus_inputs=len(rows),
            corpus_samples=len(rows) * CORPUS_REPEATS * len(MODES),
            corpus_groups=corpus_groups,
            po1_workflows=len(paired_po1),
            po1_trajectory_replays=len(paired_po1) * PO1_REPEATS * len(MODES),
            po1_planner_calls=sum(len(v) for v in trajectories.values()) * PO1_REPEATS * len(MODES),
            po1_groups=po1_groups,
        )
        save(folder / 'summary.json', summary)
        print(encode(summary), flush=True)
    except Exception as exc:
        save(folder / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc()))
        raise


if __name__ == '__main__':
    measure()
