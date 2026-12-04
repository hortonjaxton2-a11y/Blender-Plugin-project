"""Third, independent SR2 semantics: full-state SMT transition constraints."""
from copy import deepcopy
from fractions import Fraction
from itertools import permutations
from time import perf_counter_ns

from runtime import z3


class Unsupported(ValueError):
    pass


def rational(value):
    if type(value) not in (int, Fraction):
        raise Unsupported('exact numbers only')
    f = Fraction(value)
    return z3.RealVal(f'{f.numerator}/{f.denominator}')


class Encoding:
    def __init__(self):
        self.constraints = []
        self.steps = 0

    def state(self, rows):
        """Validate a concrete definition graph, then constrain all output values."""
        refs = {}
        for key, row in rows.items():
            if not isinstance(key, str) or not key or set(row) != {'x', 'expr'}:
                raise Unsupported('state fields')
            expr = row['expr']
            if expr is None:
                refs[key] = []
            elif expr.get('kind') == 'affine' and set(expr) == {'kind', 'terms', 'bias'}:
                terms = expr['terms']
                if len(terms) not in (1, 2) or any(len(t) != 2 for t in terms):
                    raise Unsupported('affine arity')
                refs[key] = [s for s, w in terms]
                if len(set(refs[key])) != len(refs[key]):
                    raise ValueError('repeated affine input')
                for _, weight in terms:
                    rational(weight)
                rational(expr['bias'])
            elif expr.get('kind') == 'select' and set(expr) == {'kind', 'control', 'threshold', 'low', 'high'}:
                refs[key] = [expr['control'], expr['low'], expr['high']]
                rational(expr['threshold'])
            else:
                raise Unsupported('expression fields')
            if any(source not in rows for source in refs[key]):
                raise ValueError('missing referenced object')
        visiting, visited = set(), set()
        def visit(key):
            if key in visiting:
                raise ValueError('cyclic definition')
            if key in visited:
                return
            visiting.add(key)
            for source in refs[key]:
                visit(source)
            visiting.remove(key)
            visited.add(key)
        for key in rows:
            visit(key)
        values = {key: z3.Real(f's{self.steps}_v{i}') for i, key in enumerate(sorted(rows))}
        self.steps += 1
        result = {}
        for key, row in rows.items():
            expr = row['expr']
            expected = row['x']
            if expr is not None and expr['kind'] == 'affine':
                expected = rational(expr['bias']) + z3.Sum([rational(w) * values[s] for s, w in expr['terms']])
            elif expr is not None:
                expected = z3.If(values[expr['control']] < rational(expr['threshold']), values[expr['low']], values[expr['high']])
            self.constraints.append(values[key] == expected)
            result[key] = {'x': values[key], 'expr': deepcopy(expr)}
        return result

    def initial(self, raw):
        if any(set(row) != {'x', 'expr'} for row in raw.values()):
            raise Unsupported('initial fields')
        return self.state({k: {'x': rational(row['x']), 'expr': deepcopy(row['expr'])} for k, row in raw.items()})

    def execute(self, before, operation):
        if set(operation) != {'base', 'writes'}:
            raise Unsupported('operation fields')
        if not operation['writes']:
            raise ValueError('empty operation')
        rows = {k: {'x': row['x'], 'expr': deepcopy(row['expr'])} for k, row in before.items()}
        for key, patch in operation['writes'].items():
            if key not in rows or not patch:
                raise ValueError('missing target or empty patch')
            if set(patch) - {'x', 'expr'}:
                raise Unsupported('write fields')
            if 'x' in patch:
                if before[key]['expr'] is not None and patch.get('expr', True) is not None:
                    raise ValueError('bound assignment')
                rows[key]['x'] = rational(patch['x'])
            if 'expr' in patch:
                rows[key]['expr'] = deepcopy(patch['expr'])
        return self.state(rows)


def materialize(model, state):
    return {key: {'x': model.eval(row['x'], model_completion=True).as_fraction(), 'expr': deepcopy(row['expr'])}
            for key, row in state.items()}


def assess(initial, history, operations, capture=False):
    if not 2 <= len(operations) <= 3 or any(type(o.get('base')) is not int or o['base'] != len(history) for o in operations):
        return dict(status='UNKNOWN', solver_status='not_called', witness='unsupported context/group')
    encoding = Encoding()
    try:
        base = encoding.initial(initial)
        for i, operation in enumerate(history):
            if operation.get('base') != i:
                raise Unsupported('prefix context')
            base = encoding.execute(base, operation)
        standalone = [encoding.execute(base, o) for o in operations]
    except Unsupported as exc:
        return dict(status='UNKNOWN', solver_status='not_called', witness=str(exc))
    except ValueError as exc:
        return dict(status='INVALID', solver_status='not_called', witness=str(exc))
    finals, bad, labels = [], [], []
    for order in permutations(range(len(operations))):
        current = base
        try:
            for i in order:
                current = encoding.execute(current, operations[i])
        except Unsupported as exc:
            return dict(status='UNKNOWN', solver_status='not_called', witness=str(exc))
        except ValueError as exc:
            return dict(status='CONFLICT', solver_status='not_called', witness=dict(kind='illegal_order', order=order, detail=str(exc)))
        clauses = []
        for operation, alone in zip(operations, standalone):
            for key, fields in operation['writes'].items():
                for field in fields:
                    clauses.append(current[key][field] != alone[key][field] if field == 'x' else z3.BoolVal(current[key][field] != alone[key][field]))
                if 'expr' in fields:
                    clauses.append(current[key]['x'] != alone[key]['x'])
            for key in base:
                clauses.append(z3.And(alone[key]['x'] != base[key]['x'], current[key]['x'] != alone[key]['x']))
        if finals:
            for key in current:
                clauses.extend([current[key]['x'] != finals[0][key]['x'], z3.BoolVal(current[key]['expr'] != finals[0][key]['expr'])])
        bad.append(z3.Or(clauses))
        labels.append(order)
        finals.append(current)
    solver = z3.Solver()
    solver.set(timeout=5000, random_seed=0)
    solver.add(encoding.constraints)
    solver.push()
    solver.add(z3.Or(bad))
    formula = solver.to_smt2() if capture else None
    start = perf_counter_ns()
    answer = solver.check()
    result = dict(solver_status=str(answer), constraints=len(encoding.constraints), states=encoding.steps)
    if capture:
        result['smt2'] = formula
    if answer == z3.sat:
        model = solver.model()
        first_bad = next(i for i, clause in enumerate(bad) if z3.is_true(model.eval(clause, model_completion=True)))
        result.update(status='CONFLICT', witness=dict(kind='smt_order_or_effect', order=labels[first_bad],
                      base=materialize(model, base), final=materialize(model, finals[first_bad])))
    elif answer == z3.unknown:
        result.update(status='UNKNOWN', reason_unknown=solver.reason_unknown())
    else:
        solver.pop()
        feasibility = solver.check()
        result['state_constraints_status'] = str(feasibility)
        if feasibility == z3.sat:
            result.update(status='SAFE', state=materialize(solver.model(), finals[0]))
        else:
            result.update(status='UNKNOWN', reason_unknown='unverified or infeasible state encoding')
    result['solver_ns'] = perf_counter_ns() - start
    return result
