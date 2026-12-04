"""Observe existing call sites; adapt only the classifier used at those sites."""
from copy import deepcopy
from time import perf_counter_ns
from types import SimpleNamespace

from common import protocol,engine,EvidenceCache,ExactMemo,PrefixCache,partition_baseline
from cases import MEMBERS,event


class Session:
    def __init__(self,mode,record=False):
        self.mode,self.record=mode,record
        self.calls=[];self.action=None;self.epoch=None;self.round_id=None
        self.reset_cache()

    def reset_cache(self):
        factory=PrefixCache if self.mode in {'prefix','prefix_planner_only'} else ExactMemo if self.mode=='exact_memo' else EvidenceCache
        self.cache=factory()

    def __enter__(self):
        self.saved_engine=protocol.engine
        protocol.engine=SimpleNamespace(CONTRACT=engine.CONTRACT,hc=engine.hc,new_work=engine.new_work,assess=self.initialize)
        return self

    def __exit__(self,*exc):
        protocol.engine=self.saved_engine

    def invoke(self,site,initial,history,proposals,edges,epoch):
        query=dict(initial=initial,history=history,proposals=proposals,edges=edges,epoch=epoch)
        saved=deepcopy(query) if self.record else None
        mode='full' if site=='initialize' and self.mode in {'original','prefix_planner_only'} else self.mode
        start=perf_counter_ns()
        if mode=='full':
            result=engine.assess(initial,history,proposals,edges)
        elif mode=='fresh_partition':
            result=partition_baseline.assess(initial,history,proposals,edges)
        else:
            result=self.cache.query(initial,history,proposals,edges,epoch)
        ns=perf_counter_ns()-start
        row=dict(site=site,action=self.action,round_id=self.round_id,ns=ns,status=result['status'],
                 hit=result.get('cache_hit',False),reuse=result.get('reuse_kind','regional' if result.get('cache_hit') else 'recompute'),
                 nodes=result['work']['nodes_evaluated'])
        if self.record:
            assert query==saved,'classifier mutated its input'
            row.update(query=saved,result=deepcopy(result))
        self.calls.append(row)
        return result

    def initialize(self,initial,history,proposals,edges):
        return self.invoke('initialize',initial,history,proposals,edges,self.epoch)

    def query(self,initial,history,proposals,edges=(),epoch='experiment'):
        return self.invoke('planning',initial,history,proposals,edges,epoch)

    def new_round(self,initial,history,epoch,round_id):
        self.epoch,self.round_id=epoch,round_id
        return protocol.Round(initial,history,MEMBERS,epoch,round_id,self)


def snapshot(room):
    plan=deepcopy(room.plan)
    if plan is not None:
        plan.pop('cache_hits',None)
        # Diagnostic witnesses are not wire messages; only protocol outcomes are compared.
        if plan['status']!='PLANNED':
            plan.pop('reason',None);plan.pop('witness',None)
    return dict(phase=room.phase,history=room.history,state=room.state,packet=room.packet,journal=room.journal,
                requests=room.requests,deferred=room.deferred,plan=plan,reason=room.reason,
                ready=sorted(room.ready_members),applied=sorted(room.applied_members))


