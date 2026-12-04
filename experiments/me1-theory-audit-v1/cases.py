"""Predeclared small grammar, hand witnesses, and arithmetic families."""
from copy import deepcopy
from fractions import Fraction
from itertools import product
import random


def ev(i, writes, client=None, parent=None):
    return dict(id=i, client=client or i, base=0, parent=parent, writes=writes)


def aff(source, weight=1, bias=0):
    return dict(kind='affine', terms=[[source, weight]], bias=bias)


def q(initial, events, edges=()):
    return dict(initial=initial, history=[], proposals=events, edges=list(edges))


def free(**values):
    return {key: dict(x=value, expr=None) for key, value in values.items()}


def grammar():
    actions = [
        {'t': {'x': 0}}, {'t': {'x': 1}}, {'t': {'expr': aff('s')}},
        {'t': {'expr': None}}, {'t': {'expr': None, 'x': 0}},
        {'s': {'x': 1}}, {'s': {'x': -1}},
        {'t': {'expr': dict(kind='select', control='s', threshold=Fraction(1, 2), low='s', high='u')}},
    ]
    result = []
    for context in range(4):
        for codes in product(range(8), repeat=3):
            es = [ev(f'p{i}', deepcopy(actions[c])) for i, c in enumerate(codes)]
            if context == 1:
                for i, e in enumerate(es):
                    e.update(client='local', parent=None if i == 0 else f'p{i-1}')
            if context == 2:
                es[0]['client'] = es[1]['client'] = 'local'
                es[1]['parent'] = 'p0'
            edges = [['p0', 'p1'], ['p1', 'p2']] if context == 3 else []
            result.append(dict(name=f'grammar_{context}_{codes[0]}{codes[1]}{codes[2]}',
                               group=f'context_{context}', query=q(free(s=0, t=0, u=1), es, edges)))
    assert len(result) == 2048
    return result


def manual():
    rows = []
    rows.append(dict(name='transient_cycle_acyclic_final', query=q(free(a=0, b=0), [
        ev('p0', {'a': {'expr': aff('b')}}),
        ev('p1', {'b': {'expr': aff('a')}}, 'local'),
        ev('p2', {'b': {'expr': None, 'x': 0}}, 'local', 'p1')], [['p0', 'p1']])))
    rows.append(dict(name='repeated_expression_nonconvex_fiber', query=q(free(s=0, t=0), [
        ev('p0', {'t': {'expr': aff('s')}}, 'local'),
        ev('p1', {'t': {'expr': None, 'x': 0}}, 'local', 'p0'),
        ev('p2', {'t': {'expr': aff('s')}}, 'local', 'p1')])))
    rows.append(dict(name='equal_incomparable_definitions', query=q(free(s=0, t=0), [
        ev('p0', {'t': {'expr': aff('s')}}), ev('p1', {'t': {'expr': aff('s')}})])))
    rows.append(dict(name='bare_unbind_observed_bound_invalid', query=q(free(s=0, t=0), [
        ev('p0', {'t': {'expr': aff('s')}}, 'local'),
        ev('p1', {'t': {'expr': None}}, 'local', 'p0')])))
    initial = free(s1=0, s2=0, s3=0, t=0)
    initial['z12'] = dict(x=0, expr=dict(kind='affine', terms=[['s1', 1], ['s2', 1]], bias=0))
    initial['z'] = dict(x=0, expr=dict(kind='affine', terms=[['z12', 1], ['s3', 1]], bias=0))
    rows.append(dict(name='atomic_overlap_cancellation', query=q(initial, [
        ev('w1', {'s1': {'x': 1}, 's2': {'x': -1}}),
        ev('w2', {'s1': {'x': 1}, 's3': {'x': -1}}),
        ev('r', {'t': {'x': 0}}), ev('b', {'t': {'expr': aff('z')}})], [['r', 'b']])))
    initial = free(s=Fraction(1, 3), t=0)
    initial['t']['expr'] = aff('s')
    rows.append(dict(name='initial_binding_explicit_capture', query=q(initial, [
        ev('u', {'t': {'expr': None, 'x': Fraction(1, 3)}}, 'local'),
        ev('w', {'t': {'x': Fraction(2, 3)}}, 'local', 'u')])))
    rows.append(dict(name='same_value_schedule_not_observation', query=q(free(s=0, t=0), [
        ev('r', {'t': {'x': 0}}), ev('b', {'t': {'expr': aff('s')}}),
        ev('w', {'s': {'x': 1}})], [['r', 'b'], ['b', 'w']])))
    rows.append(dict(name='different_value_schedule_not_retirement', query=q(free(s=0, t=0), [
        ev('r', {'t': {'x': 1}}), ev('b', {'t': {'expr': aff('s')}})], [['r', 'b']])))
    for row in rows:
        row['group'] = 'hand_review'
    return rows


def planning():
    rows = []
    for i in range(6):
        value = [Fraction(0), Fraction(1, 3), Fraction(-2)][i % 3]
        es = [ev('rA', {'t': {'x': value}}), ev('bA', {'t': {'expr': aff('s')}}),
              ev('rB', {'u': {'x': value + (i == 5)}}), ev('bB', {'u': {'expr': aff('s')}})]
        if i in [2, 3]:
            es[0]['client'] = es[2]['client'] = 'Alice'
            es[2]['parent'] = 'rA'
            es[3]['client'] = es[1]['client'] = 'Bob'
            es[1]['parent'] = 'bB'
        edges = [['rA', 'bA']] if i == 4 else []
        rows.append(dict(name=f'plan_two_components_{i}', group='plan_exhaustive',
                         query=q(free(s=value, t=0, u=0), es, edges)))
    for i in range(6):
        es = [ev('r', {'t': {'x': i % 2}}), ev('b', {'t': {'expr': aff('s')}}),
              ev('w', {'s': {'x': 1}}), ev('d', {'d': {'x': Fraction(1, 7)}})]
        if i == 2:
            es[2]['client'] = es[1]['client'] = 'binder'
            es[1]['parent'] = 'w'
        edges = [['w', 'b']] if i == 3 else ([['b', 'w']] if i == 4 else [])
        if i == 5:
            es[3]['writes'] = {'t': {'x': 2}}
        rows.append(dict(name=f'plan_takeover_{i}', group='plan_exhaustive',
                         query=q(free(s=0, t=0, d=0), es, edges)))
    return rows


def reductions(make_query):
    rng = random.Random(2026120461)
    rows = []
    for m in [2, 3, 4, 5]:
        for j in range(10):
            weights = [rng.randrange(1, 10) for _ in range(m)]
            target = rng.randrange(1, sum(weights) + 3)
            rows.append(dict(name=f'subset_{m}_{j}', weights=weights, target=target,
                             query=make_query(weights, target)))
    return rows


def arithmetic():
    rows = []
    for depth in [8, 16, 32, 64]:
        initial = free(s=Fraction(1, 3))
        previous = 's'
        for i in range(depth):
            key = f'n{i}'
            initial[key] = dict(x=0, expr=aff(previous, Fraction(1, 2**61 - 1), Fraction(1, 2**31 - 1)))
            previous = key
        rows.append(dict(name=f'rational_depth_{depth}', depth=depth, query=q(initial, [])))
    return rows
