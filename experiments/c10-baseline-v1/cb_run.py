"""Freeze CB1, validate generic O1-O4 baseline, run ablations, replay actual calls, and prepare Servois2 catalog."""
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from itertools import combinations
from pathlib import Path
import sys
import traceback
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/c10-baseline-v1/2026-12-03'
PRIOR = ROOT / 'results/necessity-baseline-v1/2026-12-03'

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'experiments/necessity-baseline-v1'))
sys.path.insert(0, str(ROOT / 'experiments/active-entry-v1'))
sys.path.insert(0, str(ROOT / 'experiments/servois2-history-v1'))

from ae_support import bs2, read, save, encode, decode, key, sha, exact, oc1
import ae_rules
import nb_search
import cb_rules
from cb_cases import manual
from sh_bridge import Compiler, OutsideDomain
from sh_support import prefix_reference

MODES = ['oc1', 'nb1_prereq', 'ae1_c10', 'generic_c10']
EARLY_AE1_CERTS = {
    'final_effect_contradiction',
    'forced_definition_cycle',
    'necessary_order_cycle',
    'generalized_binding_order_cycle',
    'different_free_assignments_before_binding',
    'live_binding_values_disagree',
    'invariant_binding_entry_mismatch',
    'conditioned_binding_entry_exclusion',
    'joint_atomic_entry_exclusion',
    'live_binding_entry_exclusion',
}
ABLATION_WITNESSES = {
    'ignore_restorer_in_O3': 'w_restorer_splits_free_epochs',
    'ignore_restorer_in_O4': 'w_restorer_avoids_entry_obligation',
    'ignore_intra_raw_retirement_in_O2': 'w_intra_raw_retirement_needed',
    'ignore_binder_observation_in_O4': 'w_binder_retires_dual_frontier',
    'exclude_if_any_binder_fails_in_O4': 'w_two_binders_one_observes_raw',
}


def query_key(q):
    return key({k: q[k] for k in ('initial', 'history', 'proposals', 'edges')})


def run_mode(q, mode, capture=False):
    if mode == 'oc1': return oc1.search(q, 'combined', capture)
    if mode == 'nb1_prereq': return nb_search.search(q, capture)
    if mode == 'ae1_c10': return ae_rules.search(q, 'active', capture)
    if mode == 'generic_c10': return cb_rules.search(q, capture, 'none')
    raise ValueError(mode)


def collect_sources():
    prior = read(PRIOR / 'validated/plan.lock.json')
    paths = {ROOT / p for p in prior['sources']}
    paths.update(p for p in HERE.iterdir() if p.suffix in {'.py', '.md'})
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
    return prior, sorted(paths)


def freeze(stage, data):
    prior, paths = collect_sources()
    receipt = read(PRIOR / 'delivery-verification.json')
    preserved = {p: h for p, h in receipt['artifacts'].items()
                 if p not in {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}}
    preserved[(PRIOR / 'delivery-verification.json').relative_to(ROOT).as_posix()] = sha(PRIOR / 'delivery-verification.json')
    for p, h in {**prior['sources'], **preserved}.items():
        assert sha(ROOT / p) == h, p
    for p, h in prior['dependency']['files'].items():
        assert sha(ROOT / prior['dependency_path'] / p) == h, p
    lit_dir = ROOT / 'study/c10-overlap-2026-12-03'
    evidence = {}
    for item in read(lit_dir / 'local-sources.json').values():
        assert sha(ROOT / item['path']) == item['sha256'], item['path']
        evidence[item['path']] = item['sha256']
    for p in sorted(lit_dir.rglob('*')):
        if p.is_file(): evidence[p.relative_to(ROOT).as_posix()] = sha(p)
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
        sources=sources,
        preserved_count=len(preserved),
        prior_receipt_sha256=sha(PRIOR / 'delivery-verification.json'),
        evidence=evidence,
        inputs_sha256=sha(folder / 'inputs.json'),
        dependency_path=prior['dependency_path'],
        dependency=prior['dependency'],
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


def corpus():
    nb_inputs = PRIOR / 'validated/inputs.json'
    inherited = [dict(origin='NB1', name=r['name'], query=r['query']) for r in read(nb_inputs)['unique']]
    added = [dict(origin='CB1_manual', **r) for r in manual()]
    entries = inherited + added
    unique, mapping, seen = [], [], {}
    for row in entries:
        k = query_key(row['query'])
        if k not in seen:
            seen[k] = len(unique)
            unique.append(row)
        mapping.append(seen[k])
    old_keys = {query_key(r['query']) for r in inherited}
    new_distinct = sum(query_key(r['query']) not in old_keys for r in unique)
    assert len(inherited) == 1781 and len(added) == 16 and new_distinct == 16 and len(unique) == 1797
    return dict(
        entries=entries,
        unique=unique,
        mapping=mapping,
        modes=MODES,
        ablations=cb_rules.ABLATIONS[1:],
        source_hashes={nb_inputs.relative_to(ROOT).as_posix(): sha(nb_inputs)},
    )


