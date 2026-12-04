"""Pre-registered manual witnesses and fixed-seed multi-event scaling benchmarks for ME1."""
from fractions import Fraction
import random

DETECT_SEED = 2026120355
PLAN_SEED = 2026120356


def ev(eid, client, base, writes, parent=None):
    return dict(id=eid, client=client, base=base, parent=parent, writes=writes)


def aff(terms, bias=0):
    return dict(kind='affine', terms=[[s, w] for s, w in terms], bias=bias)


def sel(control, threshold, low, high):
    return dict(kind='select', control=control, threshold=threshold, low=low, high=high)


def make_subset_sum_query(weights, target):
    m = len(weights)
    initial = {
        'c0': dict(x=0, expr=None),
        'c1': dict(x=1, expr=None),
        't': dict(x=0, expr=None),
    }
    for i in range(m):
        initial[f's{i}'] = dict(x=0, expr=None)
    initial['u0'] = dict(x=0, expr=aff([['s0', 1]], 0))
    for i in range(1, m):
        initial[f'u{i}'] = dict(x=0, expr=aff([[f'u{i-1}', 1], [f's{i}', 1]], 0))
    top = f'u{m-1}'
    initial['ge_t'] = dict(x=0, expr=sel(top, target, 'c0', 'c1'))
    initial['ge_tp1'] = dict(x=0, expr=sel(top, target + 1, 'c0', 'c1'))
    initial['eq_t'] = dict(x=0, expr=aff([['ge_t', 1], ['ge_tp1', -1]], 0))
    proposals = [ev(f'p{i}', f'c{i}', 0, {f's{i}': dict(x=weights[i])}) for i in range(m)]
    proposals.append(ev('r', 'cr', 0, {'t': dict(x=0)}))
    proposals.append(ev('b', 'cb', 0, {'t': dict(expr=aff([['eq_t', 1]], 0))}))
    return dict(initial=initial, history=[], proposals=proposals, edges=[['r', 'b']])


