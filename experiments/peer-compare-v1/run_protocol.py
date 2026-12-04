"""Three isolated Blender processes using the uploaded C1 package over loopback TCP."""
from pathlib import Path
import json
import os
import socket
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'results/peer-compare-v1/2026-11-30'
PACKAGE = BASE / 'runtime/c1_collab'
BLENDERS = [Path('D:/Blender/blender-4.5.15-windows-x64/blender.exe'),
            Path('D:/Blender/blender-5.2.3-windows-x64/blender.exe')]
out = BASE / sys.argv[1]
out.mkdir(exist_ok=False)
children, logs, sequences = [], [], {}
summary = {'scope': 'Actual TCP, one Blender server and two independent headless LocalReplica clients; no GUI capture.',
           'checks': [], 'steps': []}


def wait_for(fn, timeout=20):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = fn()
        if value:
            return value
        time.sleep(.04)
    raise TimeoutError('expected state did not arrive')


def launch(name, blender, script, args, config=None):
    folder = out / name
    folder.mkdir()
    for d in ['config', 'tmp', 'scripts']:
        (folder / d).mkdir()
    if config is not None:
        (folder / 'config.json').write_text(json.dumps(config), encoding='utf-8')
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUTF8': '1',
           'BLENDER_USER_CONFIG': str(folder / 'config'), 'BLENDER_USER_SCRIPTS': str(folder / 'scripts'),
           'TEMP': str(folder / 'tmp'), 'TMP': str(folder / 'tmp')}
    log = (folder / 'console.log').open('w', encoding='utf-8')
    logs.append(log)
    proc = subprocess.Popen([str(blender), '--background', '--factory-startup', '--disable-autoexec',
                             '--python-exit-code', '10', '--python', str(script), '--', *map(str, args)],
                            stdout=log, stderr=subprocess.STDOUT, env=env,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    children.append((name, proc))
    return folder


def command(name, action, **kwargs):
    i = sequences[name] = sequences.get(name, 0) + 1
    folder = out / name
    tmp = folder / f'command-{i}.tmp'
    tmp.write_text(json.dumps({'action': action, **kwargs}), encoding='utf-8')
    tmp.replace(folder / f'command-{i}.json')
    response = folder / f'response-{i}.json'
    wait_for(response.exists)
    data = json.loads(response.read_text(encoding='utf-8'))
    assert data['ok'], data
    return data['result']


def same(a, b):
    assert a['faces'] == b['faces'] and a['edges'] == b['edges']
    assert a['vertices'].keys() == b['vertices'].keys()
    assert max((abs(x-y) for k in a['vertices'] for x,y in zip(a['vertices'][k],b['vertices'][k])), default=0) < 1e-5


def settled(after):
    def poll():
        states = [command(n, 'status') for n in ['alice', 'bob']]
        return states if all(s['version'] > after and s['pending'] == 0 for s in states) else None
    a, b = wait_for(poll)
    assert a['version'] == b['version']
    same(a['state'], b['state'])
    return a, b


def record(name, a, b):
    same(a['state'], b['state'])
    summary['checks'].append(name)
    summary['steps'].append({'case': name, 'version': a['version'], 'state': a['state'],
                             'rounds': [m for m in a['messages'] if m['t'] == 'round']})
    (out / 'progress.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')


try:
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    launch('server', BLENDERS[0], PACKAGE / 'c1_server.py',
           ['--port', port, '--delta', '2', '--duration', '55', '--strategy', 'C1C2RDBTOE', '--out', out / 'server.json'])

    def listening():
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=.1):
                return True
        except OSError:
            return False
    wait_for(listening)
    for n, blender in zip(['alice', 'bob'], BLENDERS):
        cfg = {'package': str(PACKAGE), 'port': port, 'name': n}
        launch(n, blender, ROOT / 'experiments/peer-compare-v1/protocol_client.py', [out / n], cfg)
    for n in ['alice', 'bob']:
        wait_for((out / n / 'ready.json').exists)
    a, b = [command(n, 'status') for n in ['alice', 'bob']]
    record('joined_same_snapshot', a, b)
    vertices = sorted(a['state']['vertices'], key=int)
    v, other = int(vertices[0]), int(vertices[-1])
    initial = a['state']['vertices'][str(v)]

    for n, amount in [('alice', .25), ('bob', .5)]:
        command(n, 'edit', type='translate', sel={'v': [v]}, p={'d': [amount, 0, 0]})
    for n in ['alice', 'bob']:
        command(n, 'submit')
    a, b = settled(0)
    assert abs(a['state']['vertices'][str(v)][0] - initial[0] - .75) < 1e-5
    rounds = [m for m in a['messages'] if m['t'] == 'round']
    assert len(rounds) == 1 and len(rounds[0]['kept']) == 2, 'concurrency window not achieved'
    record('same_vertex_relative_translations_compose', a, b)

    previous = a['version']
    assert command('alice', 'undo')['undo_status'] == 'undone'
    command('alice', 'submit')
    a, b = settled(previous)
    assert abs(a['state']['vertices'][str(v)][0] - initial[0] - .5) < 1e-5
    record('undo_preserves_other_author_move', a, b)
    previous = a['version']
    assert command('alice', 'redo')['redo_status'] == 'redone'
    command('alice', 'submit')
    a, b = settled(previous)
    assert abs(a['state']['vertices'][str(v)][0] - initial[0] - .75) < 1e-5
    record('redo_reapplies_own_move', a, b)

    previous = a['version']
    command('alice', 'edit', type='delete', sel={'v': [other]}, p={'context': 'VERTS'})
    command('bob', 'edit', type='translate', sel={'v': [other]}, p={'d': [0, .3, 0]})
    for n in ['alice', 'bob']:
        command(n, 'submit')
    a, b = settled(previous)
    last = [m for m in a['messages'] if m['t'] == 'round'][-1]
    assert len(last['kept']) == 1 and len(last['dropped']) == 1, last
    record('delete_vs_move_retains_one_and_reports_loss', a, b)

    reconnect = command('bob', 'reconnect')
    assert reconnect['name'] == 'bob-2' and reconnect['pending'] == 0
    same(a['state'], reconnect['state'])
    record('reconnect_unique_identity_and_snapshot', a, reconnect)
    previous = a['version']
    command('bob', 'edit', type='translate', sel={'v': [v]}, p={'d': [0, 0, .2]})
    command('bob', 'submit')
    a, b = settled(previous)
    assert abs(a['state']['vertices'][str(v)][2] - initial[2] - .2) < 1e-5
    record('edit_after_reconnect', a, b)
    for n in ['alice', 'bob']:
        command(n, 'save')
        command(n, 'quit')
    for n, proc in children:
        proc.wait(timeout=65 if n == 'server' else 15)
        assert proc.returncode == 0, (n, proc.returncode)
    server = json.loads((out / 'server.json').read_text(encoding='utf-8'))
    # The server's full snapshot encodes faces and wire edges separately.
    assert {str(k): v for k, v in server['final']['add_v'].items()} == a['state']['vertices']
    assert server['final']['add_f'] == a['state']['faces']
    edges = {tuple(sorted(e)) for e in server['final']['add_e']}
    for face in server['final']['add_f'].values():
        edges.update(tuple(sorted((face[i], face[(i+1) % len(face)]))) for i in range(len(face)))
    assert sorted(map(list, edges)) == a['state']['edges']
    summary['server_version'] = server['version']
    summary['blenders'] = [a['blender'], b['blender']]
    summary['status'] = 'pass'
except Exception:
    summary['status'] = 'fail'
    summary['error'] = traceback.format_exc()
finally:
    for n, proc in children:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
    summary['exit_codes'] = {n: p.returncode for n, p in children}
    for log in logs:
        log.close()
    (out / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
print(json.dumps({k: v for k, v in summary.items() if k != 'steps'}, indent=2))
sys.exit(0 if summary['status'] == 'pass' else 1)
