"""Read-only reconstruction and SHA-256 verification of SS1 delivery; --seal writes receipt."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
import re
from statistics import median
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/servois2-synth-v1/2026-12-03'
PRIOR = ROOT / 'results/c10-baseline-v1/2026-12-03'

sys.path.insert(0, str(ROOT / 'experiments/active-entry-v1'))
from ae_support import read, save, decode, sha


def main(seal=False):
    # 1. Verify prior CB1 receipt, rev54 byte-exact backups, and all 24,443 preserved hashes
    prior_receipt_path = PRIOR / 'delivery-verification.json'
    prior_receipt = read(prior_receipt_path)
    mutable = {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}
    backups = {
        '.research/STATE.md': ROOT / '.research/verification/STATE-before-2026-12-03-ss1-rev54.md',
        'study/research-progress-2026-11-24.md': ROOT / '.research/verification/plan-before-2026-12-03-ss1-rev54.md',
    }
    for rel, bpath in backups.items():
        assert sha(bpath) == prior_receipt['artifacts'][rel], rel
    preserved = {p: h for p, h in prior_receipt['artifacts'].items() if p not in mutable}
    preserved[prior_receipt_path.relative_to(ROOT).as_posix()] = sha(prior_receipt_path)
    for p, h in preserved.items():
        assert sha(ROOT / p) == h, p

    # 2. Verify SS1 stage locks, source snapshots, dependency locks, and preserved initial attempt
    stages = ['synthesized-final', 'online-measured']
    all_sources = set()
    for st in stages:
        folder = OUT / st
        lock = read(folder / 'plan.lock.json')
        assert sha(folder / 'inputs.json') == lock['inputs_sha256'], st
        assert lock['prior_receipt_sha256'] == sha(prior_receipt_path), st
        for p, h in lock['sources'].items():
            assert sha(ROOT / p) == sha(folder / 'snapshot' / p) == h, (st, p)
            all_sources.add(p)
        if 'dependency' in lock:
            for p, h in lock['dependency']['files'].items():
                assert sha(ROOT / lock['dependency_path'] / p) == h, (st, p)

    first_attempt = OUT / 'synthesized/failure.json'
    assert first_attempt.exists() and read(first_attempt)['completed'] == 0
    synth_lock = read(OUT / 'synthesized-final/plan.lock.json')
    assert sha(first_attempt) == synth_lock['prior_attempt_failure_sha256']
    online_lock = read(OUT / 'online-measured/plan.lock.json')
    assert online_lock['synthesized_summary_sha256'] == sha(OUT / 'synthesized-final/summary.json')
    assert online_lock['synthesized_records_sha256'] == sha(OUT / 'synthesized-final/records.json')

    # Verify upstream run.ml dead --ncom reference cited in RUN_NOTES.md
    run_ml = (ROOT / 'references/algorithm-baselines/servois2-atva2023-v1/source/servois2/src/run.ml').read_text(encoding='utf-8')
    assert '"--ncom", Arg.Set ncom' in run_ml and 'EUop(Not, cond_smt)' in run_ml

    # 3. Reconstruct offline synthesis results from records.json, nonvacuity.json, and raw run files
    sf = OUT / 'synthesized-final'
    sf_summary = read(sf / 'summary.json')
    sf_records = read(sf / 'records.json')
    sf_nv = read(sf / 'nonvacuity.json')
    assert sf_summary['status'] == 'pass' and not (sf / 'failure.json').exists()
    assert len(sf_nv) == sf_summary['specs'] == sf_summary['nonvacuity_sat'] == sf_summary['parse_calls'] == 12
    assert all(row['result'] == 'sat' for row in sf_nv)
    assert len(sf_records) == sf_summary['synth_runs'] == 38
    assert sf_summary['verify_calls'] == 38 * 2 + 12 == 88

    runs_dir = sf / 'runs'
    for idx, r in enumerate(sf_records):
        assert r['index'] == idx
        assert r['valid_phi'] is True and r['valid_phi_tilde'] is True
        assert not r['benches']['hard_wall_timeout']
        for proc_key in ['synth_process', 'verify_phi_process', 'verify_phitilde_process']:
            proc = r[proc_key]
            assert proc['exit_code'] == 0 and not proc['hard_timeout']
            assert (runs_dir / proc['stdout_file']).exists() and (runs_dir / proc['stderr_file']).exists()

    comp_by_g = {
        g: dict(
            runs=sum(r['grammar'] == g for r in sf_records),
            complete=sum(r['grammar'] == g and r['complete_phi'] for r in sf_records),
            incomplete=sum(r['grammar'] == g and not r['complete_phi'] for r in sf_records),
        )
        for g in ['G_atomic', 'G_domain']
    }
    assert comp_by_g == sf_summary['complete_by_grammar']
    assert comp_by_g['G_atomic'] == {'runs': 18, 'complete': 8, 'incomplete': 10}
    assert comp_by_g['G_domain'] == {'runs': 20, 'complete': 15, 'incomplete': 5}
    assert sum(r['grammar'] == 'G_domain' and r['heuristic'] == 'poke2' and r['complete_phi'] for r in sf_records) == 6
    assert sum(r['grammar'] == 'G_atomic' and r['task'].startswith(('T4_', 'T5_', 'T6_')) and r['complete_phi'] for r in sf_records) == 0
    assert sum(r['benches']['smtqueries'] for r in sf_records) == sf_summary['total_recorded_smt_queries'] == 1666

    # 4. Reconstruct online evaluation, structural boundaries, and 6,000 paired timing samples
    om = OUT / 'online-measured'
    om_summary = read(om / 'summary.json')
    eval_rows = read(om / 'evaluations.json')
    boundaries = read(om / 'structural_boundaries.json')
    paired = read(om / 'paired.json')
    t_lines = [decode(s) for s in (om / 'timing_samples.jsonl').read_text(encoding='utf-8').splitlines()]

    assert om_summary['status'] == 'pass' and not (om / 'failure.json').exists()
    assert len(eval_rows) == om_summary['instances'] == len(paired) == 240
    assert len(boundaries) == om_summary['structural_boundaries'] == 3
    assert len(t_lines) == om_summary['timing_samples'] == 6000
    assert om_summary['false_decisions'] == 0

    cov = {g: Counter() for g in ['G_atomic', 'G_domain']}
    for idx, row in enumerate(eval_rows):
        assert row['index'] == idx
        exp = row['expected_ok']
        for g in ['G_atomic', 'G_domain']:
            out = row['synth_outcomes'][g]
            if out['pure_decision'] is not None:
                assert out['pure_decision'] == exp
            assert out['hybrid_decision'] == exp
            cov[g][out['pure_source']] += 1
    assert cov['G_atomic'] == {'PHI': 40, 'PHI_TILDE': 80, 'UNKNOWN_INCOMPLETE': 120}
    assert cov['G_domain'] == {'PHI': 100, 'PHI_TILDE': 140}

    assert boundaries[0]['name'] == 'three_binding_cycle_pairwise_blind'
    assert boundaries[0]['reference_status'] == boundaries[0]['generic_c10_status'] == 'UNRESOLVED'
    assert len(boundaries[0]['pairwise_initial_statuses']) == 3
    assert all(p['status'] == 'SAFE' for p in boundaries[0]['pairwise_initial_statuses'])
    assert boundaries[1]['reference_status'] == boundaries[1]['generic_c10_status'] == 'PLANNED'
    assert boundaries[2]['reference_status'] == boundaries[2]['generic_c10_status'] == 'UNRESOLVED'

    buckets = {}
    for item in t_lines:
        buckets.setdefault((item['index'], item['mode']), []).append(item['ns'])
    assert len(buckets) == 240 * 5 and all(len(v) == 5 for v in buckets.values())
    for p in paired:
        for m, val in p['median_ns'].items():
            assert median(buckets[(p['index'], m)]) == val

    # 5. Verify STATE (revision 55), master plan checkboxes, comparison-branch preservation, and Markdown links
    state_text = (ROOT / '.research/STATE.md').read_text(encoding='utf-8')
    assert '- revision：55' in state_text and '2026-12-03（SS1）' in state_text
    branches = lambda t: [line for line in t.splitlines() if line.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
    assert branches(state_text) == branches(backups['.research/STATE.md'].read_text(encoding='utf-8'))

    plan_text = (ROOT / 'study/research-progress-2026-11-24.md').read_text(encoding='utf-8')
    assert all(re.search(r'^- \[ \] \*\*' + p + r'：', plan_text, re.M) for p in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9'])

    docs = [
        ROOT / 'study/research-progress-2026-12-03-servois2-synth.md',
        ROOT / 'study/research-progress-2026-11-24.md',
        HERE / 'README.md',
        HERE / 'PROTOCOL.md',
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

    artifacts = dict(preserved)
    collect = []
    for st in stages + ['synthesized']:
        collect.extend(p for p in (OUT / st).rglob('*') if p.is_file())
    collect.extend(p for p in HERE.iterdir() if p.is_file() and p.suffix in {'.py', '.md'})
    collect.extend(ROOT / p for p in all_sources)
    collect.extend(docs)
    collect.extend(backups.values())
    collect.extend([ROOT / '.research/STATE.md', ROOT / 'study/research-progress-2026-11-24.md'])
    for p in collect:
        artifacts[p.relative_to(ROOT).as_posix()] = sha(p)

    result = dict(
        status='pass',
        audited_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        specs=sf_summary['specs'],
        nonvacuity_sat=sf_summary['nonvacuity_sat'],
        synth_runs=sf_summary['synth_runs'],
        verify_calls=sf_summary['verify_calls'],
        complete_by_grammar=comp_by_g,
        recorded_smt_queries=sf_summary['total_recorded_smt_queries'],
        online_instances=om_summary['instances'],
        online_timing_samples=om_summary['timing_samples'],
        structural_boundaries=om_summary['structural_boundaries'],
        false_decisions=om_summary['false_decisions'],
        source_files=len(all_sources),
        prior_preserved=len(preserved),
        local_links=links,
        scope='Full SS1 record reconstruction and SHA-256 verification; no rerun of experiments',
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
