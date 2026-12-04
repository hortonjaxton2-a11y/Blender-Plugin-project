"""Generation-time capture and historical context boundaries."""
from copy import deepcopy
import unittest

from inputs import affine,node,op
import oracle
import admission


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.initial={'a':node(2),'t':node(expr=affine(('a',1)))}

    def test_generation_value_survives_later_input(self):
        raw=[op('t',expr=None),op('a',x=9)]
        original=deepcopy(raw)
        for engine in [oracle,admission]:
            history,ops=engine.prepare(self.initial,[],raw)
            self.assertEqual(ops[0]['writes']['t']['x'],2)
            self.assertEqual(raw,original)
            result=engine.assess(self.initial,history,ops)
            self.assertEqual(result['status'],'SAFE')
            self.assertEqual(result['state']['t']['x'],2)
            self.assertEqual(result['state']['a']['x'],9)
            self.assertEqual(engine.assess(self.initial,[],raw)['status'],'INVALID')

    def test_prefix_generation_and_stale_base_are_distinct(self):
        prefix=[op('a',x=5)]
        operations=[dict(op('t',expr=None),base=1),dict(op('a',x=9),base=1)]
        for engine in [oracle,admission]:
            history,ops=engine.prepare(self.initial,prefix,operations)
            self.assertEqual(ops[0]['writes']['t']['x'],5)
            self.assertEqual(engine.assess(self.initial,history,ops)['state']['t']['x'],5)
            stale=deepcopy(ops);stale[0]['base']=0
            self.assertEqual(engine.assess(self.initial,history,stale)['status'],'UNKNOWN')
            self.assertEqual(stale[0]['base'],0)

    def test_explicit_unbind_value_is_not_overwritten(self):
        operations=[op('t',expr=None,x=7),op('a',x=9)]
        for engine in [oracle,admission]:
            history,ops=engine.prepare(self.initial,[],operations)
            self.assertEqual(ops[0]['writes']['t']['x'],7)
            result=engine.assess(self.initial,history,ops)
            self.assertEqual(result['status'],'SAFE')
            self.assertEqual(result['state']['t']['x'],7)


if __name__=='__main__':
    unittest.main(verbosity=2)
