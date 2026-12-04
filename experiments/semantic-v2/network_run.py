"""Bounded localhost fault-injection harness for two fresh Blender processes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import time
import traceback

from codec import decode, encode
import detector
from network_cases import scenarios
import reference

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BINARIES = [Path('D:/Blender/blender-4.5.15-windows-x64/blender.exe'),
            Path('D:/Blender/blender-5.2.3-windows-x64/blender.exe')]


def run_version(binary, out):
    out.mkdir(parents=True, exist_ok=False)
    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    listener.listen(4)
    listener.settimeout(45)
    port = listener.getsockname()[1]
    clients, processes, logs, trace, results = {}, {}, {}, [], []
    start = time.perf_counter_ns()

    def accept(resume=False):
        s, _ = listener.accept()
        s.settimeout(40)
        reader = s.makefile('rb')
        hello = decode(reader.readline())
        assert hello['type'] == 'hello' and hello['client'] in {'alice', 'bob'}, hello
        assert bool(hello['resume']) == resume, hello
        trace.append(dict(event='connected', hello=hello, t_ns=time.perf_counter_ns()-start))
        return hello['client'], (s, reader)

    def send(client, msg, fragment=False):
        payload = (encode(msg) + '\n').encode()
        s = clients[client][0]
        if fragment:
            s.sendall(payload[:7])
            time.sleep(0.01)
            s.sendall(payload[7:])
        else:
            s.sendall(payload)
        trace.append(dict(event='sent', client=client, message=msg, fragmented=fragment, t_ns=time.perf_counter_ns()-start))

    def receive(client):
        line = clients[client][1].readline()
        if not line:
            raise EOFError('Client disconnected while server expected message: ' + client)
        msg = decode(line)
        trace.append(dict(event='received', client=client, message=msg, t_ns=time.perf_counter_ns()-start))
        return msg

    try:
        for client in ['alice', 'bob']:
            output = out / client
            output.mkdir()
            logs[client] = (output / 'blender.log').open('w', encoding='utf-8')
            environment = os.environ.copy()
            for key, folder in [('BLENDER_USER_CONFIG', 'config'), ('BLENDER_USER_SCRIPTS', 'scripts'),
                                ('BLENDER_USER_DATAFILES', 'datafiles')]:
                directory = output / 'profile' / folder
                directory.mkdir(parents=True)
                environment[key] = str(directory.resolve())
            command = [str(binary), '--background', '--factory-startup', '--python-exit-code', '7',
                       '--python', str(HERE / 'blender_client.py'), '--', '--port', str(port),
                       '--client', client, '--output', str(output)]
            processes[client] = subprocess.Popen(command, stdout=logs[client], stderr=subprocess.STDOUT,
                                                 cwd=ROOT, env=environment, creationflags=subprocess.CREATE_NO_WINDOW)
        for _ in range(2):
            name, connection = accept()
            assert name not in clients
            clients[name] = connection
        for item in scenarios():
            base = detector.evaluate(item['initial'], {}, detector.new_work())
            for index, client in enumerate(['alice', 'bob']):
                send(client, dict(type='init', name=item['name'], state=base, operation=item['operations'][index]), item['schedule']=='fragment')
            proposals, duplicates, seen = [], 0, {}
            for client in ['alice', 'bob']:
                msg = receive(client)
                assert msg['type'] == 'proposal' and msg['id'] == item['name'] + ':' + client
                seen[msg['id']] = msg
                proposals.append(msg)
                if client == 'alice':
                    duplicate = receive(client)
                    assert duplicate == msg
                    duplicates += 1
            operations = [m['operation'] for m in proposals]
            assert operations == item['operations'], 'Native capture changed declared operation'
            candidate = detector.assess(base, [], operations)
            oracle = reference.assess(base, [], operations)
            assert candidate['status'] == oracle['status'] == item['expected'], (item, candidate, oracle)
            status = candidate['status']
            accepted = list(seen) if status == 'SAFE' else []
            revision, final = 0, base
            if status == 'SAFE':
                assert candidate['state'] == oracle['state']
                revision, final = 1, candidate['state']
                first = dict(type='commit', revision=1, state=final, accepted_ids=accepted)
                if item['schedule'] in {'reorder', 'reconnect'}:
                    final = detector.execute(final, dict(base=1, writes={'z': {'x': 9}}), {}, detector.new_work())
                    revision = 2
                if item['schedule'] == 'reconnect':
                    for s, reader in clients.values():
                        s.shutdown(socket.SHUT_RDWR)
                        reader.close()
                        s.close()
                    clients = {}
                    for _ in range(2):
                        name, connection = accept(resume=True)
                        clients[name] = connection
                    for client in clients:
                        send(client, dict(type='snapshot', revision=revision, state=final, accepted_ids=accepted))
                elif item['schedule'] == 'reorder':
                    for client in clients:
                        send(client, dict(type='commit', revision=2, state=final, accepted_ids=[]))
                        send(client, first)
                        send(client, first)
                else:
                    for client in clients:
                        send(client, first, item['schedule']=='fragment')
            else:
                for client in clients:
                    send(client, dict(type='reject', revision=0, state=base, status=status, witness=candidate.get('witness')))
            for client in clients:
                send(client, dict(type='check', revision=revision, state=final, status=status))
            checked = {client: receive(client) for client in clients}
            assert all(r['type'] == 'checked' for r in checked.values())
            assert checked['alice']['actual'] == checked['bob']['actual']
            if item['schedule'] == 'reorder':
                assert all(r['applied'] == [1, 2] and r['duplicate_commits'] == 1 for r in checked.values()), checked
            if item['schedule'] == 'reconnect':
                assert all(r['applied'] == ['snapshot:2'] for r in checked.values()), checked
            results.append(dict(case=item['name'], status=status, schedule=item['schedule'], method=candidate.get('method'),
                                duplicate_proposals_ignored=duplicates, final_revision=revision, clients=checked))
            print(binary.parent.name, item['name'], status, 'HOST_OK', flush=True)
        for client in clients:
            send(client, dict(type='finish'))
        exits = {client: process.wait(timeout=30) for client, process in processes.items()}
        assert all(code == 0 for code in exits.values()), exits
        versions = {client: json.loads((out/client/'result.json').read_text(encoding='utf-8'))['version'] for client in clients}
        summary = dict(status='pass', binary=str(binary), binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                       versions=versions, cases=results, exit_codes=exits, transport='localhost TCP; application-level injected schedules')
        (out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
        return summary
    except Exception:
        (out / 'error.txt').write_text(traceback.format_exc(), encoding='utf-8')
        raise
    finally:
        (out / 'trace.jsonl').write_text(''.join(encode(r) + '\n' for r in trace), encoding='utf-8', newline='\n')
        listener.close()
        for s, reader in clients.values():
            reader.close()
            s.close()
        for process in processes.values():
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
        for log in logs.values():
            log.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    output = ROOT / 'results/semantic-v2/2026-11-24' / args.run_id
    output.mkdir(parents=True, exist_ok=False)
    manifest = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.iterdir() if p.suffix in {'.py', '.md'}}
    (output / 'inputs.lock.json').write_text(encode(dict(files=manifest, scenarios=scenarios())) + '\n', encoding='utf-8')
    results = [run_version(binary, output / binary.parent.name) for binary in BINARIES]
    (output / 'summary.json').write_text(json.dumps(dict(status='pass', versions=[r['versions'] for r in results],
                scenario_version_pairs=sum(len(r['cases']) for r in results), host_checks=sum(len(r['cases'])*2 for r in results)), indent=2) + '\n', encoding='utf-8')
    print('SR2_NETWORK_HOST_ALL_OK', flush=True)


if __name__ == '__main__':
    main()
