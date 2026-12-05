"""Comprehensive stdlib + optional-Z3 unit & oracle suite for CoDesign 0.2 (`co_design_v2`)."""
import copy
from fractions import Fraction as F
import json
import os
from pathlib import Path
import random
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'plugin-v0.2/co_design_v2'))

import codec
import core
import guard
import hc2_engine


def cube_obj(name='Cube', x=0, y=0.0, z=0.0, expr=None):
    return {
        'name': name,
        'color': [0.2, 0.5, 0.8, 1.0],
        'expr': expr,
        'location.x': F(x),
        'location.y': float(y),
        'location.z': float(z),
        'rotation.x': 0.0,
        'rotation.y': 0.0,
        'rotation.z': 0.0,
        'scale.x': 1.0,
        'scale.y': 1.0,
        'scale.z': 1.0,
        'mesh': {
            'vertices': [[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                         [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]],
            'edges': [],
            'faces': [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4],
                      [2, 3, 7, 6], [0, 3, 7, 4], [1, 2, 6, 5]],
        },
    }


def affine_expr(s1, w1, bias=0, s2=None, w2=0):
    terms = [[s1, F(w1)]]
    if s2 is not None:
        terms.append([s2, F(w2)])
    return {'kind': 'affine', 'terms': terms, 'bias': F(bias)}


def select_expr(ctrl, tau, lo, hi):
    return {'kind': 'select', 'control': ctrl, 'threshold': F(tau), 'low': lo, 'high': hi}