def execute(case,mode,record=False):
    messages=[];rooms=[]
    start=perf_counter_ns()
    with Session(mode,record) as session:
        def action(name,fn):
            session.action=name
            before=len(session.calls);answer=fn()
            messages.append(dict(action=name,response=answer,calls=len(session.calls)-before))
            return answer
        def initialize(initial,history,epoch,label):
            session.action=label+'.initialize'
            before=len(session.calls)
            try:
                room=session.new_round(initial,history,epoch,label)
            except ValueError as exc:
                messages.append(dict(action=session.action,response=dict(error=str(exc)),calls=len(session.calls)-before))
                return None
            messages.append(dict(action=session.action,response=dict(status='OPEN',revision=len(room.history)),calls=len(session.calls)-before))
            return room
        def collect(room,proposals,label,mixed=False,late=None):
            ids=lambda client:[e['id'] for e in proposals if e['client']==client]
            if mixed:
                first=proposals[0]
                action(label+'.submit',lambda:room.submit(first['client'],first))
                action(label+'.duplicate_submit',lambda:room.submit(first['client'],first))
                for client in MEMBERS:
                    action(label+'.early_seal:'+client,lambda c=client:room.seal(c,ids(c)))
                for item in proposals[1:]:
                    action(label+'.delayed_submit',lambda e=item:room.submit(e['client'],e))
                if late:
                    action(label+'.late_submit',lambda:room.submit(late['client'],late))
            else:
                for item in proposals:
                    action(label+'.submit',lambda e=item:room.submit(e['client'],e))
                for client in MEMBERS:
                    action(label+'.seal:'+client,lambda c=client:room.seal(c,ids(c)))
        def finish(room,label,mixed=False,timeout=False):
            if room.phase!='PREPARED':
                return
            token=room.packet['digest'];epoch=room.epoch
            if mixed:
                action(label+'.wrong_epoch',lambda:room.ready('alice','old',token))
                action(label+'.wrong_digest',lambda:room.ready('alice',epoch,'wrong'))
                action(label+'.resume_prepared',lambda:room.resume('bob',epoch,room.base_revision))
            for client in MEMBERS:
                if timeout and client=='charlie':
                    action(label+'.timeout',lambda:room.abort('injected prepare timeout'))
                    return
                action(label+'.ready:'+client,lambda c=client:room.ready(c,epoch,token))
                if mixed and client=='alice':
                    action(label+'.duplicate_ready',lambda:room.ready('alice',epoch,token))
            if mixed:
                action(label+'.ready_after_commit',lambda:room.ready('bob',epoch,token))
                action(label+'.resume_committed',lambda:room.resume('bob',epoch,room.base_revision))
                action(label+'.resume_current',lambda:room.resume('bob',epoch,len(room.history)))
                action(label+'.resume_wrong_epoch',lambda:room.resume('bob','old',room.base_revision))
            for client in MEMBERS:
                action(label+'.applied:'+client,lambda c=client:room.acknowledge_applied(c,epoch,token,len(room.history)))
            if mixed:
                action(label+'.duplicate_applied',lambda:room.acknowledge_applied('bob',epoch,token,len(room.history)))

        control=case['control'];mixed=case['delivery']=='mixed'
        root=case['initial'];epoch=case['epoch']
        first=initialize(root,case['history'],epoch,'r1')
        assert first is not None
        collect(first,case['proposals'],'r1',mixed,case['follow'] if mixed else None)
        finish(first,'r1',mixed,control=='timeout')
        rooms.append(first)
        history=first.history
        if control=='epoch_change':
            epoch+=':reopened'
        elif control=='root_change':
            root=deepcopy(root);root['z']['x']+=1
        elif control=='cache_loss':
            session.reset_cache()
        elif control in {'changed_history','invalid_history'}:
            history=deepcopy(history)
            if control=='changed_history':
                history[-1]['writes']['b']['x']+=1
            else:
                history[-1]['base']=99
        second=initialize(root,history,epoch,'r2')
        if second is not None:
            rooms.append(second)
            if control is None or control=='event_bound':
                if mixed:
                    action('r2.already_committed',lambda:second.submit(case['proposals'][0]['client'],case['proposals'][0]))
                proposals=[case['follow']]
                if control=='event_bound':
                    proposals=proposals+[event('overflow','z',base=4,client='bob',x=8)]
                collect(second,proposals,'r2')
                finish(second,'r2',mixed)
        # References to completed rooms are stable. Copy/serialize after the timed path.
        elapsed=perf_counter_ns()-start
    outcome=dict(messages=messages,rooms=[deepcopy(snapshot(room)) for room in rooms])
    return dict(ns=elapsed,calls=session.calls,outcome=outcome)
