"""Frozen, directed HC2 regression audit; not a new random evaluation set."""
from collections import Counter
from copy import deepcopy
from datetime import datetime,timezone,timedelta
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'experiments/order-search-v4'))
from os4_support import bs2,read,save,encode,sha,key,equal,solve,exact
from os4_search import search,MODES
from bs_guards import verify as guards

OUT=ROOT/'results/project-audit-v1/2026-12-01/semantic-rerun'


def main():
    sources=[('HC2','results/binding-semantics-v2/2026-11-30/validated-fixed/inputs.json','manual'),
        ('HS1','results/hc2-smt-v1/2026-11-30/validated-initial/inputs.json','manual'),
        ('OS4','results/order-search-v4/2026-12-01/validated-initial/inputs.json','unique')]
    cases=[]
    for group,path,field in sources:
        for i,row in enumerate(read(ROOT/path)[field]):
            if group=='OS4' and row['kind']!='manual_new':continue
            cases.append(dict(group=group,name=row['name'],query=row['query'],expected=row['expected'],source=path,index=i))
    # User's explicit semantic choice: both free sources change, derived sum follows.
    q=dict(initial={'a':dict(x=0,expr=None),'b':dict(x=0,expr=None),'t':dict(x=0,expr=dict(kind='affine',terms=[['a',1],['b',1]],bias=0))},
        history=[],proposals=[dict(id='alice',client='alice',base=0,parent=None,writes={'a':dict(x=1)}),
        dict(id='bob',client='bob',base=0,parent=None,writes={'b':dict(x=1)})],edges=[],epoch='audit-user-semantics')
    cases.append(dict(group='user_decision',name='derived_sum_0_to_2',query=q,expected='SAFE',expected_t=2))
    OUT.mkdir(parents=True,exist_ok=False);save(OUT/'inputs.json',cases)
    prior=read(ROOT/'results/order-search-v4/2026-12-01/validated-initial/plan.lock.json');snapshots={}
    for path,digest in prior['sources'].items():
        p=ROOT/path;assert sha(p)==digest,(path,'changed since OS4 validation')
        target=OUT/'source-snapshot'/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(p.read_bytes());snapshots[path]=digest
    path=Path(__file__);target=OUT/'source-snapshot'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(path.read_bytes())
    snapshots[path.relative_to(ROOT).as_posix()]=sha(path)
    save(OUT/'plan.lock.json',dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
        sources=snapshots,source_inputs={p:sha(ROOT/p) for _,p,_ in sources},inputs_sha256=sha(OUT/'inputs.json'),
        dependency=prior['dependency'],python=sys.executable,scope='Directed regression of existing hand-calculated cases plus one explicit user-choice example; not independent new research sampling'))
    done={};records=[];compares=0;plans=0;smt_calls=0;uses=[]
    try:
        with (OUT/'records.jsonl').open('w',encoding='utf-8') as log:
            for i,row in enumerate(cases):
                q=row['query'];k=key(q)
                if k not in done:
                    before=deepcopy(q);ref=bs2.independent(q);smt=solve(q);smt_calls+=1;assert equal(ref,smt)
                    answers={}
                    for mode in bs2.MODES:
                        answer=bs2.invoke(mode,bs2.factory(mode),q);assert equal(ref,answer),(row['name'],mode);answers[mode]=answer;compares+=1
                    plan=exact(q);results={}
                    for mode in MODES:
                        result=search(q,mode);assert all(result[f]==plan[f] for f in ['status','base_label','min_edges'])
                        if result['status']=='PLANNED':
                            chosen=dict(q,edges=q['edges']+result['extra_edges']);proof=bs2.independent(chosen)
                            assert proof['status']=='SAFE' and proof['state']==result['state']
                        results[mode]=result;plans+=1
                    assert q==before
                    record=dict(index=len(done),first_source=i,query=q,reference=ref,smt=smt,candidates=answers,plan_reference=plan,search=results)
                    done[k]=record;records.append(record);log.write(encode(record)+'\n');log.flush()
                record=done[k];wanted=row['expected']
                if isinstance(wanted,dict):assert all(record['plan_reference'][f]==wanted[f] for f in ['status','min_edges'])
                else:assert record['reference']['status']==wanted
                if 'expected_t' in row:assert record['reference']['state']['t']['x']==row['expected_t']
                uses.append(dict(source=i,record=record['index']))
        checks=guards();assert len(checks)==16;save(OUT/'guards.json',checks);save(OUT/'source-map.json',uses)
        result=dict(status='pass',source_cases=len(cases),source_groups=dict(Counter(c['group'] for c in cases)),unique=len(done),
            detector_comparisons=compares,search_comparisons=plans,smt_invocations=smt_calls,smt_actual=sum(bool(r['smt'].get('checks')) for r in records),
            guards=len(checks),labels=dict(Counter(r['reference']['status'] for r in records)),inputs_preserved=True,algorithm_sources_unchanged=True)
        save(OUT/'summary.json',result);print(encode(result),flush=True)
    except Exception as exc:
        save(OUT/'failure.json',dict(source_index=len(uses),exception=repr(exc)));raise


if __name__=='__main__':main()
