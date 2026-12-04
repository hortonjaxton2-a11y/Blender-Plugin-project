"""Launch two real, isolated Blender hosts and exercise the installed adapter."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import traceback
import uuid

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT/'plugin'


def wait_for(fn, seconds=20):
    end = time.monotonic()+seconds
    while time.monotonic() < end:
        result = fn()
        if result:
            return result
        time.sleep(0.08)
    raise TimeoutError('Timed out waiting for expected host state')


class Host:
    def __init__(self, folder, blender, name, port, token):
        self.folder, self.seq = folder/name, 0
        self.folder.mkdir(parents=True)
        (self.folder/'config.json').write_text(json.dumps(dict(user=name, port=port, token=token)))
        env = {**os.environ, 'BLENDER_USER_RESOURCES': str(self.folder/'config'),
               'BLENDER_USER_CONFIG': str(self.folder/'config'), 'BLENDER_USER_SCRIPTS': str(self.folder/'scripts'),
               'PYTHONDONTWRITEBYTECODE': '1'}
        self.log = (self.folder/'console.log').open('w', encoding='utf8')
        self.proc = subprocess.Popen([str(blender), '--background', '--factory-startup',
                                      '--python', str(PLUGIN/'tests/host_client.py'), '--', str(self.folder)],
                                     env=env, stdout=self.log, stderr=subprocess.STDOUT)

    def command(self, action, **kwargs):
        if self.proc.poll() is not None:
            raise RuntimeError(f'{self.folder.name} exited: {self.proc.returncode}; see console.log')
        self.seq += 1
        path = self.folder/f'command-{self.seq}.json'
        tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps({'action': action, **kwargs}), encoding='utf8')
        tmp.replace(path)
        response = self.folder/f'response-{self.seq}.json'
        wait_for(response.exists)
        value = json.loads(response.read_text(encoding='utf8'))
        if not value['ok']:
            raise AssertionError(value['error'])
        return value['result']

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=10)
        self.log.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--a', default=r'D:\Blender\blender-4.5.15-windows-x64\blender.exe')
    parser.add_argument('--b', default=r'D:\Blender\blender-5.2.3-windows-x64\blender.exe')
    parser.add_argument('--out', default=str(ROOT/'results/codesign-v0.1'/time.strftime('%Y%m%d-%H%M%S')))
    args = parser.parse_args()
    folder = Path(args.out)
    folder.mkdir(parents=True, exist_ok=False)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    token = uuid.uuid4().hex
    server_log = (folder/'server-console.log').open('w', encoding='utf8')
    server = subprocess.Popen([sys.executable, str(PLUGIN/'co_design/transport.py'), '--port', str(port),
                               '--token', token, '--log', str(folder/'server.jsonl')],
                              stdout=server_log, stderr=subprocess.STDOUT)
    hosts, checks = [], []
    def passed(name):
        checks.append(name)
        print('PASS', name, flush=True)
    try:
        wait_for(lambda: (folder/'server-console.log').stat().st_size > 0)
        for name, executable in [('Alice', args.a), ('Bob', args.b)]:
            hosts.append(Host(folder, executable, name, port, token))
        a, b = hosts
        for h in hosts:
            wait_for((h.folder/'ready.json').exists, 40)
        def synced():
            x, y = a.command('get'), b.command('get')
            if x['pending'] or y['pending'] or x['conflict'] or y['conflict']:
                return False
            if x['revision'] != y['revision'] or x['state'] != y['state']:
                return False
            # Compare actual Blender records, not just cached network state.
            for snapshot in (x, y):
                if snapshot['local'] != snapshot['state']:
                    return False
            return x, y
        def settle():
            return wait_for(synced)
        def byname(snapshot, name):
            return next(v for v in snapshot['local'].values() if v['name'] == name)
        def concurrent(action_a, action_b):
            a.command('pause', value=True)
            b.command('pause', value=True)
            action_a(); action_b()
            a.command('flush'); b.command('flush')
            a.command('pause', value=False)
            b.command('pause', value=False)
        wait_for(lambda: len(a.command('get')['users']) == 2 and len(b.command('get')['users']) == 2)
        passed('two_real_hosts_connected')
        a.command('create', name='SharedCube')
        x, y = settle()
        assert x['unshared_cube_exists'] and y['unshared_cube_exists']
        passed('create_and_preserve_unshared_scene')
        concurrent(lambda: a.command('set', name='SharedCube', axis=0, value=2),
                   lambda: b.command('set', name='SharedCube', axis=1, value=3))
        x, _ = settle()
        assert byname(x, 'SharedCube')['location.x'] == 2 and byname(x, 'SharedCube')['location.y'] == 3
        passed('concurrent_independent_axes_merge')
        concurrent(lambda: a.command('set', name='SharedCube', axis=0, value=7),
                   lambda: b.command('set', name='SharedCube', axis=0, value=9))
        wait_for(lambda: a.command('get')['conflict'] or b.command('get')['conflict'])
        loser = a if a.command('get')['conflict'] else b
        rejected = loser.command('get')['conflict']
        assert rejected['operation'] and rejected['witnesses']
        (folder/'conflict-example.json').write_text(json.dumps(rejected, ensure_ascii=False, indent=2), encoding='utf8')
        loser.command('resolve', retry=True)
        x, _ = settle()
        assert byname(x, 'SharedCube')['location.x'] in (7, 9)
        passed('same_field_conflict_preserved_and_explicit_retry')
        a.command('mesh', name='SharedCube'); a.command('flush')
        x, _ = settle()
        assert byname(x, 'SharedCube')['mesh']['vertices'][0][2] == 0
        passed('whole_mesh_edit_propagates')
        a.command('create', name='Follower', location=[0, -2, 0]); settle()
        a.command('bind', target='Follower', source='SharedCube', weight=2, bias=1); settle()
        a.command('set', name='SharedCube', axis=0, value=4); a.command('flush')
        x, _ = settle()
        assert byname(x, 'Follower')['location.x'] == 9
        passed('affine_dependency_evaluates_in_both_hosts')
        a.command('bind', target='Follower', source='SharedCube', weight=0.333333, bias=0.123456); settle()
        a.command('set', name='SharedCube', axis=0, value=12345.123456); a.command('flush')
        settle()
        time.sleep(0.8)
        settle()
        passed('float32_dependency_has_no_feedback_loop')
        a.command('bind', target='Follower', source='SharedCube', weight=0, bias=1); settle()
        concurrent(lambda: a.command('set', name='SharedCube', axis=0, value=6),
                   lambda: b.command('bind', target='Follower', source='SharedCube', weight=0, bias=5))
        x, _ = settle()
        assert byname(x, 'Follower')['location.x'] == 5
        passed('zero_weight_preserves_independent_edits')
        a.command('bind', target='Follower', source='SharedCube', weight=1); settle()
        concurrent(lambda: a.command('set', name='SharedCube', axis=0, value=8),
                   lambda: b.command('bind', target='Follower', source=None))
        wait_for(lambda: a.command('get')['conflict'] or b.command('get')['conflict'])
        loser = a if a.command('get')['conflict'] else b
        assert loser.command('get')['conflict']['witnesses']
        loser.command('resolve', retry=False); settle()
        passed('historical_dependency_conflict_and_accept_remote')
        a.command('bind', target='Follower', source=None); settle()
        a.command('delete', name='Follower'); a.command('flush')
        x, _ = settle()
        assert all(o['name'] != 'Follower' for o in x['state'].values())
        passed('delete_propagates')
        b.command('disconnect')
        a.command('set', name='SharedCube', axis=2, value=2); a.command('flush')
        wait_for(lambda: not a.command('get')['pending'])
        b.command('connect')
        x, _ = settle()
        assert byname(x, 'SharedCube')['location.z'] == 2
        assert list((b.folder/'config/co_design').glob('before-rejoin-*.blend'))
        passed('reconnect_snapshot_with_local_blend_backup')
        for h in hosts:
            h.command('save')
        for h in hosts:
            h.command('quit')
            assert h.proc.wait(timeout=15) == 0
        passed('packaged_addon_disable_and_clean_host_exit')
        report = {'ok': True, 'checks': checks, 'versions': [json.loads((h.folder/'ready.json').read_text()) for h in hosts],
                  'final_revision': x['revision'], 'scope': 'real TCP + two Blender hosts; not a formal proof or benchmark'}
        (folder/'summary.json').write_text(json.dumps(report, indent=2), encoding='utf8')
        print(json.dumps(report), flush=True)
    except Exception:
        (folder/'failure.txt').write_text(traceback.format_exc(), encoding='utf8')
        (folder/'summary.json').write_text(json.dumps({'ok': False, 'passed_before_failure': checks}), encoding='utf8')
        raise
    finally:
        for h in hosts:
            h.close()
        server.terminate(); server.wait(timeout=10); server_log.close()


if __name__ == '__main__':
    main()
