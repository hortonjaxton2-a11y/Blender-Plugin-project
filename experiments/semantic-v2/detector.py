"""Candidate SR2 detector: Kahn evaluation, union slice, R2/R3 and fallback.

Does not import the independent reference. All decisions are contract-relative.
"""
from copy import deepcopy
from fractions import Fraction
from heapq import heappop, heappush
from itertools import permutations


class OutsideModel(ValueError):
    pass


def exact(v):
    if type(v) not in (int, Fraction):
        raise OutsideModel('non-exact value')
    return Fraction(v)


def dependencies(expr):
    if expr is None:
        return set()
    if expr.get('kind') == 'affine' and set(expr) == {'kind', 'terms', 'bias'}:
        terms = expr['terms']
        if len(terms) not in (1, 2) or any(len(t) != 2 for t in terms):
            raise OutsideModel('unsupported affine inputs')
        refs = set()
        for source, weight in terms:
            if source in refs:
                raise ValueError('duplicate affine input')
            refs.add(source)
            exact(weight)
        exact(expr['bias'])
        return refs
    if expr.get('kind') == 'select' and set(expr) == {'kind', 'control', 'threshold', 'low', 'high'}:
        exact(expr['threshold'])
        return {expr['control'], expr['low'], expr['high']}
    raise OutsideModel('unsupported expression')


def evaluate(rows, fixed, work):
    """Evaluate the supplied region; fixed contains boundary values only."""
    result = deepcopy(rows)
    degrees, children = {}, {k: set() for k in rows}
    values = dict(fixed)
    for k, row in result.items():
        if not isinstance(k, str) or not k or set(row) != {'x', 'expr'}:
            raise OutsideModel('unsupported row')
        row['x'] = exact(row['x'])
        refs = dependencies(row['expr'])
        if refs - (rows.keys() | fixed.keys()):
            raise ValueError('missing input')
        degrees[k] = len(refs & rows.keys())
        for source in refs & rows.keys():
            children[source].add(k)
    queue = []
    for k, degree in degrees.items():
        if degree == 0:
            heappush(queue, k)
    work['state_evaluations'] += 1
    visited = 0
    while queue:
        k = heappop(queue)
        expr = result[k]['expr']
        value = result[k]['x']
        if expr is not None:
            if expr['kind'] == 'select':
                branch = 'high' if values[expr['control']] >= expr['threshold'] else 'low'
                value = values[expr[branch]]
            else:
                value = exact(expr['bias'])
                for source, coefficient in expr['terms']:
                    value += exact(coefficient) * values[source]
        result[k]['x'] = values[k] = value
        work['nodes_evaluated'] += 1
        visited += 1
        for child in sorted(children[k]):
            degrees[child] -= 1
            if degrees[child] == 0:
                heappush(queue, child)
    if visited != len(rows):
        raise ValueError('cyclic region')
    return result


def execute(rows, operation, fixed, work):
    if set(operation) != {'base', 'writes'}:
        raise OutsideModel('unsupported operation fields')
    if not operation['writes']:
        raise ValueError('empty operation')
    updated = deepcopy(rows)
    for key, fields in operation['writes'].items():
        if key not in rows or not fields:
            raise ValueError('missing target or empty change')
        if set(fields) - {'x', 'expr'}:
            raise OutsideModel('unsupported field')
        if 'x' in fields and rows[key]['expr'] is not None and fields.get('expr', True) is not None:
            raise ValueError('cannot assign bound value')
        updated[key].update(deepcopy(fields))
    return evaluate(updated, fixed, work)


def new_work():
    return dict(nodes_evaluated=0, state_evaluations=0, permutations=0)


def slice_region(base, operations):
    downstream = {k: set() for k in base}
    forms = [(k, row['expr']) for k, row in base.items()]
    seeds = set()
    for operation in operations:
        if set(operation) != {'base', 'writes'}:
            raise OutsideModel('operation fields')
        for key, patch in operation['writes'].items():
            if key not in base:
                raise ValueError('missing target')
            seeds.add(key)
            if 'expr' in patch:
                forms.append((key, patch['expr']))
    for target, expr in forms:
        for source in dependencies(expr):
            if source not in base:
                raise ValueError('missing source')
            downstream[source].add(target)
    affected, todo = set(seeds), list(seeds)
    while todo:
        for child in downstream[todo.pop()]:
            if child not in affected:
                affected.add(child)
                todo.append(child)
    boundary = set()
    for target, expr in forms:
        if target in affected:
            boundary.update(dependencies(expr) - affected)
    return affected, boundary


