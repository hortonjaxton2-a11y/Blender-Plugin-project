import argparse
import platform
import random
import statistics
import time

from corpus import node,event,affine
import engine
import reference
from evidence_cache import EvidenceCache,ExactMemo
from records import freeze,save,encode


def query(size,outside_value):
    initial={'a':node(1),'b':node(2),'t':node(),'u':node(),'z':node()}
    initial.update({f'outer_{i}':node() for i in range(size-len(initial))})
    history=[event('h0','t',client='author',expr=dict(kind='affine',terms=[['a',1],['b',1]],bias=0)),
             event('h1','u',base=1,client='author',expr=affine('t')),
             event('h2','z',base=2,client='outer',x=outside_value)]
    proposals=[event('p0','a',base=2,x=2),event('p1','b',base=2,client='bob',x=3)]
    return initial,history,proposals


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);args=parser.parse_args()
    out=freeze(args.run_id,dict(sizes=[32,128,512],workloads=['identical_request','changed_exterior_history'],
                                warmup=2,repeats=9,mode_shuffle_seed=42,python=platform.python_version(),
                                includes='key building, validation and result materialization; correctness comparisons after timing',
                                scope='Local synthetic pilot, not general performance or a comparison with external research tools'))
    rows=[];rng=random.Random(42)
    for size in [32,128,512]:
        for workload in ['identical_request','changed_exterior_history']:
            cases={value:query(size,value) for value in [7,8]}
            expected={value:reference.assess(*case) for value,case in cases.items()}
            assert all(item['status']=='SAFE' for item in expected.values())
            exact,certificate=ExactMemo(),EvidenceCache()
            calls={'reference':reference.assess,'full':engine.assess,'exact_memo':exact.query,'certificate':certificate.query}
            for call in calls.values():
                for _ in range(2):
                    call(*cases[7])
            for repeat in range(9):
                value=7 if workload=='identical_request' else (8 if repeat%2==0 else 7)
                modes=list(calls);rng.shuffle(modes)
                for mode in modes:
                    start=time.perf_counter_ns()
                    result=calls[mode](*cases[value])
                    elapsed=time.perf_counter_ns()-start
                    assert result['status']=='SAFE' and result['state']==expected[value]['state']
                    rows.append(dict(size=size,workload=workload,repeat=repeat,mode=mode,ns=elapsed,
                                     hit=result.get('cache_hit'),nodes=result['work']['nodes_evaluated']))
            print(size,workload,'TIMING_OK',flush=True)
    save(out/'samples.json',rows)
    groups=[]
    for size in [32,128,512]:
        for workload in ['identical_request','changed_exterior_history']:
            for mode in ['reference','full','exact_memo','certificate']:
                selected=[r for r in rows if (r['size'],r['workload'],r['mode'])==(size,workload,mode)]
                ms=[r['ns']/1e6 for r in selected]
                quartiles=statistics.quantiles(ms,n=4,method='inclusive')
                groups.append(dict(size=size,workload=workload,mode=mode,samples=len(ms),median_ms=statistics.median(ms),
                                   q1_ms=quartiles[0],q3_ms=quartiles[2],hits=sum(r['hit'] is True for r in selected),
                                   median_nodes=statistics.median(r['nodes'] for r in selected)))
    summary=dict(status='pass',timed_samples=len(rows),groups=groups,scope='Synthetic pilot; two workloads, nine repetitions, no external baseline or novelty claim')
    save(out/'summary.json',summary);print(encode(summary),flush=True)


if __name__=='__main__':
    main()