def manual_cases():
    cases = []

    # B1: 6 SUBSET-SUM co-NP reduction gadgets (m = 6, 8, 10 -> k = 8, 10, 12)
    b1_specs = [
        ('b1_subset_sum_m6_sat', [4, 7, 10, 13, 16, 22], 23, 'CONFLICT'),
        ('b1_subset_sum_m6_unsat', [4, 8, 12, 16, 20, 24], 23, 'SAFE'),
        ('b1_subset_sum_m8_sat', [6, 9, 14, 15, 21, 26, 30, 35], 36, 'CONFLICT'),
        ('b1_subset_sum_m8_unsat', [6, 12, 18, 24, 30, 42, 48, 54], 37, 'SAFE'),
        ('b1_subset_sum_m10_sat', [7, 11, 16, 19, 25, 29, 34, 38, 43, 47], 52, 'CONFLICT'),
        ('b1_subset_sum_m10_unsat', [10, 20, 30, 40, 50, 60, 70, 80, 90, 100], 55, 'SAFE'),
    ]
    for name, weights, target, expected in b1_specs:
        cases.append(dict(
            name=name, group='B1_subset_sum_gadget',
            query=make_subset_sum_query(weights, target),
            expected_detect=expected, expected_poly='UNKNOWN_GUARD',
        ))

    # B2: Multi-write idempotent overlap affine cancellation witnesses (k = 6)
    init_b2 = {
        's1': dict(x=0, expr=None), 's2': dict(x=0, expr=None),
        's3': dict(x=0, expr=None), 's4': dict(x=0, expr=None),
        'd': dict(x=0, expr=None), 't': dict(x=0, expr=None),
        'u12': dict(x=0, expr=aff([['s1', 1], ['s2', 1]], 0)),
        'u34': dict(x=0, expr=aff([['s3', 1], ['s4', 1]], 0)),
        'z': dict(x=0, expr=aff([['u12', 1], ['u34', 1]], 0)),
    }
    cases.append(dict(
        name='b2_multiwrite_overlap_cancel_conflict', group='B2_multiwrite_overlap',
        query=dict(
            initial=init_b2,
            history=[ev('h0', 'ch', 0, {'d': dict(x=5)})],
            proposals=[
                ev('w1', 'c1', 1, {'s1': dict(x=1), 's2': dict(x=-1)}),
                ev('w2', 'c2', 1, {'s1': dict(x=1), 's3': dict(x=-1)}),
                ev('w3', 'c3', 1, {'s4': dict(x=1)}),
                ev('r', 'cr', 1, {'t': dict(x=0)}),
                ev('b', 'cb', 1, {'t': dict(expr=aff([['z', 1]], 0))}),
            ],
            edges=[['r', 'b'], ['w1', 'w3'], ['w2', 'w3']],
        ),
        expected_detect='CONFLICT', expected_poly='UNKNOWN_GUARD',
    ))
    cases.append(dict(
        name='b2_multiwrite_disjoint_balanced_safe', group='B2_multiwrite_overlap',
        query=dict(
            initial=init_b2,
            history=[ev('h0', 'ch', 0, {'d': dict(x=5)})],
            proposals=[
                ev('w1', 'c1', 1, {'s1': dict(x=2), 's2': dict(x=-2)}),
                ev('w2', 'c2', 1, {'s3': dict(x=3), 's4': dict(x=-3)}),
                ev('w3', 'c3', 1, {'d': dict(x=5)}),
                ev('r', 'cr', 1, {'t': dict(x=0)}),
                ev('b', 'cb', 1, {'t': dict(expr=aff([['z', 1]], 0))}),
            ],
            edges=[['r', 'b']],
        ),
        expected_detect='SAFE', expected_poly='UNKNOWN_GUARD',
    ))

    # B3: Diamond shared-source cancellation, zero-weight chain, decided select branch (poly_summary decides directly!)
    init_diam = {
        's0': dict(x=1, expr=None), 's1': dict(x=2, expr=None),
        'p_pos0': dict(x=2, expr=aff([['s0', 2]], 0)),
        'p_neg0': dict(x=-2, expr=aff([['s0', -2]], 0)),
        'd0': dict(x=0, expr=aff([['p_pos0', 1], ['p_neg0', 1]], 0)),
        'p_pos1': dict(x=6, expr=aff([['s1', 3]], 0)),
        'p_neg1': dict(x=-6, expr=aff([['s1', -3]], 0)),
        'd1': dict(x=0, expr=aff([['p_pos1', 1], ['p_neg1', 1]], 0)),
        'sum_d': dict(x=5, expr=aff([['d0', 1], ['d1', 1]], 5)),
        't': dict(x=0, expr=None),
    }
    for j in range(6):
        init_diam[f'm{j}'] = dict(x=0, expr=None)
    cases.append(dict(
        name='b3_diamond_shared_source_cancel_safe', group='B3_poly_tractable',
        query=dict(
            initial=init_diam,
            history=[ev('h0', 'c0', 0, {'s0': dict(x=4)}), ev('h1', 'c1', 0, {'s1': dict(x=-3)})],
            proposals=[
                ev('e0', 'c0', 2, {'s0': dict(x=9)}),
                ev('e1', 'c1', 2, {'s1': dict(x=7)}),
                *[ev(f'q{j}', f'cm{j}', 2, {f'm{j}': dict(x=j + 1)}) for j in range(4)],
                ev('r', 'cr', 2, {'t': dict(x=5)}),
                ev('b', 'cb', 2, {'t': dict(expr=aff([['sum_d', 1]], 0))}),
            ],
            edges=[['r', 'b']],
        ),
        expected_detect='SAFE', expected_poly='SAFE',
    ))

    init_zw = {'s': dict(x=1, expr=None), 't': dict(x=0, expr=None)}
    init_zw['n0'] = dict(x=3, expr=aff([['s', 3]], 0))
    init_zw['n1'] = dict(x=4, expr=aff([['n0', 0]], 4))  # zero-weight cut!
    init_zw['n2'] = dict(x=8, expr=aff([['n1', 2]], 0))
    for j in range(8):
        init_zw[f'k{j}'] = dict(x=0, expr=None)
    cases.append(dict(
        name='b3_deep_zero_weight_chain_safe', group='B3_poly_tractable',
        query=dict(
            initial=init_zw,
            history=[ev('h0', 'c0', 0, {'s': dict(x=5)})],
            proposals=[
                ev('ps', 'cs', 1, {'s': dict(x=99)}),
                *[ev(f'pk{j}', f'ck{j}', 1, {f'k{j}': dict(x=10 + j)}) for j in range(8)],
                ev('r', 'cr', 1, {'t': dict(x=8)}),
                ev('b', 'cb', 1, {'t': dict(expr=aff([['n2', 1]], 0))}),
            ],
            edges=[['r', 'b']],
        ),
        expected_detect='SAFE', expected_poly='SAFE',
    ))

    init_res = dict(init_diam)
    init_res['p_neg0'] = dict(x=-1, expr=aff([['s0', -1]], 0))  # residual +1 * s0!
    init_res['d0'] = dict(x=1, expr=aff([['p_pos0', 1], ['p_neg0', 1]], 0))
    init_res['sum_d'] = dict(x=6, expr=aff([['d0', 1], ['d1', 1]], 5))
    cases.append(dict(
        name='b3_diamond_nonzero_residual_conflict', group='B3_poly_tractable',
        query=dict(
            initial=init_res,
            history=[ev('h0', 'c0', 0, {'m0': dict(x=1)})],
            proposals=[
                ev('e0', 'c0', 1, {'s0': dict(x=9)}),
                *[ev(f'q{j}', f'cm{j}', 1, {f'm{j}': dict(x=j + 1)}) for j in range(1, 6)],
                ev('r', 'cr', 1, {'t': dict(x=6)}),
                ev('b', 'cb', 1, {'t': dict(expr=aff([['sum_d', 1]], 0))}),
            ],
            edges=[['r', 'b']],
        ),
        expected_detect='CONFLICT', expected_poly='CONFLICT',
    ))

    init_sel = {
        'ctrl': dict(x=1, expr=None),
        'low_src': dict(x=3, expr=None),
        'high_src': dict(x=10, expr=None),
        'mux': dict(x=3, expr=sel('ctrl', 10, 'low_src', 'high_src')),
        't': dict(x=0, expr=None),
    }
    for j in range(5):
        init_sel[f'z{j}'] = dict(x=0, expr=None)
    cases.append(dict(
        name='b3_select_decided_branch_safe', group='B3_poly_tractable',
        query=dict(
            initial=init_sel,
            history=[ev('h0', 'cc', 0, {'ctrl': dict(x=2)})],
            proposals=[
                ev('pc', 'cc', 1, {'ctrl': dict(x=4)}),  # stays < 10!
                ev('ph', 'ch', 1, {'high_src': dict(x=999)}),  # unselected branch varies!
                *[ev(f'pz{j}', f'cz{j}', 1, {f'z{j}': dict(x=j + 2)}) for j in range(5)],
                ev('r', 'cr', 1, {'t': dict(x=3)}),
                ev('b', 'cb', 1, {'t': dict(expr=aff([['mux', 1]], 0))}),
            ],
            edges=[['r', 'b']],
        ),
        expected_detect='SAFE', expected_poly='SAFE',
    ))

    # B4: Dynamic phase-cycle & O_expr / O_step_free ablation witnesses (k = 7..8)
    init_cyc = {'a': dict(x=2, expr=None), 'b': dict(x=2, expr=None)}
    for j in range(5):
        init_cyc[f'x{j}'] = dict(x=0, expr=None)
    cyc_props = [
        ev('p1', 'ca', 0, {'a': dict(expr=aff([['b', 1]], 0))}),
        ev('p2', 'ca', 0, {'a': dict(expr=None, x=2)}, parent='p1'),
        ev('q1', 'cb', 0, {'b': dict(expr=aff([['a', 1]], 0))}),
        *[ev(f'rx{j}', f'cx{j}', 0, {f'x{j}': dict(x=j + 1)}) for j in range(5)],
    ]
    cases.append(dict(
        name='b4_ordered_unbind_prevents_cycle_safe', group='B4_phase_and_obligations',
        query=dict(initial=init_cyc, history=[], proposals=cyc_props, edges=[['p2', 'q1']]),
        expected_detect='SAFE', expected_poly='UNKNOWN_GUARD',
    ))
    cases.append(dict(
        name='b4_concurrent_unbind_allows_transient_cycle_conflict', group='B4_phase_and_obligations',
        query=dict(initial=init_cyc, history=[], proposals=cyc_props[:7], edges=[]),
        expected_detect='CONFLICT', expected_poly='UNKNOWN_GUARD',
    ))
    cases.append(dict(
        name='b4_scheduled_noncausal_expr_overwrite_conflict', group='B4_phase_and_obligations',
        query=dict(
            initial={'a': dict(x=1, expr=None), 's1': dict(x=1, expr=None), 's2': dict(x=1, expr=None),
                     **{f'y{j}': dict(x=0, expr=None) for j in range(4)}},
            history=[],
            proposals=[
                ev('u', 'c1', 0, {'a': dict(expr=aff([['s1', 1]], 0))}),
                ev('z', 'c1', 0, {'a': dict(expr=aff([['s2', 1]], 0))}, parent='u'),
                ev('w', 'c2', 0, {'a': dict(expr=aff([['s2', 1]], 0))}),
                *[ev(f'py{j}', f'cy{j}', 0, {f'y{j}': dict(x=j + 1)}) for j in range(4)],
            ],
            edges=[['u', 'w']],  # canonical [u, z, w] is ok, but [u, w, z] fails at w before z retires u!
        ),
        expected_detect='CONFLICT', expected_poly='CONFLICT',
    ))
    cases.append(dict(
        name='b4_concurrent_binder_before_raw_conflict', group='B4_phase_and_obligations',
        query=dict(
            initial={'a': dict(x=1, expr=None), 's': dict(x=2, expr=None),
                     **{f'y{j}': dict(x=0, expr=None) for j in range(5)}},
            history=[],
            proposals=[
                ev('e_raw', 'c1', 0, {'a': dict(x=2)}),
                ev('b_bind', 'c2', 0, {'a': dict(expr=aff([['s', 1]], 0))}),
                *[ev(f'py{j}', f'cy{j}', 0, {f'y{j}': dict(x=j + 1)}) for j in range(5)],
            ],
            edges=[],  # b_bind can execute before e_raw!
        ),
        expected_detect='CONFLICT', expected_poly='CONFLICT',
    ))

    # B5: Multi-round collaborative history (k = 6..12) and multi-proposal planning (p = 3..6)
    cases.append(dict(
        name='b5_nh1_six_event_round2_planned', group='B5_planning_and_sessions',
        query=dict(
            initial={'a': dict(x=0, expr=None), 'b': dict(x=1, expr=None), 'c': dict(x=2, expr=None)},
            history=[
                ev('h1', 'alice', 0, {'b': dict(x=3)}),
                ev('h2', 'bob', 1, {'c': dict(x=4)}),
                ev('h3', 'carol', 2, {'a': dict(x=3)}),
            ],
            proposals=[
                ev('p1', 'alice', 3, {'a': dict(x=6)}),
                ev('p2', 'bob', 3, {'b': dict(x=6)}),
                ev('p3', 'carol', 3, {'a': dict(expr=aff([['b', 1]], 0))}),
            ],
            edges=[],
        ),
        expected_detect='CONFLICT', expected_poly='CONFLICT',
        expected_plan='PLANNED', expected_min_edges=2,
    ))
    cases.append(dict(
        name='b5_cross_component_parent_shortcut', group='B5_planning_and_sessions',
        query=dict(
            initial={
                'a': dict(x=0, expr=None), 'sa': dict(x=1, expr=None),
                'b': dict(x=0, expr=None), 'sb': dict(x=1, expr=None),
                'd': dict(x=0, expr=None),
            },
            history=[
                ev('h1', 'sys', 0, {'sa': dict(x=5)}),
                ev('h2', 'sys', 1, {'sb': dict(x=7)}),
            ],
            proposals=[
                ev('p1', 'alice', 2, {'a': dict(x=5)}),
                ev('p2', 'alice', 2, {'b': dict(x=7)}, parent='p1'),
                ev('q1', 'bob', 2, {'b': dict(expr=aff([['sb', 1]], 0))}),
                ev('q2', 'bob', 2, {'a': dict(expr=aff([['sa', 1]], 0))}, parent='q1'),
            ],
            edges=[],
        ),
        expected_detect='CONFLICT', expected_poly='CONFLICT',
        expected_plan='PLANNED', expected_min_edges=1,
    ))
    cases.append(dict(
        name='b5_four_proposals_chain_planned', group='B5_planning_and_sessions',
        query=dict(
            initial={'a': dict(x=0, expr=None), 'sa': dict(x=4, expr=None),
                     'b': dict(x=0, expr=None), 'sb': dict(x=9, expr=None)},
            history=[ev('h1', 's', 0, {'sa': dict(x=4)}), ev('h2', 's', 1, {'sb': dict(x=9)})],
            proposals=[
                ev('p1', 'c1', 2, {'a': dict(x=4)}),
                ev('p2', 'c2', 2, {'a': dict(expr=aff([['sa', 1]], 0))}),
                ev('p3', 'c3', 2, {'b': dict(x=9)}),
                ev('p4', 'c4', 2, {'b': dict(expr=aff([['sb', 1]], 0))}),
            ],
            edges=[],
        ),
        expected_detect='CONFLICT', expected_poly='CONFLICT',
        expected_plan='PLANNED', expected_min_edges=2,
    ))
    cases.append(dict(
        name='b5_five_proposals_parallel_binders_planned', group='B5_planning_and_sessions',
        query=dict(
            initial={'a': dict(x=0, expr=None), 'sa': dict(x=3, expr=None),
                     'b': dict(x=0, expr=None), 'sb': dict(x=8, expr=None), 'c': dict(x=0, expr=None)},
            history=[ev('h1', 's', 0, {'c': dict(x=1)}), ev('h2', 's', 1, {'sa': dict(x=3)}), ev('h3', 's', 2, {'sb': dict(x=8)})],
            proposals=[
                ev('p1', 'c1', 3, {'a': dict(x=3)}),
                ev('p2', 'c2', 3, {'a': dict(expr=aff([['sa', 1]], 0))}),
                ev('p3', 'c3', 3, {'b': dict(x=8)}),
                ev('p4', 'c4', 3, {'b': dict(expr=aff([['sb', 1]], 0))}),
                ev('p5', 'c5', 3, {'c': dict(x=10)}),
            ],
            edges=[],
        ),
        expected_detect='CONFLICT', expected_poly='CONFLICT',
        expected_plan='PLANNED', expected_min_edges=2,
    ))
    cases.append(dict(
        name='b5_six_proposals_multi_target_planned', group='B5_planning_and_sessions',
        query=dict(
            initial={'a': dict(x=0, expr=None), 'sa': dict(x=2, expr=None),
                     'b': dict(x=0, expr=None), 'sb': dict(x=5, expr=None),
                     'c': dict(x=0, expr=None), 'sc': dict(x=7, expr=None)},
            history=[ev(f'h{i+1}', 's', i, {k: dict(x=v)}) for i, (k, v) in enumerate([('sa', 2), ('sb', 5), ('sc', 7), ('a', 1)])],
            proposals=[
                ev('p1', 'c1', 4, {'a': dict(x=2)}),
                ev('p2', 'c2', 4, {'a': dict(expr=aff([['sa', 1]], 0))}),
                ev('p3', 'c3', 4, {'b': dict(x=5)}),
                ev('p4', 'c4', 4, {'b': dict(expr=aff([['sb', 1]], 0))}),
                ev('p5', 'c5', 4, {'c': dict(x=7)}),
                ev('p6', 'c6', 4, {'c': dict(expr=aff([['sc', 1]], 0))}),
            ],
            edges=[],
        ),
        expected_detect='CONFLICT', expected_poly='CONFLICT',
        expected_plan='PLANNED', expected_min_edges=3,
    ))
    cases.append(dict(
        name='b5_five_proposals_four_cycle_unresolved', group='B5_planning_and_sessions',
        query=dict(
            initial={'a': dict(x=1, expr=None), 'b': dict(x=1, expr=None),
                     'c': dict(x=1, expr=None), 'd': dict(x=1, expr=None), 'e': dict(x=0, expr=None)},
            history=[ev('h1', 's', 0, {'e': dict(x=1)}), ev('h2', 's', 1, {'e': dict(x=2)})],
            proposals=[
                ev('p1', 'c1', 2, {'a': dict(expr=aff([['b', 1]], 0))}),
                ev('p2', 'c2', 2, {'b': dict(expr=aff([['c', 1]], 0))}),
                ev('p3', 'c3', 2, {'c': dict(expr=aff([['d', 1]], 0))}),
                ev('p4', 'c4', 2, {'d': dict(expr=aff([['a', 1]], 0))}),
                ev('p5', 'c5', 2, {'e': dict(x=9)}),
            ],
            edges=[],
        ),
        expected_detect='CONFLICT', expected_poly='CONFLICT',
        expected_plan='UNRESOLVED', expected_min_edges=None,
    ))
    cases.append(dict(
        name='b5_ten_history_three_proposals_planned', group='B5_planning_and_sessions',
        query=dict(
            initial={'a': dict(x=0, expr=None), 's': dict(x=1, expr=None),
                     **{f'u{j}': dict(x=0, expr=None) for j in range(4)}},
            history=[
                *[ev(f'h{i+1}', f'c{i%3}', i, {f'u{i%4}': dict(x=i + 1)}) for i in range(8)],
                ev('h9', 'c0', 8, {'s': dict(x=12)}),
            ],
            proposals=[
                ev('p1', 'c1', 9, {'a': dict(x=12)}),
                ev('p2', 'c2', 9, {'a': dict(expr=aff([['s', 1]], 0))}),
                ev('p3', 'c3', 9, {'u0': dict(x=99)}),
            ],
            edges=[],
        ),
        expected_detect='CONFLICT', expected_poly='CONFLICT',
        expected_plan='PLANNED', expected_min_edges=1,
    ))
    cases.append(dict(
        name='b5_six_proposals_frontier_disagree_unresolved', group='B5_planning_and_sessions',
        query=dict(
            initial={'a': dict(x=0, expr=None), 's': dict(x=4, expr=None),
                     **{f'v{j}': dict(x=0, expr=None) for j in range(4)}},
            history=[ev('h1', 's', 0, {'s': dict(x=4)}), ev('h2', 's', 1, {'v0': dict(x=1)})],
            proposals=[
                ev('p1', 'c1', 2, {'a': dict(x=4)}),
                ev('p2', 'c2', 2, {'a': dict(x=5)}),
                ev('p3', 'c3', 2, {'a': dict(expr=aff([['s', 1]], 0))}),
                ev('p4', 'c4', 2, {'v1': dict(x=2)}),
                ev('p5', 'c5', 2, {'v2': dict(x=3)}),
                ev('p6', 'c6', 2, {'v3': dict(x=4)}),
            ],
            edges=[],
        ),
        expected_detect='CONFLICT', expected_poly='CONFLICT',
        expected_plan='UNRESOLVED', expected_min_edges=None,
    ))

    assert len(cases) == 24
    return cases