def validate():
    data = corpus()
    folder = freeze('validated', data)
    records = []
    counts = Counter()
    statuses = Counter()
    cert_counts = {m: Counter() for m in MODES}
    coverage = Counter()
    try:
        with (folder / 'records.jsonl').open('w', encoding='utf-8') as log:
            for index, item in enumerate(data['unique']):
                q = item['query']
                reference = exact(q)
                results = {m: run_mode(q, m, True) for m in MODES}
                for m, r in results.items():
                    assert all(r[k] == reference[k] for k in ['status', 'base_label', 'min_edges']), (index, m, r, reference)
                    if r['status'] == 'PLANNED':
                        accepted = bs2.independent(dict(q, edges=q['edges'] + r['extra_edges']))
                        assert accepted['status'] == 'SAFE' and accepted['state'] == r['state'], (index, m)
                        counts['accepted_plans_rechecked'] += 1
                    counts[m + '_detector_calls'] += r['counts']['checks']
                    ck = (r['certificate'] or {}).get('kind', 'none')
                    cert_counts[m][ck] += 1
                ae_ck = (results['ae1_c10']['certificate'] or {}).get('kind', 'none')
                gen_ck = (results['generic_c10']['certificate'] or {}).get('kind', 'none')
                if ae_ck != 'none' and ae_ck != 'all_total_orders_fail':
                    # Every direct exclusion certificate in AE1 (including C4-C7, C8, C9, N2, C10) must be directly excluded by generic O1-O4 without search fallback.
                    assert gen_ck != 'none' and gen_ck != 'all_total_orders_fail', (index, item['name'], ae_ck, gen_ck)
                    assert results['generic_c10']['counts']['checks'] == 1, (index, item['name'], results['generic_c10']['counts'])
                    coverage['ae1_direct_exclusions_total'] += 1
                    coverage['ae1_direct_exclusions_covered'] += 1
                    if ae_ck in {'different_free_assignments_before_binding', 'live_binding_values_disagree'}:
                        assert gen_ck == 'free_frontier_values_disagree', (index, ae_ck, gen_ck)
                        coverage['c9_c10_value_disagree_covered_by_O3'] += 1
                    if ae_ck == 'live_binding_entry_exclusion':
                        assert gen_ck == 'transition_entry_exclusion', (index, ae_ck, gen_ck)
                        coverage['c10_entry_exclusion_covered_by_O4'] += 1
                if gen_ck != 'none' and gen_ck != 'all_total_orders_fail' and ae_ck in {'none', 'all_total_orders_fail'}:
                    coverage['generic_extra_direct_exclusions_over_ae1'] += 1
                statuses[reference['status']] += 1
                counts['reference_edge_attempts'] += len(reference['attempts'])
                row = dict(index=index, source=item, reference=reference, results=results)
                records.append(row)
                log.write(encode(row) + '\n')
                if index % 250 == 0:
                    log.flush()
                    print(f'CB1 validated {index + 1}/{len(data["unique"])}', flush=True)
            log.flush()

        by_name = {r['source']['name']: r for r in records if r['source']['origin'] == 'CB1_manual'}
        for entry in manual():
            rec = by_name[entry['name']]
            for k, v in entry['expected'].items():
                assert rec['reference'][k] == v, (entry['name'], k, rec['reference'][k], v)
        assert by_name['w_nontransitive_free_vs_entry']['results']['generic_c10']['certificate']['kind'] == 'free_frontier_values_disagree'
        assert by_name['w_nontransitive_free_vs_entry']['results']['ae1_c10']['certificate']['kind'] == 'all_total_orders_fail'
        assert by_name['two_binders_both_wrong_entry']['results']['generic_c10']['certificate']['kind'] == 'transition_entry_exclusion'
        assert by_name['two_binders_two_raw_disagree']['results']['generic_c10']['certificate']['kind'] == 'free_frontier_values_disagree'
        assert by_name['ordered_chain_two_binders_first_wrong']['results']['generic_c10']['certificate']['kind'] == 'transition_entry_exclusion'

        ablation_rows = []
        planned_rows = [r for r in records if r['reference']['status'] == 'PLANNED']
        for ab_name, expected_witness in ABLATION_WITNESSES.items():
            false_rejections = []
            for r in planned_rows:
                ab_res = cb_rules.search(r['source']['query'], False, ab_name)
                if ab_res['status'] != 'PLANNED':
                    false_rejections.append(dict(
                        index=r['index'],
                        origin=r['source']['origin'],
                        name=r['source']['name'],
                        true_min_edges=r['reference']['min_edges'],
                        ablation_status=ab_res['status'],
                        ablation_certificate=ab_res['certificate'],
                    ))
            witness_names = {w['name'] for w in false_rejections}
            assert expected_witness in witness_names, (ab_name, expected_witness, witness_names)
            ablation_rows.append(dict(
                ablation=ab_name,
                declared_witness=expected_witness,
                planned_inputs_checked=len(planned_rows),
                false_rejections_count=len(false_rejections),
                false_rejections=false_rejections,
            ))
        save(folder / 'ablation.json', ablation_rows)

        summary = dict(
            status='pass',
            unique_inputs=len(records),
            inherited_inputs=1781,
            new_distinct=16,
            modes=MODES,
            comparisons=len(records) * len(MODES),
            statuses=dict(statuses),
            counts=dict(counts),
            coverage=dict(coverage),
            certificates={m: dict(cert_counts[m]) for m in MODES},
            ablations=[dict(ablation=r['ablation'], declared_witness=r['declared_witness'],
                            false_rejections_count=r['false_rejections_count']) for r in ablation_rows],
        )
        save(folder / 'summary.json', summary)
        print(encode(summary), flush=True)
    except Exception as exc:
        save(folder / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc(), completed=len(records)))
        raise


