"""Sealed, acknowledged central batches with immutable context and replayable commits."""
from copy import deepcopy

import engine
from evidence_cache import EvidenceCache
from planner import make_plan,fixed_past
from records import digest


class Round:
    def __init__(self,initial,history,members,epoch,round_id,cache=None):
        self.initial=deepcopy(initial)
        self.history=deepcopy(history)
        self.members=set(members)
        if not self.members:
            raise ValueError('empty participant set')
        result=engine.assess(initial,history,[],fixed_past(history,[]))
        if result['status']!='SAFE':
            raise ValueError('invalid committed prefix: '+result['status'])
        self.state=deepcopy(result['state'])
        self.epoch,self.round_id=epoch,round_id
        self.base_revision=len(history)
        self.context_hash=self.context_digest()
        self.cache=cache if cache is not None else EvidenceCache()
        self.phase='COLLECT'
        self.requests={}
        self.sealed={}
        self.deferred={}
        self.ready_members=set()
        self.applied_members=set()
        self.journal=[]
        self.packet=None
        self.plan=None
        self.reason=None

    def context_digest(self):
        return digest(dict(contract=engine.CONTRACT,epoch=self.epoch if hasattr(self,'epoch') else None,
                           initial=self.initial,history=self.history))

    def submit(self,client,event):
        if client not in self.members or event.get('client')!=client:
            return dict(status='INVALID',reason='participant mismatch')
        name=event.get('id')
        if not isinstance(name,str) or not name:
            return dict(status='INVALID',reason='missing operation id')
        if name in self.requests:
            return dict(status='DUPLICATE' if self.requests[name]==event else 'INVALID',reason='known id')
        if any(e['id']==name for e in self.history):
            previous=next(e for e in self.history if e['id']==name)
            return dict(status='ALREADY_COMMITTED' if previous==event else 'INVALID')
        self.requests[name]=deepcopy(event)
        if self.phase!='COLLECT' or (client in self.sealed and name not in self.sealed[client]):
            self.deferred[name]=deepcopy(event)
            return dict(status='DEFER_NEXT_ROUND',id=name)
        self._maybe_prepare()
        return dict(status='RECEIVED',phase=self.phase)

    def seal(self,client,ids):
        if client not in self.members or len(ids)!=len(set(ids)):
            return dict(status='INVALID_SEAL')
        if client in self.sealed:
            return dict(status='DUPLICATE' if self.sealed[client]==set(ids) else 'INVALID_SEAL')
        if self.phase!='COLLECT':
            return dict(status='ROUND_CLOSED')
        self.sealed[client]=set(ids)
        self._maybe_prepare()
        return dict(status='SEALED',phase=self.phase)

    def _maybe_prepare(self):
        if self.phase!='COLLECT' or self.members!=self.sealed.keys():
            return
        ids=set().union(*self.sealed.values())
        if not ids<=self.requests.keys():
            return
        if any(self.requests[name]['client']!=client for client,names in self.sealed.items() for name in names):
            self.abort('seal ownership mismatch');return
        for name,event in self.requests.items():
            if name not in ids:
                self.deferred[name]=deepcopy(event)
        proposals=[self.requests[name] for name in sorted(ids)]
        plan=make_plan(self.initial,self.history,proposals,self.cache,self.epoch)
        self.plan=plan
        if plan['status']!='PLANNED':
            self.abort('planning: '+plan['status']);return
        packet=dict(type='prepare',contract=engine.CONTRACT,epoch=self.epoch,round_id=self.round_id,
                    base_revision=self.base_revision,context_hash=self.context_hash,members=sorted(self.members),
                    events=deepcopy(proposals),order=plan['order'],edges=plan['edges'],extra_edges=plan['extra_edges'],
                    mode=plan['mode'],final_state=deepcopy(plan['state']))
        packet['digest']=digest(packet)
        self.packet=packet
        self.phase='PREPARED'

    def prepare_message(self):
        return deepcopy(self.packet)

    def ready(self,client,epoch,plan_digest):
        if client not in self.members or epoch!=self.epoch or self.packet is None or plan_digest!=self.packet['digest']:
            return dict(status='INVALID_ACK',phase=self.phase)
        if self.phase=='COMMITTED':
            return dict(status='ALREADY_COMMITTED',revision=len(self.history))
        if self.phase!='PREPARED':
            return dict(status='ROUND_CLOSED',phase=self.phase)
        self.ready_members.add(client)
        if self.ready_members!=self.members:
            return dict(status='WAIT_READY',remaining=sorted(self.members-self.ready_members))
        return self._commit()

    def _commit(self):
        if self.context_digest()!=self.context_hash or len(self.history)!=self.base_revision:
            return self.abort('prepared context changed')
        current=deepcopy(self.state)
        proposed_history=deepcopy(self.history)
        journal=[]
        lookup={e['id']:e for e in self.packet['events']}
        try:
            for name in self.packet['order']:
                event=lookup[name]
                current=engine.hc.step(current,event,engine.new_work())
                proposed_history.append(deepcopy(event))
                journal.append(dict(type='commit',epoch=self.epoch,round_id=self.round_id,digest=self.packet['digest'],
                                    revision=len(proposed_history),event=deepcopy(event),state=deepcopy(current)))
            if current!=self.packet['final_state']:
                return self.abort('planned state differs from sequential execution')
        except ValueError as exc:
            return self.abort('invalid planned step: '+str(exc))
        # Publish only after every step has succeeded; the journal is in memory, not durable storage.
        self.history,self.state,self.journal=proposed_history,current,journal
        self.phase='COMMITTED'
        return dict(status='COMMITTED',revision=len(self.history),count=len(journal))

    def abort(self,reason):
        if self.phase=='COMMITTED':
            return dict(status='TOO_LATE',revision=len(self.history))
        self.phase='ABORTED';self.reason=reason
        return dict(status='ABORTED',reason=reason,retained_ids=sorted(self.requests),revision=len(self.history))

    def resume(self,client,epoch,revision):
        if client not in self.members or epoch!=self.epoch or not self.base_revision<=revision<=len(self.history):
            return dict(status='RESYNC_REQUIRED')
        return dict(status='REPLAY',phase=self.phase,commits=deepcopy([m for m in self.journal if m['revision']>revision]),
                    revision=len(self.history),retained_ids=sorted(set(self.requests)-{e['id'] for e in self.history}))

    def acknowledge_applied(self,client,epoch,plan_digest,revision):
        if self.phase!='COMMITTED' or client not in self.members or epoch!=self.epoch or plan_digest!=self.packet['digest'] or revision!=len(self.history):
            return dict(status='INVALID_APPLIED_ACK')
        self.applied_members.add(client)
        return dict(status='APPLIED',all_applied=self.applied_members==self.members)
