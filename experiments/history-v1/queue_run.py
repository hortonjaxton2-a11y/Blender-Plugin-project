"""Persist local arrival traces and test output; this is not a network/host run."""
import argparse
import hashlib
import io
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
sys.path.append(str(ROOT/'experiments/semantic-v2'))
from codec import encode
from corpus import affine,event,node
from coordinator import Coordinator
import oracle


def scenarios():
    initial={'a':node(1),'b':node(),'t':node(expr=affine('a'))}
    return [
        dict(name='child_before_parent_and_remote',initial=initial,messages=[
            event('a2','t',parent='a1',expr=None,x=3),event('a2','t',parent='a1',expr=None,x=3),
            event('b1','b',client='bob',x=7),event('a1','a',x=3),event('a1','a',x=3)],
            expected=['WAIT','WAIT','SAFE','SAFE','DUPLICATE'],accepted=['b1','a1','a2']),
        dict(name='unseen_then_observed_override',initial=initial,messages=[
            event('a1','a',x=2),event('b1','a',client='bob',x=4),event('b1','a',client='bob',x=4),
            event('b2','a',base=1,client='bob',x=4)],expected=['SAFE','CONFLICT','CONFLICT','SAFE'],accepted=['a1','b2']),
        dict(name='freeze_after_remote_change',initial=initial,messages=[
            event('a1','a',x=2),event('b1','t',client='bob',expr=None,x=1)],
            expected=['SAFE','SAFE'],accepted=['a1','b1']),
        dict(name='id_reuse',initial=initial,messages=[event('a1','a',x=2),event('a1','a',x=9)],
            expected=['SAFE','INVALID'],accepted=['a1']),
    ]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--run-id',required=True)
    args=parser.parse_args()
    out=ROOT/'results/history-v1/2026-11-25'/args.run_id
    out.mkdir(parents=True,exist_ok=False)
    fixtures=scenarios()
    lock=dict(scenarios=fixtures,files={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                                      for p in list(HERE.glob('*.py'))+list(HERE.glob('*.md'))},
              scope='In-memory admission and message-arrival tests; no TCP or Blender execution')
    (out/'plan.lock.json').write_text(encode(lock)+'\n',encoding='utf-8')
    records=[]
    for case in fixtures:
        room=Coordinator(case['initial'])
        log=[]
        for event,expected in zip(case['messages'],case['expected']):
            response=room.submit(event)
            assert response['status']==expected,(case['name'],response)
            proof=oracle.assess(case['initial'],room.history,[])
            assert proof['status']=='SAFE' and proof['state']==room.state
            log.append(dict(received=event,response=response,accepted_history=room.history.copy(),reference_status=proof['status']))
        assert [e['id'] for e in room.history]==case['accepted']
        records.append(dict(name=case['name'],messages=log,waiting=room.waiting,rejected=room.rejected))
        print(case['name'],'QUEUE_OK',flush=True)
    (out/'traces.json').write_text(encode(records)+'\n',encoding='utf-8')
    capture=io.StringIO()
    result=unittest.TextTestRunner(stream=capture,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromName('test_coordinator'))
    (out/'tests.txt').write_text(capture.getvalue(),encoding='utf-8')
    assert result.wasSuccessful(),capture.getvalue()
    summary=dict(status='pass',scenarios=len(records),received_messages=sum(len(r['messages']) for r in records),
                 test_methods=result.testsRun,compatible_delivery_permutations=6,
                 trace_sha256=hashlib.sha256((out/'traces.json').read_bytes()).hexdigest(),scope=lock['scope'])
    (out/'summary.json').write_text(encode(summary)+'\n',encoding='utf-8')
    print(encode(summary),flush=True)


if __name__=='__main__':
    main()