def _eval_settled(state):
    vals = {}
    rem = set(state)
    while rem:
        progressed = False
        for k in sorted(rem):
            e = state[k]['expr']
            if e is None:
                vals[k] = Fraction(state[k]['x'])
                rem.remove(k)
                progressed = True
            elif e['kind'] == 'affine':
                if all(t[0] in vals for t in e['terms']):
                    vals[k] = Fraction(e['bias']) + sum(Fraction(t[1]) * vals[t[0]] for t in e['terms'])
                    rem.remove(k)
                    progressed = True
            else:
                deps = {e['control'], e['low'], e['high']}
                if deps <= vals.keys():
                    chosen = e['low'] if vals[e['control']] < Fraction(e['threshold']) else e['high']
                    vals[k] = vals[chosen]
                    rem.remove(k)
                    progressed = True
        if not progressed:
            raise ValueError('cycle')
    return {k: dict(x=vals[k], expr=state[k]['expr']) for k in state}


def _gen_scene(rng, n_free, n_derived):
    state = {}
    free_names = [f'f{i}' for i in range(n_free)]
    for name in free_names:
        state[name] = dict(x=rng.choice([-3, -1, 0, 1, 2, 4, 6]), expr=None)
    pool = list(free_names)
    for j in range(n_derived):
        dname = f'd{j}'
        if rng.random() < 0.78 or len(pool) < 3:
            if len(pool) >= 2 and rng.random() < 0.45:
                s1, s2 = rng.sample(pool, 2)
                w1 = rng.choice([Fraction(-1), Fraction(0), Fraction(1), Fraction(2), Fraction(1, 2)])
                w2 = rng.choice([Fraction(-1), Fraction(1), Fraction(2)])
                expr = aff([[s1, w1], [s2, w2]], rng.choice([-2, 0, 1, 3]))
            else:
                s1 = rng.choice(pool)
                w1 = rng.choice([Fraction(0), Fraction(1), Fraction(-1), Fraction(2), Fraction(3, 2)])
                expr = aff([[s1, w1]], rng.choice([-1, 0, 2]))
        else:
            ctrl, low, high = rng.sample(pool, 3)
            expr = sel(ctrl, rng.choice([0, 2, 5]), low, high)
        # initial may have dname either already bound or free target for later binding
        if rng.random() < 0.45:
            state[dname] = dict(x=0, expr=expr)
            pool.append(dname)
        else:
            state[dname] = dict(x=rng.choice([0, 1, 2, 4]), expr=None)
    return _eval_settled(state), free_names


