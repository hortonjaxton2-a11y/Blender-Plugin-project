"""Read-only reconstruction of NH1 evidence; --seal writes the initial receipt."""
from collections import Counter
from datetime import datetime, timezone, timedelta
import difflib
from pathlib import Path
import re
import sys

from nh_common import (ROOT, HERE, OUT, PRIOR, BINARIES, MODES, MEMBERS, read, save, sha, encode,
    verify_snapshot, cases)


def main(seal=False):
    sources = set()
    for stage in ['prepared', 'native']:
        verify_snapshot(OUT / stage)
        lock = read(OUT / stage / 'plan.lock.json')
        sources.update(lock['sources'])
        assert lock['prior_receipt'] == sha(PRIOR / 'delivery-verification.json')
        for p, h in lock['dependency']['files'].items(): assert sha(ROOT / lock['dependency_path'] / p) == h, p
    old = (ROOT / 'experiments/host-prefix-v1/peer.py').read_text(encoding='utf-8')
    new = (HERE / 'peer.py').read_text(encoding='utf-8')
    expected_diff = ''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
        fromfile='host-prefix-v1/peer.py', tofile='n2-host-v1/peer.py'))
    assert (HERE / 'peer-origin.diff').read_text(encoding='utf-8') == expected_diff
    prior = read(PRIOR / 'delivery-verification.json')
    mutable = {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}
    backups = {
        '.research/STATE.md': ROOT / '.research/verification/STATE-before-2026-12-03-nh1-rev50.md',
        'study/research-progress-2026-11-24.md': ROOT / '.research/verification/plan-before-2026-12-03-nh1-rev50.md'}
    for p, backup in backups.items(): assert sha(backup) == prior['artifacts'][p], p
    for p, h in prior['artifacts'].items():
        if p not in mutable: assert sha(ROOT / p) == h, p
    prep = OUT / 'prepared'; native = OUT / 'native'
    fixtures = read(prep / 'fixtures.json')
    assert read(prep / 'inputs.json')['cases'] == cases() == [f['case'] for f in fixtures]
    assert read(native / 'inputs.json')['fixtures_sha256'] == sha(prep / 'fixtures.json')
    prepared = read(prep / 'summary.json')
    assert prepared['status'] == 'pass' and prepared['cases'] == len(fixtures)
    assert prepared['plans'] == sum(len(m['plans']) for f in fixtures for m in f['models'].values()) == 26
    assert prepared['detector_calls'] == sum(len(m['calls']) for f in fixtures for m in f['models'].values()) == 83
    assert prepared['reference_edge_attempts'] == sum(len(r['attempts']) for f in fixtures for m in f['models'].values() for r in m['references']) == 286
    totals = Counter(); calls = Counter(); root_queries = set(); detector_queries = set(); files = set(); outcomes = {}
    for binary in BINARIES:
        folder = native / binary.parent.name
        result = read(folder / 'summary.json'); cleanup = read(folder / 'cleanup.json')
        assert result['status'] == 'pass' and result['binary_sha256'] == sha(binary)
        assert set(result['exit_codes'].values()) == set(cleanup['exits'].values()) == {0}
        assert cleanup['port_closed'] and not cleanup['forced']
        assert len(set(result['versions'].values())) == 1
        trace = read(folder / 'trace.json')
        sent = [row for row in trace if row['kind'] == 'send']
        totals['tcp_messages_sent'] += len(sent)
        totals['tcp_messages_received'] += sum(row['kind'] == 'receive' for row in trace)
        totals['tcp_handshakes'] += sum(row['kind'] == 'connect' for row in trace)
        totals['fragmented_messages'] += sum(row['fragmented'] for row in sent)
        totals['repeat_ready_requests'] += sum(row['message']['type'] == 'repeat_ready' for row in sent)
        peers = {c: read(folder / c / 'result.json') for c in MEMBERS}
        assert all(peer['status'] == 'pass' for peer in peers.values())
        assert len(result['sessions']) == len(fixtures) * len(MODES)
        for session in result['sessions']:
            name, mode = session['name'], session['mode']; label = mode + '-' + name
            fixture = next(f for f in fixtures if f['case']['name'] == name)
            model = fixture['models'][mode]; case = fixture['case']
            totals['sessions'] += 1; totals['plans'] += len(session['plans'])
            assert encode(session['calls']) == encode(model['calls'])
            assert encode(session['plans']) == encode(model['plans'])
            for call in session['calls']:
                calls[mode, call['site']] += 1; detector_queries.add(encode(call['query']))
            for plan in session['plans']: root_queries.add(encode(plan['query']))
            for c, start in session['started'].items():
                assert start['revision'] == 0 and start['history'] == start['steps'] == []
                assert start['initial']['actual'] == {k: float(v['x']) for k, v in fixture['root_state'].items()}
                events = [e for e in peers[c]['events'] if e['session'] == label]
                captures = [e['event'] for e in events if e['kind'] == 'capture']
                assert captures == [e for spec in case['rounds'] if not spec.get('carry') for e in spec['events'] if e['client'] == c]
                assert [e['record'] if 'record' in e else e for e in events if e['kind'] == 'round_checked'] == [r['checks'][c]['record'] for r in session['rounds']]
                assert len([e for e in events if e['kind'] == 'native_step']) == sum(len(r['native_steps'][c]) for r in session['rounds'])
            for r, expected, spec, plan in zip(session['rounds'], model['rooms'], case['rounds'], session['plans']):
                assert encode(r['room']) == encode(expected)
                room = r['room']; totals['rounds'] += 1; totals[room['phase']] += 1
                totals['duplicate_proposals'] += r['duplicate_proposals']; totals['stale_ready'] += r['stale_ready']
                totals['reconnections'] += r['reconnection'] is not None
                if r['reconnection']:
                    resume = r['reconnection']['hello']['resume']; response = r['reconnection']['result']
                    assert response['status'] == 'REPLAY'
                    assert response['commits'] == [e for e in room['journal'] if e['revision'] > resume['revision']]
                    if name == 'local_revisions_then_link':
                        assert resume['revision'] == 1 and set(resume['pending']) == {'r1-a1'}
                    else: assert name == 'same_values_wrong_entry' and resume['pending'] == {'q': spec['events'][1]}
                if room['phase'] == 'ABORTED':
                    assert not room['journal'] and room['packet'] is None
                    expected_status = 'REJECTED' if name == 'six_event_bound' else 'UNRESOLVED'
                    assert plan['result']['status'] == expected_status
                    if name == 'six_event_bound':
                        assert plan['result']['base_label'] == 'UNKNOWN' and len(room['history']) == 5
                        assert len(plan['query']['history']) + len(plan['query']['proposals']) == 6
                for c, check in r['checks'].items():
                    row = check['record']; path = folder / c / row['blend']; assert path.exists()
                    assert row['actual'] == {k: float(v['x']) for k, v in room['state'].items()}
                    assert row['object_ids'] == session['started'][c]['initial']['object_ids']
                    applied = [e['revision'] for e in room['journal']]
                    assert row['applied'] == applied == [e['revision'] for e in r['native_steps'][c]]
                    assert row['duplicates'] == int(name == 'independent_adjustments')
                    wanted = {e['id']: e for e in spec['events'] if e['client'] == c} if room['phase'] == 'ABORTED' else {}
                    assert row['pending'] == wanted
                    totals['retained_round_envelopes'] += len(wanted)
                    totals['duplicate_commits'] += row['duplicates']; totals['native_steps'] += len(applied)
                    files.add(path.relative_to(ROOT).as_posix())
                if name == 'local_revisions_then_link' and r['index'] == 1:
                    assert plan['result']['extra_edges'] == [['r1-a1', 'r1-b']]
                    assert plan['result']['counts']['checks'] == (3 if mode == 'oc1' else 2)
            final = session['rounds'][-1]
            for c, end in session['ended'].items():
                assert end['pending'] == final['checks'][c]['record']['pending']
                totals['retained_end_envelopes'] += len(end['pending'])
            if case['group'] == 'scripted_workflow':
                assert len(final['room']['history']) == 5 and len(session['rounds']) == 2
                outcomes[name] = {k: v['x'] for k, v in final['room']['state'].items() if k in ['a', 'b', 'c', 't', 'u']}
        for f in fixtures:
            pair = [s for s in result['sessions'] if s['name'] == f['case']['name']]
            assert encode([r['room'] for r in pair[0]['rounds']]) == encode([r['room'] for r in pair[1]['rounds']])
        opened = read(native / ('reopen-' + binary.parent.name) / 'summary.json')
        assert opened['status'] == 'pass' and opened['files'] == len(opened['records'])
        assert read(native / ('reopen-' + binary.parent.name) / 'command.json')['exit_code'] == 0
        assert {r['path'] for r in opened['records']} == {p.relative_to(ROOT).as_posix() for p in folder.rglob('*.blend')}
        for row in opened['records']: assert sha(ROOT / row['path']) == row['sha256']
        totals['reopened_files'] += opened['files']
    actual = read(native / 'summary.json')
    assert actual['status'] == 'pass'
    for k in ['sessions', 'rounds', 'native_steps', 'reopened_files']: assert actual[k] == totals[k]
    assert actual['committed'] == totals['COMMITTED'] == 40 and actual['aborted'] == totals['ABORTED'] == 12
    assert actual['detector_calls'] == sum(calls.values()) == 166
    assert len(files) == totals['reopened_files'] == 156
    assert totals['repeat_ready_requests'] == 40 and totals['stale_ready'] == 4 and totals['reconnections'] == 8
    assert not list(OUT.rglob('failure.json'))
    report = ROOT / 'study/research-progress-2026-12-03-n2-host.md'
    links = 0
    for doc in [report, HERE / 'README.md', HERE / 'PROTOCOL.md']:
        for link in re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if '://' in link or link.startswith('#'): continue
            assert (doc.parent / link.split('#')[0]).resolve().exists(), (doc, link)
            links += 1
    result = dict(status='pass', audited_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        source_paths=len(sources), source_snapshots=sum(len(read(OUT / s / 'plan.lock.json')['sources']) for s in ['prepared', 'native']),
        prior_immutable_artifacts=len(prior['artifacts']) - len(mutable), prepared=prepared,
        native_totals=dict(totals), detector_calls={m: {site: calls[m, site] for site in ['initialize', 'search']} for m in MODES},
        unique_root_queries=len(root_queries), unique_detector_queries=len(detector_queries), final_main_values=outcomes,
        links=links, pending_persistence='Protocol logs only; not recovered from saved blend files',
        audit_script='Added after native execution; covered by delivery receipt, not runtime snapshots')
    receipt_path = OUT / 'delivery-verification.json'
    if seal:
        assert not receipt_path.exists(), 'receipt already sealed'
        state = (ROOT / '.research/STATE.md').read_text(encoding='utf-8')
        assert '- revision：51' in state and 'NH1精简N2持续宿主验证完成' in state
        branches = lambda text: [line for line in text.splitlines() if line.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
        assert branches(state) == branches(backups['.research/STATE.md'].read_text(encoding='utf-8'))
        plan = (ROOT / 'study/research-progress-2026-11-24.md').read_text(encoding='utf-8')
        assert all(re.search(r'^- \[ \] \*\*' + p + r'：', plan, re.M) for p in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9'])
        paths = {p for p in OUT.rglob('*') if p.is_file()}
        paths.update(p for p in HERE.iterdir() if p.is_file())
        paths.update([report, ROOT / '.research/STATE.md', ROOT / 'study/research-progress-2026-11-24.md'])
        paths.update(backups.values())
        result['artifacts'] = {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(paths)}
        save(receipt_path, result)
    elif receipt_path.exists():
        receipt = read(receipt_path)
        for p, h in receipt['artifacts'].items():
            if p not in mutable: assert sha(ROOT / p) == h, p
        assert all(result[k] == receipt[k] for k in result if k != 'audited_at')
    print(encode({k: v for k, v in result.items() if k != 'artifacts'}), flush=True)


if __name__ == '__main__': main('--seal' in sys.argv)
