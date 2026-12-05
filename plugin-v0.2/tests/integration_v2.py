"""Heterogeneous 3-client Blender (4.5.15 LTS + 5.2.3 LTS) ZIP integration & cross-version .blend reopen suite."""
import argparse
from fractions import Fraction as F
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
PLUGIN_V2 = ROOT / 'plugin-v0.2'
sys.path.insert(0, str(PLUGIN_V2 / 'co_design_v2'))
from codec import decode, encode


def wait_for(fn, seconds=30, desc='condition'):
    end = time.monotonic() + seconds
    last_val = None
    while time.monotonic() < end:
        last_val = fn()
        if last_val:
            return last_val
        time.sleep(0.08)
    raise TimeoutError(f'Timed out waiting for {desc}; last={last_val}')


class Host:
    def __init__(self, folder, blender_exe, name, port, token):
        self.name = name
        self.blender_exe = str(blender_exe)
        self.folder = folder / name
        self.seq = 0
        self.folder.mkdir(parents=True)
        (self.folder / 'config.json').write_text(
            json.dumps({'user': name, 'port': port, 'token': token}, indent=2),
            encoding='utf-8',
        )
        env = {
            **os.environ,
            'BLENDER_USER_RESOURCES': str(self.folder / 'config'),
            'BLENDER_USER_CONFIG': str(self.folder / 'config'),
            'BLENDER_USER_SCRIPTS': str(self.folder / 'scripts'),
            'PYTHONDONTWRITEBYTECODE': '1',
        }
        env.pop('CODESIGN_Z3_PATH', None)
        self.log = (self.folder / 'console.log').open('w', encoding='utf-8')
        # Note: -y enables Blender auto-execution of simple/scripted drivers in factory-startup background mode!
        self.proc = subprocess.Popen(
            [self.blender_exe, '--background', '--factory-startup', '-y',
             '--python', str(PLUGIN_V2 / 'tests/host_client_v2.py'), '--', str(self.folder)],
            env=env, stdout=self.log, stderr=subprocess.STDOUT,
        )

    def command(self, action, **kwargs):
        if self.proc.poll() is not None:
            raise RuntimeError(f'{self.name} exited early ({self.proc.returncode}); check {self.folder / "console.log"}')
        self.seq += 1
        path = self.folder / f'command-{self.seq}.json'
        tmp = path.with_suffix('.tmp')
        tmp.write_text(encode({'action': action, **kwargs}), encoding='utf-8')
        tmp.replace(path)
        resp_path = self.folder / f'response-{self.seq}.json'
        wait_for(resp_path.exists, seconds=25, desc=f'{self.name}:{action}')
        payload = decode(resp_path.read_text(encoding='utf-8'))
        if not payload['ok']:
            raise AssertionError(f"{self.name} failed on {action}:\n{payload['error']}")
        return payload['result']

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        self.log.close()


def run_reopen_check(blender_exe, blend_path, state_json_path, out_json_path):
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
    proc = subprocess.run(
        [str(blender_exe), '--background', '--factory-startup', '-y',
         '--python', str(PLUGIN_V2 / 'tests/reopen_check_v2.py'), '--',
         str(blend_path), str(state_json_path), str(out_json_path)],
        env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=45,
    )
    if proc.returncode != 0:
        raise AssertionError(f'Reopen check failed ({blender_exe} on {blend_path}):\n{proc.stdout}\n{proc.stderr}')
    return decode(Path(out_json_path).read_text(encoding='utf-8'))


