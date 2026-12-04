import argparse
from copy import deepcopy

from artifacts import ROOT,HERE,args,reference,EvidenceCache,equal,freeze,read,save,encode
from cache import PrefixCache


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);options=parser.parse_args()
    source=ROOT/'results/reuse-coordination-v1/2026-11-25/initial/inputs.json'
    fixture=next(c for c in read(source)['coordination'] if c['name']=='temporary_cycle')
    initial=fixture['initial'];lookup={e['id']:e for e in fixture['incoming']};order=['p1','p2','p0']
    seed=dict(history=[],proposals=fixture['incoming'],edges=[['p2','p0']],epoch='guard-room')
    cases=[]
    for count in [1,2,3]:
        q=dict(history=[lookup[n] for n in order[:count]],proposals=[lookup[n] for n in order[count:]],edges=seed['edges'],epoch=seed['epoch'])
        cases.append(dict(name=f'confirm_{count}',query=q,expected='SAFE',reuse='prefix'))
    q=deepcopy(cases[0]['query']);q['edges']=[]
    cases.append(dict(name='removed_guard',query=q,expected='CONFLICT',reuse='recompute'))
    q=dict(history=[lookup['p0']],proposals=[lookup['p1'],lookup['p2']],edges=seed['edges'],epoch=seed['epoch'])
    cases.append(dict(name='future_predecessor',query=q,expected='INVALID_SCHEDULE',reuse='recompute'))
    cases.append(dict(name='unchanged_query',query=deepcopy(seed),expected='SAFE',reuse='regional'))
    cases.append(dict(name='wrong_contract',query=deepcopy(cases[0]['query']),expected='UNKNOWN',reuse='recompute',contract='SR2'))
    cases.append(dict(name='caller_mutated_result',query=deepcopy(cases[0]['query']),expected='SAFE',reuse='prefix',mutate_return=True))
    out=freeze(options.run_id,dict(initial=initial,seed=seed,cases=cases,protocol=(HERE/'GUARD_PROTOCOL.md').read_text(encoding='utf-8')))
    rows=[];current={}
    try:
        for case in cases:
            cache=PrefixCache();base=EvidenceCache();q=case['query']
            warm=cache.query(*args(initial,seed),epoch=seed['epoch']);assert warm['status']=='SAFE'
            assert base.query(*args(initial,seed),epoch=seed['epoch'])['status']=='SAFE'
            if case.get('mutate_return'):
                warm['state']['a']['x']=999
            kwargs=dict(epoch=q['epoch'])
            if 'contract' in case:
                kwargs['contract']=case['contract']
            result=cache.query(*args(initial,q),**kwargs);baseline=base.query(*args(initial,q),**kwargs)
            ref=reference.assess(*args(initial,q)) if 'contract' not in case else None
            current=dict(case=case,result=result,baseline=baseline,reference=ref)
            assert result['status']==baseline['status']==case['expected'] and result['reuse_kind']==case['reuse']
            if ref is not None:
                assert equal(ref,result) and equal(ref,baseline)
            rows.append(dict(name=case['name'],result=result,baseline=baseline,reference=ref))
        save(out/'records.json',rows)
        summary=dict(status='pass',checks=len(rows),independent_semantic_checks=7,contract_isolation_checks=1,mismatches=0,
                     scope='Targeted post-primary guard regressions; no new random corpus')
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),completed=len(rows),current=current));raise


if __name__=='__main__':
    main()
