"""Fixed cases and unfiltered draws; no detector imports or label filtering."""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
import importlib.util
import random

SEED = 2026120304
ROOT = Path(__file__).resolve().parents[2]


def binding(source, weight=1, bias=0):
    return dict(expr=dict(kind='affine', terms=[[source, weight]], bias=bias))


def query(writes, values=(0, 1, 2), edges=()):
    return dict(initial={key: dict(x=value, expr=None) for key, value in zip('abc', values)}, history=[],
        proposals=[dict(id=key, client=key, base=0, parent=None, writes=write) for key, write in zip('pqr', writes)],
        edges=[list(edge) for edge in edges])


def corpus():
    rows = []
    def add(name, writes, expected, **kwargs):
        rows.append(dict(name=name, origin='sv2_manual', expected=expected, query=query(writes, **kwargs)))
    add('three_binding_cycle', [dict(a=binding('b')), dict(b=binding('c')), dict(c=binding('a'))], 'CONFLICT')
    add('zero_weight_cycle', [dict(a=binding('b', 0)), dict(b=binding('c', 0)), dict(c=binding('a', 0))],
        'CONFLICT', values=(0, 0, 0))
    add('chain_source_reactivity', [dict(a=binding('b')), dict(b=binding('c')), dict(c=dict(x=3))], 'SAFE')
    add('three_independent_assignments', [dict(a=dict(x=3)), dict(b=dict(x=4)), dict(c=dict(x=5))], 'SAFE')
    add('three_equal_assignments', [dict(a=dict(x=3))] * 3, 'SAFE')
    add('three_disagreeing_assignments', [dict(a=dict(x=3)), dict(a=dict(x=4)), dict(a=dict(x=5))], 'CONFLICT')
    add('ordered_matching_entry_then_follow', [dict(a=dict(x=1)), dict(a=binding('b')), dict(b=dict(x=2))],
        'SAFE', edges=[('p', 'q'), ('q', 'r')])
    add('ordered_bad_entry_no_swappable_pair', [dict(a=dict(x=0)), dict(a=binding('b')), dict(b=dict(x=2))],
        'CONFLICT', edges=[('p', 'q'), ('q', 'r')])
    add('two_equal_owners_before_binding', [dict(a=dict(x=1)), dict(a=dict(x=1)), dict(a=binding('b'))],
        'SAFE', edges=[('p', 'r'), ('q', 'r')])
    add('two_different_owners_before_binding', [dict(a=dict(x=1)), dict(a=dict(x=2)), dict(a=binding('b'))],
        'CONFLICT', edges=[('p', 'r'), ('q', 'r')])
    add('freeze_binding_source', [dict(a=dict(x=1, expr=None)), dict(a=binding('b')), dict(b=dict(x=2))], 'CONFLICT')
    add('different_definitions_equal_preview', [dict(a=binding('b')), dict(a=binding('c', 0, 1)), dict(c=dict(x=4))], 'CONFLICT')
    add('atomic_binding_source_assignment', [dict(a=binding('b'), b=dict(x=3)), dict(b=dict(x=3)), dict(c=dict(x=5))], 'SAFE')
    add('rational_chain', [dict(a=binding('b', Fraction(-1, 2), Fraction(1, 3))),
        dict(b=binding('c', Fraction(2, 3), -1)), dict(c=dict(x=Fraction(7, 3)))], 'SAFE', values=(0, Fraction(1, 2), -2))
    add('source_definition_and_matching_entry', [dict(a=dict(x=1)), dict(a=binding('b')), dict(b=binding('c'))],
        'SAFE', values=(0, 1, 1), edges=[('p', 'q')])
    add('partially_ordered_three_cycle', [dict(a=binding('b')), dict(b=binding('c')), dict(c=binding('a'))],
        'CONFLICT', edges=[('p', 'q')])
    rng = random.Random(SEED)
    values = [-2, -1, 0, Fraction(1, 2), 1, 2, Fraction(7, 3)]
    for index in range(48):
        writes = []
        for _ in range(3):
            target = rng.choice('abc')
            source = rng.choice([x for x in 'abc' if x != target])
            kind, value = rng.randrange(5), rng.choice(values)
            if kind == 0:
                write = {target: dict(x=value)}
            elif kind == 1:
                write = {target: dict(x=value, expr=None)}
            elif kind in (2, 3):
                write = {target: binding(source, rng.choice(values), value)}
                if kind == 3:
                    write[source] = dict(x=rng.choice(values))
            else:
                write = {target: dict(x=value), source: dict(x=rng.choice(values))}
            writes.append(write)
        order = rng.sample(list('pqr'), 3)
        shape = rng.randrange(3)
        edges = [] if shape == 0 else [(order[0], order[1])]
        if shape == 2:
            edges.append((order[1], order[2]))
        rows.append(dict(name=f'sv2-draw-{index:02d}', origin='sv2_generated',
            query=query(writes, values=[rng.choice(values) for _ in range(3)], edges=edges)))
    spec = importlib.util.spec_from_file_location('sv2_inherited_cases', ROOT / 'experiments/servois2-bridge-v1/sv_cases.py')
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    rows.extend(dict(row, name='sv1-' + row['name'], origin='sv1_inherited') for row in old.corpus())
    return rows


def rejected():
    original = query([dict(a=dict(x=1)), dict(a=binding('b'))])
    rows = []
    for name in ['history', 'observed', 'bound_initial', 'float', 'control', 'multiple_inputs',
                 'four_events', 'self_cycle', 'execution_cycle', 'unknown_object', 'combined_binding_value', 'unknown_edge']:
        q = deepcopy(original)
        if name == 'history': q['history'] = [deepcopy(q['proposals'][0])]
        elif name == 'observed': q['proposals'][1]['parent'] = 'p'
        elif name == 'bound_initial': q['initial']['a']['expr'] = binding('b')['expr']
        elif name == 'float': q['initial']['a']['x'] = 0.5
        elif name == 'control': q['proposals'][1]['writes']['a']['expr'] = dict(kind='select')
        elif name == 'multiple_inputs': q['proposals'][1]['writes']['a']['expr']['terms'].append(['c', 1])
        elif name == 'four_events': q['proposals'] += [deepcopy(q['proposals'][0])] * 2
        elif name == 'self_cycle': q['proposals'][1]['writes']['a'] = binding('a')
        elif name == 'execution_cycle': q['edges'] = [['p', 'q'], ['q', 'p']]
        elif name == 'unknown_object': q['proposals'][0]['writes'] = dict(d=dict(x=1))
        elif name == 'combined_binding_value': q['proposals'][1]['writes']['a']['x'] = 1
        elif name == 'unknown_edge': q['edges'] = [['p', 'z']]
        rows.append((name, q))
    return rows
