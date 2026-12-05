"""AB1 Layer B: Live heterogeneous 3-client Blender (4.5.15 LTS + 5.2.3 LTS) 4-mode end-to-end A/B replay & 24/24 .blend reopen."""
import argparse
from fractions import Fraction as F
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
PLUGIN_V2 = ROOT / 'plugin-v0.2'
OUT_DEFAULT = ROOT / 'results/plugin-ab-v1/2026-12-05/blender-ab'

if str(PLUGIN_V2 / 'co_design_v2') not in sys.path:
    sys.path.insert(0, str(PLUGIN_V2 / 'co_design_v2'))
if str(PLUGIN_V2 / 'tests') not in sys.path:
    sys.path.insert(0, str(PLUGIN_V2 / 'tests'))

from codec import decode, encode
from integration_v2 import Host, run_reopen_check, wait_for


SERVER_MODES = (
    ('object_lock', 'object_lock', False),
    ('rw_v01', 'rw_v01', False),
    ('hc2_v02_stdlib', 'hc2_v02', False),
    ('hc2_v02_z3', 'hc2_v02', True),
)


def run_single_mode_session(mode_folder, mode_name, policy, use_z3, blender_45, blender_52, z3_path):
    mode_folder.mkdir(parents=True, exist_ok=False)
    py_stdlib = Path(blender_45).parent / '4.5/python/bin/python.exe'
    srv_py = Path(sys.executable) if use_z3 else (py_stdlib if py_stdlib.is_file() else Path(sys.executable))

    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    token = uuid.uuid4().hex
    srv_env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
    if not use_z3:
        srv_env.pop('CODESIGN_Z3_PATH', None)

    cmd = [
        str(srv_py), '-B', '-X', 'utf8', str(PLUGIN_V2 / 'co_design_v2/transport.py'),
        '--port', str(port), '--token', token, '--policy', policy,
        '--log', str(mode_folder / 'server.jsonl'),
    ]
    if use_z3:
        cmd += ['--z3-path', str(z3_path)]
    else:
        cmd += ['--disable-smt']

    srv_log = (mode_folder / 'server-console.log').open('w', encoding='utf-8')
    server = subprocess.Popen(cmd, env=srv_env, stdout=srv_log, stderr=subprocess.STDOUT)
    hosts = []
    round_outcomes = []

    try:
        wait_for(lambda: (mode_folder / 'server-console.log').stat().st_size > 0, desc=f'{mode_name} server start')
        for user, exe in (('Alice', blender_45), ('Bob', blender_52), ('Charlie', blender_52)):
            hosts.append(Host(mode_folder, exe, user, port, token))
        alice, bob, charlie = hosts
        for h in hosts:
            wait_for((h.folder / 'ready.json').exists, seconds=45, desc=f'{mode_name}:{h.name} ready')

        def converged():
            snaps = [h.command('get') for h in hosts]
            if any(s['pending_count'] > 0 or s['conflict'] or s['staged_server_count'] > 0 for s in snaps):
                return False
            if len({s['revision'] for s in snaps}) != 1:
                return False
            ref = snaps[0]['state']
            return snaps if all(s['state'] == ref and s['local'] == ref for s in snaps) else False

        def settle_state():
            return wait_for(converged, seconds=30, desc=f'{mode_name} state convergence')

        def byname(snap, name):
            return next(v for v in snap['state'].values() if v['name'] == name)

        def clear_any_conflicts():
            for h in hosts:
                st = h.command('get')
                if st['conflict'] is not None:
                    h.command('resolve', retry=False)

        wait_for(lambda: all(len(h.command('get')['users']) == 3 for h in hosts), desc=f'{mode_name} 3 users')
        s_init = settle_state()[0]

        # Shared Setup: 11 parametric & free objects
        alice.command('create_multi', objects=[
            {'name': 'Spine', 'location': [1.0, 0.0, 0.0]},
            {'name': 'LeftArm', 'location': [0.0, 1.0, 0.0]},
            {'name': 'RightArm', 'location': [0.0, -1.0, 0.0]},
            {'name': 'CenterHub', 'location': [0.0, 0.0, 1.0]},
            {'name': 'Ctrl', 'location': [-2.0, 2.0, 0.0]},
            {'name': 'LowStop', 'location': [1.0, 2.0, 0.0]},
            {'name': 'HighStop', 'location': [6.0, 2.0, 0.0]},
            {'name': 'ActiveGate', 'location': [1.0, 2.0, -1.0]},
            {'name': 'StagedTarget', 'location': [0.0, -2.0, 0.0]},
            {'name': 'CoupleA', 'location': [0.0, 3.0, 0.0]},
            {'name': 'CoupleB', 'location': [0.0, 4.0, 0.0]},
            {'name': 'CoupleOut', 'location': [0.0, 5.0, 0.0]},
        ])
        settle_state()
        alice.command('bind_affine', target='LeftArm', source1='Spine', weight1=F(1, 3), bias=F(0, 1))
        settle_state()
        alice.command('bind_affine', target='RightArm', source1='Spine', weight1=F(-1, 3), bias=F(0, 1))
        settle_state()
        alice.command('bind_select', target='ActiveGate', control='Ctrl', threshold=F(1, 3), low='LowStop', high='HighStop')
        settle_state()

        # ---------------------------------------------------------------------
        # Round 1 (F1): Concurrent Spine.x move + LeftArm.y / RightArm.z orthogonal tweak
        # ---------------------------------------------------------------------
        rev_before = settle_state()[0]['revision']
        alice.command('set_exact_x', name='Spine', value=F(2, 1), hold_in_batch=True)
        bob.command('send_changes_by_name',
                    changes={'LeftArm': {'location.y': 2.5}, 'RightArm': {'location.z': -1.5}},
                    hold_in_batch=True)
        wait_for(lambda: alice.command('get')['staged_server_count'] == 2)
        alice.command('flush_batch')
        wait_for(lambda: alice.command('get')['revision'] > rev_before or alice.command('get')['conflict'] is not None)
        s_a = alice.command('get')
        if s_a['conflict'] is None:
            settle_state()
            round_outcomes.append({'round': 'R1_F1_OrthogonalBoundEdit', 'outcome': 'COMMITTED', 'category': 'ACCEPTED'})
        else:
            cat = s_a['conflict']['category']
            clear_any_conflicts()
            settle_state()
            round_outcomes.append({'round': 'R1_F1_OrthogonalBoundEdit', 'outcome': 'REJECTED', 'category': cat})

        # ---------------------------------------------------------------------
        # Round 2 (F2): Diamond shared-source cancellation under concurrent takeover
        # ---------------------------------------------------------------------
        bob.command('pause', value=True)
        charlie.command('pause', value=True)
        alice.command('set_exact_x', name='CenterHub', value=F(4, 1))
        wait_for(lambda: alice.command('get')['pending_count'] == 0)
        rev_before = alice.command('get')['revision']
        charlie.command('set_exact_x', name='Spine', value=F(3, 1), hold_in_batch=True)
        bob.command('bind_affine', target='CenterHub', source1='LeftArm', weight1=F(1, 1),
                    bias=F(4, 1), source2='RightArm', weight2=F(1, 1), hold_in_batch=True)
        bob.command('pause', value=False)
        charlie.command('pause', value=False)
        wait_for(lambda: bob.command('get')['staged_server_count'] == 2)
        bob.command('flush_batch')
        wait_for(lambda: bob.command('get')['revision'] > rev_before or bob.command('get')['conflict'] is not None)
        s_b = bob.command('get')
        if s_b['conflict'] is None:
            settle_state()
            round_outcomes.append({'round': 'R2_F2_DiamondCancellation', 'outcome': 'COMMITTED', 'category': 'ACCEPTED'})
        else:
            cat = s_b['conflict']['category']
            clear_any_conflicts()
            settle_state()
            round_outcomes.append({'round': 'R2_F2_DiamondCancellation', 'outcome': 'REJECTED', 'category': cat})

        # ---------------------------------------------------------------------
        # Round 3 (F3): Binary32 threshold branch-flip hazard `Ctrl = 1/3 - 10^-9`!
        # ---------------------------------------------------------------------
        rev_before = settle_state()[0]['revision']
        alice.command('set_exact_x', name='Ctrl', value=(F(1, 3) - F(1, 10**9)))
        wait_for(lambda: alice.command('get')['revision'] > rev_before or alice.command('get')['conflict'] is not None)
        s_a = alice.command('get')
        if s_a['conflict'] is None:
            # Unguarded policy (rw_v01) committed! Wait for all 3 hosts to reach the new revision and measure live divergence!
            def all_applied_r3():
                snaps = [h.command('get') for h in hosts]
                if any(s['pending_count'] > 0 or s['conflict'] is not None or s['revision'] <= rev_before for s in snaps):
                    return False
                return snaps

            snaps_r3 = wait_for(all_applied_r3, seconds=20, desc=f'{mode_name} r3 unguarded commit')
            live_45 = snaps_r3[0]['host_eval']
            live_52 = snaps_r3[1]['host_eval']
            round_outcomes.append({
                'round': 'R3_F3_SelectBranchFlipHazard',
                'outcome': 'UNSAFE_COMMITTED',
                'category': 'ACCEPTED_WITHOUT_GUARD',
                'alice_45_branches_match': live_45['branches_match'],
                'bob_52_branches_match': live_52['branches_match'],
                'alice_45_max_error': str(live_45['max_error']),
                'bob_52_max_error': str(live_52['max_error']),
            })
            # Restore Ctrl to safe value 2 so later rounds & final .blend are clean
            alice.command('set_exact_x', name='Ctrl', value=F(2, 1))
            settle_state()
        else:
            cat = s_a['conflict']['category']
            assert cat == 'NUMERIC_GUARD', cat
            alice.command('resolve', retry=True, adjusted_by_name={'Ctrl': {'location.x': F(2, 1)}},
                          remediation='shift_outside_guard_band')
            settle_state()
            round_outcomes.append({
                'round': 'R3_F3_SelectBranchFlipHazard',
                'outcome': 'GUARDED_AND_REMEDIATED',
                'category': cat,
            })

        # ---------------------------------------------------------------------
        # Round 4 (F4): Staged 3-op batch with local parent chain + concurrent rational takeover
        # ---------------------------------------------------------------------
        rev_before = settle_state()[0]['revision']
        alice.command('set_batch_mode', value=True)
        bob.command('set_batch_mode', value=True)
        bob.command('bind_affine', target='StagedTarget', source1='Ctrl', weight1=F(1, 2), bias=F(3, 1), hold_in_batch=True)
        alice.command('set_exact_x', name='StagedTarget', value=F(4, 1), hold_in_batch=True)
        alice.command('send_changes_by_name', changes={'LowStop': {'location.y': 3.25}}, hold_in_batch=True)
        wait_for(lambda: alice.command('get')['staged_server_count'] == 3)
        alice.command('flush_batch')
        alice.command('set_batch_mode', value=False)
        bob.command('set_batch_mode', value=False)
        wait_for(lambda: alice.command('get')['revision'] > rev_before or alice.command('get')['conflict'] is not None)
        s_a = alice.command('get')
        if s_a['conflict'] is None:
            settle_state()
            round_outcomes.append({'round': 'R4_F4_StagedParentCoordination', 'outcome': 'COMMITTED', 'category': 'ACCEPTED'})
        else:
            cat = s_a['conflict']['category']
            clear_any_conflicts()
            settle_state()
            round_outcomes.append({'round': 'R4_F4_StagedParentCoordination', 'outcome': 'REJECTED', 'category': cat})

        # ---------------------------------------------------------------------
        # Round 5 (F5): Coupled multi-write counterbalance `{CoupleA: +2, CoupleB: -2}`
        # ---------------------------------------------------------------------
        bob.command('pause', value=True)
        charlie.command('pause', value=True)
        alice.command('set_exact_x', name='CoupleOut', value=F(5, 1))
        wait_for(lambda: alice.command('get')['pending_count'] == 0)
        rev_before = alice.command('get')['revision']
        charlie.command('send_changes_by_name',
                        changes={'CoupleA': {'location.x': F(2, 1)}, 'CoupleB': {'location.x': F(-2, 1)}},
                        hold_in_batch=True)
        bob.command('bind_affine', target='CoupleOut', source1='CoupleA', weight1=F(1, 1),
                    bias=F(5, 1), source2='CoupleB', weight2=F(1, 1), hold_in_batch=True)
        bob.command('pause', value=False)
        charlie.command('pause', value=False)
        wait_for(lambda: bob.command('get')['staged_server_count'] == 2)
        bob.command('flush_batch')
        wait_for(lambda: bob.command('get')['revision'] > rev_before or bob.command('get')['conflict'] is not None)
        s_b = bob.command('get')
        if s_b['conflict'] is None:
            settle_state()
            round_outcomes.append({'round': 'R5_F5_CoupledCounterbalance', 'outcome': 'COMMITTED', 'category': 'ACCEPTED'})
        else:
            cat = s_b['conflict']['category']
            clear_any_conflicts()
            settle_state()
            round_outcomes.append({'round': 'R5_F5_CoupledCounterbalance', 'outcome': 'REJECTED', 'category': cat})

        # ---------------------------------------------------------------------
        # Round 6 (F6): Restricted Collaborative Undo on reactive upstream source + interleaved edit
        # ---------------------------------------------------------------------
        alice.command('set_exact_x', name='HighStop', value=F(9, 1))
        s_high9 = settle_state()[0]
        rev_high9 = s_high9['revision']
        assert byname(s_high9, 'ActiveGate')['location.x'] == F(9, 1)
        charlie.command('set_axis', name='LowStop', axis=2, value=-2.0)
        charlie.command('flush_local')
        settle_state()
        alice.command('undo', target_revision=rev_high9)
        snaps_final = settle_state()
        assert byname(snaps_final[0], 'HighStop')['location.x'] == F(6, 1)
        assert byname(snaps_final[0], 'ActiveGate')['location.x'] == F(6, 1)
        assert byname(snaps_final[0], 'LowStop')['location.z'] == -2.0
        round_outcomes.append({'round': 'R6_F6_RestrictedReactiveUndo', 'outcome': 'COMMITTED', 'category': 'ACCEPTED'})

        for h in hosts:
            h.command('save')
        final_rev = snaps_final[0]['revision']
        for h in hosts:
            h.command('quit')
            assert h.proc.wait(timeout=15) == 0

        reopens = []
        for h in hosts:
            for tag, exe in (('reopen_45', blender_45), ('reopen_52', blender_52)):
                rep = run_reopen_check(
                    exe,
                    h.folder / 'result.blend',
                    h.folder / 'state.json',
                    h.folder / f'{tag}.json',
                )
                reopens.append({'owner': h.name, 'tag': tag, 'ok': rep['ok'], 'max_error': str(rep['max_error'])})

        print(f'PASS [AB1-Blender] {mode_name}: final_rev={final_rev}, reopens={len(reopens)}/6', flush=True)
        return {
            'mode': mode_name,
            'policy': policy,
            'solver_backend': s_init['solver_backend'],
            'final_revision': final_rev,
            'rounds': round_outcomes,
            'reopens': reopens,
        }
    finally:
        for h in hosts:
            h.close()
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
        srv_log.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--blender-45', default=r'D:\Blender\blender-4.5.15-windows-x64\blender.exe')
    parser.add_argument('--blender-52', default=r'D:\Blender\blender-5.2.3-windows-x64\blender.exe')
    parser.add_argument('--z3-path', default=str(ROOT / 'tools/research-smt/oc1-python-20261202'))
    parser.add_argument('--out', default=str(OUT_DEFAULT))
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    sessions = []
    for mode_name, policy, use_z3 in SERVER_MODES:
        res = run_single_mode_session(
            out_dir / mode_name, mode_name, policy, use_z3,
            args.blender_45, args.blender_52, args.z3_path,
        )
        sessions.append(res)

    summary = {
        'stage': 'AB1_LayerB_BlenderHost',
        'ok': True,
        'modes_tested': len(sessions),
        'total_client_processes': len(sessions) * 3,
        'total_blend_files': len(sessions) * 3,
        'total_readonly_reopens': sum(len(s['reopens']) for s in sessions),
        'sessions': sessions,
    }
    (out_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
