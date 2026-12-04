"""Read-only reconstruction and SHA-256 verification of ME1 delivery; --seal writes receipt."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import re
from statistics import median
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/multievent-scale-v1/2026-12-03'
PRIOR = ROOT / 'results/servois2-synth-v1/2026-12-03'

sys.path.insert(0, str(ROOT / 'experiments/active-entry-v1'))
from ae_support import read, save, decode, sha


def main(seal=False):
    # 1. Verify prior SS1 receipt, rev55 byte-exact backups, and all 25,140 preserved hashes
    prior_receipt_path = PRIOR / 'delivery-verification.json'
    prior_receipt = read(prior_receipt_path)
    mutable = {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}
    backups = {
        '.research/STATE.md': ROOT / '.research/verification/STATE-before-2026-12-03-me1-rev55.md',
        'study/research-progress-2026-11-24.md': ROOT / '.research/verification/plan-before-2026-12-03-me1-rev55.md',
    }
    for rel, bpath in backups.items():
        assert sha(bpath) == prior_receipt['artifacts'][rel], rel
    preserved = {p: h for p, h in prior_receipt['artifacts'].items() if p not in mutable}
    preserved[prior_receipt_path.relative_to(ROOT).as_posix()] = sha(prior_receipt_path)
    for p, h in preserved.items():
        assert sha(ROOT / p) == h, p

    # 2. Verify ME1 stage locks, source snapshots, and dependency locks
    stages = ['validated', 'measured']
    all_sources = set()
    for st in stages:
        folder = OUT / st
        lock = read(folder / 'plan.lock.json')
        assert lock['contract'] == 'HC2-M1-unbounded-same-value-binding-v1'
        assert sha(folder / 'inputs.json') == lock['inputs_sha256'], st
        assert lock['prior_receipt_sha256'] == sha(prior_receipt_path), st
        for p, h in lock['sources'].items():
            assert sha(ROOT / p) == sha(folder / 'snapshot' / p) == h, (st, p)
            all_sources.add(p)
        for p, h in lock['dependency']['files'].items():
            assert sha(ROOT / lock['dependency_path'] / p) == h, (st, p)

    # 3. Reconstruct validated counts from raw records
    val = OUT / 'validated'
    val_summary = read(val / 'summary.json')
    assert val_summary['status'] == 'pass' and not (val / 'failure.json').exists()

    cb_lines = [decode(s) for s in (val / 'cb1_regression.jsonl').read_text(encoding='utf-8').splitlines()]
    a2_lifted = read(val / 'a2_lifted_controls.json')
    assert len(cb_lines) == val_summary['cohort_a_cb1']['total'] == 1797
    a1_rows = [r for r in cb_lines if r['cohort'] == 'A1_in_scope']
    a2_rows = [r for r in cb_lines if r['cohort'] == 'A2_lifted']
    assert len(a1_rows) == val_summary['cohort_a_cb1']['a1_in_scope_exact_match'] == 1793
    assert len(a2_rows) == len(a2_lifted) == val_summary['cohort_a_cb1']['a2_lifted_controls'] == 4
    assert sum(r['checks'] for r in a1_rows) == val_summary['cohort_a_cb1']['a1_cegar_detector_calls'] == 2339

    manual_rows = read(val / 'manual_records.json')
    assert len(manual_rows) == val_summary['cohort_b_manual']['total'] == 24
    assert sum(r['poly_summary_status'] != 'UNKNOWN_GUARD' for r in manual_rows) == 14
    assert sum(r['poly_summary_status'] == 'UNKNOWN_GUARD' for r in manual_rows) == 10
    assert sum(r['planning'] is not None and r['planning']['independent_verification']['verified'] for r in manual_rows) == 8

    ablations = read(val / 'ablations.json')
    assert len(ablations) == val_summary['ablations_verified'] == 4
    for ab in ablations[:3]:
        assert ab['true_status'] == 'CONFLICT' and ab['ablated_status'] == 'SAFE'
    assert ablations[3]['true_min_edges'] == 1 and ablations[3]['ablated_min_edges'] == 2

    det_rows = read(val / 'detection_records.json')
    assert len(det_rows) == val_summary['cohort_c_detection']['total'] == 240
    assert all(r['trace_smt_status'] == r['ideal_bfs_status'] == r['status'] for r in det_rows)
    assert all(r['poly_status'] == r['status'] for r in det_rows)

    plan_rows = read(val / 'planning_records.json')
    assert len(plan_rows) == val_summary['cohort_d_planning']['total'] == 90
    assert all(r['independent_verification']['verified'] for r in plan_rows)
    assert sum(r['proposals_count'] == 4 and r['p4_ref_enum']['status'] == r['cegar_status'] for r in plan_rows) == 30

    # 4. Reconstruct measured paired timing counts and medians
    meas = OUT / 'measured'
    meas_summary = read(meas / 'summary.json')
    assert meas_summary['status'] == 'pass' and not (meas / 'failure.json').exists()
    det_samples = [decode(s) for s in (meas / 'detect_samples.jsonl').read_text(encoding='utf-8').splitlines()]
    plan_samples = [decode(s) for s in (meas / 'plan_samples.jsonl').read_text(encoding='utf-8').splitlines()]
    det_paired = read(meas / 'detect_paired.json')
    plan_paired = read(meas / 'plan_paired.json')

    assert len(det_samples) == meas_summary['detect_samples'] == 2640
    assert len(plan_samples) == meas_summary['plan_samples'] == 540
    assert len(det_paired) == 240 and len(plan_paired) == 90

    det_buckets = {}
    for s in det_samples:
        det_buckets.setdefault((s['index'], s['mode']), []).append(s['ns'])
    for p in det_paired:
        for m, val_ns in p['median_ns'].items():
            if val_ns is not None:
                assert median(det_buckets[(p['index'], m)]) == val_ns

    plan_buckets = {}
    for s in plan_samples:
        plan_buckets.setdefault((s['index'], s['mode']), []).append(s['ns'])
    for p in plan_paired:
        for m, val_ns in p['median_ns'].items():
            if val_ns is not None:
                assert median(plan_buckets[(p['index'], m)]) == val_ns

    # 5. Verify STATE (revision 56), master plan checkboxes, comparison-branch preservation, and Markdown links
    state_text = (ROOT / '.research/STATE.md').read_text(encoding='utf-8')
    assert '- revision：56' in state_text and '2026-12-03（ME1）' in state_text
    branches = lambda t: [line for line in t.splitlines() if line.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
    assert branches(state_text) == branches(backups['.research/STATE.md'].read_text(encoding='utf-8'))

    plan_text = (ROOT / 'study/research-progress-2026-11-24.md').read_text(encoding='utf-8')
    assert all(re.search(r'^- \[ \] \*\*' + p + r'：', plan_text, re.M) for p in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9'])

    docs = [
        ROOT / 'study/research-progress-2026-12-03-multievent-scale.md',
        ROOT / 'study/research-progress-2026-11-24.md',
        HERE / 'README.md',
        HERE / 'CONTRACT.md',
        HERE / 'PROOF_NOTES.md',
        HERE / 'PROTOCOL.md',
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
    for st in stages:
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
        contract='HC2-M1-unbounded-same-value-binding-v1',
        cb1_a1_in_scope=len(a1_rows),
        cb1_a2_lifted=len(a2_rows),
        manual_witnesses=len(manual_rows),
        ablations=len(ablations),
        detection_queries=len(det_rows),
        planning_queries=len(plan_rows),
        detect_timing_samples=len(det_samples),
        plan_timing_samples=len(plan_samples),
        source_files=len(all_sources),
        prior_preserved=len(preserved),
        local_links=links,
        scope='Full ME1 record reconstruction and SHA-256 verification; no rerun of experiments',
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
