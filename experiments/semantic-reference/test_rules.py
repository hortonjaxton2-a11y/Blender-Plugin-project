from fractions import Fraction
import unittest

from cases import bind, case, change, obj
from reference import assess, settle
from rules import zero_unbind_rule


class RuleChecks(unittest.TestCase):
    def test_zero_removal_and_source_update_both_orders(self):
        initial = {'a': obj('A'), 'b': obj('B', binding=bind('a', 0, 3))}
        ops = [dict(change('a', x=7), base=0), dict(change('b', binding=None), base=0)]
        for order in (ops, ops[::-1]):
            self.assertIsNotNone(zero_unbind_rule(settle(initial), 0, order))
            self.assertEqual(assess(initial, [], order)['status'], 'SAFE')

    def test_downstream_and_other_branch(self):
        initial = {'a': obj('A'), 'b': obj('B', binding=bind('a', 0, 3)),
                   'c': obj('C', binding=bind('b', -2, 1)),
                   'd': obj('D', binding=bind('a', 3, 1))}
        item = case('branch', initial, [change('a', x=7), change('b', binding=None)])
        self.assertIsNotNone(zero_unbind_rule(settle(initial), 0, item['operations']))
        result = assess(initial, [], item['operations'])
        self.assertEqual(result['status'], 'SAFE')
        self.assertEqual([result['state'][key]['x'] for key in 'abcd'], [7, 3, -5, 22])

    def test_guard_rejects_nonzero_and_other_operations(self):
        for weight in (-1, 1, Fraction(1, 2)):
            initial = settle({'a': obj('A'), 'b': obj('B', binding=bind('a', weight))})
            ops = [dict(change('a', x=7), base=0), dict(change('b', binding=None), base=0)]
            self.assertIsNone(zero_unbind_rule(initial, 0, ops))
        initial = settle({'a': obj('A'), 'b': obj('B', binding=bind('a', 0))})
        for second in (change('b', binding=bind('a', 1)), change('b', binding=None, y=1), {'deletes': ['b']}):
            self.assertIsNone(zero_unbind_rule(initial, 0, [dict(change('a', x=7), base=0), dict(second, base=0)]))

    def test_context_group_size_and_unsupported_assignment(self):
        initial = settle({'a': obj('A'), 'b': obj('B', binding=bind('a', 0))})
        good = [dict(change('a', x=7), base=0), dict(change('b', binding=None), base=0)]
        self.assertIsNone(zero_unbind_rule(initial, 1, good))
        self.assertIsNone(zero_unbind_rule(initial, 0, [*good, good[0]]))
        for value in (True, 0.5, 1_000_001):
            self.assertIsNone(zero_unbind_rule(initial, 0, [dict(change('a', x=value), base=0), good[1]]))


if __name__ == '__main__':
    unittest.main(verbosity=2)
