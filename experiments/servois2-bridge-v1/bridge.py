"""Independent symbolic two-operation encoding. No HC2 or oracle imports."""
from fractions import Fraction
import json


class OutsideDomain(ValueError):
    pass


def number(x):
    if type(x) not in (int, Fraction):
        raise OutsideDomain('only exact integer/rational values')
    return Fraction(x)


def literal(x):
    x = number(x)
    n = str(x.numerator) if x >= 0 else f'(- {-x.numerator})'
    return n if x.denominator == 1 else f'(/ {n} {x.denominator})'


def both(parts):
    return '(and ' + ' '.join(parts) + ')' if parts else 'true'


def compile_spec(q, strict=True, validity_returns=False):
    if strict and validity_returns:
        raise ValueError('select one instrumentation strategy')
    if q['history'] or q['edges'] or len(q['proposals']) != 2:
        raise OutsideDomain('requires two operations, no history, no extra order')
    initial = q['initial']
    if set(initial) != {'a', 'b'} or any(v['expr'] is not None for v in initial.values()):
        raise OutsideDomain('requires exactly two initially free objects a,b')
    a0, b0 = number(initial['a']['x']), number(initial['b']['x'])
    ops = q['proposals']
    if [e['id'] for e in ops] != ['p', 'q'] or len({e['client'] for e in ops}) != 2:
        raise OutsideDomain('requires canonical distinct p,q identities and clients')
    definitions = []
    for event in ops:
        if event['base'] != 0 or event['parent'] is not None:
            raise OutsideDomain('operations must be unobserved at generation')
        if not event['writes'] or not set(event['writes']) <= {'a', 'b'}:
            raise OutsideDomain('unknown or empty write set')
        for target, patch in event['writes'].items():
            if set(patch) == {'x'}:
                number(patch['x'])
            elif target == 'a' and set(patch) == {'expr', 'x'} and patch['expr'] is None:
                number(patch['x'])
            elif target == 'a' and set(patch) == {'expr'} and isinstance(patch['expr'], dict):
                expr = patch['expr']
                if set(expr) != {'kind', 'terms', 'bias'} or expr['kind'] != 'affine' or len(expr['terms']) != 1 or expr['terms'][0][0] != 'b':
                    raise OutsideDomain('only a single structural b reference is supported')
                definition = (number(expr['terms'][0][1]), number(expr['bias']))
                if definition not in definitions:
                    definitions.append(definition)
            else:
                raise OutsideDomain('unsupported field patch')
    def code(patch):
        expr = patch['expr']
        return 0 if expr is None else definitions.index((number(expr['terms'][0][1]), number(expr['bias']))) + 1

    rationals = {}
    def smt(x):
        x = number(x)
        if x.denominator == 1:
            return literal(x)
        if x not in rationals:
            rationals[x] = 'svrat' + str(len(rationals))
        return rationals[x]

    variables = [('a', 'Real'), ('b', 'Real'), ('definition', 'Int'),
                 ('seen_p', 'Bool'), ('seen_q', 'Bool'), ('bad', 'Bool')]
    methods = []
    for event in ops:
        writes = event['writes']; patch = writes.get('a', {})
        d = str(code(patch)) if 'expr' in patch else 'definition'
        b = smt(writes['b']['x']) if 'b' in writes else 'b'
        a = smt(patch['x']) if 'x' in patch else 'a'
        for index, (weight, bias) in reversed(list(enumerate(definitions, 1))):
            a = f'(ite (= definition_new {index}) (+ (* {smt(weight)} b_new) {smt(bias)}) {a})'
        equations = [f'(= a_new {a})', f'(= b_new {b})', f'(= definition_new {d})']
        for name in ('p', 'q'):
            value = 'true' if name == event['id'] else 'seen_' + name
            equations.append(f'(= seen_{name}_new {value})')
        valid = []
        if set(patch) == {'x'}:
            valid.append('(= definition 0)')
        for owner in ops:
            conditions = []
            for target, fields in owner['writes'].items():
                if target == 'b':
                    conditions.append(f'(= b_new {smt(fields["x"])})')
                elif 'expr' in fields:
                    conditions.append(f'(= definition_new {code(fields)})')
                    if 'x' in fields:
                        conditions.append(f'(= a_new {smt(fields["x"])})')
                else:
                    eq = f'(= a_new {smt(fields["x"])})'
                    conditions.append(f'(ite (= definition_new 0) {eq} (=> (and (= definition 0) seen_{owner["id"]}) {eq}))')
            valid.append(f'(=> seen_{owner["id"]}_new {both(conditions)})')
        equations.append(f'(= bad_new (or bad (not {both(valid)})))')
        returns = [dict(name='ok', type='Bool')] if validity_returns else []
        if validity_returns:
            equations.append('(= ok (not bad_new))')
        methods.append(dict(name=event['id'], args=[], **{'return': returns}, requires='true',
                            ensures=both(equations), terms={}))
    equality = [f'(= {name}_1 {name}_2)' for name, _ in variables]
    if strict:
        equality += ['(not bad_1)', '(not bad_2)']
    initial_formula = both([f'(= a {smt(a0)})', f'(= b {smt(b0)})', '(= definition 0)',
                            '(not seen_p)', '(not seen_q)', '(not bad)'])
    preamble = '\n'.join(f'(define-fun {name} () Real {literal(value)})' for value, name in rationals.items())
    return dict(name='hc2_two_operation_bridge', preamble=preamble,
                state=[dict(name=n, type=t) for n, t in variables],
                states_equal=dict(definition=both(equality)), precondition=initial_formula,
                methods=methods, predicates=[])


def serialize_spec(q, strict=True, validity_returns=False):
    # JSON is a YAML subset; all SMT formulae stay quoted strings, never YAML floats.
    return json.dumps(compile_spec(q, strict, validity_returns), indent=2) + '\n'
