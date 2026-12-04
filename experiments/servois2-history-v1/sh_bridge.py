"""Finite history compiler. No HC2, candidate search, or reference imports."""
from copy import deepcopy
from itertools import product
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'experiments/servois2-multievent-v1'))
from bridge import Compiler as SV2Compiler, OutsideDomain, number, literal, both, either, acyclic, serialize


def definition(expr, objects):
    if expr is None: return None
    if not isinstance(expr, dict) or set(expr) != {'kind', 'terms', 'bias'} or expr['kind'] != 'affine':
        raise OutsideDomain('affine definitions only')
    terms = expr['terms']
    if not isinstance(terms, list) or not 1 <= len(terms) <= 2 or any(len(t) != 2 for t in terms):
        raise OutsideDomain('one or two affine inputs required')
    if any(t[0] not in objects for t in terms) or len({t[0] for t in terms}) != len(terms):
        raise OutsideDomain('missing or repeated source')
    # Definition identity includes term order; algebraic equivalence is not definition equality.
    return (tuple((source, number(weight)) for source, weight in terms), number(expr['bias']))


class Compiler(SV2Compiler):
    def __init__(self, query, policy='observed'):
        self.query = query
        assert policy in {'observed', 'no_retirement', 'order_as_observation'}
        self.policy = 'observed'  # Domain admission always uses the actual contract.
        initial = query['initial']; history = query['history']; proposals = query['proposals']
        events = history + proposals
        if not 1 <= len(events) <= 5: raise OutsideDomain('one to five total events required')
        if len(proposals) > 3: raise OutsideDomain('at most three proposals')
        self.objects = sorted(initial)
        if not 1 <= len(self.objects) <= 8 or any(not re.fullmatch('[a-z][a-z0-9_]*', k) for k in self.objects):
            raise OutsideDomain('one to eight simple object identifiers required')
        self.definitions = {x: [] for x in self.objects}; possible = {x: set() for x in self.objects}
        self.initial_codes = {}
        for target, row in initial.items():
            if set(row) != {'x', 'expr'}: raise OutsideDomain('state schema')
            number(row['x']); self.initial_codes[target] = self.register(target, row['expr'])
            possible[target].add(self.initial_codes[target])
        self.events = {}
        for index, e in enumerate(events):
            if set(e) != {'id', 'client', 'base', 'parent', 'writes'}: raise OutsideDomain('event schema')
            if not isinstance(e['id'], str) or not e['id'] or e['id'] in self.events: raise OutsideDomain('event identity')
            if not isinstance(e['client'], str) or not e['client']: raise OutsideDomain('client identity')
            if type(e['base']) is not int or not 0 <= e['base'] <= len(history): raise OutsideDomain('base outside available history')
            if e['parent'] is not None and not isinstance(e['parent'], str): raise OutsideDomain('parent schema')
            if index < len(history) and (e['base'] > index or e['parent'] is not None and e['parent'] not in self.events):
                raise OutsideDomain('history generation context unavailable')
            writes = e['writes']
            if not isinstance(writes, dict) or not writes or not set(writes) <= set(initial): raise OutsideDomain('write targets')
            for target, patch in writes.items():
                if set(patch) == {'x'}: number(patch['x'])
                elif set(patch) == {'expr'} and patch['expr'] is not None:
                    possible[target].add(self.register(target, patch['expr']))
                elif set(patch) == {'x', 'expr'} and patch['expr'] is None:
                    number(patch['x']); possible[target].add(0)
                else: raise OutsideDomain('unsupported field patch')
            self.events[e['id']] = e
        self.ids = list(self.events)
        self.symbols = {key: f'e{i}' for i, key in enumerate(self.ids)}
        self.history_ids = [e['id'] for e in history]
        self.views = {}
        for key, e in self.events.items():
            prefix = self.history_ids[:e['base']]; chain = []; seen = {key}; parent = e['parent']
            while parent is not None:
                if parent in seen or parent not in self.events: raise OutsideDomain('missing/cyclic parent')
                previous = self.events[parent]
                if previous['client'] != e['client'] or previous['base'] > e['base']: raise OutsideDomain('incompatible parent')
                seen.add(parent)
                if parent in prefix: break
                chain.append(parent); parent = previous['parent']
            self.views[key] = prefix + list(reversed(chain))
        self.parents = {key: set(view) for key, view in self.views.items()}
        for edge in query['edges']:
            if len(edge) != 2 or any(k not in self.events for k in edge): raise OutsideDomain('execution edge schema')
            if edge[1] in self.history_ids and edge[0] not in self.history_ids: raise OutsideDomain('proposal cannot precede history')
            self.parents[edge[1]].add(edge[0])
        if not acyclic(self.parents): raise OutsideDomain('execution cycle')
        self.relation = {key: self.ancestors(key) for key in self.ids}
        if any(a not in self.relation[b] for a, b in zip(self.history_ids, self.history_ids[1:])):
            raise OutsideDomain('committed history must be ordered')
        if any(not set(self.history_ids) <= self.relation[e['id']] for e in proposals):
            raise OutsideDomain('proposals must execute after committed history')
        self.initial_state = self.settle(initial)
        for key in self.ids:
            state = self.initial_state
            for prior in self.views[key]: state = self.raw_step(state, prior)
            self.raw_step(state, key)  # Domain check in the original generation context.
        state = self.initial_state; done = []
        for key in self.history_ids:
            state, valid = self.concrete_step(state, done, key)
            if not valid: raise OutsideDomain('invalid committed history')
            done.append(key)
        self.policy = policy
        self.rationals = {}
        self.variables = [(f'd_{x}', 'Int') for x in self.objects] + [(f'x_{x}', 'Real') for x in self.objects]
        self.variables += [(self.seen(k), 'Bool') for k in self.ids] + [('bad', 'Bool')]
        self.combinations = []
        for codes in product(*(sorted(possible[x]) for x in self.objects)):
            definitions = {x: self.definitions[x][code - 1] if code else None for x, code in zip(self.objects, codes)}
            if acyclic({x: [s for s, _ in d[0]] if d else [] for x, d in definitions.items()}):
                self.combinations.append((codes, definitions))
        before = {name: name for name, _ in self.variables}; after = {name: name + '_new' for name, _ in self.variables}
        self.methods = []
        for key in self.ids:
            formula = self.step(before, after, key)
            self.methods.append(dict(name=self.symbols[key], args=[], **{'return': [dict(name='ok', type='Bool')]},
                requires='true', ensures=both([f'(= {after[k]} {v})' for k, v in formula.items()] + ['(= ok (not bad_new))']), terms={}))
        self.methods.append(dict(name='probe', args=[], **{'return': [dict(name='ok', type='Bool')]}, requires='true',
            ensures=both([f'(= {after[k]} {k})' for k, _ in self.variables] + ['(= ok (not bad))']), terms={}))

    def seen(self, key): return 'seen_' + self.symbols[key]

    def register(self, target, expr):
        d = definition(expr, self.objects)
        if d is None: return 0
        if d not in self.definitions[target]: self.definitions[target].append(d)
        return self.definitions[target].index(d) + 1

    def code(self, target, patch):
        d = definition(patch['expr'], self.objects)
        return 0 if d is None else self.definitions[target].index(d) + 1

    def ancestors(self, key):
        return set(self.parents[key]).union(*(self.ancestors(p) for p in self.parents[key]))

    def settle(self, state):
        result = deepcopy(state); visited = set(); active = set()
        def evaluate(key):
            if key in active: raise OutsideDomain('structural cycle in generation')
            if key in visited: return result[key]['x']
            active.add(key); d = definition(result[key]['expr'], self.objects)
            value = number(result[key]['x']) if d is None else d[1] + sum(w * evaluate(s) for s, w in d[0])
            result[key]['x'] = value; active.remove(key); visited.add(key)
            return value
        for key in self.objects: evaluate(key)
        return result

    def raw_step(self, state, key):
        after = deepcopy(state)
        for target, patch in self.events[key]['writes'].items():
            if 'x' in patch and patch.get('expr', state[target]['expr']) is not None:
                raise OutsideDomain('assignment to bound target in generation')
            after[target].update(patch)
        return self.settle(after)

    def replacers(self, owner, target, field):
        if self.policy == 'no_retirement': return []
        observation = self.relation if self.policy == 'order_as_observation' else self.views
        return [key for key, e in self.events.items() if owner in observation[key] and
            (field in e['writes'].get(target, {}) or field == 'x' and e['writes'].get(target, {}).get('expr') is not None)]

    def concrete_step(self, before, done, key):
        after = self.raw_step(before, key); advanced = done + [key]; valid = True
        for owner in advanced:
            for target, patch in self.events[owner]['writes'].items():
                for field, value in patch.items():
                    if any(r in advanced for r in self.replacers(owner, target, field)): continue
                    if field == 'x' and set(patch) == {'x'} and after[target]['expr'] is not None:
                        if before[target]['expr'] is None and owner in done: valid &= after[target]['x'] == number(value)
                    else:
                        valid &= (definition(after[target][field], self.objects) == definition(value, self.objects)
                                  if field == 'expr' else after[target][field] == number(value))
        return after, valid

    def step(self, before, after, key):
        writes = self.events[key]['writes']; result = {}; raw = {}; valid = []
        for target in self.objects:
            patch = writes.get(target, {})
            result['d_' + target] = str(self.code(target, patch)) if 'expr' in patch else before['d_' + target]
            raw[target] = self.smt(patch['x']) if 'x' in patch else before['x_' + target]
            if set(patch) == {'x'}: valid.append(f'(= {before["d_" + target]} 0)')
        values = dict(raw); guards = []
        for codes, definitions in reversed(self.combinations):
            guard = both([f'(= {after["d_" + x]} {code})' for x, code in zip(self.objects, codes)])
            guards.append(guard)
            def expand(target):
                d = definitions[target]
                if d is None: return raw[target]
                return '(+ ' + self.smt(d[1]) + ' ' + ' '.join(f'(* {self.smt(w)} {expand(s)})' for s, w in d[0]) + ')'
            for target in self.objects: values[target] = f'(ite {guard} {expand(target)} {values[target]})'
        result.update({'x_' + target: value for target, value in values.items()})
        result.update({self.seen(owner): 'true' if owner == key else before[self.seen(owner)] for owner in self.ids})
        valid.append(either(guards))
        for owner in self.ids:
            for target, patch in self.events[owner]['writes'].items():
                for field, value in patch.items():
                    active = both([after[self.seen(owner)], '(not ' + either([after[self.seen(r)] for r in self.replacers(owner, target, field)]) + ')'])
                    if field == 'expr': condition = f'(= {after["d_" + target]} {self.code(target, patch)})'
                    else:
                        eq = f'(= {after["x_" + target]} {self.smt(value)})'
                        if set(patch) == {'x'}:
                            entering = both([f'(= {before["d_" + target]} 0)', before[self.seen(owner)]])
                            condition = f'(ite (= {after["d_" + target]} 0) {eq} (=> {entering} {eq}))'
                        else: condition = eq
                    valid.append(f'(=> {active} {condition})')
        result['bad'] = f'(or {before["bad"]} (not {both(valid)}))'
        return result

    def spec(self, prefix):
        values = {f'd_{x}': str(self.initial_codes[x]) for x in self.objects}
        values.update({f'x_{x}': self.smt(self.initial_state[x]['x']) for x in self.objects})
        values.update({self.seen(key): 'false' for key in self.ids}); values['bad'] = 'false'
        statements = []; previous = None
        for index in range(len(prefix) + 1):
            current = {name: f'ctx_{index}_{name}' for name, _ in self.variables}
            if index: values = self.step(previous, current, prefix[index - 1])
            for name, kind in self.variables:
                value = f'(+ 0.0 {values[name]})' if kind == 'Real' else values[name]
                statements.append(f'(define-fun {current[name]} () {kind} {value})')
            previous = current
        preamble = [f'(define-fun {name} () Real {literal(value)})' for value, name in self.rationals.items()]
        return dict(name='hc2_finite_history_bridge', preamble='\n'.join(preamble + statements),
            state=[dict(name=n, type=t) for n, t in self.variables],
            states_equal=dict(definition=both([f'(= {n}_1 {n}_2)' for n, _ in self.variables])),
            precondition=both([f'(= {n} {previous[n]})' for n, _ in self.variables]), methods=self.methods, predicates=[])