def opportunities():
    val_folder, _ = verify_stage_lock('validated')
    assert read(val_folder / 'summary.json')['status'] == 'pass'
    hist_path = ROOT / 'results/order-constraints-v1/2026-12-02/observed/inputs.json'
    po_plans_path = ROOT / 'results/protocol-opportunities-v1/2026-12-03/validated-final/plans.json'
    po_uses_path = ROOT / 'results/protocol-opportunities-v1/2026-12-03/validated-final/uses.json'
    nh_prep_path = ROOT / 'results/n2-host-v1/2026-12-03/prepared/fixtures.json'
    nh_45_path = ROOT / 'results/n2-host-v1/2026-12-03/native/blender-4.5.15-windows-x64/summary.json'
    nh_52_path = ROOT / 'results/n2-host-v1/2026-12-03/native/blender-5.2.3-windows-x64/summary.json'
    source_files = [hist_path, po_plans_path, po_uses_path, nh_prep_path, nh_45_path, nh_52_path]
    folder = freeze('opportunities', dict(
        source_hashes={p.relative_to(ROOT).as_posix(): sha(p) for p in source_files},
        modes=MODES,
        scope='Offline replay of all 340 historical calls, PO1 120 plans, and NH1 52 native rounds; zero added queries',
    ))
    try:
        cache = {}
        def eval_query(q):
            k = query_key(q)
            if k not in cache:
                ref = exact(q)
                res = {m: run_mode(q, m, True) for m in MODES}
                for m, r in res.items():
                    assert all(r[f] == ref[f] for f in ['status', 'base_label', 'min_edges'])
                    if r['status'] == 'PLANNED':
                        chk = bs2.independent(dict(q, edges=q['edges'] + r['extra_edges']))
                        assert chk['status'] == 'SAFE' and chk['state'] == r['state']
                cache[k] = dict(query=q, reference=ref, results=res)
            return k, cache[k]

        # 1. 340 historical calls (123 unique)
        hist_data = read(hist_path)
        hist_rows = [eval_query(r['query']) for r in hist_data['records']]
        hist_summary = {}
        for scope in ['all', 'previous_actual', 'hc2_native']:
            uses = [u for u in hist_data['uses'] if scope == 'all' or u['source'] == scope]
            idxs = {u['index'] for u in uses}
            hist_summary[scope] = dict(
                calls=len(uses),
                unique_inputs=len(idxs),
                checks={m: sum(hist_rows[u['index']][1]['results'][m]['counts']['checks'] for u in uses) for m in MODES},
                ae1_c10_exclusions=sum((hist_rows[u['index']][1]['results']['ae1_c10']['certificate'] or {}).get('kind')
                                       in {'live_binding_values_disagree', 'live_binding_entry_exclusion'} for u in uses),
                generic_o3_o4_exclusions=sum((hist_rows[u['index']][1]['results']['generic_c10']['certificate'] or {}).get('kind')
                                             in {'free_frontier_values_disagree', 'transition_entry_exclusion'} for u in uses),
            )

        # 2. PO1 120 planning calls (36 unique: 114 main workflow + 6 targeted control)
        po_plans = read(po_plans_path)
        po_uses = read(po_uses_path)
        po_eval = [eval_query(p['query']) for p in po_plans]
        po_summary = {}
        for group in ['scripted_workflow', 'targeted_control']:
            uses = [u for u in po_uses if u['group'] == group]
            idxs = {u['index'] for u in uses}
            po_summary[group] = dict(
                plan_calls=len(uses),
                unique_plans=len(idxs),
                checks={m: sum(po_eval[u['index']][1]['results'][m]['counts']['checks'] for u in uses) for m in MODES},
                ae1_c10_exclusions=sum((po_eval[u['index']][1]['results']['ae1_c10']['certificate'] or {}).get('kind')
                                       in {'live_binding_values_disagree', 'live_binding_entry_exclusion'} for u in uses),
                generic_o3_exclusions=sum((po_eval[u['index']][1]['results']['generic_c10']['certificate'] or {}).get('kind')
                                          == 'free_frontier_values_disagree' for u in uses),
                generic_o4_exclusions=sum((po_eval[u['index']][1]['results']['generic_c10']['certificate'] or {}).get('kind')
                                          == 'transition_entry_exclusion' for u in uses),
            )

        # 3. NH1 52 native Blender rounds across 24 sessions (2 versions x 2 modes x 6 cases; 9 unique root queries)
        nh_fixtures = {f['case']['name']: f['case']['group'] for f in read(nh_prep_path)}
        nh_calls = []
        for bpath in [nh_45_path, nh_52_path]:
            bdata = read(bpath)
            for sess in bdata['sessions']:
                group = nh_fixtures[sess['name']]
                for r_idx, plan in enumerate(sess['plans']):
                    _, evaluated = eval_query(plan['query'])
                    nh_calls.append(dict(
                        host=bpath.parent.name,
                        session_mode=sess['mode'],
                        task=sess['name'],
                        group=group,
                        round_index=r_idx + 1,
                        evaluated=evaluated,
                    ))
        assert len(nh_calls) == 52
        nh_summary = {}
        for group in ['scripted_workflow', 'targeted_control']:
            uses = [c for c in nh_calls if c['group'] == group]
            uniq = {query_key(c['evaluated']['query']) for c in uses}
            nh_summary[group] = dict(
                native_round_plans=len(uses),
                unique_root_queries=len(uniq),
                checks={m: sum(c['evaluated']['results'][m]['counts']['checks'] for c in uses) for m in MODES},
                ae1_c10_exclusions=sum((c['evaluated']['results']['ae1_c10']['certificate'] or {}).get('kind')
                                       in {'live_binding_values_disagree', 'live_binding_entry_exclusion'} for c in uses),
                generic_o3_o4_exclusions=sum((c['evaluated']['results']['generic_c10']['certificate'] or {}).get('kind')
                                             in {'free_frontier_values_disagree', 'transition_entry_exclusion'} for c in uses),
            )

        save(folder / 'unique_evaluated.json', list(cache.values()))
        summary = dict(
            status='pass',
            total_unique_queries_evaluated=len(cache),
            mode_comparisons=len(cache) * len(MODES),
            historical_340=hist_summary,
            po1_120=po_summary,
            nh1_52=nh_summary,
        )
        save(folder / 'summary.json', summary)
        print(encode(summary), flush=True)
    except Exception as exc:
        save(folder / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc()))
        raise


