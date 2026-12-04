"""Sixteen predeclared C10 obligation-separation and boundary controls."""
from copy import deepcopy
from fractions import Fraction


def state(a=0, b=1, c=3, d=5):
    return {k: dict(x=v, expr=None) for k, v in dict(a=a, b=b, c=c, d=d).items()}


def affine(terms=(('b', 1),), bias=0):
    return dict(kind='affine', terms=[[s, w] for s, w in terms], bias=bias)


def ev(eid, client, writes, base=0, parent=None):
    return dict(id=eid, client=client, base=base, parent=parent, writes=deepcopy(writes))


def manual():
    rows = []
    def add(name, initial, history, proposals, edges, status, base_label, min_edges, servois2_in_domain=True):
        rows.append(dict(
            name=name,
            query=dict(initial=deepcopy(initial), history=deepcopy(history),
                       proposals=deepcopy(proposals), edges=[list(e) for e in edges]),
            expected=dict(status=status, base_label=base_label, min_edges=min_edges),
            servois2_in_domain=servois2_in_domain,
        ))

    # 1. Non-transitive concurrent history separates O3 (M_free={h0,p}) from C10's L(q)={p}.
    add('w_nontransitive_free_vs_entry',
        state(a=0, b=2, c=3, d=5),
        [ev('h0', 'alice', {'a': {'x': 1}}), ev('h1', 'bob', {'a': {'x': 1}})],
        [ev('p', 'bob', {'a': {'x': 2}}, base=0, parent='h1'),
         ev('q', 'charlie', {'a': {'expr': affine()}}, base=2)],
        [['h0', 'h1'], ['h1', 'p'], ['h1', 'q']],
        'UNRESOLVED', 'CONFLICT', None)

    # 2. Binder observes entire dual frontier (L(q)=empty); secondary pair forces base CONFLICT -> PLANNED(1).
    add('w_binder_retires_dual_frontier',
        state(a=0, b=2, c=0, d=5),
        [ev('h0', 'alice', {'a': {'x': 1}}), ev('h1', 'bob', {'a': {'x': 1}})],
        [ev('q', 'charlie', {'a': {'expr': affine()}}, base=2),
         ev('r1', 'alice', {'c': {'x': 5}}, base=2),
         ev('r2', 'bob', {'c': {'expr': affine((('d', 1),), 0)}}, base=2)],
        [['h0', 'h1'], ['h1', 'q'], ['h1', 'r1'], ['h1', 'r2']],
        'PLANNED', 'CONFLICT', 1)

    # 3. Intra-A causal replacement retires h(0) via p(1) before r(1) and q(bind b=1) -> PLANNED(2).
    add('w_intra_raw_retirement_needed',
        state(a=0, b=1, c=3, d=5),
        [ev('h', 'alice', {'a': {'x': 0}})],
        [ev('p', 'alice', {'a': {'x': 1}}, base=1),
         ev('r', 'bob', {'a': {'x': 1}}, base=0),
         ev('q', 'charlie', {'a': {'expr': affine()}}, base=0)],
        [['h', 'p'], ['h', 'r'], ['h', 'q']],
        'PLANNED', 'CONFLICT', 2)

    # 4. Restorer u(expr=None,x=1) splits two free epochs h0(0) and q(1) -> PLANNED(1).
    add('w_restorer_splits_free_epochs',
        state(a=0, b=0, c=3, d=5),
        [ev('h0', 'alice', {'a': {'x': 0}})],
        [ev('b_op', 'bob', {'a': {'expr': affine()}}, base=0),
         ev('u', 'bob', {'a': {'expr': None, 'x': 1}}, base=1, parent='b_op'),
         ev('q', 'charlie', {'a': {'x': 1}}, base=0)],
        [['h0', 'b_op'], ['h0', 'u'], ['h0', 'q']],
        'PLANNED', 'CONFLICT', 1)

    # 5. Restorer u allows p(a=1) after b_op(a=b=0) without p ever entering b_op -> PLANNED(1).
    add('w_restorer_avoids_entry_obligation',
        state(a=0, b=0, c=3, d=5),
        [],
        [ev('b_op', 'bob', {'a': {'expr': affine()}}),
         ev('u', 'bob', {'a': {'expr': None, 'x': 1}}, parent='b_op'),
         ev('p', 'alice', {'a': {'x': 1}})],
        [],
        'PLANNED', 'CONFLICT', 1)

    # 6. Two identical binders where b1 observes h(0) and b2 does not -> PLANNED(1) via b1->b2.
    add('w_two_binders_one_observes_raw',
        state(a=0, b=1, c=3, d=5),
        [ev('h', 'alice', {'a': {'x': 0}})],
        [ev('b1', 'bob', {'a': {'expr': affine()}}, base=1),
         ev('b2', 'charlie', {'a': {'expr': affine()}}, base=0)],
        [['h', 'b1'], ['h', 'b2']],
        'PLANNED', 'CONFLICT', 1)

    # 7. Two binders, both unobservant and excluded at entry (AE1 declines len(bind)!=1; O4 excludes).
    add('two_binders_both_wrong_entry',
        state(a=0, b=1, c=3, d=5),
        [],
        [ev('w', 'alice', {'a': {'x': 0}}),
         ev('b1', 'bob', {'a': {'expr': affine()}}),
         ev('b2', 'charlie', {'a': {'expr': affine()}})],
        [],
        'UNRESOLVED', 'CONFLICT', None)

    # 8. Two raw writes disagree + two binders (AE1 declines C9 & C10; O3 excludes).
    add('two_binders_two_raw_disagree',
        state(a=0, b=1, c=3, d=5),
        [ev('w1', 'alice', {'a': {'x': 0}})],
        [ev('w2', 'bob', {'a': {'x': 1}}),
         ev('b1', 'charlie', {'a': {'expr': affine()}}),
         ev('b2', 'dave', {'a': {'expr': affine()}})],
        [['w1', 'w2'], ['w1', 'b1'], ['w1', 'b2']],
        'UNRESOLVED', 'CONFLICT', None)

    # 9. Ordered binder chain b1->b2 where unique minimal binder b1 fails entry guard -> UNRESOLVED.
    add('ordered_chain_two_binders_first_wrong',
        state(a=0, b=1, c=0, d=5),
        [],
        [ev('w', 'alice', {'a': {'x': 0}}),
         ev('b1', 'bob', {'a': {'expr': affine()}}),
         ev('b2', 'bob', {'a': {'expr': affine((('c', 1),), 0)}}, parent='b1')],
        [],
        'UNRESOLVED', 'CONFLICT', None)

    # 10. Two matching raw writes + binding takeover + subsequent source update normal propagation -> PLANNED(1).
    add('same_value_two_raw_matching_then_propagate',
        state(a=0, b=1, c=3, d=5),
        [ev('w1', 'alice', {'a': {'x': 1}})],
        [ev('w2', 'bob', {'a': {'x': 1}}),
         ev('b_bind', 'charlie', {'a': {'expr': affine()}}),
         ev('src_up', 'charlie', {'b': {'x': 4}}, parent='b_bind')],
        [['w1', 'w2'], ['w1', 'b_bind'], ['w1', 'src_up']],
        'PLANNED', 'CONFLICT', 1)

    # 11. Two-input rational affine entry exclusion -> UNRESOLVED.
    add('two_input_rational_entry_excluded',
        state(a=0, b=1, c=2, d=5),
        [],
        [ev('w1', 'alice', {'a': {'x': Fraction(3, 2)}}),
         ev('w2', 'bob', {'a': {'x': Fraction(3, 2)}}),
         ev('b_bind', 'charlie', {'a': {'expr': affine((('b', Fraction(1, 2)), ('c', -1)), 2)}})],
        [],
        'UNRESOLVED', 'CONFLICT', None)

    # 12. Joint atomic two-source update excludes middle sum 2 ({0, 4} only) -> UNRESOLVED.
    add('joint_atomic_two_sources_excluded',
        state(a=0, b=0, c=0, d=5),
        [ev('w1', 'alice', {'a': {'x': 2}})],
        [ev('w2', 'bob', {'a': {'x': 2}}),
         ev('b_bind', 'charlie', {'a': {'expr': affine((('b', 1), ('c', 1)), 0)}}),
         ev('src_pair', 'dave', {'b': {'x': 2}, 'c': {'x': 2}})],
        [['w1', 'w2'], ['w1', 'b_bind'], ['w1', 'src_pair']],
        'UNRESOLVED', 'CONFLICT', None)

    # 13. Explicit freeze (expr=None, x=1) does not pause like ordinary assignment -> UNRESOLVED.
    add('explicit_freeze_conflicts_with_same_value_bind',
        state(a=0, b=1, c=3, d=5),
        [],
        [ev('frz', 'alice', {'a': {'expr': None, 'x': 1}}),
         ev('b_bind', 'bob', {'a': {'expr': affine()}})],
        [],
        'UNRESOLVED', 'CONFLICT', None)

    # 14. Execution edges w1->w2->b_bind do not fabricate causal observation -> UNRESOLVED.
    add('execution_edge_does_not_retire_frontier',
        state(a=0, b=2, c=3, d=5),
        [],
        [ev('w1', 'alice', {'a': {'x': 1}}),
         ev('w2', 'bob', {'a': {'x': 2}}),
         ev('b_bind', 'charlie', {'a': {'expr': affine()}})],
        [['w1', 'w2'], ['w2', 'b_bind']],
        'UNRESOLVED', 'CONFLICT', None)

    # 15. Select-expression entry exclusion (in-domain for HC2, outside affine Servois2 bridge).
    add('select_branch_entry_excluded',
        state(a=0, b=0, c=2, d=5),
        [],
        [ev('w1', 'alice', {'a': {'x': 4}}),
         ev('w2', 'bob', {'a': {'x': 4}}),
         ev('b_bind', 'charlie', {'a': {'expr': {'kind': 'select', 'control': 'b', 'threshold': 0, 'low': 'c', 'high': 'd'}}})],
        [],
        'UNRESOLVED', 'CONFLICT', None, servois2_in_domain=False)

    # 16. Six-event cap remains REJECTED/UNKNOWN (outside 5-event bound).
    add('six_event_cap_rejected',
        state(a=0, b=1, c=3, d=5),
        [ev('h0', 'alice', {'a': {'x': 1}}),
         ev('h1', 'alice', {'a': {'x': 1}}, base=1),
         ev('h2', 'alice', {'a': {'x': 1}}, base=2)],
        [ev('p0', 'bob', {'a': {'x': 1}}, base=3),
         ev('p1', 'charlie', {'a': {'x': 1}}, base=3),
         ev('p2', 'dave', {'a': {'expr': affine()}}, base=3)],
        [],
        'REJECTED', 'UNKNOWN', None, servois2_in_domain=False)

    assert len(rows) == 16
    return rows
