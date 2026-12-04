"""Independent SR2 oracle: full snapshots and repeated full topological passes.

No imports from detector/cache, no slicing, no rule-specific shortcuts.
"""
from copy import deepcopy
from fractions import Fraction
from itertools import permutations


class Unsupported(ValueError):
    pass


def number(value):
    if type(value) not in (int, Fraction):
        raise Unsupported('only exact rational numbers')
    return Fraction(value)


def settle(state, work):
    result = deepcopy(state)
    work['state_evaluations'] += 1
    refs = {}
    for key, row in result.items():
        if not isinstance(key, str) or not key or set(row) != {'x', 'expr'}:
            raise Unsupported('state schema')
        row['x'] = number(row['x'])
        e = row['expr']
        if e is None:
            refs[key] = set()
        elif e.get('kind') == 'affine' and set(e) == {'kind', 'terms', 'bias'}:
            terms = e['terms']
            if not 1 <= len(terms) <= 2 or any(len(t) != 2 for t in terms):
                raise Unsupported('affine arity')
            refs[key] = {t[0] for t in terms}
            if len(refs[key]) != len(terms):
                raise ValueError('duplicate input')
            e['terms'] = [[s, number(w)] for s, w in terms]
            e['bias'] = number(e['bias'])
        elif e.get('kind') == 'select' and set(e) == {'kind', 'control', 'threshold', 'low', 'high'}:
            refs[key] = {e['control'], e['low'], e['high']}
            e['threshold'] = number(e['threshold'])
        else:
            raise Unsupported('expression schema')
        if refs[key] - result.keys():
            raise ValueError('dangling reference')
    pending, done = set(result), set()
    while pending:
        ready = [k for k in sorted(pending) if refs[k] <= done]
        if not ready:
            raise ValueError('structural cycle')
        for key in ready:
            e = result[key]['expr']
            if e is not None:
                if e['kind'] == 'affine':
                    result[key]['x'] = sum((w * result[s]['x'] for s, w in e['terms']), e['bias'])
                else:
                    chosen = e['low'] if result[e['control']]['x'] < e['threshold'] else e['high']
                    result[key]['x'] = result[chosen]['x']
            work['nodes_evaluated'] += 1
            pending.remove(key)
            done.add(key)
    return result


def apply(state, op, work):
    if set(op) != {'base', 'writes'}:
        raise Unsupported('operation schema')
    if not op['writes']:
        raise ValueError('empty writes')
    result = deepcopy(state)
    for key, patch in op['writes'].items():
        if key not in state or not patch:
            raise ValueError('missing object or empty patch')
        if set(patch) - {'x', 'expr'}:
            raise Unsupported('patch schema')
        if 'x' in patch and state[key]['expr'] is not None and patch.get('expr', True) is not None:
            raise ValueError('bound assignment')
        result[key].update(deepcopy(patch))
    return settle(result, work)


def assess(initial, history, operations):
    work = dict(nodes_evaluated=0, state_evaluations=0, permutations=0)
    def result(status, **kw):
        return dict(status=status, work=work, **kw)
    if not 2 <= len(operations) <= 3 or any(type(o.get('base')) is not int or o['base'] != len(history) for o in operations):
        return result('UNKNOWN', witness='group/context outside contract')
    try:
        snapshots = [settle(initial, work)]
        for index, op in enumerate(history):
            if op.get('base') != index:
                raise Unsupported('non-sequential prefix')
            snapshots.append(apply(snapshots[-1], op, work))
        base = snapshots[-1]
        alone = [apply(base, o, work) for o in operations]
    except Unsupported as exc:
        return result('UNKNOWN', witness=str(exc))
    except ValueError as exc:
        return result('INVALID', witness=str(exc))
    obligations = []
    for op, after in zip(operations, alone):
        requirements = []
        for key, patch in op['writes'].items():
            requirements.extend((key, field, deepcopy(after[key][field])) for field in patch)
            if 'expr' in patch:
                requirements.append((key, 'x', after[key]['x']))
        requirements.extend((key, 'x', row['x']) for key, row in after.items() if row['x'] != base[key]['x'])
        obligations.append(requirements)
    first = None
    for order in permutations(range(len(operations))):
        work['permutations'] += 1
        current = base
        try:
            for i in order:
                current = apply(current, operations[i], work)
        except Unsupported as exc:
            return result('UNKNOWN', witness=str(exc))
        except ValueError as exc:
            return result('CONFLICT', witness=dict(kind='illegal_order', order=order, detail=str(exc)))
        for i, requirements in enumerate(obligations):
            for key, field, value in requirements:
                if current[key][field] != value:
                    return result('CONFLICT', witness=dict(kind='effect_lost', owner=i, object=key, field=field, order=order, expected=value, actual=current[key][field]))
        if first is not None and first != current:
            return result('CONFLICT', witness=dict(kind='order_difference', order=order))
        first = current
    return result('SAFE', state=first)