def run_stdlib_three_client_suite(folder, blender_45, blender_52):
    folder.mkdir(parents=True, exist_ok=False)
    py_stdlib = Path(blender_45).parent / '4.5/python/bin/python.exe'
    if not py_stdlib.is_file():
        py_stdlib = Path(sys.executable)

    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    token = uuid.uuid4().hex
    srv_env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
    srv_env.pop('CODESIGN_Z3_PATH', None)
    server_log = (folder / 'server-console.log').open('w', encoding='utf-8')
    server = subprocess.Popen(
        [str(py_stdlib), '-B', '-X', 'utf8', str(PLUGIN_V2 / 'co_design_v2/transport.py'),
         '--port', str(port), '--token', token, '--policy', 'hc2_v02', '--disable-smt',
         '--log', str(folder / 'server.jsonl')],
        env=srv_env, stdout=server_log, stderr=subprocess.STDOUT,
    )

    hosts = []
    checks = []

    def passed(label):
        checks.append(label)
        print('PASS [stdlib-3client]', label, flush=True)

    try:
        wait_for(lambda: (folder / 'server-console.log').stat().st_size > 0, desc='server ready')
        specs = [('Alice', blender_45), ('Bob', blender_52), ('Charlie', blender_52)]
        for name, exe in specs:
            hosts.append(Host(folder, exe, name, port, token))
        alice, bob, charlie = hosts
        for h in hosts:
            wait_for((h.folder / 'ready.json').exists, seconds=45, desc=f'{h.name} ready.json')

        def synced():
            snaps = [h.command('get') for h in hosts]
            if any(s['pending_count'] > 0 or s['conflict'] or s['staged_server_count'] > 0 for s in snaps):
                return False
            revs = {s['revision'] for s in snaps}
            if len(revs) != 1:
                return False
            ref = snaps[0]['state']
            for s in snaps:
                if s['state'] != ref or s['local'] != ref:
                    return False
                if not s['host_eval'] or not (
                    s['host_eval']['f32_equal'] and s['host_eval']['bounds_cover']
                    and s['host_eval']['within_eps'] and s['host_eval']['branches_match']
                ):
                    return False
            return snaps

        def settle():
            return wait_for(synced, seconds=30, desc='3-host convergence')

        def byname(snap, name):
            return next(v for v in snap['state'].values() if v['name'] == name)

        wait_for(lambda: all(len(h.command('get')['users']) == 3 for h in hosts), desc='3 online users')
        s0 = settle()[0]
        assert s0['solver_backend'] == 'poly_summary_stdlib', s0['solver_backend']
        passed('three_heterogeneous_hosts_connected_stdlib')

        # 1. Publish 7 shared objects and preserve factory unshared Cube in all 3 hosts
        alice.command('create_multi', objects=[
            {'name': 'SourceA', 'location': [0.0, 2.0, 0.0]},
            {'name': 'SourceB', 'location': [0.0, -2.0, 0.0]},
            {'name': 'AffineMix', 'location': [0.0, 0.0, 1.0]},
            {'name': 'SelectGate', 'location': [0.0, 0.0, -1.0]},
            {'name': 'MidPos', 'location': [0.0, 3.0, 0.0]},
            {'name': 'MidNeg', 'location': [0.0, -3.0, 0.0]},
            {'name': 'FreeCube', 'location': [1.0, 0.0, 0.0]},
        ])
        snaps = settle()
        assert all(s['unshared_cube_exists'] for s in snaps)
        passed('publish_and_preserve_unshared_objects')

        # 2. Concurrent independent non-x axes across all 3 clients + whole-mesh propagation
        for h in hosts:
            h.command('pause', value=True)
        alice.command('set_axis', name='FreeCube', axis=1, value=2.5)
        bob.command('set_axis', name='FreeCube', axis=2, value=-1.5)
        charlie.command('set_axis', name='SourceB', axis=1, value=-3.5)
        for h in hosts:
            h.command('flush_local')
        for h in hosts:
            h.command('pause', value=False)
        s_axes = settle()[0]
        assert byname(s_axes, 'FreeCube')['location.y'] == 2.5
        assert byname(s_axes, 'FreeCube')['location.z'] == -1.5
        assert byname(s_axes, 'SourceB')['location.y'] == -3.5

        alice.command('mesh_bump', name='FreeCube', delta=0.5)
        alice.command('flush_local')
        s_mesh = settle()[0]
        assert byname(s_mesh, 'FreeCube')['mesh']['vertices'][0][2] == 0.0
        passed('concurrent_independent_axes_and_mesh_sync')

        # 3. 2-input rational affine native SCRIPTED driver + float32 echo stability
        alice.command('set_exact_x', name='SourceA', value=F(2, 1))
        settle()
        bob.command('set_exact_x', name='SourceB', value=F(3, 1))
        settle()
        bob.command('bind_affine', target='AffineMix', source1='SourceA', weight1=F(1, 3),
                    bias=F(1, 1), source2='SourceB', weight2=F(2, 7))
        snaps = settle()
        expected_mix = F(1, 1) + F(2, 3) + F(6, 7)  # 53/21
        assert byname(snaps[0], 'AffineMix')['location.x'] == expected_mix
        for s in snaps:
            drv = s['drivers']['AffineMix']
            assert drv['has_driver'] and drv['valid'] and drv['simple'] and drv['mapping_supported']
        rev_before_sleep = snaps[0]['revision']
        time.sleep(0.6)
        assert settle()[0]['revision'] == rev_before_sleep
        passed('two_input_rational_affine_native_driver')

        # 4. Select native SCRIPTED driver evaluated identically across 4.5.15 and 5.2.3 on both branches
        charlie.command('bind_select', target='SelectGate', control='SourceA',
                        threshold=F(1, 3), low='SourceB', high='AffineMix')
        snaps = settle()
        # SourceA = 2 >= 1/3 -> SelectGate == AffineMix (53/21)
        assert byname(snaps[0], 'SelectGate')['location.x'] == expected_mix
        alice.command('set_exact_x', name='SourceA', value=F(-1, 1))
        snaps = settle()
        # SourceA = -1 < 1/3 -> SelectGate == SourceB (3)
        assert byname(snaps[0], 'SelectGate')['location.x'] == F(3, 1)
        alice.command('set_exact_x', name='SourceA', value=F(2, 1))
        settle()
        passed('select_native_driver_cross_version_eval')

        # 5. Diamond shared-source cancellation under concurrent takeover (poly_summary stdlib)
        alice.command('bind_affine', target='MidPos', source1='SourceA', weight1=F(1, 1), bias=F(0, 1))
        settle()
        alice.command('bind_affine', target='MidNeg', source1='SourceA', weight1=F(-1, 1), bias=F(0, 1))
        settle()
        for h in hosts:
            h.command('pause', value=True)
        alice.command('set_exact_x', name='FreeCube', value=F(4, 1))
        charlie.command('set_exact_x', name='SourceA', value=F(5, 1))
        bob.command('bind_affine', target='FreeCube', source1='MidPos', weight1=F(1, 1),
                    bias=F(4, 1), source2='MidNeg', weight2=F(1, 1))
        # Ensure Alice's ordinary write arrives before Bob's concurrent takeover, or stage in batch!
        alice.command('pause', value=False)
        charlie.command('pause', value=False)
        wait_for(lambda: alice.command('get')['pending_count'] == 0 and charlie.command('get')['pending_count'] == 0)
        bob.command('pause', value=False)
        snaps = settle()
        assert byname(snaps[0], 'SourceA')['location.x'] == F(5, 1)
        assert byname(snaps[0], 'FreeCube')['location.x'] == F(4, 1)
        passed('diamond_cancellation_concurrent_takeover')

        # Unbind FreeCube back to free at x=4 so we can test CEGAR batch coordination next
        bob.command('unbind_freeze', target='FreeCube')
        settle()

        # 6. Staged batch coordination with Alice local parent chain + Bob concurrent takeover (1 forced edge!)
        alice.command('set_batch_mode', value=True)
        bob.command('set_batch_mode', value=True)
        # Bob stages bind FIRST (FreeCube = 1*SourceA + 1 == 6 when SourceA == 5), Alice stages FreeCube.x = 6 + parent SourceB.z = 1.5!
        bob.command('bind_affine', target='FreeCube', source1='SourceA', weight1=F(1, 1), bias=F(1, 1), hold_in_batch=True)
        alice.command('set_exact_x', name='FreeCube', value=F(6, 1), hold_in_batch=True)
        alice.command('send_changes_by_name', changes={'SourceB': {'location.z': 1.5}}, hold_in_batch=True)
        wait_for(lambda: alice.command('get')['staged_server_count'] == 3, desc='3 staged ops')
        alice.command('flush_batch')
        alice.command('set_batch_mode', value=False)
        bob.command('set_batch_mode', value=False)
        snaps = settle()
        assert byname(snaps[0], 'FreeCube')['location.x'] == F(6, 1)
        assert byname(snaps[0], 'SourceB')['location.z'] == 1.5
        passed('cegar_staged_batch_with_local_parent_chain')

        # Unbind FreeCube cleanly for independent edits later
        bob.command('unbind_freeze', target='FreeCube')
        settle()

        # 7. NUMERIC_GUARD rejection on SelectGate threshold band + lineage resubmit
        alice.command('set_exact_x', name='SourceA', value=(F(1, 3) + F(1, 10**9)))
        wait_for(lambda: alice.command('get')['conflict'] is not None, desc='Alice NUMERIC_GUARD')
        c_num = alice.command('get')['conflict']
        assert c_num['category'] == 'NUMERIC_GUARD', c_num
        (folder / 'numeric-guard-example.json').write_text(encode(c_num) + '\n', encoding='utf-8')
        alice.command('resolve', retry=True, adjusted_by_name={'SourceA': {'location.x': F(2, 1)}},
                      remediation='shift_outside_select_guard')
        snaps = settle()
        assert byname(snaps[0], 'SourceA')['location.x'] == F(2, 1)
        passed('numeric_guard_rejection_and_lineage_resubmit')

        # 8. UNSUPPORTED_FCURVE rejection on BOTH 4.5.15 (GENERATOR) and 5.2.3 (BEZIER) default drivers
        alice.command('bind_affine', target='FreeCube', source1='SourceA', weight1=F(1, 2), bias=F(0, 1), mapping_mode='default')
        wait_for(lambda: alice.command('get')['conflict'] is not None, desc='Alice 4.5.15 UNSUPPORTED_FCURVE')
        c_fc45 = alice.command('get')['conflict']
        assert c_fc45['category'] == 'UNSUPPORTED_FCURVE', c_fc45
        # Retry automatically clears FCurve to identity and links lineage!
        alice.command('resolve', retry=True, remediation='clear_45_generator_to_identity')
        settle()
        alice.command('unbind_freeze', target='FreeCube')
        settle()

        bob.command('bind_affine', target='FreeCube', source1='SourceB', weight1=F(1, 2), bias=F(0, 1), mapping_mode='default')
        wait_for(lambda: bob.command('get')['conflict'] is not None, desc='Bob 5.2.3 UNSUPPORTED_FCURVE')
        c_fc52 = bob.command('get')['conflict']
        assert c_fc52['category'] == 'UNSUPPORTED_FCURVE', c_fc52
        bob.command('resolve', retry=False)
        settle()
        passed('default_fcurve_rejection_45_generator_and_52_bezier')

        # 9. BUDGET_UNKNOWN honest rejection in stdlib mode on coupled multi-write cancellation
        alice.command('create_multi', objects=[
            {'name': 'CoupleA', 'location': [0.0, 4.0, 0.0]},
            {'name': 'CoupleB', 'location': [0.0, 5.0, 0.0]},
            {'name': 'CoupleOut', 'location': [0.0, 6.0, 0.0]},
        ])
        settle()
        alice.command('set_exact_x', name='CoupleOut', value=F(5, 1))
        # Pause Bob & Charlie BEFORE Alice's u_t commits? Wait: Bob & Charlie need base BEFORE u_t for concurrent takeover!
        # Let's create a fresh pair: pause Bob & Charlie, Alice sets CoupleOut.x = 7, then Bob & Charlie stage at old base!
        bob.command('pause', value=True)
        charlie.command('pause', value=True)
        alice.command('set_exact_x', name='CoupleOut', value=F(7, 1))
        wait_for(lambda: alice.command('get')['pending_count'] == 0)
        charlie.command('send_changes_by_name',
                        changes={'CoupleA': {'location.x': F(2, 1)}, 'CoupleB': {'location.x': F(-2, 1)}},
                        hold_in_batch=True)
        bob.command('bind_affine', target='CoupleOut', source1='CoupleA', weight1=F(1, 1),
                    bias=F(7, 1), source2='CoupleB', weight2=F(1, 1), hold_in_batch=True)
        bob.command('pause', value=False)
        charlie.command('pause', value=False)
        wait_for(lambda: bob.command('get')['staged_server_count'] == 2, desc='2 coupled staged ops')
        bob.command('flush_batch')
        wait_for(lambda: bob.command('get')['conflict'] is not None and charlie.command('get')['conflict'] is not None,
                 desc='BUDGET_UNKNOWN rejection')
        assert bob.command('get')['conflict']['category'] == 'BUDGET_UNKNOWN'
        bob.command('resolve', retry=False)
        charlie.command('resolve', retry=False)
        settle()
        passed('budget_unknown_honest_rejection_without_z3')

        # 10. Restricted Collaborative Undo — BLOCKED when downstream same-value takeover premise would break!
        bob.command('create', name='UndoGuardObj', location=[4.0, 1.0, 0.0])  # UndoGuardObj.x = 4
        settle()
        alice.command('set_exact_x', name='CoupleA', value=F(4, 1))
        s_after_a = settle()[0]
        alice_target_rev = s_after_a['revision']
        bob.command('bind_affine', target='UndoGuardObj', source1='CoupleA', weight1=F(1, 1), bias=F(0, 1))
        settle()
        alice.command('undo', target_revision=alice_target_rev)
        wait_for(lambda: alice.command('get')['conflict'] is not None, desc='Alice UNDO_CONFLICT')
        c_undo_blk = alice.command('get')['conflict']
        assert c_undo_blk['category'] == 'UNDO_CONFLICT', c_undo_blk
        assert c_undo_blk['certificate']['kind'] == 'downstream_takeover_value_premise_broken', c_undo_blk
        (folder / 'undo-conflict-example.json').write_text(encode(c_undo_blk) + '\n', encoding='utf-8')
        alice.command('resolve', retry=False)
        settle()
        passed('restricted_undo_blocked_on_broken_takeover_premise')

        # 11. Restricted Collaborative Undo — ACCEPTED on upstream source edit with reactive drivers + interleaved edit!
        alice.command('set_exact_x', name='SourceA', value=F(3, 1))
        s_src3 = settle()[0]
        rev_src3 = s_src3['revision']
        assert byname(s_src3, 'AffineMix')['location.x'] == F(1, 1) + F(1, 1) + F(6, 7)  # 20/7
        charlie.command('set_axis', name='FreeCube', axis=1, value=-2.25)
        charlie.command('flush_local')
        settle()
        alice.command('undo', target_revision=rev_src3)
        snaps = settle()
        assert byname(snaps[0], 'SourceA')['location.x'] == F(2, 1)
        assert byname(snaps[0], 'AffineMix')['location.x'] == expected_mix  # back to 53/21!
        assert byname(snaps[0], 'FreeCube')['location.y'] == -2.25  # Charlie's interleaved edit preserved!
        assert str(rev_src3) in {str(k) for k in snaps[0]['undone_revisions']}

        alice.command('request_lineage')
        wait_for(lambda: alice.command('get')['lineage'] is not None, desc='lineage snapshot')
        lineage = alice.command('get')['lineage']
        assert len(lineage['chains']) >= 2
        assert len(lineage['undo_records']) >= 2
        (folder / 'lineage-snapshot.json').write_text(encode(lineage) + '\n', encoding='utf-8')
        passed('restricted_undo_accepted_and_lineage_verified')

        # 12. Disconnect, offline remote edit, and rejoin with automatic .blend backup
        charlie.command('disconnect')
        alice.command('set_axis', name='FreeCube', axis=2, value=3.25)
        alice.command('flush_local')
        wait_for(lambda: alice.command('get')['pending_count'] == 0)
        charlie.command('connect')
        snaps = settle()
        assert byname(snaps[0], 'FreeCube')['location.z'] == 3.25
        assert list((charlie.folder / 'config/co_design_v2').glob('before-rejoin-*.blend'))
        passed('disconnect_and_rejoin_with_blend_backup')

        # 13. Save .blend on all 3 hosts, clean shutdown, and cross-version read-only reopen verification!
        for h in hosts:
            h.command('save')
        final_rev = snaps[0]['revision']
        for h in hosts:
            h.command('quit')
            assert h.proc.wait(timeout=15) == 0
        passed('clean_three_host_shutdown')

        reopen_matrix = []
        # Reopen Alice (saved by 4.5.15) in BOTH 4.5.15 and 5.2.3, and Bob/Charlie (saved by 5.2.3) in BOTH 5.2.3 and 4.5.15!
        for h in hosts:
            for tag, exe in (('reopen_45', blender_45), ('reopen_52', blender_52)):
                rep = run_reopen_check(
                    exe,
                    h.folder / 'result.blend',
                    h.folder / 'state.json',
                    h.folder / f'{tag}.json',
                )
                reopen_matrix.append({'owner': h.name, 'tag': tag, **rep})
        passed('cross_version_readonly_blend_reopen_6_of_6')

        return {
            'mode': 'stdlib_three_client',
            'ok': True,
            'checks': checks,
            'hosts': [json.loads((h.folder / 'ready.json').read_text(encoding='utf-8')) for h in hosts],
            'final_revision': final_rev,
            'reopen_count': len(reopen_matrix),
            'max_reopen_error': str(max(r['max_error'] for r in reopen_matrix)),
            'chains_count': len(lineage['chains']),
            'undo_records_count': len(lineage['undo_records']),
        }
    finally:
        for h in hosts:
            h.close()
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
        server_log.close()