def requirements(base, alone, operations):
    out = []
    for operation, end in zip(operations, alone):
        need = {}
        for k, fields in operation['writes'].items():
            for field in fields:
                need[k, field] = end[k][field]
            if 'expr' in fields:
                need[k, 'x'] = end[k]['x']
        for k in base:
            if base[k]['x'] != end[k]['x']:
                need[k, 'x'] = end[k]['x']
        out.append(need)
    return out


def lost_effect(state, needs):
    for i, need in enumerate(needs):
        for (key, field), expected in need.items():
            if state[key][field] != expected:
                return dict(kind='effect_lost', owner=i, object=key, field=field,
                            expected=expected, actual=state[key][field])
    return None


def only_values(operation):
    return bool(operation['writes']) and all(set(patch) == {'x'} for patch in operation['writes'].values())


def decide_valid_base(base, operations, mode, work):
    affected, boundary = (set(base), set()) if mode == 'full' else slice_region(base, operations)
    local = {k: deepcopy(base[k]) for k in sorted(affected)}
    fixed = {k: base[k]['x'] for k in sorted(boundary)}
    alone = [execute(local, operation, fixed, work) for operation in operations]
    needs = requirements(local, alone, operations)
    method = 'full_permutations' if mode == 'full' else 'slice_permutations'

    def finish(status, final=None, witness=None):
        result = dict(status=status, work=work, method=method, region=sorted(affected), boundary=sorted(boundary))
        if status == 'SAFE':
            result['state'] = {**deepcopy(base), **deepcopy(final)}
        if witness is not None:
            result['witness'] = witness
        return result

    if mode == 'rules' and len(operations) == 2:
        for i, j in ((0, 1), (1, 0)):
            writes = operations[i]['writes']
            if len(writes) != 1 or not only_values(operations[j]):
                continue
            target, patch = next(iter(writes.items()))
            if patch == {'expr': None} and base[target]['expr'] is not None and target not in operations[j]['writes']:
                if alone[j][target]['x'] == base[target]['x']:
                    method = 'R2_invariant_unbind'
                    final = deepcopy(alone[j])
                    final[target]['expr'] = None
                    return finish('SAFE', final)

    if mode == 'rules' and all(only_values(o) for o in operations):
        method = 'R3_joint_values'
        merged = {}
        for operation in operations:
            for key, patch in operation['writes'].items():
                if key in merged and merged[key] != patch:
                    return finish('CONFLICT', witness=dict(kind='different_explicit_values', object=key))
                merged[key] = patch
        final = execute(local, {'base': operations[0]['base'], 'writes': merged}, fixed, work)
        failure = lost_effect(final, needs)
        return finish('CONFLICT', witness=failure) if failure else finish('SAFE', final)

    first = None
    for order in permutations(range(len(operations))):
        work['permutations'] += 1
        current = local
        try:
            for i in order:
                current = execute(current, operations[i], fixed, work)
        except ValueError as exc:
            if isinstance(exc, OutsideModel):
                raise
            return finish('CONFLICT', witness=dict(kind='illegal_order', order=order, detail=str(exc)))
        failure = lost_effect(current, needs)
        if failure:
            return finish('CONFLICT', witness=dict(order=order, **failure))
        if first is not None and first != current:
            return finish('CONFLICT', witness=dict(kind='order_difference', order=order))
        first = current
    return finish('SAFE', first)


def assess(initial, history, operations, mode='rules'):
    work = new_work()
    if mode not in {'rules', 'slice', 'full'}:
        raise ValueError('unknown detector mode')
    if not 2 <= len(operations) <= 3 or any(type(o.get('base')) is not int or o['base'] != len(history) for o in operations):
        return dict(status='UNKNOWN', witness='unsupported context/group', work=work)
    try:
        base = evaluate(initial, {}, work)
        for index, operation in enumerate(history):
            if operation.get('base') != index:
                raise OutsideModel('prefix context')
            base = execute(base, operation, {}, work)
        return decide_valid_base(base, operations, mode, work)
    except OutsideModel as exc:
        return dict(status='UNKNOWN', witness=str(exc), work=work)
    except ValueError as exc:
        return dict(status='INVALID', witness=str(exc), work=work)
