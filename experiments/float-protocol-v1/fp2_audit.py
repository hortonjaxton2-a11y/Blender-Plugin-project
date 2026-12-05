"""Read-only reconstruction and SHA-256 verification of FP2 delivery; --seal writes receipt."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from fractions import Fraction as F
from pathlib import Path
import re
import sys
from urllib.parse import unquote

from fp2_common import (
    ROOT, HERE, OUT, PRIOR_RECEIPT, CONTRACT, BASE_CONTRACT, MODES, MEMBERS, BINARIES, EPS, MUTABLE,
    cases, verify_snapshot, read, save, encode, sha,
)

PACKAGE_BASELINE = ROOT / '.research/verification/2026-11-24-preparation-audit.json'
BRANCHES = ('- 比较支线状态：', '- 本对话的比较学习支线：')


def main(seal=False):
    # 1. Verify rev62 handoff receipt, rev62 byte-exact backups, frozen CoDesign 0.1 package, and all 26,535 preserved hashes
    prior = read(PRIOR_RECEIPT)
    assert prior['revision'] == 62 and prior['status'] == 'pass_with_inherited_disclosed_gaps'
    assert prior['inherited_historical_gap_references'] == 8
    backups = {
        '.research/STATE.md': ROOT / '.research/verification/STATE-before-2026-12-05-fp2-rev62.md',
        'study/research-progress-2026-11-24.md': ROOT / '.research/verification/plan-before-2026-12-05-fp2-rev62.md',
    }
    for rel, bpath in backups.items():
        assert sha(bpath) == prior['artifacts'][rel], rel

    preserved = {p: h for p, h in prior['artifacts'].items() if p not in MUTABLE}
    preserved[PRIOR_RECEIPT.relative_to(ROOT).as_posix()] = sha(PRIOR_RECEIPT)
    for p, h in preserved.items():
        assert sha(ROOT / p) == h, p

    pkg = read(PACKAGE_BASELINE)['package']
    assert sha(ROOT / 'dist/CoDesign-0.1.0.zip') == pkg['archive_sha256']
    for name, item in pkg['files'].items():
        assert sha(ROOT / 'plugin/co_design' / name) == item['sha256'], name

    # 2. Verify FP2 stage locks, snapshots, Blender binaries, and zero failure.json
    stages = ['prepared', 'native']
    all_sources = set()
    for st in stages:
        folder = OUT / st
        lock = verify_snapshot(folder)
        assert lock['contract'] == CONTRACT and lock['base_contract'] == BASE_CONTRACT, st
        assert lock['prior_receipt_sha256'] == sha(PRIOR_RECEIPT), st
        all_sources.update(lock['sources'])
    assert not list(OUT.rglob('failure.json'))

    # 3. Reconstruct prepared preflight counts from raw fixtures
    prep = OUT / 'prepared'
    native = OUT / 'native'
    fixtures = read(prep / 'fixtures.json')
    assert encode(read(prep / 'inputs.json')['cases']) == encode(cases()) == encode([f['case'] for f in fixtures])
    assert read(native / 'inputs.json')['fixtures_sha256'] == sha(prep / 'fixtures.json')
    prepared = read(prep / 'summary.json')
    assert prepared['status'] == 'pass' and prepared['contract'] == CONTRACT
    assert prepared['cases'] == len(fixtures) == 7
    assert prepared['rounds_per_mode'] == sum(len(f['case']['rounds']) for f in fixtures) == 27
    assert prepared['category_counts_per_mode'] == {
        'ACCEPTED': 17, 'BUDGET_UNKNOWN': 1, 'NUMERIC_GUARD': 4, 'SEMANTIC_CONFLICT': 3, 'UNSUPPORTED_FCURVE': 2,
    }
    assert prepared['plan_calls'] == {
        m: sum(len(f['models'][m]['plans']) for f in fixtures) for m in MODES
    } == {'cegar_plan': 26, 'staged_enum': 26}
    assert prepared['detector_calls'] == {
        m: sum(len(f['models'][m]['calls']) for f in fixtures) for m in MODES
    } == {'cegar_plan': 31, 'staged_enum': 33}
    assert prepared['guard_verifications'] == {
        m: sum(f['models'][m]['verifications']['guard_verifications'] for f in fixtures) for m in MODES
    } == {'cegar_plan': 22, 'staged_enum': 22}
    assert prepared['resolved_resubmission_chains_per_mode'] == 6
    assert prepared['max_committed_revision'] == 12

    # Verify intermediate-step-only guard catch in Case 3 Round 3 & BUDGET_UNKNOWN null certificate in Case 6 Round 2
    case3 = next(f for f in fixtures if f['case']['name'] == 'intermediate_step_and_scale_bound_guard')
    r3_cert = case3['models']['cegar_plan']['rooms'][2]['certificate']
    assert r3_cert['kind'] == 'numeric_guard' and r3_cert['intermediate_only_violation'] is True
    assert r3_cert['final_state_accepted'] is True and r3_cert['failed_event'] == 's3-b-band'

    case6 = next(f for f in fixtures if f['case']['name'] == 'budget_unknown_conservative_abort_and_recover')
    for m in MODES:
        r2_room = case6['models'][m]['rooms'][1]
        assert r2_room['category'] == 'BUDGET_UNKNOWN' and r2_room['certificate']['certificate'] is None

    # 4. Reconstruct native dual-Blender 3-client TCP, 4-way rejection/resubmission, FCurve empirical evidence, and 324 reopens
    totals = Counter()
    cat_counts = Counter()
    calls_by_mode = Counter()
    root_queries = set()
    non_injected_det_queries = set()
    blend_files = set()
    observed_step_errors = []
    fcurve_empirical = {}

    for binary in BINARIES:
        vname = binary.parent.name
        folder = native / vname
        result = read(folder / 'summary.json')
        cleanup = read(folder / 'cleanup.json')
        assert result['status'] == 'pass' and result['contract'] == CONTRACT
        assert result['binary_sha256'] == sha(binary)
        assert set(result['exit_codes'].values()) == set(cleanup['exits'].values()) == {0}
        assert cleanup['port_closed'] and not cleanup['forced']
        assert len(set(result['versions'].values())) == 1

        trace = read(folder / 'trace.json')
        sent = [row for row in trace if row['kind'] == 'send']
        totals['tcp_events'] += len(trace)
        totals['tcp_messages_sent'] += len(sent)
        totals['tcp_messages_received'] += sum(row['kind'] == 'receive' for row in trace)
        totals['tcp_handshakes'] += sum(row['kind'] == 'connect' for row in trace)
        totals['fragmented_messages'] += sum(row['fragmented'] for row in sent)
        totals['repeat_ready_requests'] += sum(row['message']['type'] == 'repeat_ready' for row in sent)

        peers = {c: read(folder / c / 'result.json') for c in MEMBERS}
        assert all(peer['status'] == 'pass' for peer in peers.values())
        assert len(result['sessions']) == len(fixtures) * len(MODES) == 14

        for session in result['sessions']:
            name, mode = session['name'], session['mode']
            fixture = next(f for f in fixtures if f['case']['name'] == name)
            model = fixture['models'][mode]
            case = fixture['case']
            totals['sessions'] += 1
            totals['plans'] += len(session['plans'])
            totals['resolved_chains'] += len(session['disposition']['chains'])
            assert encode(session['calls']) == encode(model['calls'])
            assert encode(session['plans']) == encode(model['plans'])
            assert encode(session['disposition']['chains']) == encode(model['disposition']['chains'])

            for call in session['calls']:
                calls_by_mode[mode] += 1
                if not call['injected']:
                    non_injected_det_queries.add(encode(call['query']))
            for plan in session['plans']:
                root_queries.add(encode(plan['query']))

            for c, start in session['started'].items():
                assert start['revision'] == 0 and start['history'] == start['steps'] == []
                assert start['initial']['mapping_supported'] and start['initial']['bounds_cover']
                assert start['initial']['protected_max_error'] <= EPS

            for r, expected_room, spec in zip(session['rounds'], model['rooms'], case['rounds']):
                room = r['room']
                assert room['phase'] == expected_room['phase'] and room['category'] == expected_room['category']
                assert encode(room['state']) == encode(expected_room['state'])
                assert encode(room['history']) == encode(expected_room['history'])
                totals['rounds'] += 1
                totals[room['phase']] += 1
                cat_counts[room['category']] += 1
                totals['duplicate_proposals'] += r['duplicate_proposals']
                totals['stale_ready'] += r['stale_ready']
                totals['stale_attestation'] += r['stale_attestation']
                totals['deferred_late'] += r['deferred_late']
                totals['reconnections'] += (r['reconnection'] is not None)

                if r['reconnection']:
                    rec = r['reconnection']
                    assert rec['result']['status'] == 'REPLAY'
                    if name == 'select_guard_band_reject_and_resubmit':
                        assert rec['kind'] == 'partial_commit_reconnect' and rec['client'] == 'alice'
                        assert rec['hello']['resume']['revision'] == 4 and len(rec['result']['commits']) == 2
                    else:
                        assert name == 'dyadic_freeze_vs_rational_takeover_and_late_defer'
                        assert rec['kind'] == 'aborted_retain_reconnect' and rec['client'] == 'bob'
                        assert rec['hello']['resume']['revision'] == 4 and set(rec['hello']['resume']['pending']) == {'d3-bind-d'}
                        assert rec['result']['commits'] == []

                if name == 'default_fcurve_mapping_reject_and_resubmit' and mode == 'cegar_plan':
                    if r['index'] == 2:
                        drv = room['certificate']['inspections']['f2-bind-default']['drivers']['c']
                        if '4.5.15' in vname:
                            assert len(drv['mapping_points']) == 0 and drv['modifiers'][0]['type'] == 'GENERATOR'
                        else:
                            assert len(drv['mapping_points']) == 2 and len(drv['modifiers']) == 0
                        fcurve_empirical[vname + ':collect_gate'] = dict(
                            points=len(drv['mapping_points']),
                            modifiers=[m['type'] for m in drv['modifiers']],
                        )
                    elif r['index'] == 4:
                        drv = room['certificate']['attestations']['bob']['step_fcurves'][-1]['drivers']['sa']
                        if '4.5.15' in vname:
                            assert len(drv['mapping_points']) == 0 and drv['modifiers'][0]['type'] == 'GENERATOR'
                        else:
                            assert len(drv['mapping_points']) == 2 and len(drv['modifiers']) == 0
                        fcurve_empirical[vname + ':pre_commit_gate'] = dict(
                            points=len(drv['mapping_points']),
                            modifiers=[m['type'] for m in drv['modifiers']],
                        )

                accepted = {e['id'] for e in room['history']}
                for c, steps_c in r['native_steps'].items():
                    for st_row in steps_c:
                        assert st_row['mapping_supported'] and st_row['bounds_cover'] and st_row['f32_equal']
                        assert st_row['protected_max_error'] <= EPS
                        observed_step_errors.append(st_row['max_error'])
                for c, check in r['checks'].items():
                    row = check['record']
                    path = folder / c / row['blend']
                    assert path.exists(), path
                    assert row['mapping_supported'] and row['bounds_cover'] and row['f32_equal']
                    assert row['protected_max_error'] <= EPS
                    assert row['object_ids'] == session['started'][c]['initial']['object_ids']
                    applied = [e['revision'] for e in room['journal']]
                    assert row['applied'] == applied == [e['revision'] for e in r['native_steps'][c]]
                    assert row['duplicates'] == int(bool(case.get('fragmented_tcp')) and room['phase'] == 'COMMITTED')
                    wanted = {k: e for k, e in room['requests'].items() if k not in accepted and e['client'] == c}
                    assert row['pending'] == wanted
                    totals['retained_round_envelopes'] += len(wanted)
                    totals['duplicate_commits'] += row['duplicates']
                    totals['native_steps'] += len(applied)
                    blend_files.add(path.relative_to(ROOT).as_posix())

            final = session['rounds'][-1]
            for c, end in session['ended'].items():
                assert end['pending'] == final['checks'][c]['record']['pending']
                totals['retained_end_envelopes'] += len(end['pending'])
            if name == 'unresolvable_conflict_carried_retry_guard':
                carried_kinds = [s['kind'] for s in session['disposition']['submissions'] if s['round_id'].endswith(':r3')]
                assert carried_kinds.count('CARRIED_RETRY') == 3 and 'NEW' not in carried_kinds

        reopen_dir = native / ('reopen-' + vname)
        opened = read(reopen_dir / 'summary.json')
        assert opened['status'] == 'pass' and opened['files'] == len(opened['records']) == 162
        assert read(reopen_dir / 'command.json')['exit_code'] == 0
        assert {r['path'] for r in opened['records']} == {p.relative_to(ROOT).as_posix() for p in folder.rglob('*.blend')}
        for row in opened['records']:
            assert sha(ROOT / row['path']) == row['sha256'], row['path']
            assert row['mapping_supported'] and row['protected_max_error'] <= EPS
        totals['reopened_files'] += opened['files']

    actual = read(native / 'summary.json')
    assert actual['status'] == 'pass' and actual['contract'] == CONTRACT
    for k in ['sessions', 'rounds', 'native_steps', 'reopened_files']:
        assert actual[k] == totals[k], k
    assert actual['committed'] == totals['COMMITTED'] == 68
    assert actual['aborted'] == totals['ABORTED'] == 40
    assert actual['category_counts'] == dict(cat_counts) == {
        'ACCEPTED': 68, 'BUDGET_UNKNOWN': 4, 'NUMERIC_GUARD': 16, 'SEMANTIC_CONFLICT': 12, 'UNSUPPORTED_FCURVE': 8,
    }
    assert actual['resolved_resubmission_chains'] == totals['resolved_chains'] == 24
    assert actual['max_committed_revision'] == 12
    assert actual['max_committed_step_error'] == max(observed_step_errors) == F(1, 12582912)
    assert actual['detector_calls_total'] == sum(calls_by_mode.values()) == 128
    assert actual['detector_calls_by_mode'] == dict(calls_by_mode) == {'cegar_plan': 62, 'staged_enum': 66}
    assert len(blend_files) == totals['reopened_files'] == 324
    assert actual['reconnections'] == totals['reconnections'] == 8
    assert actual['stale_ready_rejected'] == totals['stale_ready'] == 4
    assert actual['stale_attestation_rejected'] == totals['stale_attestation'] == 4
    assert actual['deferred_late_proposals'] == totals['deferred_late'] == 4
    assert actual['duplicate_proposals_ignored'] == totals['duplicate_proposals'] == 116
    assert totals['repeat_ready_requests'] == 68 and totals['duplicate_commits'] == 48
    assert len(root_queries) == 23 and len(non_injected_det_queries) == 29

    # 5. Verify STATE (revision 63), comparison branches, master plan open items, and Markdown links
    state_text = (ROOT / '.research/STATE.md').read_text(encoding='utf-8')
    before_state = backups['.research/STATE.md'].read_text(encoding='utf-8')
    assert '- revision：62' in before_state and '- revision：63' in state_text
    assert '2026-12-05（FP2）' in state_text
    assert [x for x in before_state.splitlines() if x.startswith(BRANCHES)] == [
        x for x in state_text.splitlines() if x.startswith(BRANCHES)
    ]

    plan_text = (ROOT / 'study/research-progress-2026-11-24.md').read_text(encoding='utf-8')
    assert all(re.search(r'^- \[ \] \*\*' + p + r'：', plan_text, re.M) for p in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9'])

    docs = [
        ROOT / 'study/research-progress-2026-12-05-float-protocol.md',
        ROOT / 'study/research-progress-2026-11-24.md',
        HERE / 'README.md',
        HERE / 'CONTRACT.md',
        HERE / 'PROTOCOL.md',
    ]
    receipt_dest = OUT / 'delivery-verification.json'
    links = 0
    for doc in docs:
        for target in re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if re.match(r'^[a-zA-Z]+:', target) or target.startswith('#'):
                continue
            dest = (doc.parent / unquote(target.split('#')[0])).resolve()
            if dest == receipt_dest and seal:
                links += 1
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
    collect.extend([ROOT / m for m in MUTABLE])
    for p in collect:
        artifacts[p.relative_to(ROOT).as_posix()] = sha(p)

    result = dict(
        status='pass_with_inherited_disclosed_gaps',
        revision=63,
        audited_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        contract=CONTRACT,
        base_contract=BASE_CONTRACT,
        prior_receipt=PRIOR_RECEIPT.relative_to(ROOT).as_posix(),
        prior_preserved_immutable=len(preserved),
        inherited_historical_gap_references=8,
        mutable_backup_map={k: v.relative_to(ROOT).as_posix() for k, v in backups.items()},
        source_paths=len(all_sources),
        source_snapshots=sum(len(read(OUT / s / 'plan.lock.json')['sources']) for s in stages),
        prepared=prepared,
        native_totals=dict(totals),
        category_counts=dict(cat_counts),
        fcurve_empirical=fcurve_empirical,
        unique_root_queries=len(root_queries),
        unique_non_injected_detector_queries=len(non_injected_det_queries),
        local_links=links,
        pending_and_lineage_persistence='Protocol sidecar logs only; not recovered from saved blend files',
        scope='Full FP2 record reconstruction, 324 .blend SHA-256 verification, and rev62 immutable chain verification; 8 prior historical reference gaps remain disclosed as inherited',
        audit_source='Added after native execution and sealed in delivery-verification.json',
        artifacts=artifacts,
    )
    if seal:
        assert not receipt_dest.exists(), 'delivery-verification.json already sealed'
        save(receipt_dest, result)
    elif receipt_dest.exists():
        prev = read(receipt_dest)
        for p, h in prev['artifacts'].items():
            if p not in MUTABLE:
                assert sha(ROOT / p) == h, p
        assert all(result[k] == prev[k] for k in result if k != 'audited_at')
    print(encode({k: len(v) if k == 'artifacts' else v for k, v in result.items()}), flush=True)


if __name__ == '__main__':
    main('--seal' in sys.argv)
