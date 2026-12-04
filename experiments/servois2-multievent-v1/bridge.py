"""SV2 independent symbolic compiler: no detector/reference imports."""
from fractions import Fraction
from itertools import combinations, product
import json


class OutsideDomain(ValueError):
    pass


def number(value):
    if type(value) not in (int, Fraction):
        raise OutsideDomain('exact integers/rationals required')
    return Fraction(value)


def literal(value):
    value = number(value)
    numerator = str(value.numerator) if value >= 0 else f'(- {-value.numerator})'
    return numerator if value.denominator == 1 else f'(/ {numerator} {value.denominator})'


def both(parts):
    return '(and ' + ' '.join(parts) + ')' if parts else 'true'


def either(parts):
    return '(or ' + ' '.join(parts) + ')' if parts else 'false'


def acyclic(graph):
    pending = set(graph)
    while pending:
        ready = {node for node in pending if not set(graph[node]) & pending}
        if not ready:
            return False
        pending -= ready
    return True


class Compiler:
    def __init__(self, query):
        self.query = query
        initial, events = query['initial'], query['proposals']
        self.objects = sorted(initial)
        if self.objects not in (['a', 'b'], ['a', 'b', 'c']):
            raise OutsideDomain('two or three canonical objects required')
        if query['history'] or len(events) not in (2, 3):
            raise OutsideDomain('two or three events and no history required')
        self.ids = ['p', 'q', 'r'][:len(events)]
        if [event['id'] for event in events] != self.ids or len({e['client'] for e in events}) != len(events):
            raise OutsideDomain('canonical distinct event/client identities required')
        for state in initial.values():
            if set(state) != {'x', 'expr'} or state['expr'] is not None:
                raise OutsideDomain('initial objects must be free')
            number(state['x'])
        self.definitions = {target: [] for target in self.objects}
        for event in events:
            if type(event['base']) is not int or event['base'] != 0 or event['parent'] is not None:
                raise OutsideDomain('events must be mutually unobserved')
            writes = event['writes']
            if not writes or not set(writes) <= set(self.objects):
                raise OutsideDomain('nonempty writes to known objects required')
            graph = {target: [] for target in self.objects}
            for target, patch in writes.items():
                if set(patch) == {'x'} or (set(patch) == {'expr', 'x'} and patch['expr'] is None):
                    number(patch['x'])
                elif set(patch) == {'expr'} and isinstance(patch['expr'], dict):
                    expr = patch['expr']
                    if (set(expr) != {'kind', 'terms', 'bias'} or expr['kind'] != 'affine'
                            or len(expr['terms']) != 1 or len(expr['terms'][0]) != 2
                            or expr['terms'][0][0] not in self.objects):
                        raise OutsideDomain('one-input affine expressions required')
                    definition = (expr['terms'][0][0], number(expr['terms'][0][1]), number(expr['bias']))
                    graph[target] = [definition[0]]
                    if definition not in self.definitions[target]:
                        self.definitions[target].append(definition)
                else:
                    raise OutsideDomain('unsupported field patch')
            if not acyclic(graph):
                raise OutsideDomain('each event must be acyclic in its generation view')
        self.parents = {key: set() for key in self.ids}
        for edge in query['edges']:
            if len(edge) != 2 or any(item not in self.ids for item in edge):
                raise OutsideDomain('unknown execution edge')
            self.parents[edge[1]].add(edge[0])
        if not acyclic(self.parents):
            raise OutsideDomain('execution edges must be a DAG')
        self.events = dict(zip(self.ids, events))
        self.rationals = {}
        self.variables = [(f'd_{x}', 'Int') for x in self.objects]
        self.variables += [(f'x_{x}', 'Real') for x in self.objects]
        self.variables += [(f'seen_{key}', 'Bool') for key in self.ids] + [('bad', 'Bool')]
        self.combinations = []
        for codes in product(*(range(len(self.definitions[x]) + 1) for x in self.objects)):
            definition = {x: self.definitions[x][code - 1] if code else None for x, code in zip(self.objects, codes)}
            if acyclic({x: [value[0]] if value else [] for x, value in definition.items()}):
                self.combinations.append((codes, definition))
        self.methods = []
        before = {name: name for name, _ in self.variables}
        after = {name: name + '_new' for name, _ in self.variables}
        for key in self.ids:
            formula = self.step(before, after, key)
            self.methods.append(dict(name=key, args=[], **{'return': [dict(name='ok', type='Bool')]},
                requires='true', ensures=both([f'(= {after[name]} {value})' for name, value in formula.items()]
                                             + ['(= ok (not bad_new))']), terms={}))
        self.methods.append(dict(name='probe', args=[], **{'return': [dict(name='ok', type='Bool')]},
            requires='true', ensures=both([f'(= {after[name]} {name})' for name, _ in self.variables]
                                         + ['(= ok (not bad))']), terms={}))

    def smt(self, value):
        value = number(value)
        if value.denominator == 1:
            return literal(value)
        if value not in self.rationals:
            self.rationals[value] = 'svrat' + str(len(self.rationals))
        return self.rationals[value]

    def code(self, target, patch):
        expr = patch['expr']
        if expr is None:
            return 0
        value = (expr['terms'][0][0], number(expr['terms'][0][1]), number(expr['bias']))
        return self.definitions[target].index(value) + 1

    def step(self, before, after, key):
        writes = self.events[key]['writes']
        result, raw, valid = {}, {}, []
        for target in self.objects:
            patch = writes.get(target, {})
            result['d_' + target] = str(self.code(target, patch)) if 'expr' in patch else before['d_' + target]
            raw[target] = self.smt(patch['x']) if 'x' in patch else before['x_' + target]
            if set(patch) == {'x'}:
                valid.append(f'(= {before["d_" + target]} 0)')
        values = {target: raw[target] for target in self.objects}
        guards = []
        for codes, definitions in reversed(self.combinations):
            guard = both([f'(= {after["d_" + x]} {code})' for x, code in zip(self.objects, codes)])
            guards.append(guard)
            def expand(target):
                definition = definitions[target]
                if definition is None:
                    return raw[target]
                source, weight, bias = definition
                return f'(+ (* {self.smt(weight)} {expand(source)}) {self.smt(bias)})'
            for target in self.objects:
                values[target] = f'(ite {guard} {expand(target)} {values[target]})'
        result.update({'x_' + target: value for target, value in values.items()})
        for owner in self.ids:
            result['seen_' + owner] = 'true' if owner == key else before['seen_' + owner]
        valid.append(either(guards))
        for owner in self.ids:
            effects = []
            for target, patch in self.events[owner]['writes'].items():
                d, x = after['d_' + target], after['x_' + target]
                if 'expr' in patch:
                    effects.append(f'(= {d} {self.code(target, patch)})')
                    if 'x' in patch:
                        effects.append(f'(= {x} {self.smt(patch["x"])})')
                else:
                    eq = f'(= {x} {self.smt(patch["x"])})'
                    entering = both([f'(= {before["d_" + target]} 0)', before['seen_' + owner]])
                    effects.append(f'(ite (= {d} 0) {eq} (=> {entering} {eq}))')
            valid.append(f'(=> {after["seen_" + owner]} {both(effects)})')
        result['bad'] = f'(or {before["bad"]} (not {both(valid)}))'
        return result

    def prefixes(self):
        def visit(prefix):
            enabled = [key for key in self.ids if key not in prefix and self.parents[key] <= set(prefix)]
            yield prefix, enabled
            for key in enabled:
                yield from visit(prefix + (key,))
        return list(visit(()))

    def spec(self, prefix):
        values = {f'd_{x}': '0' for x in self.objects}
        values.update({f'x_{x}': self.smt(self.query['initial'][x]['x']) for x in self.objects})
        values.update({f'seen_{key}': 'false' for key in self.ids})
        values['bad'] = 'false'
        statements = []
        previous = None
        for index in range(len(prefix) + 1):
            current = {name: f'ctx_{index}_{name}' for name, _ in self.variables}
            if index:
                values = self.step(previous, current, prefix[index - 1])
            for name, kind in self.variables:
                value = f'(+ 0.0 {values[name]})' if kind == 'Real' else values[name]
                statements.append(f'(define-fun {current[name]} () {kind} {value})')
            previous = current
        preamble = [f'(define-fun {name} () Real {literal(value)})' for value, name in self.rationals.items()]
        return dict(name='hc2_finite_multievent_bridge', preamble='\n'.join(preamble + statements),
            state=[dict(name=name, type=kind) for name, kind in self.variables],
            states_equal=dict(definition=both([f'(= {name}_1 {name}_2)' for name, _ in self.variables])),
            precondition=both([f'(= {name} {previous[name]})' for name, _ in self.variables]),
            methods=self.methods, predicates=[])

    def checks(self, enabled):
        return [(key, 'probe', 'legality') for key in enabled] + [(a, b, 'swap') for a, b in combinations(enabled, 2)]


def serialize(spec):
    return json.dumps(spec, indent=2) + '\n'
