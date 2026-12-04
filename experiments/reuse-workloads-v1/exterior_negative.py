"""Fill the documented exterior-history coverage gap without changing the matrix."""
import argparse
from copy import deepcopy

from support import HERE,OUT,engine,reference,EvidenceCache,ExactMemo,arguments,compact,equal,freeze,read,save,encode,sha
from workloads import event
import partition_baseline
from evidence_cache import closed_region,certificate_key


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);args=parser.parse_args()
    source=OUT/'validation-initial';data=read(source/'inputs.json');cases=[]
    for f in data['fixtures']:
        if f['axes']['region']=='all':
            continue
        query=deepcopy(f['seed'])
        query['history'][2]=event('invalid-exterior','w',base=2,client='third',x=20)
        cases.append(dict(id=f['id'],initial=f['initial'],seed=f['seed'],query=query))
    out=freeze(args.run_id,dict(cases=cases,source_inputs_sha256=sha(source/'inputs.json'),
                               run_notes=(HERE/'RUN_NOTES.md').read_text(encoding='utf-8')))
    rows=[];current={}
    try:
        for case in cases:
            current=dict(case=case);initial=case['initial'];q=case['query'];seed=case['seed']
            certificate,memo=EvidenceCache(),ExactMemo()
            for cache in [certificate,memo]:
                assert cache.query(*arguments(initial,seed),epoch=seed['epoch'])['status']=='SAFE'
            plan=engine.plan_context(q['history'],q['proposals'],q['edges'])
            key,_=certificate_key(initial,plan,closed_region(initial,plan),q['epoch'])
            assert key==certificate.entry['key']
            ref=reference.assess(*arguments(initial,q))
            results=dict(full=engine.assess(*arguments(initial,q)),fresh_partition=partition_baseline.assess(*arguments(initial,q)),
                         certificate=certificate.query(*arguments(initial,q),epoch=q['epoch']),exact_memo=memo.query(*arguments(initial,q),epoch=q['epoch']))
            current.update(reference=ref,results=results)
            assert ref['status']=='INVALID_HISTORY' and all(equal(ref,r) for r in results.values())
            assert results['certificate']['cache_hit'] is False
            # Generation failure in the exterior can raise Rejected before projected_check
            # returns; that path uses the existing generic context/structure reason.
            assert results['certificate']['cache_reason'] in {'exterior_not_safe','context_or_structure_not_reusable'}
            rows.append(dict(id=case['id'],regional_key_unchanged=True,reference=compact(ref),results={k:compact(v) for k,v in results.items()}))
        save(out/'records.json',rows)
        summary=dict(status='pass',cases=len(rows),exterior_rejections=len(rows),mismatches=0,
                     scope='Supplementary exterior invalid-history checks; excluded from main matrix and timing samples')
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),completed=len(rows),current=current));raise


if __name__=='__main__':
    main()
