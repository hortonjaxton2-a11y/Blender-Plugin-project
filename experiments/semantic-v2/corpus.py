"""Inputs and manual labels fixed before candidate results; no detector imports."""
from copy import deepcopy
from fractions import Fraction
from itertools import combinations
from random import Random

import reference


def node(x=0, expr=None):
    return {'x': x, 'expr': expr}


def affine(*terms, bias=0):
    return {'kind': 'affine', 'terms': [list(t) for t in terms], 'bias': bias}


def select(control='c', low='a', high='b', threshold=0):
    return dict(kind='select', control=control, low=low, high=high, threshold=threshold)


def op(key, **fields):
    return {'base': 0, 'writes': {key: fields}}


def case(name, state, operations, expected=None, history=()):
    return dict(name=name, initial=deepcopy(state), history=deepcopy(list(history)),
                operations=[dict(deepcopy(o), base=o.get('base', len(history))) for o in operations], expected=expected)


def manual():
    pair = {'a': node(2), 'b': node(3)}
    summed = {**pair, 't': node(expr=affine(('a', 2), ('b', -1), bias=4))}
    switched = {**pair, 'c': node(-1), 't': node(expr=select())}
    free = {k: node() for k in 'abc'}
    cycle = [op(k, expr=affine((s, 0))) for k, s in zip('abc', 'bca')]
    rows = [
        case('free_disjoint', pair, [op('a', x=5), op('b', x=-4)], 'SAFE'),
        case('same_value', pair, [op('a', x=5), op('a', x=5)], 'SAFE'),
        case('different_values', pair, [op('a', x=5), op('a', x=7)], 'CONFLICT'),
        case('affine_unbind_cancellation', summed, [op('t', expr=None), {'base': 0, 'writes': {'a': {'x': 3}, 'b': {'x': 5}}}], 'SAFE'),
        case('affine_unbind_nonzero', summed, [op('t', expr=None), op('a', x=3)], 'CONFLICT'),
        case('affine_effect_collision', summed, [op('a', x=3), op('b', x=5)], 'CONFLICT'),
        case('inactive_branch_unbind', switched, [op('t', expr=None), op('b', x=8)], 'SAFE'),
        case('active_branch_unbind', switched, [op('t', expr=None), op('a', x=8)], 'CONFLICT'),
        case('inactive_branch_parallel', switched, [op('a', x=8), op('b', x=9)], 'SAFE'),
        case('control_effect_collision', switched, [op('a', x=8), op('c', x=1)], 'CONFLICT'),
        case('control_below_threshold', switched, [op('a', x=8), op('c', x=-2)], 'SAFE'),
        case('threshold_equality_high', switched, [op('t', expr=None), op('c', x=0)], 'CONFLICT'),
        case('equivalent_branches_control_unbind', {**switched, 'b': node(2)}, [op('t', expr=None), op('c', x=1)], 'SAFE'),
        case('activation_without_standalone_effect', {**switched, 'b': node(2)}, [op('b', x=8), op('c', x=1)], 'SAFE'),
        case('expr_replacement_snapshot', {**pair, 't': node(expr=affine(('a', 0)))}, [op('a', x=4), op('t', expr=affine(('a', 1)))], 'CONFLICT'),
        case('same_expr_and_independent', summed, [op('t', expr=affine(('a', 2), ('b', -1), bias=4)), op('a', x=2)], 'SAFE'),
        case('different_expr_same_value', pair | {'t': node()}, [op('t', expr=affine(('a', 0))), op('t', expr=affine(('b', 0)))], 'CONFLICT'),
        case('three_way_cycle', free, cycle, 'CONFLICT'),
        case('three_independent', free, [op('a', x=1), op('b', x=2), op('c', x=3)], 'SAFE'),
        case('bound_write_invalid', summed, [op('t', x=5), op('a', x=6)], 'INVALID'),
        case('missing_reference_invalid', pair, [op('b', expr=affine(('missing', 0))), op('a', x=1)], 'INVALID'),
        case('float_unknown', pair, [op('a', x=0.5), op('b', x=1)], 'UNKNOWN'),
        case('unsupported_kind', pair, [op('a', expr={'kind': 'python'}), op('b', x=1)], 'UNKNOWN'),
        case('mixed_context_unknown', pair, [dict(op('a', x=1), base=3), op('b', x=1)], 'UNKNOWN'),
    ]
    rows.extend(case(f'cycle_pair_{i}_{j}', free, [cycle[i], cycle[j]], 'SAFE') for i, j in combinations(range(3), 2))
    history = [op('t', expr=None), dict(op('a', x=-2), base=1)]
    rows.append(case('historical_unbind_then_free', summed, [dict(op('a', x=7), base=2), dict(op('t', x=9), base=2)], 'SAFE', history))
    return rows


def generated():
    rng = Random(730241)
    numbers = [Fraction(n, d) for n, d in [(-3, 1), (-1, 2), (0, 1), (1, 2), (2, 1), (5, 1)]]
    weights = [-2, -1, 0, 1, 2]
    for index in range(500):
        keys = list('abcdef'[:rng.randint(3, 6)])
        state = {}
        for i, key in enumerate(keys):
            expression = None
            kind = rng.choice(['free', 'affine', 'select']) if i else 'free'
            if kind == 'affine':
                refs = rng.sample(keys[:i], rng.randint(1, min(2, i)))
                expression = affine(*[(s, rng.choice(weights)) for s in refs], bias=rng.choice(numbers))
            elif kind == 'select':
                expression = select(*[rng.choice(keys[:i]) for _ in range(3)], threshold=rng.choice(numbers))
            state[key] = node(rng.choice(numbers), expression)
        history = []
        current = reference.settle(state, dict(nodes_evaluated=0, state_evaluations=0))
        for h in range(index % 3):
            roots = [k for k in keys if current[k]['expr'] is None]
            change = dict(op(rng.choice(roots), x=rng.choice(numbers)), base=h)
            history.append(change)
            current = reference.apply(current, change, dict(nodes_evaluated=0, state_evaluations=0))
        pool = []
        for key in keys:
            if current[key]['expr'] is None:
                pool.extend(op(key, x=v) for v in rng.sample(numbers, 2))
            pool.append(op(key, expr=None))
            source = rng.choice(keys)
            pool.append(op(key, expr=affine((source, rng.choice(weights)), bias=rng.choice(numbers))))
            pool.append(op(key, expr=select(*[rng.choice(keys) for _ in range(3)], threshold=rng.choice(numbers))))
        pairs = rng.sample(list(combinations(range(len(pool)), 2)), 12)
        triples = [rng.sample(range(len(pool)), 3) for _ in range(3)]
        for number, group in enumerate(pairs + triples):
            operations = [dict(pool[i], base=len(history)) for i in group]
            yield case(f'generated_{index:03d}_{number:02d}', state, operations, history=history)
