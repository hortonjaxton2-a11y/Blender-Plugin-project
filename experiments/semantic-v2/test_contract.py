from copy import deepcopy
from fractions import Fraction
from itertools import permutations
import unittest

from corpus import affine, manual, node, op, select
import detector
from evidence_cache import EvidenceCache
import reference


class ContractTests(unittest.TestCase):
    def check_all(self, state, operations, expected):
        oracle = reference.assess(state, [], operations)
        self.assertEqual(oracle['status'], expected, oracle)
        for mode in ['full', 'slice', 'rules']:
            actual = detector.assess(state, [], operations, mode)
            self.assertEqual(actual['status'], expected, (mode, actual))
            if expected == 'SAFE':
                self.assertEqual(actual['state'], oracle['state'])
        return oracle

    def test_hand_calculated_contract(self):
        for c in manual():
            with self.subTest(c['name']):
                self.assertEqual(reference.assess(c['initial'], c['history'], c['operations'])['status'], c['expected'])

    def test_negative_chain_cancellation_with_descendants(self):
        state = {'a': node(1), 'b': node(2), 'c': node(expr=affine(('a', -2), ('b', 1))),
                 't': node(expr=affine(('c', -3), bias=2)), 'd': node(expr=affine(('t', -1))), 'z': node(7)}
        operations = [op('t', expr=None), {'base': 0, 'writes': {'a': {'x': 2}, 'b': {'x': 4}}}]
        self.check_all(state, operations, 'SAFE')
        self.assertEqual(detector.assess(state, [], operations)['method'], 'R2_invariant_unbind')

    def test_rational_not_float_tolerance(self):
        state = {'a': node(Fraction(1, 3)), 't': node(expr=affine(('a', Fraction(-2, 3))))}
        self.check_all(state, [op('t', expr=None), op('a', x=Fraction(1, 3) + Fraction(1, 10**12))], 'CONFLICT')

    def test_three_operation_control_combination(self):
        state = {'a': node(2), 'b': node(2), 'c': node(-1), 't': node(expr=select())}
        self.check_all(state, [op('a', x=3), op('b', x=3), op('c', x=1)], 'SAFE')
        self.check_all(state, [op('a', x=3), op('b', x=4), op('c', x=1)], 'CONFLICT')

    def test_proposed_edges_in_union_and_group_not_pairs(self):
        state = {k: node() for k in 'abc'}
        operations = [op(k, expr=affine((s, 0))) for k, s in zip('abc', 'bca')]
        for order in permutations(operations):
            self.check_all(state, list(order), 'CONFLICT')

    def test_cache_boundary_cut_and_fresh_outer_state(self):
        original = {'a': node(2), 'b': node(3), 'c': node(-1), 't': node(expr=select()), 'z': node(0)}
        operations = [op('t', expr=None), op('b', x=8)]
        scenarios = [
            ('outside_value', {'z': node(77)}, True, 'certificate_valid'),
            ('boundary_value', {'a': node(4)}, False, 'region_changed'),
            ('control', {'c': node(1)}, False, 'region_changed'),
            ('unchanged_branch_control', {'c': node(-2)}, False, 'boundary_changed'),
            ('new_outgoing_edge', {'z': node(expr=affine(('b', 1)))}, False, 'outgoing_cut_changed'),
            ('invalid_outer_cycle', {'z': node(expr=affine(('z', 0)))}, False, 'invalid'),
        ]
        for name, patch, expected_hit, reason in scenarios:
            with self.subTest(name):
                cache = EvidenceCache()
                self.assertFalse(cache.assess(original, operations, 0)['cache_hit'])
                new = deepcopy(original)
                new.update(patch)
                at_revision = [dict(o, base=17) for o in operations]
                cached = cache.assess(new, at_revision, 17)
                fresh = self.check_all(new, operations, reference.assess(new, [], operations)['status'])
                self.assertEqual(cached['cache_hit'], expected_hit)
                self.assertEqual(cached['cache_reason'], reason)
                self.assertEqual(cached['status'], fresh['status'])
                if cached['status'] == 'SAFE':
                    self.assertEqual(cached['state'], fresh['state'])
                    self.assertEqual(cached['state']['z'], fresh['state']['z'])

    def test_unknown_and_invalid_never_cached_safe(self):
        cache = EvidenceCache()
        state = {'a': node(1), 'b': node(2)}
        self.assertEqual(cache.assess(state, [op('a', x=4), op('b', x=5)], 8)['status'], 'UNKNOWN')
        self.assertEqual(cache.assess(state, [op('a', x=4.0), op('b', x=5)], 0)['status'], 'UNKNOWN')


if __name__ == '__main__':
    unittest.main()
