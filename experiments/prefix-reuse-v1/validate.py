import argparse
from collections import Counter

from artifacts import ROOT,args,reference,EvidenceCache,digest,equal,freeze,save,read,sha,encode
from cache import PrefixCache
from cases import corpus,SEED


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);options=parser.parse_args()
    old=ROOT/'results/reuse-workloads-v1/2026-11-25/validation-initial/inputs.json'
    inherited=read(old)['lifecycle'];fresh=corpus()
    out=freeze(options.run_id,dict(seed=SEED,fresh=fresh,inherited=inherited,inherited_input_sha256=sha(old)))
    rows=[];current={};counters=Counter();labels=Counter();work=Counter()
    def check(name,initial,q,new,baseline,expected=None,prefix=None,kind='fresh'):
        nonlocal current
        current=dict(name=name,initial=initial,query=q)
        before=digest([initial,q]);ref=reference.assess(*args(initial,q))
        base=baseline.query(*args(initial,q),epoch=q['epoch'])
        result=new.query(*args(initial,q),epoch=q['epoch'])
        current.update(reference=ref,baseline=base,result=result)
        assert equal(ref,base) and equal(ref,result) and digest([initial,q])==before,current
        if expected is not None:
            assert ref['status']==expected,current
        if prefix is not None:
            assert (result['reuse_kind']=='prefix')==prefix,current
        rows.append(dict(name=name,kind=kind,query=q,reference=ref,baseline=base,result=result))
        counters[kind]+=1;labels[kind+':'+ref['status']]+=1
        counters[kind+':old_hits']+=int(base['cache_hit'])
        counters[kind+':new_hits']+=int(result['cache_hit'])
        counters[kind+':prefix_hits']+=int(result['reuse_kind']=='prefix')
        work[kind+':old_nodes']+=base['work']['nodes_evaluated']
        work[kind+':new_nodes']+=result['work']['nodes_evaluated']
    def warmed(initial,q):
        new,base=PrefixCache(),EvidenceCache()
        for cache in [new,base]:
            assert cache.query(*args(initial,q),epoch=q['epoch'])['status']=='SAFE'
        return new,base
    try:
        for item in inherited:
            new,baseline=PrefixCache(),EvidenceCache()
            for index,q in enumerate(item['stages']):
                check(item['id']+f':stage{index}',item['initial'],q,new,baseline,'SAFE',index in [1,3],kind='history_regression')
            for negative in item['negative']:
                new,baseline=warmed(item['initial'],item['stages'][1])
                check(item['id']+':'+negative['name'],item['initial'],negative['query'],new,baseline,negative['expected'],False,kind='old_negative')
        print('HISTORY_REGRESSION',counters['history_regression'],counters['old_negative'],'OK',flush=True)
        for index,item in enumerate(fresh):
            new,baseline=PrefixCache(),EvidenceCache()
            check(item['name']+':cold',item['initial'],item['seed'],new,baseline,'SAFE',False,kind='cold')
            for order,sequence in enumerate(item['sequences']):
                new,baseline=warmed(item['initial'],item['seed'])
                for stage,q in enumerate(sequence):
                    check(item['name']+f':order{order}:stage{stage}',item['initial'],q,new,baseline,'SAFE',True,kind='confirmation')
            for q in item['extra_restrictions']:
                new,baseline=warmed(item['initial'],item['seed'])
                check(item['name']+':stronger_execution',item['initial'],q,new,baseline,'SAFE',True,kind='stronger_execution')
            for negative in item['negative']:
                # The unchanged certified initial state is always used for warming.
                new,baseline=warmed(item['initial'],negative['seed'])
                check(item['name']+':'+negative['name'],negative['initial'],negative['query'],new,baseline,negative['expected'],False,kind='new_negative')
            if (index+1)%16==0:
                print('FRESH_CASES',index+1,'/',len(fresh),'OK',flush=True)
        save(out/'records.json',rows)
        summary=dict(status='pass',fresh_models=len(fresh),comparisons=len(rows),counts=counters,labels=labels,semantic_node_evaluations=work,
                     mismatches=0,scope='Bounded sufficient-rule validation and semantic evaluation counts; no latency, general proof, novelty or host claim')
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),completed=len(rows),current=current));raise


if __name__=='__main__':
    main()
