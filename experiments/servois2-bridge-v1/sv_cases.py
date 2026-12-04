"""Fixed manual contrasts and unfiltered draws; no detector imports."""
from copy import deepcopy
from fractions import Fraction
import random

SEED = 2026120201


def binding(weight=1, bias=0):
    return dict(expr=dict(kind='affine', terms=[['b', weight]], bias=bias))


def query(wp, wq, a=0, b=1):
    return dict(initial=dict(a=dict(x=a, expr=None), b=dict(x=b, expr=None)),
                history=[], proposals=[dict(id=n, client=n, base=0, parent=None, writes=w)
                                       for n, w in zip(('p', 'q'), (wp, wq))], edges=[])


def corpus():
    rows = []
    def add(name, wp, wq, expected, **initial):
        rows.append(dict(name=name, origin='manual', query=query(wp, wq, **initial), expected=expected))
    add('independent_assignments', dict(a=dict(x=2)), dict(b=dict(x=3)), 'SAFE')
    add('same_assignment', dict(a=dict(x=2)), dict(a=dict(x=2)), 'SAFE')
    add('different_assignments', dict(a=dict(x=2)), dict(a=dict(x=3)), 'CONFLICT')
    add('binding_source_update', dict(a=binding()), dict(b=dict(x=2)), 'SAFE')
    add('same_binding', dict(a=binding()), dict(a=binding()), 'SAFE')
    add('different_binding_same_preview', dict(a=binding()), dict(a=binding(0, 1)), 'CONFLICT')
    add('same_value_assignment_binding', dict(a=dict(x=1)), dict(a=binding()), 'CONFLICT')
    add('different_value_assignment_binding', dict(a=dict(x=2)), dict(a=binding()), 'CONFLICT')
    add('explicit_freeze_binding', dict(a=dict(expr=None, x=1)), dict(a=binding()), 'CONFLICT')
    add('freeze_source_independent', dict(a=dict(expr=None, x=1)), dict(b=dict(x=2)), 'SAFE')
    add('atomic_binding_and_source', dict(a=binding(), b=dict(x=2)), dict(b=dict(x=2)), 'SAFE')
    add('rational_binding', dict(a=binding(Fraction(1, 2), Fraction(-1, 3))),
        dict(b=dict(x=Fraction(5, 3))), 'SAFE', b=Fraction(1, 3))
    add('zero_weight_structural_reference', dict(a=binding(0, 2)), dict(b=dict(x=4)), 'SAFE')
    add('atomic_assignment_binding', dict(a=dict(x=2), b=dict(x=2)), dict(a=binding()), 'CONFLICT')
    rng = random.Random(SEED)
    vals = [-2, -1, 0, Fraction(1, 2), 1, 2, Fraction(7, 3)]
    for i in range(72):
        writes = []
        for _ in range(2):
            kind = rng.randrange(6)
            value = rng.choice(vals)
            if kind == 0:
                w = dict(a=dict(x=value))
            elif kind == 1:
                w = dict(b=dict(x=value))
            elif kind == 2:
                w = dict(a=dict(x=value, expr=None))
            elif kind == 3:
                w = dict(a=binding(rng.choice(vals), value))
            elif kind == 4:
                w = dict(a=binding(rng.choice(vals), value), b=dict(x=rng.choice(vals)))
            else:
                w = dict(a=dict(x=value), b=dict(x=rng.choice(vals)))
            writes.append(w)
        rows.append(dict(name=f'draw-{i:02d}', origin='generated',
                         query=query(*writes, a=rng.choice(vals), b=rng.choice(vals))))
    return rows


def rejected():
    q = query(dict(a=dict(x=1)), dict(a=binding()))
    rows = []
    for reason in ('history', 'extra_order', 'observed', 'bound_initial', 'source_definition', 'float', 'control'):
        value = deepcopy(q)
        if reason == 'history': value['history'] = [deepcopy(q['proposals'][0])]
        elif reason == 'extra_order': value['edges'] = [['p', 'q']]
        elif reason == 'observed': value['proposals'][1]['parent'] = 'p'
        elif reason == 'bound_initial': value['initial']['a']['expr'] = binding()['expr']
        elif reason == 'source_definition': value['proposals'][0]['writes'] = dict(b=binding())
        elif reason == 'float': value['initial']['a']['x'] = 0.5
        elif reason == 'control': value['proposals'][1]['writes']['a']['expr'] = dict(kind='select')
        rows.append((reason, value))
    return rows
