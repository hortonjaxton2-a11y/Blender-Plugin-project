"""Hand-derived fixtures and a deterministic finite corpus fixed before comparison."""
from copy import deepcopy
from itertools import combinations_with_replacement, product

from reference import Unsupported, apply, settle


def obj(name, x=0, binding=None):
    return {'x': x, 'y': 0, 'name': name, 'binding': binding}


def bind(source, weight=1, bias=0):
    return {'source': source, 'weight': weight, 'bias': bias}


def change(oid, **patch):
    return {'changes': {oid: patch}}


def case(name, initial, operations, expected=None, history=()):
    return {'name': name, 'initial': deepcopy(initial),
            'history': [dict(op, base=i) for i, op in enumerate(history)],
            'operations': [dict(op, base=op.get('base', len(history))) for op in operations],
            'expected': expected}


def manual_cases():
    plain = {'a': obj('A'), 'b': obj('B')}
    linked = {'a': obj('A'), 'b': obj('B', binding=bind('a'))}
    zero = {'a': obj('A'), 'b': obj('B', binding=bind('a', 0))}
    x = change('a', x=3)
    fixtures = [
        case('independent_axes', plain, [x, change('a', y=2)], 'SAFE'),
        case('independent_name', plain, [x, change('a', name='renamed')], 'SAFE'),
        case('same_field_different', plain, [x, change('a', x=7)], 'CONFLICT'),
        case('same_field_same_value', plain, [x, x], 'SAFE'),
        case('zero_source_bias', zero, [x, change('b', binding=bind('a', 0, 4))], 'SAFE'),
        case('nonzero_source_bias', linked, [x, change('b', binding=bind('a', 1, 4))], 'CONFLICT'),
        case('control_activation', zero, [x, change('b', binding=bind('a', 1))], 'CONFLICT'),
        case('historical_unbind', linked, [x, change('b', binding=None)], 'CONFLICT'),
        case('two_zero_edges_cycle', plain, [change('a', binding=bind('b', 0)),
                                           change('b', binding=bind('a', 0))], 'CONFLICT'),
        case('delete_referenced_source', linked, [{'deletes': ['a']}, change('b', y=2)], 'INVALID'),
        case('delete_group_vs_independent', {**linked, 'c': obj('C')},
             [{'deletes': ['a', 'b']}, change('c', y=2)], 'SAFE'),
        case('delete_vs_new_reference', plain, [{'deletes': ['a']}, change('b', binding=bind('a', 0))], 'CONFLICT'),
        case('bound_x_assignment', linked, [change('b', x=2), change('a', y=2)], 'INVALID'),
        case('atomic_unbind_delete', linked,
             [{'deletes': ['a'], 'changes': {'b': {'binding': None}}}, change('b', y=2)], 'SAFE'),
        case('independent_creates', plain, [{'creates': {'c': obj('C')}}, {'creates': {'d': obj('D')}}], 'SAFE'),
        case('same_id_create', plain, [{'creates': {'c': obj('C')}}, {'creates': {'c': obj('C')}}], 'CONFLICT'),
        case('post_unbind_prefix', linked, [x, change('b', x=5)], 'SAFE', [change('b', binding=None)]),
        case('same_base_after_two_steps', plain, [x, change('b', y=2)], 'SAFE',
             [change('a', x=1), change('a', x=0)]),
        case('mixed_contexts_unknown', plain, [dict(x, base=0), change('b', y=2)], 'UNKNOWN', [change('a', y=1)]),
        case('unsupported_mesh', plain, [change('a', mesh={}), change('b', y=2)], 'UNKNOWN'),
        case('three_independent', plain, [x, change('a', y=2), change('b', name='new')], 'SAFE'),
        case('four_node_historical_cut', {**linked, 'c': obj('C', binding=bind('b')),
                                        'd': obj('D', binding=bind('c'))},
             [x, change('c', binding=None)], 'CONFLICT'),
    ]
    triangle = {key: obj(key.upper()) for key in 'abc'}
    edges = [change('a', binding=bind('b', 0)), change('b', binding=bind('c', 0)),
             change('c', binding=bind('a', 0))]
    for i, j in ((0, 1), (0, 2), (1, 2)):
        fixtures.append(case(f'triangle_pair_{i}{j}', triangle, [edges[i], edges[j]], 'SAFE'))
    fixtures.append(case('three_way_zero_cycle', triangle, edges, 'CONFLICT'))
    return fixtures


def finite_cases(stats):
    seen = set()
    for xa, xb in product((0, 1), repeat=2):
        for target, weight in ((None, 0), ('a', 0), ('a', 1), ('b', 0), ('b', 1)):
            initial = {'a': obj('A', xa), 'b': obj('B', xb)}
            if target:
                initial[target]['binding'] = bind('b' if target == 'a' else 'a', weight)
            initial = settle(initial)
            identity = repr(initial)
            if identity in seen:
                continue
            seen.add(identity)
            edits = []
            for oid, other in (('a', 'b'), ('b', 'a')):
                edits.extend(change(oid, x=value) for value in (0, 1, 2))
                edits.extend([change(oid, y=1), change(oid, name='new_' + oid), change(oid, binding=None)])
                edits.extend(change(oid, binding=bind(other, w, bias)) for w, bias in product((0, 1), repeat=2))
                edits.append({'deletes': [oid]})
            edits.extend([{'creates': {'c': obj('C')}}, {'deletes': ['a', 'b']},
                          {'changes': {'b': {'binding': None}}, 'deletes': ['a']},
                          {'changes': {'a': {'binding': None}}, 'deletes': ['b']}])
            valid = []
            for op in edits:
                try:
                    apply(initial, op)
                except Unsupported:
                    raise  # A generator outside its declared domain is a test error.
                except ValueError:
                    stats['individually_invalid_operations'] += 1
                else:
                    valid.append(op)
            stats['initial_states'] += 1
            stats['valid_operations'] += len(valid)
            for i, pair in enumerate(combinations_with_replacement(valid, 2)):
                yield case(f'pair_s{len(seen):02d}_{i:03d}', initial, pair)
    for weights in product((0, 1), repeat=3):
        operations = [change(oid, binding=bind(source, weight))
                      for oid, source, weight in zip('abc', 'bca', weights)]
        yield case('cycle_' + ''.join(map(str, weights)),
                   {key: obj(key.upper()) for key in 'abc'}, operations)