class CoDesignV2CoreTests(unittest.TestCase):
    def test_exact_fraction_wire_codec(self):
        payload = {
            'third': F(1, 3),
            'seventh': F(2, 7),
            'near_tau': F(1, 3) + F(1, 10**9),
            'nested': [F(-5, 11), {'whole': F(4, 1)}],
        }
        raw = codec.encode(payload)
        restored = codec.decode(raw)
        self.assertEqual(restored, payload)
        self.assertIsInstance(restored['third'], F)
        self.assertIsInstance(restored['nested'][1]['whole'], F)

    def test_policy_contrast_zero_weight_and_diamond_cancellation(self):
        # 1. Zero-weight independence: object_lock rejects, rw_v01 & hc2_v02 accept
        for policy, expect_type in (('object_lock', 'reject'), ('rw_v01', 'commit'), ('hc2_v02', 'commit')):
            room = core.Room(policy=policy, allow_smt=False)
            r1 = room.submit({'id': 'init', 'base': 0, 'creates': {
                's': cube_obj('S', x=2),
                't': cube_obj('T', x=5, expr=affine_expr('s', 0, bias=5)),
            }}, 'Alice')
            self.assertEqual(r1['type'], 'commit')
            r2 = room.submit({'id': 'a1', 'base': 1, 'changes': {'s': {'location.x': F(9)}}}, 'Alice')
            self.assertEqual(r2['type'], 'commit')
            r3 = room.submit({'id': 'b1', 'base': 1, 'changes': {'t': {'expr': affine_expr('s', 0, bias=7)}}}, 'Bob')
            self.assertEqual(r3['type'], expect_type, policy)
            if expect_type == 'commit':
                self.assertEqual(room.state['s']['location.x'], F(9))
                self.assertEqual(room.state['t']['location.x'], F(7))

        # 2. Diamond shared-source cancellation: object_lock & rw_v01 reject, hc2_v02 stdlib poly_summary accepts!
        for policy, expect_type in (('object_lock', 'reject'), ('rw_v01', 'reject'), ('hc2_v02', 'commit')):
            room = core.Room(policy=policy, allow_smt=False)
            room.submit({'id': 'init', 'base': 0, 'creates': {
                'src': cube_obj('Src', x=1),
                'm1': cube_obj('M1', x=1, expr=affine_expr('src', 1, 0)),
                'm2': cube_obj('M2', x=-1, expr=affine_expr('src', -1, 0)),
                'out': cube_obj('Out', x=0),
            }}, 'Alice')
            # Alice sets Out.x = 4 (free write at base 1)
            room.submit({'id': 'u_out', 'base': 1, 'changes': {'out': {'location.x': F(4)}}}, 'Alice')
            # Concurrently from base 1, Charlie moves Src.x = 6 (so M1=6, M2=-6, M1+M2 still 0!)
            room.submit({'id': 'c_src', 'base': 1, 'changes': {'src': {'location.x': F(6)}}}, 'Charlie')
            # Concurrently from base 1, Bob binds Out = 1*M1 + 1*M2 + 4 (same-value takeover of u_out!)
            res = room.submit({
                'id': 'b_bind', 'base': 1,
                'changes': {'out': {'expr': affine_expr('m1', 1, bias=4, s2='m2', w2=1)}},
            }, 'Bob')
            self.assertEqual(res['type'], expect_type, policy)
            if expect_type == 'commit':
                self.assertEqual(room.state['out']['location.x'], F(4))
                self.assertEqual(room.state['src']['location.x'], F(6))

    def test_select_branch_invariance_stdlib(self):
        room = core.Room(policy='hc2_v02', allow_smt=False)
        room.submit({'id': 'init', 'base': 0, 'creates': {
            'ctrl': cube_obj('Ctrl', x=0),
            'lo': cube_obj('Lo', x=3),
            'hi': cube_obj('Hi', x=10),
            'gate': cube_obj('Gate', x=0),
        }}, 'Alice')
        room.submit({'id': 'set_gate', 'base': 1, 'changes': {'gate': {'location.x': F(3)}}}, 'Alice')
        # Ctrl stays strictly below tau=1/2 (0 -> 1/5), while Hi changes 10 -> 25 (inactive branch!)
        room.submit({'id': 'move_ctrl', 'base': 1, 'changes': {'ctrl': {'location.x': F(1, 5)}}}, 'Charlie')
        room.submit({'id': 'move_hi', 'base': 1, 'changes': {'hi': {'location.x': F(25)}}}, 'Charlie')
        # Bob (at base 1, concurrent with set_gate and Charlie's moves) binds Gate = select(ctrl < 1/2 ? lo : hi) -> 3!
        res = room.submit({'id': 'bind_gate', 'base': 1, 'changes': {
            'gate': {'expr': select_expr('ctrl', F(1, 2), 'lo', 'hi')},
        }}, 'Bob')
        self.assertEqual(res['type'], 'commit')
        self.assertEqual(room.state['gate']['location.x'], F(3))

    def test_dual_mode_budget_unknown_vs_optional_z3(self):
        # Coupled multi-write atomic cancellation: Charlie atomically writes a.x=2, b.x=-2 in ONE concurrent proposal
        # while Bob (observing u_t: t.x=5) binds t = 1*a + 1*b + 5.
        # Linear interval bounds on independent roots see a in {0,2}, b in {-2,0} -> [-2, 2], so stdlib returns BUDGET_UNKNOWN,
        # whereas optional Z3 exact_summary proves a + b == 0 in both ideals (without Charlie and with Charlie) -> commit_batch!
        def run_case(allow_smt, b_delta):
            room = core.Room(policy='hc2_v02', allow_smt=allow_smt)
            room.submit({'id': 'init', 'base': 0, 'creates': {
                'a': cube_obj('A', x=0),
                'b': cube_obj('B', x=0),
                't': cube_obj('T', x=0),
            }}, 'Alice')
            room.submit({'id': 'u_t', 'base': 1, 'changes': {'t': {'location.x': F(5)}}}, 'Alice')
            return room.submit_batch([
                {'client': 'Charlie', 'op': {'id': 'coupled', 'base': 1, 'parent': None, 'changes': {
                    'a': {'location.x': F(2)},
                    'b': {'location.x': F(b_delta)},
                }}},
                {'client': 'Bob', 'op': {'id': 'bind_t', 'base': 1, 'parent': None, 'changes': {
                    't': {'expr': affine_expr('a', 1, bias=5, s2='b', w2=1)},
                }}},
            ])

        res_stdlib = run_case(allow_smt=False, b_delta=-2)
        self.assertEqual(res_stdlib['type'], 'reject')
        self.assertEqual(res_stdlib['category'], 'BUDGET_UNKNOWN')

        if hc2_engine.get_optional_z3() is not None:
            res_z3_safe = run_case(allow_smt=True, b_delta=-2)
            self.assertEqual(res_z3_safe['type'], 'commit_batch')
            self.assertEqual(res_z3_safe['extra_edges'], [])

            # When b_delta = -1, 0-edge schedule is refuted by Z3 and planner repairs via ['bind_t', 'coupled']
            res_z3_repaired = run_case(allow_smt=True, b_delta=-1)
            self.assertEqual(res_z3_repaired['type'], 'commit_batch')
            self.assertEqual(res_z3_repaired['extra_edges'], [['bind_t', 'coupled']])

            # When 'coupled' is ALSO required before 'bind_t' (via s -> f_s takeover), Z3 proves UNRESOLVED -> SEMANTIC_CONFLICT
            room_unres = core.Room(policy='hc2_v02', allow_smt=True)
            room_unres.submit({'id': 'init', 'base': 0, 'creates': {
                'a': cube_obj('A', x=0), 'b': cube_obj('B', x=0), 't': cube_obj('T', x=0),
                's': cube_obj('S', x=0), 'fs': cube_obj('FS', x=0),
            }}, 'Alice')
            room_unres.submit({'id': 'u_tf', 'base': 1, 'changes': {
                't': {'location.x': F(5)}, 'fs': {'location.x': F(3)},
            }}, 'Alice')
            res_unres = room_unres.submit_batch([
                {'client': 'Charlie', 'op': {'id': 'coupled', 'base': 1, 'parent': None, 'changes': {
                    'a': {'location.x': F(2)}, 'b': {'location.x': F(-1)}, 's': {'location.x': F(3)},
                }}},
                {'client': 'Bob', 'op': {'id': 'bind_t', 'base': 1, 'parent': None, 'changes': {
                    't': {'expr': affine_expr('a', 1, bias=5, s2='b', w2=1)},
                    'fs': {'expr': affine_expr('s', 1, bias=0)},
                }}},
            ])
            self.assertEqual(res_unres['type'], 'reject')
            self.assertEqual(res_unres['category'], 'SEMANTIC_CONFLICT')

    def test_cegar_batch_coordination_and_local_parent_chain(self):
        room = core.Room(policy='hc2_v02', allow_smt=False)
        room.submit({'id': 'init', 'base': 0, 'creates': {
            'src': cube_obj('Src', x=3),
            't': cube_obj('T', x=0),
            'aux': cube_obj('Aux', x=0),
        }}, 'Alice')
        # Batch with Alice local parent chain (op_a1 sets t.x=5, op_a2 sets aux.y=4) + Bob concurrent bind t = 1*src + 2 (=5)
        # Without coordination edge op_a1 -> op_b1, running op_b1 before op_a1 fails (writing free x onto bound t).
        batch_res = room.submit_batch([
            {'client': 'Bob', 'op': {'id': 'op_b1', 'base': 1, 'parent': None,
                                     'changes': {'t': {'expr': affine_expr('src', 1, bias=2)}}}},
            {'client': 'Alice', 'op': {'id': 'op_a1', 'base': 1, 'parent': None,
                                       'changes': {'t': {'location.x': F(5)}}}},
            {'client': 'Alice', 'op': {'id': 'op_a2', 'base': 1, 'parent': 'op_a1',
                                       'changes': {'aux': {'location.y': 4.0}}}},
        ])
        self.assertEqual(batch_res['type'], 'commit_batch')
        self.assertIn(['op_a1', 'op_b1'], batch_res['extra_edges'])
        self.assertLess(batch_res['order'].index('op_a1'), batch_res['order'].index('op_b1'))
        self.assertLess(batch_res['order'].index('op_a1'), batch_res['order'].index('op_a2'))
        self.assertEqual(room.state['t']['location.x'], F(5))
        self.assertEqual(room.state['aux']['location.y'], 4.0)

    def test_fp2_step_guards_fcurve_and_lineage_chains(self):
        room = core.Room(policy='hc2_v02', allow_smt=False)
        room.submit({'id': 'init', 'base': 0, 'creates': {
            'ctrl': cube_obj('Ctrl', x=0),
            'lo': cube_obj('Lo', x=1),
            'hi': cube_obj('Hi', x=2),
            'gate': cube_obj('Gate', x=1, expr=select_expr('ctrl', F(1, 3), 'lo', 'hi')),
            'amp': cube_obj('Amp', x=0),
        }}, 'Alice')

        # 1. Exact threshold / rounding guard band -> NUMERIC_GUARD
        r_guard = room.submit(
            {'id': 'g_bad', 'base': 1, 'changes': {'ctrl': {'location.x': F(1, 3) + F(1, 10**9)}}},
            'Alice',
        )
        self.assertEqual(r_guard['category'], 'NUMERIC_GUARD')
        self.assertIn('select_guard_band', r_guard['certificate']['subreason'])

        # 2. Retry with default FCurve mapping -> UNSUPPORTED_FCURVE (linked to g_bad)
        r_fcurve = room.submit(
            {'id': 'g_retry_fcurve', 'base': 1, 'changes': {'ctrl': {'location.x': F(1)}}},
            'Alice',
            sidecar={'driver_mapping': 'default', 'supersedes': ['g_bad'], 'remediation': 'shift_outside_guard'},
            inspection={'mapping_supported': False},
        )
        self.assertEqual(r_fcurve['category'], 'UNSUPPORTED_FCURVE')

        # 3. Retry with identity mapping -> ACCEPTED (completes 3-hop lineage chain!)
        r_ok = room.submit(
            {'id': 'g_retry_ok', 'base': 1, 'changes': {'ctrl': {'location.x': F(1)}}},
            'Alice',
            sidecar={'driver_mapping': 'identity', 'supersedes': ['g_retry_fcurve'], 'remediation': 'clear_fcurve_to_identity'},
            inspection={'mapping_supported': True},
        )
        self.assertEqual(r_ok['type'], 'commit')
        chains = room.disposition.resolved_chains()
        self.assertEqual(len(chains), 1)
        self.assertEqual(chains[0]['hops'], ['g_bad', 'g_retry_fcurve', 'g_retry_ok'])
        self.assertEqual(chains[0]['final_committed_revision'], r_ok['revision'])

        # 4. Intermediate-step-only guard violation inside a 2-step batch must be rejected!
        r_inter = room.submit_batch([
            {'client': 'Alice', 'op': {'id': 'step1_bad', 'base': room.revision, 'parent': None,
                                       'changes': {'ctrl': {'location.x': F(1, 3)}}}},
            {'client': 'Alice', 'op': {'id': 'step2_safe', 'base': room.revision, 'parent': 'step1_bad',
                                       'changes': {'ctrl': {'location.x': F(2)}}}},
        ])
        self.assertEqual(r_inter['type'], 'reject')
        self.assertEqual(r_inter['category'], 'NUMERIC_GUARD')
        self.assertTrue(r_inter['certificate']['intermediate_only_violation'])
        self.assertEqual(r_inter['certificate']['failed_step'], 1)

        # 5. Large-amplitude binary32 ULP error exceeding EPS (1e-5) -> NUMERIC_GUARD
        r_eps = room.submit_batch([
            {'client': 'Bob', 'op': {'id': 'big_src', 'base': room.revision, 'parent': None,
                                     'changes': {'amp': {'location.x': F(500)}}}},
            {'client': 'Bob', 'op': {'id': 'big_aff', 'base': room.revision, 'parent': 'big_src',
                                     'changes': {'lo': {'expr': affine_expr('amp', F(1, 3), 0)}}}},
        ])
        self.assertEqual(r_eps['category'], 'NUMERIC_GUARD')
        self.assertIn('error_bound_exceeds_eps', r_eps['certificate']['subreason'])

    def test_restricted_collaborative_undo_positive_and_negative_cases(self):
        # Positive 1 & 2: upstream source undo with reactive follower + interleaved independent edit
        room = core.Room(policy='hc2_v02', allow_smt=False)
        room.submit({'id': 'init', 'base': 0, 'creates': {
            'a': cube_obj('A', x=0),
            'f': cube_obj('F', x=1, expr=affine_expr('a', F(1, 3), bias=1)),
            'free': cube_obj('Free', x=2),
        }}, 'Alice')  # r1
        room.submit({'id': 'a_move', 'base': 1, 'changes': {'a': {'location.x': F(6)}}}, 'Alice')  # r2 -> f.x = 3
        room.submit({'id': 'b_free', 'base': 2, 'changes': {'free': {'location.y': 5.0}}}, 'Bob')  # r3
        self.assertEqual(room.state['f']['location.x'], F(3))

        # Negative 1: Bob cannot undo Alice's r2
        bad_owner = room.submit_undo(2, 'Bob')
        self.assertEqual(bad_owner['category'], 'UNDO_CONFLICT')
        self.assertEqual(bad_owner['certificate']['kind'], 'undo_ownership_mismatch')

        # Alice safely undoes r2 -> a.x=0, f.x=1 (reactive!), while Bob's r3 (free.y=5.0) is preserved!
        ok_undo = room.submit_undo(2, 'Alice')
        self.assertEqual(ok_undo['type'], 'commit')
        self.assertEqual(room.state['a']['location.x'], F(0))
        self.assertEqual(room.state['f']['location.x'], F(1))
        self.assertEqual(room.state['free']['location.y'], 5.0)
        # Cannot double-undo r2
        dup = room.submit_undo(2, 'Alice')
        self.assertEqual(dup['certificate']['kind'], 'already_undone')

        # Positive 3: Undo an explicit unbind/freeze restores the driver!
        r_unbind = room.submit({'id': 'b_unbind', 'base': room.revision,
                                'changes': {'f': {'expr': None, 'location.x': F(1)}}}, 'Bob')
        self.assertIsNone(room.state['f']['expr'])
        ok_rebind = room.submit_undo(r_unbind['revision'], 'Bob')
        self.assertEqual(ok_rebind['type'], 'commit')
        self.assertIsNotNone(room.state['f']['expr'])

        # Negative 2: Downstream same-value binding takeover premise broken!
        room2 = core.Room(policy='hc2_v02', allow_smt=False)
        room2.submit({'id': 'init', 'base': 0, 'creates': {
            'a': cube_obj('A', x=0),
            't': cube_obj('T', x=3),
        }}, 'Bob')  # r1
        room2.submit({'id': 'a_3', 'base': 1, 'changes': {'a': {'location.x': F(3)}}}, 'Alice')  # r2
        room2.submit({'id': 'b_takeover', 'base': 2, 'changes': {'t': {'expr': affine_expr('a', 1, 0)}}}, 'Bob')  # r3
        blk_takeover = room2.submit_undo(2, 'Alice')
        self.assertEqual(blk_takeover['category'], 'UNDO_CONFLICT')
        self.assertEqual(blk_takeover['certificate']['kind'], 'downstream_takeover_value_premise_broken')
        self.assertEqual(blk_takeover['certificate']['blocking_revision'], 3)

        # Negative 3: Downstream explicit freeze premise broken!
        room3 = core.Room(policy='hc2_v02', allow_smt=False)
        room3.submit({'id': 'init', 'base': 0, 'creates': {
            'a': cube_obj('A', x=0),
            'f': cube_obj('F', x=0, expr=affine_expr('a', 2, 0)),
        }}, 'Bob')  # r1
        room3.submit({'id': 'a_3', 'base': 1, 'changes': {'a': {'location.x': F(3)}}}, 'Alice')  # r2 -> f.x=6
        room3.submit({'id': 'b_freeze', 'base': 2, 'changes': {'f': {'expr': None, 'location.x': F(6)}}}, 'Bob')  # r3
        blk_freeze = room3.submit_undo(2, 'Alice')
        self.assertEqual(blk_freeze['category'], 'UNDO_CONFLICT')
        self.assertEqual(blk_freeze['certificate']['kind'], 'downstream_explicit_freeze_premise_broken')
        self.assertEqual(blk_freeze['certificate']['blocking_revision'], 3)

        # Negative 4: Created object referenced later by driver
        room4 = core.Room(policy='hc2_v02', allow_smt=False)
        room4.submit({'id': 'init', 'base': 0, 'creates': {'t': cube_obj('T', x=0)}}, 'Bob')  # r1
        room4.submit({'id': 'c_new', 'base': 1, 'creates': {'s_new': cube_obj('SNew', x=0)}}, 'Alice')  # r2
        room4.submit({'id': 'b_ref', 'base': 2, 'changes': {'t': {'expr': affine_expr('s_new', 1, 0)}}}, 'Bob')  # r3
        blk_create = room4.submit_undo(2, 'Alice')
        self.assertEqual(blk_create['category'], 'UNDO_CONFLICT')
        self.assertEqual(blk_create['certificate']['kind'], 'created_object_referenced_by_driver')

    def test_counterfactual_undo_randomized_oracle_80_histories(self):
        rng = random.Random(20261205)
        accepted_undos = 0
        blocked_undos = 0
        for case_idx in range(80):
            room = core.Room(policy='hc2_v02', allow_smt=False)
            room.submit({'id': f'init-{case_idx}', 'base': 0, 'creates': {
                's1': cube_obj('S1', x=0),
                's2': cube_obj('S2', x=1),
                'f1': cube_obj('F1', x=0),
                'f2': cube_obj('F2', x=2),
            }}, 'Alice')
            clients = ('Alice', 'Bob', 'Charlie')
            for step in range(6):
                who = rng.choice(clients)
                oid = rng.choice(('s1', 's2', 'f1', 'f2'))
                kind = rng.choice(('x', 'y', 'bind', 'unbind'))
                cur_obj = room.state[oid]
                op = None
                if kind == 'x' and cur_obj['expr'] is None:
                    op = {'id': f'op-{case_idx}-{step}', 'base': room.revision,
                          'changes': {oid: {'location.x': F(rng.choice((-2, -1, 0, 1, 2, 3)), rng.choice((1, 2, 3)))}}}
                elif kind == 'y':
                    op = {'id': f'op-{case_idx}-{step}', 'base': room.revision,
                          'changes': {oid: {'location.y': float(rng.randint(-3, 3))}}}
                elif kind == 'bind' and oid in ('f1', 'f2'):
                    src = rng.choice(('s1', 's2'))
                    w = F(rng.choice((1, 2)), rng.choice((1, 3)))
                    b_val = cur_obj['location.x'] - w * room.state[src]['location.x']
                    op = {'id': f'op-{case_idx}-{step}', 'base': room.revision,
                          'changes': {oid: {'expr': affine_expr(src, w, bias=b_val)}}}
                elif kind == 'unbind' and cur_obj['expr'] is not None:
                    op = {'id': f'op-{case_idx}-{step}', 'base': room.revision,
                          'changes': {oid: {'expr': None, 'location.x': cur_obj['location.x']}}}
                if op is not None:
                    room.submit(op, who)

            if room.revision < 2:
                continue
            target_rev = rng.randint(2, room.revision)
            ev = [e for e in room.events if e['revision'] == target_rev][0]
            pre_snapshot = copy.deepcopy(room.states[target_rev - 1])
            suffix_ops = [copy.deepcopy(e['op']) for e in room.events if e['revision'] > target_rev]

            res = room.submit_undo(target_rev, ev['client'])
            if res['type'] == 'commit':
                accepted_undos += 1
                # Independent brute-force counterfactual replay from S_{r-1}
                oracle_state = pre_snapshot
                for sop in suffix_ops:
                    oracle_state = core.apply_scene_op(oracle_state, sop)
                self.assertEqual(room.state, oracle_state)
                g = guard.evaluate_x_guard(guard.extract_x_substate(room.state))
                self.assertTrue(g['accepted'])
            else:
                blocked_undos += 1
                self.assertIn(res['category'], {'UNDO_CONFLICT', 'NUMERIC_GUARD'})

        self.assertGreaterEqual(accepted_undos, 15)
        self.assertGreaterEqual(blocked_undos, 10)


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(CoDesignV2CoreTests)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    print(json.dumps({
        'tests_run': result.testsRun,
        'successful': result.wasSuccessful(),
        'optional_z3_detected': hc2_engine.get_optional_z3() is not None,
    }))
    sys.exit(0 if result.wasSuccessful() else 1)