def prepare_servois2():
    val_folder, _ = verify_stage_lock('validated')
    assert read(val_folder / 'summary.json')['status'] == 'pass'
    entries = manual()
    oracle = bs2.oracle
    queries, records, catalogs, domain_rejections = [], [], [], []
    seen = {}

    def register_query(name, origin, q):
        k = query_key(q)
        if k in seen: return seen[k]
        c = Compiler(q)
        ref = bs2.independent(q)
        cand = bs2.model.assess(**q)
        assert cand['status'] == ref['status'] and ref['status'] in {'SAFE', 'CONFLICT'}
        if ref['status'] == 'SAFE': assert cand['state'] == ref['state']
        prefixes = []
        author_calls = 0
        for prefix, enabled in c.prefixes():
            pref_ref = prefix_reference(c, prefix, oracle)
            checks = c.checks(enabled)
            author_calls += len(checks)
            prefixes.append(dict(prefix=list(prefix), enabled=list(enabled), reference=pref_ref, check_count=len(checks)))
        idx = len(queries)
        seen[k] = idx
        queries.append(dict(index=idx, name=name, origin=origin, query=q))
        records.append(dict(index=idx, name=name, reference=ref, prefixes=prefixes, author_calls=author_calls))
        return idx

    def relation_sig(c):
        return tuple((k, tuple(sorted(c.relation[k]))) for k in c.ids)

    for entry in entries:
        q = entry['query']
        if not entry['servois2_in_domain']:
            try:
                Compiler(q)
                raise AssertionError(f'Expected OutsideDomain for {entry["name"]}')
            except OutsideDomain as exc:
                domain_rejections.append(dict(name=entry['name'], reason=str(exc), hc2=exact(q)['base_label']))
            continue
        ids = [e['id'] for e in q['proposals']]
        options = [(a, b) for a in ids for b in ids if a != b and [a, b] not in q['edges']]
        reps = []; pos = {}; attempts = []
        for size in range(len(options) + 1):
            for chosen in combinations(options, size):
                extra = [list(e) for e in chosen]
                trial = dict(q, edges=q['edges'] + extra)
                try:
                    c = Compiler(trial)
                except OutsideDomain as exc:
                    assert str(exc) == 'execution cycle', str(exc)
                    attempts.append(dict(extra_edges=extra, status='UNSCHEDULABLE'))
                    continue
                sig = relation_sig(c)
                if sig not in pos:
                    q_idx = register_query(f'{entry["name"]}__rep{len(reps):02d}', 'cb1_catalog', trial)
                    pos[sig] = len(reps)
                    reps.append(dict(input_index=q_idx, extra_edges=extra, min_edges=size))
                attempts.append(dict(extra_edges=extra, status='REPRESENTED', representative=pos[sig]))
        ref_plan = exact(q)
        catalogs.append(dict(
            root=dict(name=entry['name'], query=q),
            reference=dict(status=ref_plan['status'], base_label=ref_plan['base_label'],
                           min_edges=ref_plan['min_edges'],
                           state=ref_plan.get('state')),
            representatives=reps,
            attempts_count=len(attempts),
        ))

    by_name = {e['name']: e['query'] for e in entries}
    ablations = [
        dict(name='ablation_no_retire_binder_dual', origin='cb1_bridge_ablation', policy='no_retirement',
             query=dict(by_name['w_binder_retires_dual_frontier'],
                        edges=by_name['w_binder_retires_dual_frontier']['edges'] + [['r1', 'r2']]),
             expected='SAFE', expected_ablation='CONFLICT'),
        dict(name='ablation_no_retire_intra_raw', origin='cb1_bridge_ablation', policy='no_retirement',
             query=dict(by_name['w_intra_raw_retirement_needed'],
                        edges=by_name['w_intra_raw_retirement_needed']['edges'] + [['p', 'r'], ['r', 'q']]),
             expected='SAFE', expected_ablation='CONFLICT'),
        dict(name='ablation_order_as_obs_frontier', origin='cb1_bridge_ablation', policy='order_as_observation',
             query=deepcopy(by_name['execution_edge_does_not_retire_frontier']),
             expected='CONFLICT', expected_ablation='SAFE'),
        dict(name='ablation_order_as_obs_two_binders', origin='cb1_bridge_ablation', policy='order_as_observation',
             query=dict(by_name['two_binders_both_wrong_entry'], edges=[['w', 'b1'], ['b1', 'b2']]),
             expected='CONFLICT', expected_ablation='SAFE'),
    ]

    folder = freeze('servois2-prepared', dict(
        manual_entries=len(entries),
        in_domain_roots=len(catalogs),
        out_of_domain_controls=len(domain_rejections),
        unique_queries=len(queries),
        ablations=len(ablations),
    ))
    save(folder / 'queries.json', queries)
    save(folder / 'records.json', records)
    save(folder / 'catalogs.json', catalogs)
    save(folder / 'ablations.json', ablations)
    save(folder / 'domain_rejections.json', domain_rejections)
    summary = dict(
        status='pass',
        in_domain_roots=len(catalogs),
        out_of_domain_controls=len(domain_rejections),
        unique_queries=len(queries),
        expected_prefixes=sum(len(r['prefixes']) for r in records),
        expected_author_calls=sum(r['author_calls'] for r in records),
        ablations=len(ablations),
    )
    save(folder / 'summary.json', summary)
    print(encode(summary), flush=True)


if __name__ == '__main__':
    cmd = sys.argv[1]
    {'validate': validate, 'opportunities': opportunities, 'prepare-servois2': prepare_servois2}[cmd]()