def _make_valid_patch(rng, view_state, free_names):
    all_keys = sorted(view_state)
    free_now = [k for k in all_keys if view_state[k]['expr'] is None]
    bound_now = [k for k in all_keys if view_state[k]['expr'] is not None]
    roll = rng.random()
    if roll < 0.55 and free_now:
        t = rng.choice(free_now)
        return {t: dict(x=rng.choice([-2, 0, 1, 2, 3, 5, 8]))}
    if roll < 0.85 and free_now:
        # bind a free non-upstream target to avoid self/cycle in view_state
        candidates = [k for k in free_now if k.startswith('d')] or free_now
        t = rng.choice(candidates)
        sources = [s for s in free_names if s != t]
        if sources:
            s1 = rng.choice(sources)
            w1 = rng.choice([Fraction(0), Fraction(1), Fraction(2), Fraction(-1)])
            # bias chosen with 50% chance to match current t.x (creating realistic同值接管 cases!)
            cur_tx = view_state[t]['x']
            cur_sx = view_state[s1]['x']
            bias = (cur_tx - w1 * cur_sx) if rng.random() < 0.55 else Fraction(rng.choice([0, 1, 3]))
            trial = dict(view_state)
            trial[t] = dict(x=view_state[t]['x'], expr=aff([[s1, w1]], bias))
            try:
                _eval_settled(trial)
                return {t: dict(expr=aff([[s1, w1]], bias))}
            except ValueError:
                pass
    if bound_now:
        t = rng.choice(bound_now)
        return {t: dict(expr=None, x=view_state[t]['x'])}
    t = rng.choice(free_names)
    return {t: dict(x=rng.choice([0, 1, 2, 4]))}