def run_z3_enhanced_coupled_suite(folder, blender_45, blender_52, z3_path):
    """Verify optional Z3 server upgrade resolves the exact coupled guard that returned BUDGET_UNKNOWN in stdlib."""
    folder.mkdir(parents=True, exist_ok=False)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    token = uuid.uuid4().hex
    srv_env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
    server_log = (folder / 'server-console.log').open('w', encoding='utf-8')
    server = subprocess.Popen(
        [sys.executable, '-B', '-X', 'utf8', str(PLUGIN_V2 / 'co_design_v2/transport.py'),
         '--port', str(port), '--token', token, '--policy', 'hc2_v02', '--z3-path', str(z3_path),
         '--log', str(folder / 'server.jsonl')],
        env=srv_env, stdout=server_log, stderr=subprocess.STDOUT,
    )
    hosts = []
    try:
        wait_for(lambda: (folder / 'server-console.log').stat().st_size > 0, desc='Z3 server ready')
        for name, exe in (('Alice', blender_45), ('Bob', blender_52), ('Charlie', blender_52)):
            hosts.append(Host(folder, exe, name, port, token))
        alice, bob, charlie = hosts
        for h in hosts:
            wait_for((h.folder / 'ready.json').exists, seconds=45, desc=f'{h.name} ready')

        def synced():
            snaps = [h.command('get') for h in hosts]
            if any(s['pending_count'] > 0 or s['conflict'] or s['staged_server_count'] > 0 for s in snaps):
                return False
            if len({s['revision'] for s in snaps}) != 1:
                return False
            ref = snaps[0]['state']
            return snaps if all(s['state'] == ref and s['local'] == ref for s in snaps) else False

        wait_for(lambda: all(len(h.command('get')['users']) == 3 for h in hosts), desc='Z3 3 users')
        s0 = wait_for(synced, seconds=30, desc='Z3 initial sync')[0]
        assert s0['solver_backend'] == 'exact_summary_z3', s0['solver_backend']

        alice.command('create_multi', objects=[
            {'name': 'CoupleA', 'location': [0.0, 0.0, 0.0]},
            {'name': 'CoupleB', 'location': [0.0, 1.0, 0.0]},
            {'name': 'CoupleOut', 'location': [0.0, 2.0, 0.0]},
        ])
        wait_for(synced, seconds=30)

        bob.command('pause', value=True)
        charlie.command('pause', value=True)
        alice.command('set_exact_x', name='CoupleOut', value=F(7, 1))
        wait_for(lambda: alice.command('get')['pending_count'] == 0)
        charlie.command('send_changes_by_name',
                        changes={'CoupleA': {'location.x': F(2, 1)}, 'CoupleB': {'location.x': F(-2, 1)}},
                        hold_in_batch=True)
        bob.command('bind_affine', target='CoupleOut', source1='CoupleA', weight1=F(1, 1),
                    bias=F(7, 1), source2='CoupleB', weight2=F(1, 1), hold_in_batch=True)
        bob.command('pause', value=False)
        charlie.command('pause', value=False)
        wait_for(lambda: bob.command('get')['staged_server_count'] == 2, desc='Z3 2 coupled staged')
        bob.command('flush_batch')
        snaps = wait_for(synced, seconds=30, desc='Z3 coupled commit')
        out_obj = next(v for v in snaps[0]['state'].values() if v['name'] == 'CoupleOut')
        assert out_obj['location.x'] == F(7, 1)
        assert out_obj['expr'] is not None

        for h in hosts:
            h.command('quit')
            assert h.proc.wait(timeout=15) == 0
        print('PASS [z3-3client] exact_summary_z3_resolves_coupled_guard', flush=True)
        return {
            'mode': 'z3_three_client',
            'ok': True,
            'solver_backend': 'exact_summary_z3',
            'final_revision': snaps[0]['revision'],
        }
    finally:
        for h in hosts:
            h.close()
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
        server_log.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--blender-45', default=r'D:\Blender\blender-4.5.15-windows-x64\blender.exe')
    parser.add_argument('--blender-52', default=r'D:\Blender\blender-5.2.3-windows-x64\blender.exe')
    parser.add_argument('--z3-path', default=str(ROOT / 'tools/research-smt/oc1-python-20261202'))
    parser.add_argument('--out', default=str(ROOT / 'results/codesign-v0.2/2026-12-05/integration'))
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        stdlib_res = run_stdlib_three_client_suite(out_dir / 'stdlib-3client', args.blender_45, args.blender_52)
        z3_res = None
        if Path(args.z3_path).is_dir():
            z3_res = run_z3_enhanced_coupled_suite(out_dir / 'z3-3client', args.blender_45, args.blender_52, args.z3_path)
        summary = {
            'ok': True,
            'contract': 'CoDesign-0.2-HC2-M1-FP2-Undo-v1',
            'archive': 'dist/CoDesign-0.2.0.zip',
            'stdlib_suite': stdlib_res,
            'z3_suite': z3_res,
        }
        (out_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(summary, ensure_ascii=False), flush=True)
    except Exception:
        (out_dir / 'failure.txt').write_text(traceback.format_exc(), encoding='utf-8')
        raise


if __name__ == '__main__':
    main()
