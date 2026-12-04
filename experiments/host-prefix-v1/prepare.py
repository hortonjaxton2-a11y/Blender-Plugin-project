"""Independent reference preparation and bounded protocol validation before host use."""
import argparse
from copy import deepcopy
import sys
import traceback

from evidence import ROOT,HERE,freeze,read,save,encode
from scenarios import scenarios,MEMBERS,MODES
sys.path.insert(0,str(ROOT/'experiments/protocol-reuse-v1'))
from runtime import Session,snapshot
from common import reference
sys.path.insert(0,str(HERE))


def replay(initial,events):
    work=dict(nodes_evaluated=0,state_evaluations=0)
    state=reference.hc.kernel.settle(initial,work);steps=[]
    for index,event in enumerate(events):
        state=reference.hc.step(state,event,work)
        steps.append(dict(revision=index+1,event=deepcopy(event),state=deepcopy(state)))
    return steps


def check_calls(calls):
    for call in calls:
        q=call['query'];result=reference.assess(q['initial'],q['history'],q['proposals'],q['edges'])
        assert result['status']==call['result']['status']
        if result['status']=='SAFE':
            assert result['state']==call['result']['state']
        call['reference']=result


def model_run(case,mode):
    snapshots=[]
    with Session(mode,True) as session:
        history=deepcopy(case['history'])
        for index in [1,2]:
            if index==2 and case['name']=='cache_loss':
                session.reset_cache()
            session.action=f'r{index}.initialize'
            room=session.new_round(case['initial'],history,'epoch:'+case['name'],case['name']+f':r{index}')
            proposals=case['first'] if index==1 else case['second']
            session.action=f'r{index}.collect'
            for e in proposals:
                room.submit(e['client'],e)
            for client in MEMBERS:
                room.seal(client,[e['id'] for e in proposals if e['client']==client])
            assert room.phase=='PREPARED',(case['name'],index,room.reason)
            if index==1 and case['name']=='frozen_late':
                assert room.submit('charlie',case['follow'])['status']=='DEFER_NEXT_ROUND'
            session.action=f'r{index}.ready'
            for client in MEMBERS:
                if index==1 and case['name']=='timeout_retry' and client=='charlie':
                    room.abort('injected prepare timeout');break
                room.ready(client,room.epoch,room.packet['digest'])
            assert room.phase==(case['expected_first'] if index==1 else 'COMMITTED')
            replayed=replay(case['initial'],room.history)
            for item in room.journal:
                assert item['state']==replayed[item['revision']-1]['state']
            snapshots.append(deepcopy(snapshot(room)));history=room.history
        check_calls(session.calls)
        hits=sum(c['reuse']=='prefix' for c in session.calls)
        assert hits==(case['expected_prefix'] if mode=='prefix' else 0)
        return dict(rooms=snapshots,calls=session.calls)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);args=parser.parse_args()
    out=freeze(args.run_id,dict(cases=scenarios(),members=MEMBERS,modes=MODES));inputs=read(out/'inputs.json')
    fixtures=[];current={}
    try:
        for case in inputs['cases']:
            current=case
            results={mode:model_run(case,mode) for mode in MODES}
            # applied acknowledgements are host-dependent; preparation stops at server commit.
            assert encode(results['original']['rooms'])==encode(results['prefix']['rooms'])
            fixtures.append(dict(case=case,root_state=reference.hc.kernel.settle(case['initial'],dict(nodes_evaluated=0,state_evaluations=0)),
                                 bootstrap=replay(case['initial'],case['history']),models=results))
        save(out/'fixtures.json',fixtures)
        summary=dict(status='pass',cases=len(fixtures),mode_pairs=len(fixtures)*2,
                     calls=sum(len(m['calls']) for f in fixtures for m in f['models'].values()),
                     prefix_hits=sum(c['reuse']=='prefix' for f in fixtures for c in f['models']['prefix']['calls']),
                     scope='Pure Python preflight, not host verification')
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(current=current,error=repr(exc),traceback=traceback.format_exc()));raise


if __name__=='__main__':
    main()
