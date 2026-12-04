"""Independent, hand-derived checks of SR1 rather than candidate agreement."""
import ast
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
import unittest

from cases import bind, change, manual_cases, obj
from reference import apply, assess, replay, settle


class ReferenceChecks(unittest.TestCase):
    def test_hand_calculated_labels(self):
        for item in manual_cases():
            with self.subTest(item=item['name']):
                result = assess(item['initial'], item['history'], item['operations'])
                self.assertEqual(result['status'], item['expected'], result)

    def test_exact_rational_chain(self):
        state = {'a': obj('A', Fraction(1, 3)),
                 'b': obj('B', binding=bind('a', Fraction(3, 2), Fraction(1, 5))),
                 'c': obj('C', binding=bind('b', -2, 1))}
        result = settle(state)
        self.assertEqual(result['b']['x'], Fraction(7, 10))
        self.assertEqual(result['c']['x'], Fraction(-2, 5))

    def test_inputs_and_all_historical_snapshots_preserved(self):
        initial = {'a': obj('A'), 'b': obj('B', binding=bind('a'))}
        before = deepcopy(initial)
        history = [dict(change('a', x=i + 1), base=i) for i in range(140)]
        snapshots = replay(initial, history)
        self.assertEqual(initial, before)
        self.assertEqual(len(snapshots), 141)
        self.assertEqual([s['b']['x'] for s in snapshots], list(range(141)))
        later = apply(snapshots[-1], change('b', binding=None))
        self.assertIsNotNone(snapshots[-1]['b']['binding'])
        self.assertIsNone(later['b']['binding'])

    def test_invalid_composition_is_atomic(self):
        state = settle({'a': obj('A'), 'b': obj('B', binding=bind('a'))})
        before = deepcopy(state)
        with self.assertRaisesRegex(ValueError, 'dangling'):
            apply(state, {'deletes': ['a']})
        self.assertEqual(state, before)

    def test_final_equality_alone_does_not_preserve_effect(self):
        item = next(c for c in manual_cases() if c['name'] == 'control_activation')
        base = settle(item['initial'])
        p, q = item['operations']
        self.assertEqual(apply(apply(base, p), q), apply(apply(base, q), p))
        result = assess(item['initial'], [], [p, q])
        self.assertEqual(result['status'], 'CONFLICT')
        self.assertEqual(result['witness']['kind'], 'effect_lost')
        self.assertEqual((result['witness']['expected'], result['witness']['actual']), (0, 3))

    def test_float_input_is_not_silently_exact(self):
        state = {'a': obj('A', 0.1), 'b': obj('B')}
        ops = [dict(change('a', y=1), base=0), dict(change('b', y=1), base=0)]
        self.assertEqual(assess(state, [], ops)['status'], 'UNKNOWN')

    def test_reference_has_no_candidate_dependency(self):
        source = Path(__file__).with_name('reference.py').read_text(encoding='utf8')
        tree = ast.parse(source)
        modules = [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        self.assertEqual(set(modules), {'copy', 'fractions', 'itertools'})
        self.assertFalse(any(isinstance(node, ast.Import) for node in ast.walk(tree)))
        self.assertFalse(any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                             and node.func.id in {'eval', 'exec', '__import__', 'open'} for node in ast.walk(tree)))


if __name__ == '__main__':
    unittest.main(verbosity=2)
