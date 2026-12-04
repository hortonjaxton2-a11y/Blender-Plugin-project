"""Read-only reconstruction and hash verification of CB1 delivery; --seal writes receipt."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
import re
import sys
from urllib.parse import unquote

from cb_run import ROOT, HERE, OUT, PRIOR, MODES, ABLATION_WITNESSES, read, save, decode, query_key, sha


def main(seal=False):
    # 1. Verify prior NB1 receipt and all 9,684 preserved artifacts + backups
    prior_receipt_path = PRIOR / 'delivery-verification.json'
    prior_receipt = read(prior_receipt_path)
    mutable = {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}
    backups = {
        '.research/STATE.md': ROOT / '.research/verification/STATE-before-2026-12-03-cb1-rev53.md',
        'study/research-progress-2026-11-24.md': ROOT / '.research/verification/plan-before-2026-12-03-cb1-rev53.md',
    }
    for rel, bpath in backups.items():
        assert sha(bpath) == prior_receipt['artifacts'][rel], rel
    preserved = {p: h for p, h in prior_receipt['artifacts'].items() if p not in mutable}
    preserved[prior_receipt_path.relative_to(ROOT).as_posix()] = sha(prior_receipt_path)
    for p, h in preserved.items():
        assert sha(ROOT / p) == h, p

    # 2. Verify all 5 CB1 stage locks and snapshots
    stages = ['validated', 'opportunities', 'servois2-prepared', 'measured', 'servois2-verified-final']
    all_sources = set()
    for st in stages:
        folder = OUT / st
        lock = read(folder / 'plan.lock.json')
        assert sha(folder / 'inputs.json') == lock['inputs_sha256'], st
        for p, h in lock['sources'].items():
            assert sha(ROOT / p) == sha(folder / 'snapshot' / p) == h, (st, p)
            all_sources.add(p)
        if 'dependency' in lock:
            for p, h in lock['dependency']['files'].items():
                assert sha(ROOT / lock['dependency_path'] / p) == h, (st, p)

    # Verify preserved first WSL attempt failure record
    first_attempt = OUT / 'servois2-verified/failure.json'
    assert first_attempt.exists() and read(first_attempt)['completed'] == 0
    assert sha(first_attempt) == read(OUT / 'servois2-verified-final/plan.lock.json')['prior_attempt_failure_sha256']

    # 3. Reconstruct validated counts from records.jsonl
    val = OUT / 'validated'
    val_summary = read(val / 'summary.json')
    val_inputs = read(val / 'inputs.json')
    rows = [decode(s) for s in (val / 'records.jsonl').read_text(encoding='utf-8').splitlines()]
    assert val_summary['status'] == 'pass' and not (val / 'failure.json').exists()
    assert len(rows) == len(val_inputs['unique']) == 1797
    assert len({query_key(r['source']['query']) for r in rows}) == 1797

    counts = Counter()
    statuses = Counter()
    certs = {m: Counter() for m in MODES}
    coverage = Counter()
    for idx, (item, row) in enumerate(zip(val_inputs['unique'], rows)):
        assert row['index'] == idx and row['source'] == item
        ref = row['reference']
        statuses[ref['status']] += 1
        counts['reference_edge_attempts'] += len(ref['attempts'])
        for m in MODES:
            res = row['results'][m]
            assert all(res[k] == ref[k] for k in ['status', 'base_label', 'min_edges'])
            if res['status'] == 'PLANNED':
                assert res['min_edges'] == len(res['extra_edges'])
                counts['accepted_plans_rechecked'] += 1
            counts[m + '_detector_calls'] += res['counts']['checks']
            certs[m][(res['certificate'] or {}).get('kind', 'none')] += 1
        ae_ck = (row['results']['ae1_c10']['certificate'] or {}).get('kind', 'none')
        gen_ck = (row['results']['generic_c10']['certificate'] or {}).get('kind', 'none')
        if ae_ck not in {'none', 'all_total_orders_fail'}:
            assert gen_ck not in {'none', 'all_total_orders_fail'}
            assert row['results']['generic_c10']['counts']['checks'] == 1
            coverage['ae1_direct_exclusions_total'] += 1
            coverage['ae1_direct_exclusions_covered'] += 1
            if ae_ck in {'different_free_assignments_before_binding', 'live_binding_values_disagree'}:
                assert gen_ck == 'free_frontier_values_disagree'
                coverage['c9_c10_value_disagree_covered_by_O3'] += 1
            if ae_ck == 'live_binding_entry_exclusion':
                assert gen_ck == 'transition_entry_exclusion'
                coverage['c10_entry_exclusion_covered_by_O4'] += 1
        if gen_ck not in {'none', 'all_total_orders_fail'} and ae_ck in {'none', 'all_total_orders_fail'}:
            coverage['generic_extra_direct_exclusions_over_ae1'] += 1

    assert dict(counts) == val_summary['counts']
    assert dict(statuses) == val_summary['statuses']
    assert dict(coverage) == val_summary['coverage']
    assert {m: dict(certs[m]) for m in MODES} == val_summary['certificates']
    assert coverage['ae1_direct_exclusions_covered'] == coverage['ae1_direct_exclusions_total'] == 942

    # 4. Verify 5 obligation ablations
    ablations = read(val / 'ablation.json')
    assert len(ablations) == 5
    for ab in ablations:
        expected_w = ABLATION_WITNESSES[ab['ablation']]
        assert ab['declared_witness'] == expected_w and ab['false_rejections_count'] == len(ab['false_rejections']) >= 1
        assert expected_w in {w['name'] for w in ab['false_rejections']}

    # 5. Verify opportunities, measured, and servois2-verified-final summaries
    opp_summary = read(OUT / 'opportunities/summary.json')
    assert opp_summary['status'] == 'pass' and not (OUT / 'opportunities/failure.json').exists()
    assert opp_summary['historical_340']['all']['ae1_c10_exclusions'] == 0
    assert opp_summary['po1_120']['scripted_workflow']['ae1_c10_exclusions'] == 0
    assert opp_summary['nh1_52']['scripted_workflow']['ae1_c10_exclusions'] == 0

    meas_summary = read(OUT / 'measured/summary.json')
    assert meas_summary['status'] == 'pass' and not (OUT / 'measured/failure.json').exists()
    assert meas_summary['corpus_samples'] == 1797 * 3 * 4 == 21564
    assert meas_summary['po1_trajectory_replays'] == 48 * 5 * 4 == 960

    sv_summary = read(OUT / 'servois2-verified-final/summary.json')
    sv_records = read(OUT / 'servois2-verified-final/records.json')
    sv_planning = read(OUT / 'servois2-verified-final/planning.json')
    sv_ablations = read(OUT / 'servois2-verified-final/ablations.json')
    assert sv_summary['status'] == 'pass' and not (OUT / 'servois2-verified-final/failure.json').exists()
    assert len(sv_records) == sv_summary['inputs'] == 148
    assert len(sv_planning) == sv_summary['planning_roots'] == 14
    assert len(sv_ablations) == sv_summary['ablations'] == 4
    assert sv_summary['author_calls'] == sum(r['author_calls'] for r in sv_records) == 1102
    assert sv_summary['author_nonvacuity_sat'] == 1124

    # 6. Verify literature sources, rendered pages, STATE, master plan, and Markdown links
    lit_dir = ROOT / 'study/c10-overlap-2026-12-03'
    local_sources = read(lit_dir / 'local-sources.json')
    for item in local_sources.values():
        assert sha(ROOT / item['path']) == item['sha256'], item['path']
    rendered_pages = list((lit_dir / 'pages').glob('*.png'))
    assert len(rendered_pages) == 15

    state_text = (ROOT / '.research/STATE.md').read_text(encoding='utf-8')
    assert '- revision：54' in state_text and '2026-12-03（CB1）' in state_text
    branches = lambda t: [line for line in t.splitlines() if line.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
    assert branches(state_text) == branches(backups['.research/STATE.md'].read_text(encoding='utf-8'))

    plan_text = (ROOT / 'study/research-progress-2026-11-24.md').read_text(encoding='utf-8')
    assert all(re.search(r'^- \[ \] \*\*' + p + r'：', plan_text, re.M) for p in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9'])

    docs = [
        ROOT / 'study/research-progress-2026-12-03-c10-baseline.md',
        lit_dir / 'CLAIM_AUDIT.md',
        HERE / 'README.md',
        HERE / 'PROTOCOL.md',
        HERE / 'PROOF_OBLIGATIONS.md',
        HERE / 'RUN_NOTES.md',
    ]
    receipt_dest = OUT / 'delivery-verification.json'
    links = 0
    for doc in docs:
        for target in re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if re.match(r'^[a-zA-Z]+:', target) or target.startswith('#'):
                continue
            dest = (doc.parent / unquote(target.split('#')[0])).resolve()
            if dest == receipt_dest and not dest.exists():
                continue
            assert dest.exists(), (doc, target)
            links += 1
        for img in re.findall(r'!\[[^\]]*\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if re.match(r'^[a-zA-Z]+:', img):
                continue
            assert (doc.parent / unquote(img)).resolve().exists(), (doc, img)

    artifacts = dict(preserved)
    collect = []
    for st in stages + ['servois2-verified']:
        collect.extend(p for p in (OUT / st).rglob('*') if p.is_file())
    collect.extend(p for p in HERE.iterdir() if p.is_file() and p.suffix in {'.py', '.md'})
    collect.extend(p for p in lit_dir.rglob('*') if p.is_file())
    collect.extend(ROOT / p for p in all_sources)
    collect.extend(docs)
    collect.extend(backups.values())
    collect.extend([ROOT / '.research/STATE.md', ROOT / 'study/research-progress-2026-11-24.md'])
    for p in collect:
        artifacts[p.relative_to(ROOT).as_posix()] = sha(p)

    result = dict(
        status='pass',
        audited_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        unique_inputs=len(rows),
        new_distinct=16,
        comparisons=len(rows) * len(MODES),
        coverage=dict(coverage),
        counts=dict(counts),
        servois2_inputs=sv_summary['inputs'],
        servois2_author_calls=sv_summary['author_calls'],
        servois2_nonvacuity_sat=sv_summary['author_nonvacuity_sat'],
        corpus_timing_samples=meas_summary['corpus_samples'],
        po1_trajectory_replays=meas_summary['po1_trajectory_replays'],
        source_files=len(all_sources),
        prior_preserved=len(preserved),
        literature_visual_pages=len(rendered_pages),
        local_links=links,
        scope='Full CB1 record reconstruction and SHA-256 verification; no rerun of experiments',
        audit_source='Added after execution and sealed in delivery-verification.json',
        artifacts=artifacts,
    )
    if seal:
        assert not receipt_dest.exists(), 'delivery-verification.json already sealed'
        save(receipt_dest, result)
    elif receipt_dest.exists():
        prev = read(receipt_dest)
        for p, h in prev['artifacts'].items():
            if p not in mutable:
                assert sha(ROOT / p) == h, p
    print({k: len(v) if k == 'artifacts' else v for k, v in result.items()}, flush=True)


if __name__ == '__main__':
    main('--seal' in sys.argv)
