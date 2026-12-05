"""Deterministic generator for AB1 paired identical-prefix 48-scenario (240-probe + 96-undo) suite & live Blender 6-round workflow."""
import copy
from fractions import Fraction as F
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'plugin-v0.2/co_design_v2'))
import core

SEED = 2026120501


def cube_obj(name, x=0, y=0.0, z=0.0, expr=None):
    return {
        'name': name,
        'color': [0.25, 0.55, 0.85, 1.0],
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
            'vertices': [[-0.5, -0.5, -0.5], [-0.5, -0.5, 0.5], [-0.5, 0.5, -0.5], [-0.5, 0.5, 0.5],
                         [0.5, -0.5, -0.5], [0.5, -0.5, 0.5], [0.5, 0.5, -0.5], [0.5, 0.5, 0.5]],
            'edges': [[0, 1], [0, 2], [0, 4], [1, 3], [1, 5], [2, 3], [2, 6], [3, 7], [4, 5], [4, 6], [5, 7], [6, 7]],
            'faces': [[0, 1, 3, 2], [2, 3, 7, 6], [6, 7, 5, 4], [4, 5, 1, 0], [2, 6, 4, 0], [7, 3, 1, 5]],
        },
    }


def affine(s1, w1, bias=0, s2=None, w2=0):
    terms = [[s1, F(w1)]]
    if s2 is not None:
        terms.append([s2, F(w2)])
    return {'kind': 'affine', 'terms': terms, 'bias': F(bias)}


def select(ctrl, tau, lo, hi):
    return {'kind': 'select', 'control': ctrl, 'threshold': F(tau), 'low': lo, 'high': hi}


def make_room_with_setup(policy, allow_smt, setup_ops):
    """Create a fresh Room and apply sequential single-author setup commits so all 4 policies share identical prefix history."""
    room = core.Room(policy=policy, allow_smt=allow_smt)
    for client, op in setup_ops:
        res = room.submit(copy.deepcopy(op), client)
        assert res['type'] == 'commit', (policy, op['id'], res)
    return room


