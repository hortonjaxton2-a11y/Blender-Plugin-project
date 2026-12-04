"""Run MH1 multi-round (>5 events, up to 5 proposals/round) tasks over real TCP in Blender 4.5.15 & 5.2.3 LTS."""
from copy import deepcopy
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import traceback

from mh_common import (
    ROOT, HERE, OUT, CONTRACT, MODES, MEMBERS, BINARIES, PEER_SCRIPT, REOPEN_SCRIPT,
    Session, read, save, encode, decode, sha, freeze, verify_snapshot, snapshot, replay,
)


def profile(directory):
    env = os.environ.copy()
    for key, name in [
        ('BLENDER_USER_CONFIG', 'config'),
        ('BLENDER_USER_SCRIPTS', 'scripts'),
        ('BLENDER_USER_DATAFILES', 'datafiles'),
    ]:
        path = directory / 'profile' / name
        path.mkdir(parents=True, exist_ok=True)
        env[key] = str(path.resolve())
    return env


def run_version(binary, out, fixtures):
    out.mkdir(parents=True, exist_ok=False)
    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    listener.listen(4)
    listener.settimeout(60)
    port = listener.getsockname()[1]
    clients, processes, logs, commands, versions = {}, {}, {}, {}, {}
    trace, sessions = [], []
    start = time.perf_counter_ns()

    def record(kind, **values):
        trace.append(deepcopy(dict(kind=kind, ns=time.perf_counter_ns() - start, **values)))

    def accept():
        conn, _ = listener.accept()
        conn.settimeout(60)
        reader = conn.makefile('rb')
        hello = decode(reader.readline())
        assert hello['type'] == 'hello' and hello['client'] in MEMBERS
        record('connect', hello=hello)
        return hello, (conn, reader)

    def send(client, message, fragment=False):
        data = (encode(message) + '\n').encode()
        if fragment:
            clients[client][0].sendall(data[:7])
            time.sleep(0.002)
            clients[client][0].sendall(data[7:])
        else:
            clients[client][0].sendall(data)
        record('send', client=client, message=message, fragmented=fragment)

    def receive(client):
        raw = clients[client][1].readline()
        if not raw:
            raise EOFError('Disconnected: ' + client)
        message = decode(raw)
        record('receive', client=client, message=message)
        return message

    def reconnect(client):
        conn, reader = clients.pop(client)
        conn.shutdown(socket.SHUT_RDWR)
        reader.close()
        conn.close()
        hello, pair = accept()
        assert hello['client'] == client
        clients[client] = pair
        return hello

    try:
        for client in MEMBERS:
            directory = out / client
            directory.mkdir()
            env = profile(directory)
            logs[client] = (directory / 'blender.log').open('w', encoding='utf-8')
            command = [
                str(binary), '--background', '--factory-startup', '--python-exit-code', '7',
                '--python', str(PEER_SCRIPT), '--',
                '--port', str(port), '--client', client, '--output', str(directory.resolve()),
            ]
            commands[client] = dict(argv=command, profiles={k: v for k, v in env.items() if k.startswith('BLENDER_USER_')})
            processes[client] = subprocess.Popen(
                command, stdout=logs[client], stderr=subprocess.STDOUT,
                env=env, cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW,
            )

        for _ in MEMBERS:
            hello, pair = accept()
            client = hello['client']
            assert client not in clients and hello['resume'] is None
            clients[client] = pair
            versions[client] = hello['version']

        for mode in MODES:
            for fixture in fixtures:
                case = fixture['case']
                name = case['name']
                epoch = 'epoch:' + name
                fragmented = (name == 'five_round_sustained_modeling')
                carried_ids_by_client = {c: set() for c in MEMBERS}

                with Session(mode) as session:
                    for client in MEMBERS:
                        send(client, dict(
                            type='start', session=mode + '-' + name, epoch=epoch, scenario=name,
                            root_state=fixture['root_state'], bootstrap=fixture['bootstrap'],
                        ), fragmented)
                    started = {c: receive(c) for c in MEMBERS}
                    for message in started.values():
                        assert message['type'] == 'started' and message['revision'] == len(case['history'])
                        assert message['history'] == case['history'] and len(message['steps']) == len(case['history'])
                        assert message['initial']['actual'] == {k: float(v['x']) for k, v in fixture['root_state'].items()}

                    history, rounds = deepcopy(case['history']), []
                    for index, spec in enumerate(case['rounds'], 1):
                        room = session.new_round(case['initial'], history, epoch, name + f':r{index}')
                        proposals = spec['events']
                        duplicates = stale_ready = deferred_count = 0

                        stale_flag = (name == 'four_round_cross_component_shortcut' and index == 4)
                        for client in MEMBERS:
                            new_ops = [] if spec.get('carry') else [
                                e for e in proposals if e['client'] == client and e['id'] not in carried_ids_by_client[client]
                            ]
                            send(client, dict(
                                type='begin_round', round_id=room.round_id, epoch=epoch,
                                base_revision=room.base_revision, state=room.state, history=history,
                                operations=new_ops, stale_ready=stale_flag,
                            ), fragmented)
                            if spec.get('late') is not None and spec['late']['client'] == client:
                                send(client, dict(type='capture_later', event=spec['late']), fragmented)

                        for client in MEMBERS:
                            while True:
                                msg = receive(client)
                                if msg['type'] == 'seal':
                                    assert msg['ids'] == [e['id'] for e in proposals if e['client'] == client]
                                    send(client, dict(type='seal_result', result=room.seal(client, msg['ids'])))
                                    break
                                assert msg['type'] == 'proposal' and msg['event'] in proposals and msg['event']['client'] == client
                                result = room.submit(client, msg['event'])
                                duplicates += (result['status'] == 'DUPLICATE')
                                send(client, dict(type='receipt', result=result))
                        assert duplicates == sum(e['client'] == 'alice' for e in proposals)

                        if room.phase == 'PREPARED':
                            for client in MEMBERS:
                                send(client, room.prepare_message(), fragmented)
                            for client in MEMBERS:
                                while True:
                                    msg = receive(client)
                                    if msg['type'] == 'proposal':
                                        assert spec.get('late') is not None and msg['event'] == spec['late']
                                        res_late = room.submit(client, msg['event'])
                                        assert res_late['status'] == 'DEFER_NEXT_ROUND'
                                        deferred_count += 1
                                        send(client, dict(type='receipt', result=res_late))
                                        continue
                                    assert msg['type'] == 'ready'
                                    result = room.ready(client, msg['epoch'], msg['digest'])
                                    stale_ready += (result['status'] == 'INVALID_ACK')
                                    send(client, dict(type='ready_result', result=result))
                                    if result['status'] != 'INVALID_ACK':
                                        break

                        assert room.phase == spec['expected'], (name, mode, index, room.phase, room.reason)
                        assert stale_ready == int(stale_flag)
                        assert deferred_count == int(spec.get('late') is not None)
                        expected_steps = replay(case['initial'], room.history)
                        for item in room.journal:
                            assert item['state'] == expected_steps[item['revision'] - 1]['state']

                        steps = {c: [] for c in MEMBERS}
                        reconnection = None

                        def native_step(client, msg):
                            assert msg['type'] == 'step_applied'
                            row = msg['record']
                            expected = next(e for e in room.journal if e['revision'] == row['revision'])
                            assert row['event'] == expected['event']
                            assert row['actual'] == {k: float(v['x']) for k, v in expected['state'].items()}
                            assert row['revision'] not in [s['revision'] for s in steps[client]]
                            steps[client].append(row)

                        if room.phase == 'COMMITTED':
                            before_hist = deepcopy(room.history)
                            call_cnt = len(session.calls)
                            send('alice', dict(type='repeat_ready'))
                            msg = receive('alice')
                            assert msg['type'] == 'ready'
                            result = room.ready('alice', msg['epoch'], msg['digest'])
                            assert result['status'] == 'ALREADY_COMMITTED' and room.history == before_hist and len(session.calls) == call_cnt
                            send('alice', dict(type='ready_result', result=result))

                            partial = (name == 'four_round_cross_component_shortcut' and index == 2)
                            if partial:
                                send('alice', room.journal[0])
                                native_step('alice', receive('alice'))
                                hello = reconnect('alice')
                                revision = room.base_revision + 1
                                retained = {
                                    e['id']: e for e in proposals
                                    if e['client'] == 'alice' and e['id'] != room.journal[0]['event']['id']
                                }
                                assert hello['resume'] == dict(epoch=epoch, round_id=room.round_id, revision=revision, pending=retained)
                                response = room.resume('alice', epoch, revision)
                                assert response['commits'] == room.journal[1:]
                                send('alice', dict(type='replay', result=response))
                                reconnection = dict(kind='partial_commit_reconnect', client='alice', hello=hello, result=response)

                            for client in MEMBERS:
                                if partial and client == 'alice':
                                    continue
                                delivery = (list(reversed(room.journal)) + [room.journal[0]]) if fragmented else room.journal
                                for item in delivery:
                                    send(client, item, fragmented)

                            for client in MEMBERS:
                                while True:
                                    msg = receive(client)
                                    if msg['type'] == 'step_applied':
                                        native_step(client, msg)
                                        continue
                                    assert msg['type'] == 'applied'
                                    assert room.acknowledge_applied(client, msg['epoch'], msg['digest'], msg['revision'])['status'] == 'APPLIED'
                                    break
                                assert [s['revision'] for s in steps[client]] == list(range(room.base_revision + 1, len(room.history) + 1))
                            if partial:
                                msg = receive('alice')
                                assert msg['type'] == 'replayed' and msg['revision'] == len(room.history) and not msg['pending']
                            assert room.applied_members == set(MEMBERS)
                        else:
                            assert not room.journal and room.history == history
                            for client in MEMBERS:
                                send(client, dict(type='abort', state=room.state, revision=len(history)))

                        accepted = {e['id'] for e in room.history}
                        pending = {
                            c: {k: e for k, e in room.requests.items() if k not in accepted and e['client'] == c}
                            for c in MEMBERS
                        }
                        carried_ids_by_client = {c: set(pending[c]) for c in MEMBERS}

                        for client in MEMBERS:
                            send(client, dict(
                                type='check', index=index, phase=room.phase, revision=len(room.history),
                                history=room.history, state=room.state, pending=pending[client],
                            ))
                        checks = {c: receive(c) for c in MEMBERS}
                        for client, msg in checks.items():
                            assert msg['type'] == 'checked' and msg['record']['pending'] == pending[client]
                            assert msg['record']['actual'] == {k: float(v['x']) for k, v in room.state.items()}
                            assert msg['record']['object_ids'] == started[client]['initial']['object_ids']
                            assert msg['record']['duplicates'] == int(fragmented and room.phase == 'COMMITTED' and len(room.journal) >= 1)

                        if name == 'four_round_abort_retain_and_recover' and index == 3:
                            call_cnt = len(session.calls)
                            hello = reconnect('bob')
                            assert hello['resume'] == dict(epoch=epoch, round_id=room.round_id, revision=len(history), pending=pending['bob'])
                            response = room.resume('bob', epoch, len(history))
                            assert response['commits'] == [] and set(response['retained_ids']) == set(room.requests)
                            send('bob', dict(type='replay', result=response))
                            msg = receive('bob')
                            assert msg['type'] == 'replayed' and msg['pending'] == pending['bob'] and len(session.calls) == call_cnt
                            reconnection = dict(kind='aborted_retain_reconnect', client='bob', hello=hello, result=response)

                        observed = snapshot(room)
                        assert encode(observed) == encode(fixture['models'][mode]['rooms'][index - 1])
                        rounds.append(dict(
                            index=index, room=observed, checks=checks, native_steps=steps,
                            duplicate_proposals=duplicates, stale_ready=stale_ready,
                            deferred_late=deferred_count, reconnection=reconnection,
                        ))
                        history = room.history

                    assert encode(session.calls) == encode(fixture['models'][mode]['calls'])
                    assert encode(session.plans) == encode(fixture['models'][mode]['plans'])
                    for client in MEMBERS:
                        send(client, dict(type='end_case', pending=pending[client]))
                    ended = {c: receive(c) for c in MEMBERS}
                    for c, msg in ended.items():
                        assert msg == dict(type='ended', client=c, revision=len(history), pending=pending[c])
                    sessions.append(dict(
                        name=name, mode=mode, started=started, rounds=rounds,
                        calls=session.calls, plans=session.plans, ended=ended,
                    ))
                print(binary.parent.name, mode, name, f'rev={len(history)}', 'MH1_NATIVE_OK', flush=True)

        # Verify state/history equivalence across modes on the same Blender binary
        for f in fixtures:
            pair = [s for s in sessions if s['name'] == f['case']['name']]
            assert len(pair) == 2
            for r0, r1 in zip(pair[0]['rounds'], pair[1]['rounds']):
                assert r0['room']['phase'] == r1['room']['phase']
                assert r0['room']['state'] == r1['room']['state']
                assert r0['room']['history'] == r1['room']['history']

        for c in MEMBERS:
            send(c, dict(type='finish'))
        exits = {c: p.wait(timeout=45) for c, p in processes.items()}
        assert set(exits.values()) == {0}
        for c in MEMBERS:
            assert read(out / c / 'result.json')['status'] == 'pass'

        result = dict(
            status='pass', contract=CONTRACT, binary=str(binary), binary_sha256=sha(binary),
            versions=versions, exit_codes=exits, commands=commands, sessions=sessions,
        )
        save(out / 'summary.json', result)
        return result
    except Exception as exc:
        save(out / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc(), completed_sessions=len(sessions)))
        raise
    finally:
        listener.close()
        for conn, reader in clients.values():
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            reader.close()
            conn.close()
        forced = []
        for c, p in processes.items():
            if p.poll() is None:
                forced.append(c)
                p.terminate()
                p.wait(timeout=15)
        for log in logs.values():
            log.close()
        with socket.socket() as probe:
            probe.settimeout(1)
            closed = probe.connect_ex(('127.0.0.1', port)) != 0
        save(out / 'cleanup.json', dict(port=port, port_closed=closed, forced=forced, exits={c: p.poll() for c, p in processes.items()}))
        save(out / 'trace.json', trace)


