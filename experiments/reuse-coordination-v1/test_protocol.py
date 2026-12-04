from copy import deepcopy
import unittest

from corpus import coordination_cases,event,node,affine
from protocol import Round
import reference


class ProtocolTests(unittest.TestCase):
    def make(self,index=0):
        case=coordination_cases()[index]
        room=Round(case['initial'],[],['alice','bob','charlie'],'epoch-1','round-1')
        return case,room

    def collect(self,case,room):
        for item in case['incoming']:
            self.assertEqual(room.submit(item['client'],item)['status'],'RECEIVED')
        for client in sorted(room.members):
            room.seal(client,[e['id'] for e in case['incoming'] if e['client']==client])

    def commit(self,room):
        for client in sorted(room.members):
            response=room.ready(client,room.epoch,room.packet['digest'])
        return response

    def test_requires_all_seals_and_all_matching_ready(self):
        case,room=self.make()
        for item in case['incoming']:
            room.submit(item['client'],item)
        room.seal('alice',['p0']);room.seal('bob',['p1'])
        self.assertEqual(room.phase,'COLLECT')
        room.seal('charlie',[])
        self.assertEqual(room.phase,'PREPARED')
        self.assertEqual(room.ready('alice',room.epoch,'wrong')['status'],'INVALID_ACK')
        self.assertEqual(room.ready('alice','old',room.packet['digest'])['status'],'INVALID_ACK')
        room.ready('alice',room.epoch,room.packet['digest']);room.ready('bob',room.epoch,room.packet['digest'])
        self.assertEqual(len(room.history),0)
        self.assertEqual(room.ready('charlie',room.epoch,room.packet['digest'])['status'],'COMMITTED')

    def test_seal_before_proposal_does_not_close_early(self):
        case,room=self.make()
        room.seal('alice',['p0']);room.seal('bob',['p1']);room.seal('charlie',[])
        self.assertEqual(room.phase,'COLLECT')
        for item in case['incoming']:
            room.submit(item['client'],item)
        self.assertEqual(room.phase,'PREPARED')

    def test_order_is_executed_without_rewriting_causality(self):
        case,room=self.make(1)
        original=deepcopy(case['incoming'])
        self.collect(case,room);self.commit(room)
        order={m['event']['id']:i for i,m in enumerate(room.journal)}
        self.assertTrue(all(order[a]<order[b] for a,b in room.packet['extra_edges']))
        self.assertEqual({e['id']:e for e in room.history},{e['id']:e for e in original})
        proof=reference.assess(case['initial'],[],original,room.packet['edges'])
        self.assertEqual(proof['status'],'SAFE');self.assertEqual(proof['state'],room.state)

    def test_late_proposal_is_retained_for_next_round(self):
        case,room=self.make();self.collect(case,room)
        late=event('late','z',x=9)
        token=room.packet['digest']
        self.assertEqual(room.submit('alice',late)['status'],'DEFER_NEXT_ROUND')
        self.assertEqual(room.packet['digest'],token)
        self.commit(room)
        self.assertEqual(room.deferred['late'],late)
        self.assertNotIn('late',[e['id'] for e in room.history])

    def test_timeout_before_commit_keeps_every_proposal(self):
        case,room=self.make();self.collect(case,room)
        room.ready('alice',room.epoch,room.packet['digest'])
        response=room.abort('prepare timeout')
        self.assertEqual(response['status'],'ABORTED')
        self.assertEqual(len(room.history),0)
        self.assertEqual(set(room.requests),{'p0','p1'})
        self.assertEqual(room.ready('bob',room.epoch,room.packet['digest'])['status'],'ROUND_CLOSED')

    def test_prepared_context_change_aborts(self):
        case,room=self.make();self.collect(case,room)
        room.initial['z']['x']=7
        result=self.commit(room)
        self.assertEqual(result['status'],'ABORTED')
        self.assertEqual(len(room.history),0)

    def test_duplicate_ready_replay_and_applied_ack_are_idempotent(self):
        case,room=self.make();self.collect(case,room);self.commit(room)
        snapshot=deepcopy(room.history)
        self.assertEqual(room.ready('alice',room.epoch,room.packet['digest'])['status'],'ALREADY_COMMITTED')
        self.assertEqual(room.abort('late timeout')['status'],'TOO_LATE')
        replay=room.resume('bob',room.epoch,0)
        self.assertEqual([m['revision'] for m in replay['commits']],[1,2])
        self.assertEqual(room.resume('bob',room.epoch,2)['commits'],[])
        self.assertEqual(room.resume('bob','old',0)['status'],'RESYNC_REQUIRED')
        for _ in range(2):
            self.assertEqual(room.acknowledge_applied('bob',room.epoch,room.packet['digest'],2)['status'],'APPLIED')
        self.assertEqual(room.history,snapshot)

    def test_incompatible_values_cannot_be_solved_by_sealing(self):
        case,room=self.make(2);self.collect(case,room)
        self.assertEqual(room.phase,'ABORTED')
        self.assertEqual(room.plan['status'],'UNRESOLVED')
        self.assertFalse(room.journal)
        self.assertEqual(len(room.requests),2)

    def test_new_round_retains_real_history_context(self):
        case,room=self.make();self.collect(case,room);self.commit(room)
        follow=Round(case['initial'],room.history,room.members,room.epoch,'round-2',room.cache)
        message=event('next','z',base=2,x=9)
        follow.submit('alice',message)
        for client in follow.members:
            follow.seal(client,['next'] if client=='alice' else [])
        self.commit(follow)
        self.assertEqual(len(follow.history),3)
        self.assertEqual(follow.history[-1],message)
        self.assertEqual(follow.state['z']['x'],9)


if __name__=='__main__':
    unittest.main(verbosity=2)