def build_paired_probes_and_undos():
    """Generate 48 scenarios -> 240 paired identical-context batch probes + 96 paired Restricted Undo probes."""
    rng = random.Random(SEED)
    probes = []
    undo_probes = []

    # -------------------------------------------------------------------------
    # Family 1: F1_ModularAssembly (8 scenarios x 5 probes = 40 probes)
    # -------------------------------------------------------------------------
    for idx in range(8):
        sid = f'F1-{idx + 1:02d}'
        w = F((idx % 3) + 1, (idx % 2) + 2)
        b = F(idx + 1, 2)
        x0 = F(idx % 4, 1)
        setup = [
            ('Alice', {'id': f'{sid}-init', 'base': 0, 'creates': {
                'pillar': cube_obj('Pillar', x=x0),
                'beam': cube_obj('Beam', x=w * x0 + b, expr=affine('pillar', w, bias=b)),
                'cap': cube_obj('Cap', x=w * x0 + b + 1, expr=affine('beam', 1, bias=1)),
                'zero_link': cube_obj('ZeroLink', x=4, expr=affine('pillar', 0, bias=4)),
                'trim': cube_obj('Trim', x=0),
            }}),
        ]
        # P1: Concurrent source x move + bound follower y/z tweak
        probes.append({
            'probe_id': f'{sid}-P1', 'scenario_id': sid, 'family': 'F1_ModularAssembly',
            'subkind': 'bound_component_orthogonal_yz',
            'setup_ops': setup,
            'batch': [
                {'client': 'Alice', 'op': {'id': f'{sid}-p1-a', 'base': 1, 'parent': None,
                                           'changes': {'pillar': {'location.x': x0 + 2}}}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p1-b', 'base': 1, 'parent': None,
                                         'changes': {'beam': {'location.y': 2.5}, 'cap': {'location.z': -1.25}}}},
            ],
        })
        # P2: Concurrent source x move + bound follower rotation/scale tweak
        probes.append({
            'probe_id': f'{sid}-P2', 'scenario_id': sid, 'family': 'F1_ModularAssembly',
            'subkind': 'bound_component_rot_scale',
            'setup_ops': setup,
            'batch': [
                {'client': 'Alice', 'op': {'id': f'{sid}-p2-a', 'base': 1, 'parent': None,
                                           'changes': {'pillar': {'location.x': x0 + 3}}}},
                {'client': 'Charlie', 'op': {'id': f'{sid}-p2-c', 'base': 1, 'parent': None,
                                             'changes': {'beam': {'rotation.z': 0.5}, 'cap': {'scale.y': 1.5}}}},
            ],
        })
        # P3: Zero-weight decoupled bias update concurrent with source x move
        probes.append({
            'probe_id': f'{sid}-P3', 'scenario_id': sid, 'family': 'F1_ModularAssembly',
            'subkind': 'zero_weight_source_and_bias',
            'setup_ops': setup,
            'batch': [
                {'client': 'Alice', 'op': {'id': f'{sid}-p3-a', 'base': 1, 'parent': None,
                                           'changes': {'pillar': {'location.x': x0 + 4}}}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p3-b', 'base': 1, 'parent': None,
                                         'changes': {'zero_link': {'expr': affine('pillar', 0, bias=7 + idx)}}}},
            ],
        })
        # P4: Zero-weight unbind/freeze concurrent with source x move
        probes.append({
            'probe_id': f'{sid}-P4', 'scenario_id': sid, 'family': 'F1_ModularAssembly',
            'subkind': 'zero_weight_unbind_vs_source',
            'setup_ops': setup,
            'batch': [
                {'client': 'Alice', 'op': {'id': f'{sid}-p4-a', 'base': 1, 'parent': None,
                                           'changes': {'pillar': {'location.x': x0 + 1}}}},
                {'client': 'Charlie', 'op': {'id': f'{sid}-p4-c', 'base': 1, 'parent': None,
                                             'changes': {'zero_link': {'expr': None, 'location.x': F(4)}}}},
            ],
        })
        # P5: Disjoint independent object edits (baseline sanity)
        probes.append({
            'probe_id': f'{sid}-P5', 'scenario_id': sid, 'family': 'F1_ModularAssembly',
            'subkind': 'disjoint_components',
            'setup_ops': setup,
            'batch': [
                {'client': 'Alice', 'op': {'id': f'{sid}-p5-a', 'base': 1, 'parent': None,
                                           'changes': {'pillar': {'location.x': x0 + 2}}}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p5-b', 'base': 1, 'parent': None,
                                         'changes': {'trim': {'location.x': F(6)}}}},
            ],
        })
        # Undo pair for F1: Safe reactive upstream undo vs Ownership mismatch
        undo_setup = setup + [
            ('Alice', {'id': f'{sid}-u-r2', 'base': 1, 'changes': {'pillar': {'location.x': x0 + 3}}}),
            ('Bob', {'id': f'{sid}-u-r3', 'base': 2, 'changes': {'trim': {'location.y': 3.0}}}),
        ]
        undo_probes.append({'undo_id': f'{sid}-U1', 'family': 'F1_ModularAssembly', 'subkind': 'safe_reactive_upstream',
                            'setup_ops': undo_setup, 'target_revision': 2, 'requester': 'Alice'})
        undo_probes.append({'undo_id': f'{sid}-U2', 'family': 'F1_ModularAssembly', 'subkind': 'blocked_ownership_mismatch',
                            'setup_ops': undo_setup, 'target_revision': 2, 'requester': 'Bob'})

    # -------------------------------------------------------------------------
    # Family 2: F2_SymmetryRig (8 scenarios x 5 probes = 40 probes)
    # -------------------------------------------------------------------------
    for idx in range(8):
        sid = f'F2-{idx + 1:02d}'
        w = F((idx % 3) + 1, 3 if idx % 2 == 0 else 5)
        hub_v = F(idx + 2, 1)
        dx = F((idx % 4) + 1, 1)
        setup_sym = [
            ('Alice', {'id': f'{sid}-init', 'base': 0, 'creates': {
                'spine': cube_obj('Spine', x=1),
                'left': cube_obj('LeftArm', x=w, expr=affine('spine', w, 0)),
                'right': cube_obj('RightArm', x=-w, expr=affine('spine', -w, 0)),
                'hub': cube_obj('CenterHub', x=0),
                'aux_s': cube_obj('AuxSrc', x=2),
            }}),
            ('Alice', {'id': f'{sid}-set-hub', 'base': 1, 'changes': {'hub': {'location.x': hub_v}}}),
        ]
        # P1..P3: 3 diamond shared-source cancellation variants (concurrent Spine.x move + Hub same-value takeover!)
        for k_v, mult in enumerate((1, 2, -1), 1):
            probes.append({
                'probe_id': f'{sid}-P{k_v}', 'scenario_id': sid, 'family': 'F2_SymmetryRig',
                'subkind': 'diamond_cancellation_takeover',
                'setup_ops': setup_sym,
                'batch': [
                    {'client': 'Charlie', 'op': {'id': f'{sid}-p{k_v}-c', 'base': 1, 'parent': None,
                                                 'changes': {'spine': {'location.x': F(1) + mult * dx}}}},
                    {'client': 'Bob', 'op': {'id': f'{sid}-p{k_v}-b', 'base': 1, 'parent': None,
                                             'changes': {'hub': {'expr': affine('left', 1, bias=hub_v, s2='right', w2=1)}}}},
                ],
            })
        # P4: 2-input affine with zero second weight + concurrent AuxSrc move & same-value takeover
        probes.append({
            'probe_id': f'{sid}-P4', 'scenario_id': sid, 'family': 'F2_SymmetryRig',
            'subkind': 'two_input_zero_second_weight_takeover',
            'setup_ops': setup_sym,
            'batch': [
                {'client': 'Charlie', 'op': {'id': f'{sid}-p4-c', 'base': 1, 'parent': None,
                                             'changes': {'aux_s': {'location.x': F(9)}}}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p4-b', 'base': 1, 'parent': None,
                                         'changes': {'hub': {'expr': affine('spine', 1, bias=hub_v - 1, s2='aux_s', w2=0)}}}},
            ],
        })
        # P5: Concurrent Spine.x move + LeftArm/RightArm non-x y/z mirror tweak
        probes.append({
            'probe_id': f'{sid}-P5', 'scenario_id': sid, 'family': 'F2_SymmetryRig',
            'subkind': 'symmetry_arms_orthogonal_yz',
            'setup_ops': setup_sym,
            'batch': [
                {'client': 'Alice', 'op': {'id': f'{sid}-p5-a', 'base': 2, 'parent': None,
                                           'changes': {'spine': {'location.x': F(3)}}}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p5-b', 'base': 2, 'parent': None,
                                         'changes': {'left': {'location.y': 2.0}, 'right': {'location.y': -2.0}}}},
            ],
        })
        # Undo pair for F2: Safe interleaved undo vs Direct field supersede blocked undo
        u_setup = setup_sym + [
            ('Alice', {'id': f'{sid}-u-r3', 'base': 2, 'changes': {'aux_s': {'location.x': F(5)}}}),
            ('Bob', {'id': f'{sid}-u-r4', 'base': 3, 'changes': {'aux_s': {'location.x': F(8)}}}),
        ]
        undo_probes.append({'undo_id': f'{sid}-U1', 'family': 'F2_SymmetryRig', 'subkind': 'safe_head_undo',
                            'setup_ops': u_setup, 'target_revision': 4, 'requester': 'Bob'})
        undo_probes.append({'undo_id': f'{sid}-U2', 'family': 'F2_SymmetryRig', 'subkind': 'blocked_field_superseded',
                            'setup_ops': u_setup, 'target_revision': 3, 'requester': 'Alice'})

    # -------------------------------------------------------------------------
    # Family 3: F3_ThresholdMechanism (8 scenarios x 5 probes = 40 probes)
    # -------------------------------------------------------------------------
    for idx in range(8):
        sid = f'F3-{idx + 1:02d}'
        tau = F(1, 3) if idx % 2 == 0 else F(2, 7)
        lo_v = F(idx + 1, 1)
        hi_v = F(idx + 6, 1)
        setup_sel = [
            ('Alice', {'id': f'{sid}-init', 'base': 0, 'creates': {
                'ctrl': cube_obj('Ctrl', x=-2),
                'low': cube_obj('LowStop', x=lo_v),
                'high': cube_obj('HighStop', x=hi_v),
                'active_gate': cube_obj('ActiveGate', x=lo_v, expr=select('ctrl', tau, 'low', 'high')),
                'free_gate': cube_obj('FreeGate', x=0),
                'amp_out': cube_obj('AmpOut', x=0, expr=affine('high', F(1, 3), 0)),
            }}),
            ('Alice', {'id': f'{sid}-set-fg', 'base': 1, 'changes': {'free_gate': {'location.x': lo_v}}}),
        ]
        # P1: Inactive high-branch edit concurrent with FreeGate select takeover (Ctrl = -2 < tau)
        probes.append({
            'probe_id': f'{sid}-P1', 'scenario_id': sid, 'family': 'F3_ThresholdMechanism',
            'subkind': 'select_inactive_branch_takeover',
            'setup_ops': setup_sel,
            'batch': [
                {'client': 'Charlie', 'op': {'id': f'{sid}-p1-c', 'base': 1, 'parent': None,
                                             'changes': {'high': {'location.x': hi_v + 4}}}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p1-b', 'base': 1, 'parent': None,
                                         'changes': {'free_gate': {'expr': select('ctrl', tau, 'low', 'high')}}}},
            ],
        })
        # P2: Control stays strictly below tau (-2 -> -1) + inactive high-branch edit concurrent with FreeGate takeover
        probes.append({
            'probe_id': f'{sid}-P2', 'scenario_id': sid, 'family': 'F3_ThresholdMechanism',
            'subkind': 'select_stable_ctrl_shift_takeover',
            'setup_ops': setup_sel,
            'batch': [
                {'client': 'Charlie', 'op': {'id': f'{sid}-p2-c', 'base': 1, 'parent': None,
                                             'changes': {'ctrl': {'location.x': F(-1)}, 'high': {'location.x': hi_v + 2}}}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p2-b', 'base': 1, 'parent': None,
                                         'changes': {'free_gate': {'expr': select('ctrl', tau, 'low', 'high')}}}},
            ],
        })
        # P3: NUMERIC_HAZARD 1 — Ctrl = tau - 10^-9 (< tau over Q, but rounds UP in binary32 above float(tau), causing real host branch flip if unguarded!)
        probes.append({
            'probe_id': f'{sid}-P3', 'scenario_id': sid, 'family': 'F3_ThresholdMechanism',
            'subkind': 'numeric_hazard_select_branch_flip',
            'setup_ops': setup_sel,
            'batch': [
                {'client': 'Alice', 'op': {'id': f'{sid}-p3-bad', 'base': 2, 'parent': None,
                                           'changes': {'ctrl': {'location.x': tau - F(1, 10**9)}}}},
            ],
            'remediation': {
                'client': 'Alice',
                'supersedes': [f'{sid}-p3-bad'],
                'op': {'id': f'{sid}-p3-fix', 'base': 2, 'parent': None,
                       'changes': {'ctrl': {'location.x': F(2)}}},
            },
        })
        # P4: NUMERIC_HAZARD 2 — Large amplitude `high = 500` makes `amp_out = (1/3)*high` exceed binary32 1e-5 bound!
        probes.append({
            'probe_id': f'{sid}-P4', 'scenario_id': sid, 'family': 'F3_ThresholdMechanism',
            'subkind': 'numeric_hazard_f32_eps_exceeded',
            'setup_ops': setup_sel,
            'batch': [
                {'client': 'Alice', 'op': {'id': f'{sid}-p4-bad', 'base': 2, 'parent': None,
                                           'changes': {'high': {'location.x': F(500)}}}},
            ],
            'remediation': {
                'client': 'Alice',
                'supersedes': [f'{sid}-p4-fix-src'],
                'op': {'id': f'{sid}-p4-fix', 'base': 2, 'parent': None,
                       'changes': {'high': {'location.x': F(12)}}},
            },
        })
        probes[-1]['remediation']['supersedes'] = [f'{sid}-p4-bad']
        # P5: Safe single-author branch switch well outside guard band (`ctrl = 2`)
        probes.append({
            'probe_id': f'{sid}-P5', 'scenario_id': sid, 'family': 'F3_ThresholdMechanism',
            'subkind': 'safe_clean_branch_switch',
            'setup_ops': setup_sel,
            'batch': [
                {'client': 'Alice', 'op': {'id': f'{sid}-p5-a', 'base': 2, 'parent': None,
                                           'changes': {'ctrl': {'location.x': F(2)}}}},
            ],
        })
        # Undo pair for F3: Safe explicit unbind undo vs Downstream explicit freeze premise broken!
        u_setup_f3 = setup_sel + [
            ('Alice', {'id': f'{sid}-u-r3', 'base': 2, 'changes': {'high': {'location.x': F(9)}}}),  # amp_out becomes 3
            ('Bob', {'id': f'{sid}-u-r4', 'base': 3, 'changes': {'amp_out': {'expr': None, 'location.x': F(3)}}}),
        ]
        undo_probes.append({'undo_id': f'{sid}-U1', 'family': 'F3_ThresholdMechanism', 'subkind': 'safe_unbind_restore_driver',
                            'setup_ops': u_setup_f3, 'target_revision': 4, 'requester': 'Bob'})
        undo_probes.append({'undo_id': f'{sid}-U2', 'family': 'F3_ThresholdMechanism', 'subkind': 'blocked_explicit_freeze_premise',
                            'setup_ops': u_setup_f3, 'target_revision': 3, 'requester': 'Alice'})

    # -------------------------------------------------------------------------
    # Family 4: F4_StagedChainCoordination (8 scenarios x 5 probes = 40 probes)
    # -------------------------------------------------------------------------
    for idx in range(8):
        sid = f'F4-{idx + 1:02d}'
        src_v = F(idx + 2, 1)
        w1 = F(1, 2) if idx % 2 == 0 else F(1, 3)
        tv = w1 * src_v + F(3, 1)
        setup_c = [
            ('Alice', {'id': f'{sid}-init', 'base': 0, 'creates': {
                'src': cube_obj('Src', x=src_v),
                't1': cube_obj('Target1', x=0),
                't2': cube_obj('Target2', x=0),
                'knob': cube_obj('Knob', x=1),
                'panel': cube_obj('Panel', x=0),
            }}),
        ]
        # P1: 1-edge CEGAR batch with Alice local parent chain (t1.x = tv -> panel.y = 2) + Bob affine takeover
        probes.append({
            'probe_id': f'{sid}-P1', 'scenario_id': sid, 'family': 'F4_StagedChainCoordination',
            'subkind': 'cegar_1edge_with_parent_chain',
            'setup_ops': setup_c,
            'batch': [
                {'client': 'Bob', 'op': {'id': f'{sid}-p1-b', 'base': 1, 'parent': None,
                                         'changes': {'t1': {'expr': affine('src', w1, bias=3)}}}},
                {'client': 'Alice', 'op': {'id': f'{sid}-p1-a1', 'base': 1, 'parent': None,
                                           'changes': {'t1': {'location.x': tv}}}},
                {'client': 'Alice', 'op': {'id': f'{sid}-p1-a2', 'base': 1, 'parent': f'{sid}-p1-a1',
                                           'changes': {'panel': {'location.y': 2.0}}}},
            ],
        })
        # P2: 1-edge CEGAR batch where upstream source update must precede takeover (`Charlie` sets knob=3, `Bob` binds panel=2*knob on panel=6)
        setup_c2 = setup_c + [('Alice', {'id': f'{sid}-set-panel6', 'base': 1, 'changes': {'panel': {'location.x': F(6)}}})]
        probes.append({
            'probe_id': f'{sid}-P2', 'scenario_id': sid, 'family': 'F4_StagedChainCoordination',
            'subkind': 'cegar_1edge_source_before_binder',
            'setup_ops': setup_c2,
            'batch': [
                {'client': 'Bob', 'op': {'id': f'{sid}-p2-b', 'base': 1, 'parent': None,
                                         'changes': {'panel': {'expr': affine('knob', 2, bias=0)}}}},
                {'client': 'Charlie', 'op': {'id': f'{sid}-p2-c', 'base': 1, 'parent': None,
                                             'changes': {'knob': {'location.x': F(3)}}}},
            ],
        })
        # P3: 1-edge CEGAR batch with `select` takeover (`Alice` sets t2 = src_v, `Bob` binds t2 = select(knob < 2 ? src : panel))
        probes.append({
            'probe_id': f'{sid}-P3', 'scenario_id': sid, 'family': 'F4_StagedChainCoordination',
            'subkind': 'cegar_1edge_select_takeover',
            'setup_ops': setup_c,
            'batch': [
                {'client': 'Bob', 'op': {'id': f'{sid}-p3-b', 'base': 1, 'parent': None,
                                         'changes': {'t2': {'expr': select('knob', 2, 'src', 'panel')}}}},
                {'client': 'Alice', 'op': {'id': f'{sid}-p3-a', 'base': 1, 'parent': None,
                                           'changes': {'t2': {'location.x': src_v}}}},
            ],
        })
        # P4: 2-edge CEGAR 3-client chain (`Alice` sets panel.x = 6, `Charlie` sets knob.x = 3, `Bob` binds panel = 2*knob -> needs Alice->Bob & Charlie->Bob!)
        probes.append({
            'probe_id': f'{sid}-P4', 'scenario_id': sid, 'family': 'F4_StagedChainCoordination',
            'subkind': 'cegar_2edge_three_client',
            'setup_ops': setup_c,
            'batch': [
                {'client': 'Bob', 'op': {'id': f'{sid}-p4-b', 'base': 1, 'parent': None,
                                         'changes': {'panel': {'expr': affine('knob', 2, bias=0)}}}},
                {'client': 'Alice', 'op': {'id': f'{sid}-p4-a', 'base': 1, 'parent': None,
                                           'changes': {'panel': {'location.x': F(6)}}}},
                {'client': 'Charlie', 'op': {'id': f'{sid}-p4-c', 'base': 1, 'parent': None,
                                             'changes': {'knob': {'location.x': F(3)}}}},
            ],
        })
        # P5: 2-edge CEGAR independent parallel takeovers (`Alice` t1=tv + `Bob` bind t1, `Charlie` t2=2 + `Bob` bind t2=2*knob)
        probes.append({
            'probe_id': f'{sid}-P5', 'scenario_id': sid, 'family': 'F4_StagedChainCoordination',
            'subkind': 'cegar_2edge_dual_takeover',
            'setup_ops': setup_c,
            'batch': [
                {'client': 'Bob', 'op': {'id': f'{sid}-p5-b', 'base': 1, 'parent': None,
                                         'changes': {'t1': {'expr': affine('src', w1, bias=3)},
                                                     't2': {'expr': affine('knob', 2, bias=0)}}}},
                {'client': 'Alice', 'op': {'id': f'{sid}-p5-a', 'base': 1, 'parent': None,
                                           'changes': {'t1': {'location.x': tv}}}},
                {'client': 'Charlie', 'op': {'id': f'{sid}-p5-c', 'base': 1, 'parent': None,
                                             'changes': {'t2': {'location.x': F(2)}}}},
            ],
        })
        # Undo pair for F4: Safe object creation undo vs Blocked created-object-referenced-by-driver undo!
        u_setup_f4_safe = setup_c + [
            ('Alice', {'id': f'{sid}-u-new', 'base': 1, 'creates': {'extra': cube_obj('Extra', x=1)}}),
            ('Bob', {'id': f'{sid}-u-ind', 'base': 2, 'changes': {'panel': {'location.z': 2.5}}}),
        ]
        u_setup_f4_blk = setup_c + [
            ('Alice', {'id': f'{sid}-u-new2', 'base': 1, 'creates': {'extra': cube_obj('Extra', x=1)}}),
            ('Bob', {'id': f'{sid}-u-ref', 'base': 2, 'changes': {'t1': {'expr': affine('extra', 1, bias=-1)}}}),
        ]
        undo_probes.append({'undo_id': f'{sid}-U1', 'family': 'F4_StagedChainCoordination', 'subkind': 'safe_create_undo',
                            'setup_ops': u_setup_f4_safe, 'target_revision': 2, 'requester': 'Alice'})
        undo_probes.append({'undo_id': f'{sid}-U2', 'family': 'F4_StagedChainCoordination', 'subkind': 'blocked_created_referenced',
                            'setup_ops': u_setup_f4_blk, 'target_revision': 2, 'requester': 'Alice'})

    # -------------------------------------------------------------------------
    # Family 5: F5_CoupledLinkageGuard (8 scenarios x 5 probes = 40 probes)
    # -------------------------------------------------------------------------
    for idx in range(8):
        sid = f'F5-{idx + 1:02d}'
        d = F(idx + 1, 2)
        out_v = F(idx + 3, 1)
        setup_cpl = [
            ('Alice', {'id': f'{sid}-init', 'base': 0, 'creates': {
                'ca': cube_obj('WeightA', x=0),
                'cb': cube_obj('WeightB', x=0),
                'out': cube_obj('BalanceBeam', x=0),
                's_req': cube_obj('ReqSrc', x=0),
                'f_req': cube_obj('ReqFollow', x=0),
            }}),
            ('Alice', {'id': f'{sid}-set-out', 'base': 1, 'changes': {'out': {'location.x': out_v}, 'f_req': {'location.x': F(3)}}}),
        ]
        # P1 & P2: Balanced atomic counterbalance {ca: +d, cb: -d} concurrent with out = ca + cb + out_v
        # -> GT_SAFE_0EDGE; stdlib returns BUDGET_UNKNOWN, Z3 proves SAFE (0 edges)!
        for k_v, scale_d in enumerate((1, 2), 1):
            probes.append({
                'probe_id': f'{sid}-P{k_v}', 'scenario_id': sid, 'family': 'F5_CoupledLinkageGuard',
                'subkind': 'coupled_balanced_0edge',
                'setup_ops': setup_cpl,
                'batch': [
                    {'client': 'Charlie', 'op': {'id': f'{sid}-p{k_v}-c', 'base': 1, 'parent': None,
                                                 'changes': {'ca': {'location.x': scale_d * d}, 'cb': {'location.x': -scale_d * d}}}},
                    {'client': 'Bob', 'op': {'id': f'{sid}-p{k_v}-b', 'base': 1, 'parent': None,
                                             'changes': {'out': {'expr': affine('ca', 1, bias=out_v, s2='cb', w2=1)}}}},
                ],
            })
        # P3: Coupled balanced + required `Charlie -> Bob` ordering via `s_req=3` (`stdlib -> BUDGET_UNKNOWN`, `Z3 -> PLANNED 1 edge`)
        probes.append({
            'probe_id': f'{sid}-P3', 'scenario_id': sid, 'family': 'F5_CoupledLinkageGuard',
            'subkind': 'coupled_balanced_1edge_z3',
            'setup_ops': setup_cpl,
            'batch': [
                {'client': 'Charlie', 'op': {'id': f'{sid}-p3-c', 'base': 1, 'parent': None,
                                             'changes': {'ca': {'location.x': d}, 'cb': {'location.x': -d}, 's_req': {'location.x': F(3)}}}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p3-b', 'base': 1, 'parent': None,
                                         'changes': {'out': {'expr': affine('ca', 1, bias=out_v, s2='cb', w2=1)},
                                                     'f_req': {'expr': affine('s_req', 1, bias=0)}}}},
            ],
        })
        # P4: Unbalanced coupled {ca: +d, cb: -(d - 1/2)} repairable by `Bob -> Charlie` (1 edge!)
        probes.append({
            'probe_id': f'{sid}-P4', 'scenario_id': sid, 'family': 'F5_CoupledLinkageGuard',
            'subkind': 'coupled_unbalanced_1edge_repairable',
            'setup_ops': setup_cpl,
            'batch': [
                {'client': 'Charlie', 'op': {'id': f'{sid}-p4-c', 'base': 1, 'parent': None,
                                             'changes': {'ca': {'location.x': d}, 'cb': {'location.x': -(d - F(1, 2))}}}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p4-b', 'base': 1, 'parent': None,
                                         'changes': {'out': {'expr': affine('ca', 1, bias=out_v, s2='cb', w2=1)}}}},
            ],
        })
        # P5: Unbalanced coupled + mutual dependency (`Charlie -> Bob` needed for `f_req`, `Bob -> Charlie` needed for `out` -> GT_TRUE_CONFLICT!)
        probes.append({
            'probe_id': f'{sid}-P5', 'scenario_id': sid, 'family': 'F5_CoupledLinkageGuard',
            'subkind': 'coupled_mutual_true_conflict',
            'setup_ops': setup_cpl,
            'batch': [
                {'client': 'Charlie', 'op': {'id': f'{sid}-p5-c', 'base': 1, 'parent': None,
                                             'changes': {'ca': {'location.x': d}, 'cb': {'location.x': -(d - F(1, 2))}, 's_req': {'location.x': F(3)}}}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p5-b', 'base': 1, 'parent': None,
                                         'changes': {'out': {'expr': affine('ca', 1, bias=out_v, s2='cb', w2=1)},
                                                     'f_req': {'expr': affine('s_req', 1, bias=0)}}}},
            ],
        })
        # Undo pair for F5: Safe independent undo vs Blocked downstream same-value takeover premise!
        u_setup_f5 = setup_cpl + [
            ('Alice', {'id': f'{sid}-u-src', 'base': 2, 'changes': {'s_req': {'location.x': F(3)}}}),
            ('Bob', {'id': f'{sid}-u-tk', 'base': 3, 'changes': {'f_req': {'expr': affine('s_req', 1, bias=0)}}}),
            ('Charlie', {'id': f'{sid}-u-ind', 'base': 4, 'changes': {'ca': {'location.y': 4.0}}}),
        ]
        undo_probes.append({'undo_id': f'{sid}-U1', 'family': 'F5_CoupledLinkageGuard', 'subkind': 'safe_tail_independent',
                            'setup_ops': u_setup_f5, 'target_revision': 5, 'requester': 'Charlie'})
        undo_probes.append({'undo_id': f'{sid}-U2', 'family': 'F5_CoupledLinkageGuard', 'subkind': 'blocked_downstream_takeover_premise',
                            'setup_ops': u_setup_f5, 'target_revision': 3, 'requester': 'Alice'})

    # -------------------------------------------------------------------------
    # Family 6: F6_TrueConflictAndUndo (8 scenarios x 5 probes = 40 true conflict probes)
    # -------------------------------------------------------------------------
    for idx in range(8):
        sid = f'F6-{idx + 1:02d}'
        va = F(idx + 1, 1)
        vb = F(idx + 5, 1)
        setup_tc = [
            ('Alice', {'id': f'{sid}-init', 'base': 0, 'creates': {
                'n1': cube_obj('Node1', x=0),
                'n2': cube_obj('Node2', x=0),
                'n3': cube_obj('Node3', x=0),
            }}),
            ('Alice', {'id': f'{sid}-set-n1', 'base': 1, 'changes': {'n1': {'location.x': va}}}),
        ]
        # P1: Direct write-write conflict on Node2.x
        probes.append({
            'probe_id': f'{sid}-P1', 'scenario_id': sid, 'family': 'F6_TrueConflictAndUndo',
            'subkind': 'true_conflict_write_write_x',
            'setup_ops': setup_tc,
            'batch': [
                {'client': 'Alice', 'op': {'id': f'{sid}-p1-a', 'base': 2, 'parent': None,
                                           'changes': {'n2': {'location.x': va}}}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p1-b', 'base': 2, 'parent': None,
                                         'changes': {'n2': {'location.x': vb}}}},
            ],
        })
        # P2: Non-x write-write conflict on Node2.y
        probes.append({
            'probe_id': f'{sid}-P2', 'scenario_id': sid, 'family': 'F6_TrueConflictAndUndo',
            'subkind': 'true_conflict_write_write_y',
            'setup_ops': setup_tc,
            'batch': [
                {'client': 'Alice', 'op': {'id': f'{sid}-p2-a', 'base': 2, 'parent': None,
                                           'changes': {'n2': {'location.y': 1.5}}}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p2-b', 'base': 2, 'parent': None,
                                         'changes': {'n2': {'location.y': -2.5}}}},
            ],
        })
        # P3: Incompatible binding takeover (`Node1` has active ordinary write `va`, `Bob` binds `Node1 = 1*Node2 + vb` == `vb != va`)
        probes.append({
            'probe_id': f'{sid}-P3', 'scenario_id': sid, 'family': 'F6_TrueConflictAndUndo',
            'subkind': 'true_conflict_mismatched_takeover',
            'setup_ops': setup_tc,
            'batch': [
                {'client': 'Bob', 'op': {'id': f'{sid}-p3-b', 'base': 1, 'parent': None,
                                         'changes': {'n1': {'expr': affine('n2', 1, bias=vb)}}}},
            ],
        })
        # P4: 3-client pairwise-safe global 3-cycle (`n1 -> n2 -> n3 -> n1`!)
        probes.append({
            'probe_id': f'{sid}-P4', 'scenario_id': sid, 'family': 'F6_TrueConflictAndUndo',
            'subkind': 'true_conflict_three_party_cycle',
            'setup_ops': setup_tc,
            'batch': [
                {'client': 'Alice', 'op': {'id': f'{sid}-p4-a', 'base': 2, 'parent': None,
                                           'changes': {'n1': {'expr': affine('n2', 1, 0)}}}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p4-b', 'base': 2, 'parent': None,
                                         'changes': {'n2': {'expr': affine('n3', 1, 0)}}}},
                {'client': 'Charlie', 'op': {'id': f'{sid}-p4-c', 'base': 2, 'parent': None,
                                             'changes': {'n3': {'expr': affine('n1', 1, 0)}}}},
            ],
        })
        # P5: Concurrent delete vs driver reference (`Alice` deletes `n3`, `Bob` binds `n2` to `n3`)
        probes.append({
            'probe_id': f'{sid}-P5', 'scenario_id': sid, 'family': 'F6_TrueConflictAndUndo',
            'subkind': 'true_conflict_delete_vs_driver_ref',
            'setup_ops': setup_tc,
            'batch': [
                {'client': 'Alice', 'op': {'id': f'{sid}-p5-a', 'base': 2, 'parent': None,
                                           'deletes': ['n3']}},
                {'client': 'Bob', 'op': {'id': f'{sid}-p5-b', 'base': 2, 'parent': None,
                                         'changes': {'n2': {'expr': affine('n3', 1, 0)}}}},
            ],
        })
        # Undo pair for F6: Safe non-x interleaved undo vs Transitive 2-hop takeover premise broken!
        u_setup_f6 = [
            ('Alice', {'id': f'{sid}-u-init', 'base': 0, 'creates': {
                's': cube_obj('S', x=0),
                'mid': cube_obj('Mid', x=0, expr=affine('s', 2, 0)),
                'dst': cube_obj('Dst', x=2 * va),
            }}),
            ('Alice', {'id': f'{sid}-u-s', 'base': 1, 'changes': {'s': {'location.x': va}}}),  # mid becomes 2*va
            ('Bob', {'id': f'{sid}-u-dst', 'base': 2, 'changes': {'dst': {'expr': affine('mid', 1, 0)}}}),  # 2-hop takeover!
            ('Charlie', {'id': f'{sid}-u-y', 'base': 3, 'changes': {'s': {'location.y': 3.5}}}),
        ]
        undo_probes.append({'undo_id': f'{sid}-U1', 'family': 'F6_TrueConflictAndUndo', 'subkind': 'safe_non_x_undo',
                            'setup_ops': u_setup_f6, 'target_revision': 4, 'requester': 'Charlie'})
        undo_probes.append({'undo_id': f'{sid}-U2', 'family': 'F6_TrueConflictAndUndo', 'subkind': 'blocked_2hop_takeover_premise',
                            'setup_ops': u_setup_f6, 'target_revision': 2, 'requester': 'Alice'})

    assert len(probes) == 240, len(probes)
    assert len(undo_probes) == 96, len(undo_probes)
    return probes, undo_probes
