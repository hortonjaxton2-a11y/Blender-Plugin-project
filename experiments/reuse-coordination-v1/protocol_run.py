import argparse
import io
import unittest

from corpus import coordination_cases
from protocol import Round
from records import freeze,save,encode


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);args=parser.parse_args()
    out=freeze(args.run_id,dict(cases=coordination_cases(),test_module='test_protocol',scope='In-memory protocol tests; native host run recorded separately'))
    capture=io.StringIO()
    result=unittest.TextTestRunner(stream=capture,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromName('test_protocol'))
    (out/'tests.txt').write_text(capture.getvalue(),encoding='utf-8')
    if not result.wasSuccessful():
        save(out/'failure.json',dict(error=capture.getvalue()))
        raise AssertionError(capture.getvalue())
    traces=[]
    for case in coordination_cases():
        room=Round(case['initial'],[],['alice','bob','charlie'],'test-epoch',case['name'])
        events=[]
        for operation in case['incoming']:
            events.append(dict(action='submit',operation=operation,response=room.submit(operation['client'],operation)))
        for client in sorted(room.members):
            events.append(dict(action='seal',client=client,response=room.seal(client,[e['id'] for e in case['incoming'] if e['client']==client])))
        if room.phase=='PREPARED':
            for client in sorted(room.members):
                events.append(dict(action='ready',client=client,response=room.ready(client,room.epoch,room.packet['digest'])))
        traces.append(dict(name=case['name'],messages=events,prepare=room.packet,journal=room.journal,phase=room.phase,retained=room.requests))
    save(out/'traces.json',traces)
    summary=dict(status='pass',test_methods=result.testsRun,traces=len(traces),committed=sum(t['phase']=='COMMITTED' for t in traces),
                 aborted=sum(t['phase']=='ABORTED' for t in traces),scope='In-memory protocol, not network/host verification')
    save(out/'summary.json',summary);print(encode(summary),flush=True)


if __name__=='__main__':
    main()
