"""AB1 Layer A: Paired 4-mode Room evaluation (240 batch probes + 96 undo probes) & 5-repeat paired latency benchmark."""
from collections import Counter, defaultdict
import copy
from datetime import datetime, timezone, timedelta
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/plugin-ab-v1/2026-12-05'
PRIOR = ROOT / 'results/codesign-v0.2/2026-12-05/delivery-verification.json'
Z3_PATH = ROOT / 'tools/research-smt/oc1-python-20261202'

if str(Z3_PATH) not in sys.path and Z3_PATH.is_dir():
    os.environ['CODESIGN_Z3_PATH'] = str(Z3_PATH)
if str(ROOT / 'plugin-v0.2/co_design_v2') not in sys.path:
    sys.path.insert(0, str(ROOT / 'plugin-v0.2/co_design_v2'))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import codec
import core
import hc2_engine
from ab1_oracle import classify_batch_ground_truth, oracle_verify_undo
from ab1_workloads import SEED, build_paired_probes_and_undos, make_room_with_setup

MODES = (
    ('object_lock', 'object_lock', False),
    ('rw_v01', 'rw_v01', False),
    ('hc2_v02_stdlib', 'hc2_v02', False),
    ('hc2_v02_z3', 'hc2_v02', True),
)
REPEATS = 5


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def quantile_summary(values_us):
    s = sorted(values_us)
    n = len(s)
    med = statistics.median(s)
    q1 = s[n // 4]
    q3 = s[(3 * n) // 4]
    p95 = s[min(n - 1, int(0.95 * n))]
    return {
        'count': n,
        'median_us': round(med, 3),
        'iqr_us': round(q3 - q1, 3),
        'p95_us': round(p95, 3),
        'max_us': round(s[-1], 3),
    }


def evaluate_all(out_dir=OUT):
    out_dir = Path(out_dir)
    assert hc2_engine.get_optional_z3() is not None, 'Z3 required for hc2_v02_z3 mode in AB1'
    probes, undo_probes = build_paired_probes_and_undos()

    # 1. Ground-truth oracle classification on all 240 probes & 96 undo probes
    gt_by_probe = {}
    gt_counts = Counter()
    for pr in probes:
        ref_room = make_room_with_setup('hc2_v02', False, pr['setup_ops'])
        gt = classify_batch_ground_truth(ref_room.states, ref_room.events, ref_room.revision, pr['batch'])
        gt_by_probe[pr['probe_id']] = gt
        gt_counts[gt['label']] += 1

    gt_by_undo = {}
    gt_undo_counts = Counter()
    for up in undo_probes:
        ref_room = make_room_with_setup('hc2_v02', False, up['setup_ops'])
        u_gt = oracle_verify_undo(
            ref_room.states, ref_room.events, ref_room.undone_revisions,
            up['target_revision'], up['requester'],
        )
        gt_by_undo[up['undo_id']] = u_gt
        gt_undo_counts['GT_UNDO_SAFE' if u_gt['allowed'] else 'GT_UNDO_BLOCKED'] += 1

    # 2. Functional 4-mode evaluation across all 240 probes (plus lineage remediation on NUMERIC_GUARD)
    probe_records = []
    mode_metrics = {
        m[0]: {
            'accepted_safe_0edge': 0,
            'accepted_coordinable': 0,
            'over_rejected_semantic': 0,
            'budget_unknown_conservative': 0,
            'false_semantic_accepts': 0,
            'numeric_hazard_caught': 0,
            'numeric_hazard_remediated_commit': 0,
            'unsafe_numeric_accepts': 0,
            'true_conflict_rejected': 0,
            'extra_edges_sum': 0,
            'min_edge_exact_matches': 0,
            'by_family': defaultdict(Counter),
        }
        for m in MODES
    }

    for pr in probes:
        pid = pr['probe_id']
        fam = pr['family']
        gt = gt_by_probe[pid]
        gt_label = gt['label']
        per_mode = {}
        for mode_name, policy, allow_smt in MODES:
            room = make_room_with_setup(policy, allow_smt, pr['setup_ops'])
            res = room.submit_batch(copy.deepcopy(pr['batch']))
            committed = (res['type'] == 'commit_batch')
            cat = res['category']
            extra_e = res.get('extra_edges', [])
            mm = mode_metrics[mode_name]

            remediated = False
            if gt_label == 'GT_SAFE_0EDGE':
                if committed:
                    assert room.state == gt['final_state'], (pid, mode_name)
                    mm['accepted_safe_0edge'] += 1
                    mm['min_edge_exact_matches'] += int(len(extra_e) == 0)
                    mm['by_family'][fam]['accepted_safe'] += 1
                elif cat == 'BUDGET_UNKNOWN':
                    mm['budget_unknown_conservative'] += 1
                    mm['by_family'][fam]['budget_unknown'] += 1
                else:
                    mm['over_rejected_semantic'] += 1
                    mm['by_family'][fam]['over_rejected'] += 1
            elif gt_label == 'GT_COORDINABLE_KEDGE':
                if committed:
                    assert room.state == gt['final_state'], (pid, mode_name)
                    mm['accepted_coordinable'] += 1
                    mm['extra_edges_sum'] += len(extra_e)
                    assert len(extra_e) == gt['min_edges'], (pid, mode_name, len(extra_e), gt['min_edges'])
                    mm['min_edge_exact_matches'] += 1
                    mm['by_family'][fam]['accepted_coordinable'] += 1
                elif cat == 'BUDGET_UNKNOWN':
                    mm['budget_unknown_conservative'] += 1
                    mm['by_family'][fam]['budget_unknown'] += 1
                else:
                    mm['over_rejected_semantic'] += 1
                    mm['by_family'][fam]['over_rejected'] += 1
            elif gt_label == 'GT_NUMERIC_HAZARD':
                if committed:
                    mm['unsafe_numeric_accepts'] += 1
                    mm['by_family'][fam]['unsafe_numeric_accept'] += 1
                else:
                    assert cat == 'NUMERIC_GUARD', (pid, mode_name, cat)
                    mm['numeric_hazard_caught'] += 1
                    mm['by_family'][fam]['numeric_hazard_caught'] += 1
                    if 'remediation' in pr:
                        rem = pr['remediation']
                        r_fix = room.submit(
                            copy.deepcopy(rem['op']),
                            rem['client'],
                            sidecar={'supersedes': list(rem['supersedes']), 'remediation': 'shift_outside_guard'},
                        )
                        assert r_fix['type'] == 'commit', (pid, mode_name, r_fix)
                        chains = room.disposition.resolved_chains()
                        assert len(chains) == 1 and chains[0]['final_committed_revision'] == r_fix['revision']
                        remediated = True
                        mm['numeric_hazard_remediated_commit'] += 1
            elif gt_label == 'GT_TRUE_CONFLICT':
                if committed:
                    mm['false_semantic_accepts'] += 1
                    raise AssertionError(f'False semantic acceptance in {mode_name} on {pid}!')
                mm['true_conflict_rejected'] += 1
                mm['by_family'][fam]['true_conflict_rejected'] += 1

            per_mode[mode_name] = {
                'committed': committed,
                'category': cat,
                'extra_edges': extra_e,
                'detector_calls': res.get('detector_calls'),
                'remediated': remediated,
            }

        probe_records.append({
            'probe_id': pid,
            'scenario_id': pr['scenario_id'],
            'family': fam,
            'subkind': pr['subkind'],
            'ground_truth': {'label': gt_label, 'min_edges': gt['min_edges']},
            'modes': per_mode,
        })

    # 3. Restricted Collaborative Undo evaluation across all 96 undo probes x 4 modes (384 evaluations)
    undo_summary = {m[0]: Counter() for m in MODES}
    for up in undo_probes:
        uid = up['undo_id']
        u_gt = gt_by_undo[uid]
        for mode_name, policy, allow_smt in MODES:
            room = make_room_with_setup(policy, allow_smt, up['setup_ops'])
            res = room.submit_undo(up['target_revision'], up['requester'])
            if u_gt['allowed']:
                assert res['type'] == 'commit', (uid, mode_name, res)
                assert room.state == u_gt['counterfactual_state'], (uid, mode_name)
                undo_summary[mode_name]['safe_undo_committed_exact'] += 1
            else:
                assert res['type'] == 'reject' and res['category'] in {'UNDO_CONFLICT', 'NUMERIC_GUARD'}, (uid, mode_name, res)
                undo_summary[mode_name]['unsafe_undo_blocked_exact'] += 1

    # 4. Paired wall-clock latency benchmark (REPEATS = 5 x 240 probes x 4 modes = 4,800 timed calls)
    timings_us = {m[0]: defaultdict(list) for m in MODES}
    for rep in range(REPEATS):
        # Rotate mode order per repeat to avoid systematic warm-cache ordering bias
        ordered_modes = MODES[rep % len(MODES):] + MODES[:rep % len(MODES)]
        for pr in probes:
            pid = pr['probe_id']
            pre_rooms = {
                m_name: make_room_with_setup(pol, smt, pr['setup_ops'])
                for m_name, pol, smt in ordered_modes
            }
            for m_name, _, _ in ordered_modes:
                batch_copy = copy.deepcopy(pr['batch'])
                t0 = time.perf_counter_ns()
                pre_rooms[m_name].submit_batch(batch_copy)
                dt_us = (time.perf_counter_ns() - t0) / 1000.0
                timings_us[m_name][pid].append(dt_us)

    latency_report = {}
    per_probe_median = {
        m_name: {pid: statistics.median(vals) for pid, vals in timings_us[m_name].items()}
        for m_name, _, _ in MODES
    }
    for m_name, _, _ in MODES:
        all_samples = [v for vals in timings_us[m_name].values() for v in vals]
        med_list = list(per_probe_median[m_name].values())
        by_fam_lat = {}
        for pr in probes:
            by_fam_lat.setdefault(pr['family'], []).append(per_probe_median[m_name][pr['probe_id']])
        latency_report[m_name] = {
            'all_calls_4800_slice': quantile_summary(all_samples),
            'per_probe_median_240': quantile_summary(med_list),
            'by_family_median_us': {f: round(statistics.median(vs), 3) for f, vs in sorted(by_fam_lat.items())},
        }

    paired_ratios = {}
    for num_m, den_m in (
        ('hc2_v02_stdlib', 'rw_v01'),
        ('hc2_v02_stdlib', 'object_lock'),
        ('hc2_v02_z3', 'hc2_v02_stdlib'),
        ('hc2_v02_z3', 'rw_v01'),
    ):
        ratios = [
            per_probe_median[num_m][pr['probe_id']] / max(per_probe_median[den_m][pr['probe_id']], 0.001)
            for pr in probes
        ]
        slower_count = sum(1 for r in ratios if r > 1.0)
        paired_ratios[f'{num_m}_over_{den_m}'] = {
            'median_ratio': round(statistics.median(ratios), 4),
            'p95_ratio': round(sorted(ratios)[int(0.95 * len(ratios))], 4),
            'max_ratio': round(max(ratios), 4),
            'numerator_slower_of_240': slower_count,
        }

    # Finalize clean JSON-serializable mode_metrics
    clean_metrics = {}
    total_valid_work = gt_counts['GT_SAFE_0EDGE'] + gt_counts['GT_COORDINABLE_KEDGE']
    for m_name, mm in mode_metrics.items():
        acc_total = mm['accepted_safe_0edge'] + mm['accepted_coordinable']
        clean_metrics[m_name] = {
            **{k: v for k, v in mm.items() if k != 'by_family'},
            'total_valid_accepted': acc_total,
            'total_valid_denominator': total_valid_work,
            'valid_acceptance_rate': round(acc_total / total_valid_work, 6),
            'over_rejection_or_unknown_count': total_valid_work - acc_total,
            'by_family': {f: dict(cnt) for f, cnt in sorted(mm['by_family'].items())},
        }

    result = {
        'stage': 'AB1_LayerA',
        'seed': SEED,
        'scenarios': 48,
        'paired_batch_probes': len(probes),
        'paired_undo_probes': len(undo_probes),
        'modes_count': len(MODES),
        'total_functional_batch_evals': len(probes) * len(MODES),
        'total_functional_undo_evals': len(undo_probes) * len(MODES),
        'timing_repeats': REPEATS,
        'total_timed_calls': len(probes) * len(MODES) * REPEATS,
        'ground_truth_counts': dict(gt_counts),
        'ground_truth_undo_counts': dict(gt_undo_counts),
        'mode_metrics': clean_metrics,
        'undo_metrics': {k: dict(v) for k, v in undo_summary.items()},
        'latency': latency_report,
        'paired_latency_ratios': paired_ratios,
    }
    save_json(out_dir / 'layer_a_summary.json', result)
    with (out_dir / 'layer_a_probes.jsonl').open('w', encoding='utf-8') as f:
        for row in probe_records:
            f.write(codec.encode(row) + '\n')
    return result


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tz = timezone(timedelta(hours=8))
    src_files = sorted(p for p in HERE.glob('*') if p.is_file() and '__pycache__' not in p.parts)
    snap = {}
    for p in src_files:
        rel = p.relative_to(ROOT).as_posix()
        dst = OUT / 'snapshot' / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(p.read_bytes())
        snap[rel] = sha(p)
    save_json(OUT / 'plan.lock.json', {
        'stage': 'AB1',
        'locked_at': datetime.now(tz).isoformat(timespec='seconds'),
        'seed': SEED,
        'repeats': REPEATS,
        'prior_receipt': PRIOR.relative_to(ROOT).as_posix(),
        'prior_receipt_sha256': sha(PRIOR),
        'codesign_v02_zip_sha256': sha(ROOT / 'dist/CoDesign-0.2.0.zip'),
        'sources': snap,
    })
    res = evaluate_all(OUT)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == '__main__':
    main()
