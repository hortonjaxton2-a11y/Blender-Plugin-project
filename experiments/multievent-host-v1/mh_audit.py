"""Read-only reconstruction and SHA-256 verification of MH1 delivery; --seal writes receipt."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
import re
import sys
from urllib.parse import unquote

from mh_common import (
    ROOT, HERE, OUT, PRIOR, CONTRACT, MODES, MEMBERS, BINARIES,
    PEER_SCRIPT, REOPEN_SCRIPT, cases, verify_snapshot, read, save, encode, sha,
)


def main(seal=False):
    # 1. Verify prior ME1 receipt, rev56 byte-exact backups, and all 25,505 preserved hashes
    prior_receipt_path = PRIOR / 'delivery-verification.json'
    prior_receipt = read(prior_receipt_path)
    mutable = {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}
    backups = {
        '.research/STATE.md': ROOT / '.research/verification/STATE-before-2026-12-03-mh1-rev56.md',
        'study/research-progress-2026-11-24.md': ROOT / '.research/verification/plan-before-2026-12-03-mh1-rev56.md',
    }
    for rel, bpath in backups.items():
        assert sha(bpath) == prior_receipt['artifacts'][rel], rel
    preserved = {p: h for p, h in prior_receipt['artifacts'].items() if p not in mutable}
    preserved[prior_receipt_path.relative_to(ROOT).as_posix()] = sha(prior_receipt_path)
    for p, h in preserved.items():
        assert sha(ROOT / p) == h, p

    # Explicitly confirm zero-byte modification of frozen client & reopen scripts
    for frozen_script in [PEER_SCRIPT, REOPEN_SCRIPT]:
        rel = frozen_script.relative_to(ROOT).as_posix()
        assert rel in preserved and sha(frozen_script) == preserved[rel], rel

    # 2. Verify MH1 stage locks, source snapshots, Blender binaries, and dependency locks
    stages = ['prepared', 'native']
    all_sources = set()
    for st in stages:
        folder = OUT / st
        lock = verify_snapshot(folder)
        assert lock['contract'] == CONTRACT, st
        assert lock['prior_receipt_sha256'] == sha(prior_receipt_path), st
        all_sources.update(lock['sources'])
        for p, h in lock['dependency']['files'].items():
            assert sha(ROOT / lock['dependency_path'] / p) == h, (st, p)
    assert not list(OUT.rglob('failure.json'))

    # 3. Reconstruct prepared preflight counts from raw fixtures
    prep = OUT / 'prepared'
    native = OUT / 'native'
    fixtures = read(prep / 'fixtures.json')
    assert read(prep / 'inputs.json')['cases'] == cases() == [f['case'] for f in fixtures]
    assert read(native / 'inputs.json')['fixtures_sha256'] == sha(prep / 'fixtures.json')
    prepared = read(prep / 'summary.json')
    assert prepared['status'] == 'pass' and prepared['contract'] == CONTRACT
    assert prepared['cases'] == len(fixtures) == 6
    assert prepared['rounds_per_mode'] == sum(len(f['case']['rounds']) for f in fixtures) == 24
    assert prepared['plan_calls'] == {
        m: sum(len(f['models'][m]['plans']) for f in fixtures) for m in MODES
    } == {'cegar_plan': 24, 'staged_enum': 24}
    assert prepared['detector_calls'] == {
        m: sum(len(f['models'][m]['calls']) for f in fixtures) for m in MODES
    } == {'cegar_plan': 51, 'staged_enum': 52}
    assert prepared['max_committed_events'] == 15 and prepared['max_attempted_events'] == 15
    assert all(v['verified'] for f in fixtures for m in MODES for v in f['models'][m]['verifications'])

    # 4. Reconstruct native dual-Blender 3-client TCP, fault injection, and reopen records
    totals = Counter()
    calls = Counter()
    root_queries = set()
    detector_queries = set()
    blend_files = set()
    final_main_values = {}

    for binary in BINARIES:
        folder = native / binary.parent.name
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
        assert len(result['sessions']) == len(fixtures) * len(MODES) == 12

        for session in result['sessions']:
            name, mode = session['name'], session['mode']
            label = mode + '-' + name
            fixture = next(f for f in fixtures if f['case']['name'] == name)
            model = fixture['models'][mode]
            case = fixture['case']
            totals['sessions'] += 1
            totals['plans'] += len(session['plans'])
            assert encode(session['calls']) == encode(model['calls'])
            assert encode(session['plans']) == encode(model['plans'])
            for call in session['calls']:
                calls[mode, call['site']] += 1
                detector_queries.add(encode(call['query']))
            for plan in session['plans']:
                root_queries.add(encode(plan['query']))

            for c, start in session['started'].items():
                assert start['revision'] == 0 and start['history'] == start['steps'] == []
                assert start['initial']['actual'] == {k: float(v['x']) for k, v in fixture['root_state'].items()}
                events = [e for e in peers[c]['events'] if e['session'] == label]
                captures = [e['event'] for e in events if e['kind'] == 'capture']
                expected_captures = []
                seen_cap = set()
                for spec in case['rounds']:
                    if not spec.get('carry'):
                        for e in spec['events']:
                            if e['client'] == c and e['id'] not in seen_cap:
                                expected_captures.append(e)
                                seen_cap.add(e['id'])
                    if spec.get('late') is not None and spec['late']['client'] == c and spec['late']['id'] not in seen_cap:
                        expected_captures.append(spec['late'])
                        seen_cap.add(spec['late']['id'])
                assert captures == expected_captures, (name, mode, c)
                assert [
                    e['record'] if 'record' in e else e for e in events if e['kind'] == 'round_checked'
                ] == [r['checks'][c]['record'] for r in session['rounds']]
                assert len([e for e in events if e['kind'] == 'native_step']) == sum(
                    len(r['native_steps'][c]) for r in session['rounds']
                )

            for r, expected_room, spec, plan in zip(session['rounds'], model['rooms'], case['rounds'], session['plans']):
                assert encode(r['room']) == encode(expected_room)
                room = r['room']
                totals['rounds'] += 1
                totals[room['phase']] += 1
                totals['duplicate_proposals'] += r['duplicate_proposals']
                totals['stale_ready'] += r['stale_ready']
                totals['deferred_late'] += r['deferred_late']
                totals['reconnections'] += (r['reconnection'] is not None)
                if r['reconnection']:
                    rec = r['reconnection']
                    resume = rec['hello']['resume']
                    response = rec['result']
                    assert response['status'] == 'REPLAY'
                    if name == 'four_round_cross_component_shortcut':
                        assert rec['kind'] == 'partial_commit_reconnect' and rec['client'] == 'alice'
                        assert resume['revision'] == 4 and len(response['commits']) == 3
                        assert response['commits'] == [e for e in room['journal'] if e['revision'] > resume['revision']]
                    else:
                        assert name == 'four_round_abort_retain_and_recover'
                        assert rec['kind'] == 'aborted_retain_reconnect' and rec['client'] == 'bob'
                        assert resume['revision'] == 7 and set(resume['pending']) == {'k3-q'}
                        assert response['commits'] == []

                if room['phase'] == 'ABORTED':
                    assert not room['journal'] and room['packet'] is None
                    assert plan['result']['status'] == 'UNRESOLVED'

                accepted = {e['id'] for e in room['history']}
                for c, check in r['checks'].items():
                    row = check['record']
                    path = folder / c / row['blend']
                    assert path.exists(), path
                    assert row['actual'] == {k: float(v['x']) for k, v in room['state'].items()}
                    assert row['object_ids'] == session['started'][c]['initial']['object_ids']
                    applied = [e['revision'] for e in room['journal']]
                    assert row['applied'] == applied == [e['revision'] for e in r['native_steps'][c]]
                    assert row['duplicates'] == int(name == 'five_round_sustained_modeling' and room['phase'] == 'COMMITTED')
                    wanted = {k: e for k, e in room['requests'].items() if k not in accepted and e['client'] == c}
                    assert row['pending'] == wanted
                    totals['retained_round_envelopes'] += len(wanted)
                    totals['duplicate_commits'] += row['duplicates']
                    totals['native_steps'] += len(applied)
                    blend_files.add(path.relative_to(ROOT).as_posix())

                if name == 'four_round_cross_component_shortcut' and r['index'] == 2:
                    assert plan['result']['extra_edges'] == [['c2-p2', 'c2-q1']] and plan['result']['min_edges'] == 1
                if name == 'three_round_five_proposal_coordination' and r['index'] == 2:
                    assert plan['result']['min_edges'] == 2
                    assert plan['result']['counts']['checks'] == (2 if mode == 'cegar_plan' else 3)
                if name == 'four_round_five_proposal_cycle_guard' and r['index'] == 4:
                    assert room['phase'] == 'ABORTED' and len(room['history']) == 9

            final = session['rounds'][-1]
            for c, end in session['ended'].items():
                assert end['pending'] == final['checks'][c]['record']['pending']
                totals['retained_end_envelopes'] += len(end['pending'])
            final_main_values[name] = {k: v['x'] for k, v in final['room']['state'].items()}

        for f in fixtures:
            pair = [s for s in result['sessions'] if s['name'] == f['case']['name']]
            assert len(pair) == 2
            assert encode([r['room'] for r in pair[0]['rounds']]) == encode([r['room'] for r in pair[1]['rounds']])

        reopen_dir = native / ('reopen-' + binary.parent.name)
        opened = read(reopen_dir / 'summary.json')
        assert opened['status'] == 'pass' and opened['files'] == len(opened['records']) == 144
        assert read(reopen_dir / 'command.json')['exit_code'] == 0
        assert {r['path'] for r in opened['records']} == {p.relative_to(ROOT).as_posix() for p in folder.rglob('*.blend')}
        for row in opened['records']:
            assert sha(ROOT / row['path']) == row['sha256'], row['path']
        totals['reopened_files'] += opened['files']

    actual = read(native / 'summary.json')
    assert actual['status'] == 'pass' and actual['contract'] == CONTRACT
    for k in ['sessions', 'rounds', 'native_steps', 'reopened_files']:
        assert actual[k] == totals[k], k
    assert actual['committed'] == totals['COMMITTED'] == 84
    assert actual['aborted'] == totals['ABORTED'] == 12
    assert actual['max_committed_revision'] == 15
    assert actual['detector_calls_total'] == sum(calls.values()) == 206
    assert actual['detector_calls_by_mode'] == {
        m: calls[m, 'initialize'] + calls[m, 'search'] for m in MODES
    } == {'cegar_plan': 102, 'staged_enum': 104}
    assert len(blend_files) == totals['reopened_files'] == 288
    assert actual['reconnections'] == totals['reconnections'] == 8
    assert actual['stale_ready_rejected'] == totals['stale_ready'] == 4
    assert actual['deferred_late_proposals'] == totals['deferred_late'] == 4
    assert actual['duplicate_proposals_ignored'] == totals['duplicate_proposals'] == 112
    assert totals['repeat_ready_requests'] == 84 and totals['duplicate_commits'] == 60
    assert len(root_queries) == 23 and len(detector_queries) == 46

    # 5. Verify STATE (revision 57), master plan checkboxes, comparison-branch preservation, and Markdown links
    state_text = (ROOT / '.research/STATE.md').read_text(encoding='utf-8')
    assert '- revision：57' in state_text and '2026-12-03（MH1）' in state_text
    branches = lambda t: [line for line in t.splitlines() if line.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
    assert branches(state_text) == branches(backups['.research/STATE.md'].read_text(encoding='utf-8'))

    plan_text = (ROOT / 'study/research-progress-2026-11-24.md').read_text(encoding='utf-8')
    assert all(re.search(r'^- \[ \] \*\*' + p + r'：', plan_text, re.M) for p in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9'])

    docs = [
        ROOT / 'study/research-progress-2026-12-03-multievent-host.md',
        ROOT / 'study/research-progress-2026-11-24.md',
        HERE / 'README.md',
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
    collect.extend([ROOT / '.research/STATE.md', ROOT / 'study/research-progress-2026-11-24.md'])
    for p in collect:
        artifacts[p.relative_to(ROOT).as_posix()] = sha(p)

    result = dict(
        status='pass',
        audited_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        contract=CONTRACT,
        source_paths=len(all_sources),
        source_snapshots=sum(len(read(OUT / s / 'plan.lock.json')['sources']) for s in stages),
        prior_preserved=len(preserved),
        prepared=prepared,
        native_totals=dict(totals),
        detector_calls={m: {site: calls[m, site] for site in ['initialize', 'search']} for m in MODES},
        unique_root_queries=len(root_queries),
        unique_detector_queries=len(detector_queries),
        final_main_values=final_main_values,
        local_links=links,
        pending_persistence='Protocol logs only; not recovered from saved blend files',
        scope='Full MH1 record reconstruction, 288 .blend SHA-256 verification, and 25,505 prior-artifact verification; no rerun of experiments',
        audit_source='Added after native execution and sealed in delivery-verification.json',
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
        assert all(result[k] == prev[k] for k in result if k != 'audited_at')
    print(encode({k: len(v) if k == 'artifacts' else v for k, v in result.items()}), flush=True)


if __name__ == '__main__':
    main('--seal' in sys.argv)