def _apply_seq(initial, seq):
    st = _eval_settled(initial)
    for e in seq:
        nxt = {k: dict(x=v['x'], expr=v['expr']) for k, v in st.items()}
        for t, p in e['writes'].items():
            nxt[t].update(p)
        st = _eval_settled(nxt)
    return st


def generate_detection_suite():
    """240 deterministic multi-event queries across k in {6, 8, 12, 16, 24, 32}; no label-driven filtering."""
    rng = random.Random(DETECT_SEED)
    tiers = [6, 8, 12, 16, 24, 32]
    out = []
    for k in tiers:
        # 20 R_session (sequential committed rounds + 2..4 proposals)
        for idx in range(20):
            n_free = min(4 + k // 3, 14)
            n_der = min(3 + k // 4, 10)
            initial, free_names = _gen_scene(rng, n_free, n_der)
            p_cnt = rng.choice([2, 3, 4])
            h_cnt = k - p_cnt
            history = []
            for hi in range(h_cnt):
                # sequential server prefix guarantees valid committed history without filtering
                vst = _apply_seq(initial, history)
                patch = _make_valid_patch(rng, vst, free_names)
                history.append(ev(f'h{hi}', f'c{hi % 4}', hi, patch))
            proposals = []
            last_by_client = {}
            for pi in range(p_cnt):
                cid = f'pclient{pi % 3}'
                parent = last_by_client.get(cid) if rng.random() < 0.35 else None
                min_base = history.index(next(x for x in history if x['id'] == parent)) + 1 if (parent and any(x['id'] == parent for x in history)) else 0
                if parent and not any(x['id'] == parent for x in history):
                    p_ev = next(x for x in proposals if x['id'] == parent)
                    base = rng.randint(p_ev['base'], h_cnt)
                else:
                    base = rng.randint(max(min_base, max(0, h_cnt - 2)), h_cnt)
                # reconstruct generation view
                anc = []
                cur = parent
                all_so_far = {x['id']: x for x in history + proposals}
                while cur is not None and cur not in {x['id'] for x in history[:base]}:
                    anc.append(all_so_far[cur])
                    cur = all_so_far[cur]['parent']
                view_seq = history[:base] + list(reversed(anc))
                vst = _apply_seq(initial, view_seq)
                patch = _make_valid_patch(rng, vst, free_names)
                pev = ev(f'p{pi}', cid, base, patch, parent=parent)
                proposals.append(pev)
                last_by_client[cid] = pev['id']
            edges = []
            if p_cnt >= 2 and rng.random() < 0.35:
                edges.append([proposals[0]['id'], proposals[1]['id']])
            out.append(dict(
                name=f'c_session_k{k}_{idx:02d}',
                tier_k=k,
                regime='R_session',
                query=dict(initial=initial, history=history, proposals=proposals, edges=edges),
            ))

        # 20 R_concurrent (wide concurrent / partially ordered multi-client batch)
        for idx in range(20):
            n_free = min(6 + k // 2, 20)
            n_der = min(4 + k // 3, 12)
            initial, free_names = _gen_scene(rng, n_free, n_der)
            h_cnt = min(2, k - 4)
            p_cnt = k - h_cnt
            history = []
            for hi in range(h_cnt):
                vst = _apply_seq(initial, history)
                history.append(ev(f'h{hi}', f'hc{hi}', hi, _make_valid_patch(rng, vst, free_names)))
            proposals = []
            n_clients = max(4, p_cnt // 2)
            last_by_client = {}
            for pi in range(p_cnt):
                cid = f'wclient{pi % n_clients}'
                parent = last_by_client.get(cid) if rng.random() < 0.25 else None
                base = h_cnt if parent is None else proposals[[x['id'] for x in proposals].index(parent)]['base']
                anc = []
                cur = parent
                by_id = {x['id']: x for x in proposals}
                while cur is not None:
                    anc.append(by_id[cur])
                    cur = by_id[cur]['parent']
                vst = _apply_seq(initial, history[:base] + list(reversed(anc)))
                patch = _make_valid_patch(rng, vst, free_names)
                pev = ev(f'w{pi}', cid, base, patch, parent=parent)
                proposals.append(pev)
                last_by_client[cid] = pev['id']
            edges = []
            for a_i in range(0, p_cnt - 1, 4):
                if rng.random() < 0.3:
                    edges.append([proposals[a_i]['id'], proposals[a_i + 1]['id']])
            out.append(dict(
                name=f'c_concurrent_k{k}_{idx:02d}',
                tier_k=k,
                regime='R_concurrent',
                query=dict(initial=initial, history=history, proposals=proposals, edges=edges),
            ))
    assert len(out) == 240
    return out


def generate_planning_suite():
    """90 deterministic multi-proposal planning queries for p in {4, 5, 6} (30 per tier); no outcome filtering."""
    rng = random.Random(PLAN_SEED)
    out = []
    for p_cnt in [4, 5, 6]:
        for idx in range(30):
            h_cnt = rng.randint(2, 8)
            n_free = 4 + p_cnt // 2
            n_der = 3 + p_cnt // 2
            initial, free_names = _gen_scene(rng, n_free, n_der)
            history = []
            for hi in range(h_cnt):
                vst = _apply_seq(initial, history)
                history.append(ev(f'h{hi}', f'hc{hi % 3}', hi, _make_valid_patch(rng, vst, free_names)))
            base_state = _apply_seq(initial, history)
            proposals = []
            last_by_client = {}
            for pi in range(p_cnt):
                cid = f'pc{pi % max(3, p_cnt - 1)}'
                parent = last_by_client.get(cid) if rng.random() < 0.2 else None
                anc = []
                cur = parent
                by_id = {x['id']: x for x in proposals}
                while cur is not None:
                    anc.append(by_id[cur])
                    cur = by_id[cur]['parent']
                vst = _apply_seq(initial, history + list(reversed(anc))) if anc else base_state
                patch = _make_valid_patch(rng, vst, free_names)
                pev = ev(f'p{pi}', cid, h_cnt, patch, parent=parent)
                proposals.append(pev)
                last_by_client[cid] = pev['id']
            out.append(dict(
                name=f'd_plan_p{p_cnt}_{idx:02d}',
                proposals_count=p_cnt,
                total_events=h_cnt + p_cnt,
                query=dict(initial=initial, history=history, proposals=proposals, edges=[]),
            ))
    assert len(out) == 90
    return out
