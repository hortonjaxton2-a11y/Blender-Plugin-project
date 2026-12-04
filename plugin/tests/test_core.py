"""Contract regressions and bounded independent checks; stdlib only."""
from pathlib import Path
import itertools
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'co_design'))
from core import Room, AXES, HISTORY, canonical


def obj(name='Cube', x=0, binding=None):
    data = {k: (1.0 if k.startswith('scale') else 0.0) for k in AXES}
    return {**data, 'location.x': x, 'name': name, 'binding': binding, 'color': [0.3, 0.5, 0.8, 1],
            'mesh': {'vertices': [[0, 0, 0], [1, 0, 0], [0, 1, 0]], 'edges': [], 'faces': [[0, 1, 2]]}}


def binding(source, weight=1, bias=0):
    return dict(source=source, weight=weight, bias=bias)


class Contract(unittest.TestCase):
    def setUp(self):
        self.room = Room()
        self.n = 0
        self.op(creates={'a': obj('A'), 'b': obj('B')})

    def op(self, base=None, **kwargs):
        self.n += 1
        return self.room.submit({'id': str(self.n), 'base': self.room.revision if base is None else base, **kwargs}, 'user')

    def test_independent_axes_keep_both(self):
        rev = self.room.revision
        self.op(changes={'a': {'location.x': 2}})
        r = self.op(rev, changes={'a': {'location.y': 3}})
        self.assertEqual(r['type'], 'commit')
        self.assertTrue(r['merged'])
        self.assertEqual((self.room.state['a']['location.x'], self.room.state['a']['location.y']), (2, 3))

    def test_same_field_preserves_first_and_returns_witness(self):
        rev = self.room.revision
        self.op(changes={'a': {'location.x': 2}})
        r = self.op(rev, changes={'a': {'location.x': 9}})
        self.assertEqual(r['type'], 'reject')
        self.assertEqual(r['witnesses'][0]['kind'], 'write/write')
        self.assertEqual(self.room.state['a']['location.x'], 2)

    def test_zero_weight_allows_independent_source_and_bias(self):
        self.op(changes={'b': {'binding': binding('a', 0, 4)}})
        rev = self.room.revision
        self.op(changes={'a': {'location.x': 8}})
        r = self.op(rev, changes={'b': {'binding': binding('a', 0, 9)}})
        self.assertEqual(r['type'], 'commit')
        self.assertEqual(self.room.state['b']['location.x'], 9)

    def test_nonzero_dependency_rejects_concurrent_rebind(self):
        self.op(changes={'b': {'binding': binding('a', 2, 1)}})
        rev = self.room.revision
        self.op(changes={'a': {'location.x': 4}})
        r = self.op(rev, changes={'b': {'binding': binding('a', 2, 3)}})
        self.assertEqual(r['type'], 'reject')
        self.assertEqual(self.room.state['b']['location.x'], 9)

    def test_control_zero_to_one_invalidates_independence_both_orders(self):
        for order in (0, 1):
            self.setUp()
            self.op(changes={'b': {'binding': binding('a', 0)}})
            rev = self.room.revision
            operations = [{'a': {'location.x': 3}}, {'b': {'binding': binding('a', 1)}}]
            self.op(rev, changes=operations[order])
            self.assertEqual(self.op(rev, changes=operations[1-order])['type'], 'reject')

    def test_historical_disconnected_edge_still_conflicts(self):
        self.op(changes={'b': {'binding': binding('a')}})
        rev = self.room.revision
        self.op(changes={'b': {'binding': None}})
        r = self.op(rev, changes={'a': {'location.x': 7}})
        self.assertEqual(r['type'], 'reject')
        self.assertIn(['b', 'location.x'], r['witnesses'][0]['fields'])

    def test_new_cycle_rejected_even_zero_weight(self):
        rev = self.room.revision
        self.op(changes={'a': {'binding': binding('b', 0)}})
        r = self.op(rev, changes={'b': {'binding': binding('a', 0)}})
        self.assertEqual(r['type'], 'reject')

    def test_delete_referenced_source_is_atomic(self):
        self.op(changes={'b': {'binding': binding('a')}})
        before = json.dumps(self.room.state, sort_keys=True)
        self.assertEqual(self.op(deletes=['a'])['type'], 'reject')
        self.assertEqual(json.dumps(self.room.state, sort_keys=True), before)

    def test_delete_entire_dependency_group(self):
        self.op(changes={'b': {'binding': binding('a')}})
        self.assertEqual(self.op(deletes=['a', 'b'])['type'], 'commit')
        self.assertEqual(self.room.state, {})

    def test_bound_x_cannot_be_directly_overwritten(self):
        self.op(changes={'b': {'binding': binding('a')}})
        self.assertEqual(self.op(changes={'b': {'location.x': 8}})['type'], 'reject')

    def test_historical_snapshot_is_immutable(self):
        before = json.dumps(self.room.states[1], sort_keys=True)
        self.op(changes={'b': {'binding': binding('a', 2)}})
        self.op(changes={'a': {'location.x': 3}})
        self.assertEqual(json.dumps(self.room.states[1], sort_keys=True), before)

    def test_duplicate_receipt_does_not_reapply(self):
        op = {'id': 'fixed', 'base': 1, 'changes': {'a': {'location.x': 2}}}
        first = self.room.submit(op, 'bob')
        self.assertEqual(self.room.submit(op, 'bob'), first)
        self.assertEqual(self.room.revision, 2)

    def test_expired_context_rejected(self):
        for n in range(HISTORY + 1):
            self.op(changes={'a': {'location.x': n}})
        self.assertEqual(self.op(1, changes={'b': {'name': 'old'}})['type'], 'reject')

    def test_malformed_mesh_nan_and_unknown_fields_rejected(self):
        for patch in [{'location.x': float('nan')}, {'location.x': True}, {'evil': 'x'},
                      {'mesh': {'vertices': [[0, 0, 0]], 'edges': [], 'faces': [[0, 1, 2]]}}]:
            self.assertEqual(self.op(changes={'a': patch})['type'], 'reject')

    def test_all_six_three_client_disjoint_orders(self):
        edits = [{'a': {'location.x': 2}}, {'a': {'location.y': 3}}, {'b': {'name': 'renamed'}}]
        for order in itertools.permutations(edits):
            self.setUp()
            for edit in order:
                self.assertEqual(self.op(1, changes=edit)['type'], 'commit')
            self.assertEqual((self.room.state['a']['location.x'], self.room.state['a']['location.y'],
                              self.room.state['b']['name']), (2, 3, 'renamed'))

    def test_affine_evaluation_against_direct_arithmetic(self):
        # Independent numerical oracle, without detector/footprint calls.
        for w, x, b in itertools.product((-2, 0, 3), (-2, 0, 2), (-1, 1)):
            self.setUp()
            self.op(changes={'b': {'binding': binding('a', w, b)}})
            self.op(changes={'a': {'location.x': x}})
            self.assertEqual(self.room.state['b']['location.x'], w*x+b)

    def test_float32_wire_values_are_stable(self):
        for x in (12345.123456, 0.12345678, -0.000001, 999999.95):
            self.assertEqual(canonical(canonical(x)), canonical(x))
        self.op(changes={'b': {'binding': binding('a', 0.333333, 0.123456)}})
        self.op(changes={'a': {'location.x': 12345.123456}})
        self.assertEqual(canonical(self.room.state['b']['location.x']), self.room.state['b']['location.x'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