def main(stage, prepared):
    source = OUT / prepared
    verify_snapshot(source)
    assert read(source / 'summary.json')['status'] == 'pass'
    fixtures = read(source / 'fixtures.json')
    out = freeze(stage, dict(
        prepared=prepared,
        fixtures_sha256=sha(source / 'fixtures.json'),
        contract=CONTRACT,
        cases=[f['case'] for f in fixtures],
    ))
    summaries, reopened = [], []
    for binary in BINARIES:
        directory = out / binary.parent.name
        summaries.append(run_version(binary, directory, fixtures))
        target = out / ('reopen-' + binary.parent.name)
        target.mkdir()
        scenes = {p: sha(p) for p in directory.rglob('*.blend')}
        command = [
            str(binary), '--background', '--factory-startup', '--python-exit-code', '7',
            '--python', str(REOPEN_SCRIPT), '--',
            '--source', str(directory.resolve()),
            '--output', str((target / 'summary.json').resolve()),
        ]
        with (target / 'blender.log').open('w', encoding='utf-8') as log:
            result = subprocess.run(
                command, cwd=ROOT, env=profile(target), stdout=log, stderr=subprocess.STDOUT,
                timeout=300, creationflags=subprocess.CREATE_NO_WINDOW,
            )
        save(target / 'command.json', dict(argv=command, exit_code=result.returncode))
        assert result.returncode == 0, f'reopen failed for {binary}'
        opened = read(target / 'summary.json')
        assert opened['status'] == 'pass' and opened['files'] == len(scenes)
        assert all(sha(p) == h for p, h in scenes.items())
        reopened.append(opened['files'])
        print(binary.parent.name, 'REOPEN_OK', opened['files'], flush=True)

    all_rounds = [r for v in summaries for s in v['sessions'] for r in s['rounds']]
    det_by_mode = {
        m: sum(len(s['calls']) for v in summaries for s in v['sessions'] if s['mode'] == m)
        for m in MODES
    }
    summary = dict(
        status='pass',
        contract=CONTRACT,
        versions=[v['versions'] for v in summaries],
        sessions=sum(len(v['sessions']) for v in summaries),
        rounds=len(all_rounds),
        committed=sum(r['room']['phase'] == 'COMMITTED' for r in all_rounds),
        aborted=sum(r['room']['phase'] == 'ABORTED' for r in all_rounds),
        max_committed_revision=max(len(r['room']['history']) for r in all_rounds),
        native_steps=sum(len(steps) for r in all_rounds for steps in r['native_steps'].values()),
        reopened_files=sum(reopened),
        detector_calls_total=sum(det_by_mode.values()),
        detector_calls_by_mode=det_by_mode,
        reconnections=sum(r['reconnection'] is not None for r in all_rounds),
        stale_ready_rejected=sum(r['stale_ready'] for r in all_rounds),
        deferred_late_proposals=sum(r['deferred_late'] for r in all_rounds),
        duplicate_proposals_ignored=sum(r['duplicate_proposals'] for r in all_rounds),
        scope='Three-client multi-round (>5 events, up to 5 proposals/round) localhost TCP & dual-Blender reopen verification',
    )
    save(out / 'summary.json', summary)
    print('MH1_HOST_ALL_OK', encode(summary), flush=True)


if __name__ == '__main__':
    stage = sys.argv[1]
    assert not (OUT / stage).exists(), 'use a fresh stage; preserve previous attempts'
    try:
        main(stage, sys.argv[2])
    except Exception as exc:
        if (OUT / stage).exists():
            save(OUT / stage / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc()))
        raise
