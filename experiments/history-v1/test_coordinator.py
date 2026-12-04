from copy import deepcopy
from itertools import permutations
import unittest

from coordinator import Coordinator
from corpus import affine,event,node
import admission
import oracle


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.initial={'a':node(1),'b':node(),'t':node(expr=affine('a'))}

    def test_child_waits_then_keeps_original_base(self):
        room=Coordinator(self.initial)
        parent=event('a1','a',x=3)
        child=event('a2','t',parent='a1',expr=None,x=3)
        original=deepcopy(child)
        self.assertEqual(room.submit(child)['status'],'WAIT')
        self.assertEqual(room.submit(child)['status'],'WAIT')
        self.assertEqual(len(room.history),0)
        self.assertEqual(room.submit(event('b1','b',client='bob',x=7))['status'],'SAFE')
        response=room.submit(parent)
        self.assertEqual(response['status'],'SAFE')
        self.assertEqual([u['id'] for u in response['updates'] if u['status']=='SAFE'],['a1','a2'])
        self.assertEqual(room.history[-1],original)
        self.assertEqual(room.state['a']['x'],3)
        self.assertEqual(room.state['t']['x'],3)
        self.assertEqual(room.state['b']['x'],7)
        self.assertFalse(room.waiting)
        self.assertEqual(child,original)

    def test_unseen_write_rejected_but_observed_write_allowed(self):
        room=Coordinator(self.initial)
        self.assertEqual(room.submit(event('a1','a',x=2))['status'],'SAFE')
        old=event('b1','a',client='bob',x=4)
        self.assertEqual(room.submit(old)['status'],'CONFLICT')
        self.assertEqual(room.state['a']['x'],2)
        self.assertEqual(room.rejected['b1']['event'],old)
        self.assertEqual(room.submit(event('b2','a',base=1,client='bob',x=4))['status'],'SAFE')
        self.assertEqual(room.state['a']['x'],4)
        self.assertEqual(len(room.history),2)

    def test_old_freeze_is_not_recaptured(self):
        room=Coordinator(self.initial)
        room.submit(event('a1','a',x=2))
        freeze=event('b1','t',client='bob',expr=None,x=1)
        self.assertEqual(room.submit(freeze)['status'],'SAFE')
        self.assertEqual(room.state['t'],node(1))
        self.assertEqual(room.state['a']['x'],2)
        self.assertEqual(room.history[-1]['base'],0)

    def test_retries_and_id_reuse_never_advance_revision(self):
        room=Coordinator(self.initial)
        accepted=event('a1','a',x=2)
        room.submit(accepted)
        self.assertEqual(room.submit(accepted)['status'],'DUPLICATE')
        self.assertEqual(room.submit(event('a1','a',x=9))['status'],'INVALID')
        self.assertEqual(len(room.history),1)
        self.assertEqual(room.requests['a1'],accepted)

    def test_future_context_waits_without_rewriting(self):
        room=Coordinator(self.initial)
        future=event('b1','b',base=1,client='bob',x=5)
        self.assertEqual(room.submit(future)['status'],'WAIT')
        room.submit(event('a1','a',x=2))
        self.assertEqual(room.history[-1],future)
        self.assertEqual(room.state['b']['x'],5)

    def test_refused_parent_does_not_release_child(self):
        room=Coordinator(self.initial)
        room.submit(event('remote','a',client='bob',x=2))
        child=event('a2','b',parent='a1',x=3)
        room.submit(child)
        self.assertEqual(room.submit(event('a1','a',x=4))['status'],'CONFLICT')
        self.assertEqual(len(room.history),1)
        self.assertEqual(room.waiting['a2'],child)
        self.assertIn('a1',room.rejected)

    def test_six_delivery_orders_of_compatible_chain(self):
        events=[event('a1','a',x=2),event('a2','a',parent='a1',x=3),event('b1','b',client='bob',x=4)]
        for order in permutations(events):
            with self.subTest(order=[e['id'] for e in order]):
                room=Coordinator(self.initial)
                for msg in order:
                    room.submit(msg)
                self.assertEqual(len(room.history),3)
                self.assertEqual(room.state['a']['x'],3)
                self.assertEqual(room.state['b']['x'],4)
                self.assertFalse(room.waiting)
                self.assertFalse(room.rejected)
                reference=oracle.assess(self.initial,room.history,[])
                self.assertEqual(reference['status'],'SAFE')
                self.assertEqual(reference['state'],room.state)

    def test_bound_is_explicit_and_existing_history_is_preserved(self):
        room=Coordinator(self.initial)
        for i in range(5):
            self.assertEqual(room.submit(event(f'a{i}','a',base=i,x=i))['status'],'SAFE')
        prior=deepcopy(room.history)
        self.assertEqual(room.submit(event('outside','a',base=5,x=9))['status'],'UNKNOWN')
        self.assertEqual(room.history,prior)
        self.assertEqual(room.rejected['outside']['event']['base'],5)


if __name__=='__main__':
    unittest.main(verbosity=2)
