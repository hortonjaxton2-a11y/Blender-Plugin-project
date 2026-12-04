"""Fixed history cases and draws, without detector imports or outcome filtering."""
from copy import deepcopy
from fractions import Fraction
import random

SEED = 2026120306


def expr(source, weight=1, bias=0): return dict(kind='affine', terms=[[source, weight]], bias=bias)


def event(key, client, target, base=0, parent=None, **patch):
    return dict(id=key, client=client, base=base, parent=parent, writes={target: patch})


def query(history, proposals, edges=(), initial=None):
    initial = initial or {k: dict(x=v, expr=None) for k, v in dict(a=0, b=2, c=3).items()}
    fixed = [[a['id'], b['id']] for a, b in zip(history, history[1:])]
    if history: fixed += [[history[-1]['id'], e['id']] for e in proposals]
    return deepcopy(dict(initial=initial, history=history, proposals=proposals, edges=fixed + [list(e) for e in edges]))


def manual():
    e = event; rows = []
    def add(name, q, expected): rows.append(dict(name=name, origin='manual', query=q, expected=expected))
    p = e('p', 'alice', 'a', x=1)
    add('parent_retires_assignment', query([], [p, e('q', 'alice', 'a', parent='p', x=2)]), 'SAFE')
    add('order_does_not_retire_assignment', query([], [p, e('q', 'bob', 'a', x=2)], [('p', 'q')]), 'CONFLICT')
    add('parent_retires_before_binding', query([], [p, e('q', 'alice', 'a', parent='p', expr=expr('b'))]), 'SAFE')
    add('order_does_not_observe_binding', query([], [p, e('q', 'bob', 'a', expr=expr('b'))], [('p', 'q')]), 'CONFLICT')
    add('base_retires_assignment', query([p], [e('q', 'bob', 'a', base=1, x=2)]), 'SAFE')
    add('stale_assignment_keeps_old_effect', query([p], [e('q', 'bob', 'a', x=2)]), 'CONFLICT')
    add('base_retires_before_binding', query([p], [e('q', 'bob', 'a', base=1, expr=expr('b'))]), 'SAFE')
    add('stale_binding_checks_entry', query([p], [e('q', 'bob', 'a', expr=expr('b'))]), 'CONFLICT')
    initial = query([], [])['initial']; initial['b']['x'] = 1
    add('ordinary_history_follows_source', query([p, e('q', 'bob', 'a', expr=expr('b'))],
        [e('r', 'charlie', 'b', base=2, x=2)], initial=initial), 'SAFE')
    add('frozen_history_keeps_value', query([e('p', 'alice', 'a', expr=expr('b')),
        e('q', 'alice', 'a', base=1, expr=None, x=1)], [e('r', 'bob', 'b', base=2, x=2)], initial=initial), 'SAFE')
    bound = e('p', 'alice', 'a', expr=expr('b'))
    add('base_replaces_definition', query([bound], [e('q', 'bob', 'a', base=1, expr=expr('c'))]), 'SAFE')
    add('stale_rebind_keeps_old_definition', query([bound], [e('q', 'bob', 'a', expr=expr('c'))]), 'CONFLICT')
    add('late_retirement_does_not_repair_bad_prefix', query([], [p, e('q', 'bob', 'a', x=2),
        e('r', 'alice', 'a', parent='p', expr=expr('b'))], [('p', 'q'), ('q', 'r')]), 'CONFLICT')
    atomic = e('p', 'alice', 'a', x=1); atomic['writes']['b'] = dict(x=2)
    next_atomic = e('q', 'alice', 'a', parent='p', x=3); next_atomic['writes']['b'] = dict(x=4)
    add('atomic_observed_replacement', query([], [atomic, next_atomic]), 'SAFE')
    add('zero_weight_structural_cycle', query([], [e('p', 'alice', 'a', expr=expr('b', 0)),
        e('q', 'bob', 'b', expr=expr('a', 0))]), 'CONFLICT')
    multi = query([], [])['initial']; multi['c']['expr'] = dict(kind='affine', terms=[['a', 1], ['b', -1]], bias=0)
    add('initial_multi_input_parent_chain', query([], [p, e('q', 'alice', 'a', parent='p', x=2),
        e('r', 'bob', 'b', x=3)], initial=multi), 'SAFE')
    add('rational_observed_binding', query([e('p', 'alice', 'a', x=Fraction(1, 2))],
        [e('q', 'bob', 'a', base=1, expr=expr('b', Fraction(1, 2), Fraction(1, 2))),
         e('r', 'charlie', 'b', base=1, x=3)], initial=initial), 'SAFE')
    add('observed_freeze_and_concurrent_source', query([bound], [e('q', 'bob', 'a', base=1, expr=None, x=2),
        e('r', 'charlie', 'b', base=1, x=3)]), 'SAFE')
    return rows


def generated():
    rng = random.Random(SEED); rows = []; e = event
    for index in range(24):
        v, w, source = [rng.choice([-2, -1, 0, 1, 2, 3]) for _ in range(3)]
        base = rng.choice([0, 1]); kind = index % 4
        initial = query([], [])['initial']; initial['b']['x'] = source
        if kind == 0:
            q = query([], [e('p', 'alice', 'a', x=v), e('q', 'alice', 'a', parent='p', x=w),
                e('r', 'bob', 'a', expr=expr('b'))], [('q', 'r')] if base else [], initial)
        elif kind == 1:
            q = query([e('p', 'alice', 'a', x=v)], [e('q', 'bob', 'a', base=base, x=w),
                e('r', 'charlie', 'b', base=1, x=v)], initial=initial)
        elif kind == 2:
            q = query([e('p', 'alice', 'a', expr=expr('b'))], [e('q', 'bob', 'a', base=base, expr=expr('c')),
                e('r', 'charlie', 'c', base=1, x=w)], initial=initial)
        else:
            q = query([e('p', 'alice', 'a', x=v), e('q', 'alice', 'a', base=1, x=w)],
                [e('r', 'bob', 'a', base=2 * base, expr=expr('b')), e('s', 'charlie', 'b', base=2, x=v)], initial=initial)
        rows.append(dict(name=f'generated-{index:02d}', origin='generated', query=q))
    return rows


def rejected():
    base = manual()[0]['query']; rows = []
    def add(name, change):
        q = deepcopy(base); change(q); rows.append(dict(name=name, query=q))
    add('floating_value', lambda q: q['initial']['a'].update(x=0.5))
    add('missing_parent', lambda q: q['proposals'][1].update(parent='unknown'))
    add('foreign_parent', lambda q: q['proposals'][1].update(client='bob'))
    add('future_base', lambda q: q['proposals'][1].update(base=1))
    add('causal_cycle', lambda q: q['proposals'][0].update(parent='q'))
    add('execution_cycle', lambda q: q['edges'].append(['q', 'p']))
    add('unknown_target', lambda q: q['proposals'][0]['writes'].update(unknown=dict(x=1)))
    add('control_function', lambda q: q['initial']['c'].update(expr=dict(kind='select', control='a', threshold=0, low='a', high='b')))
    add('generation_bound_assignment', lambda q: q['initial']['a'].update(expr=expr('b')))
    q = query([event('p', 'alice', 'a', x=1), event('q', 'bob', 'a', x=2)], [event('r', 'alice', 'b', base=2, x=3)])
    rows.append(dict(name='invalid_committed_history', query=q))
    return rows
