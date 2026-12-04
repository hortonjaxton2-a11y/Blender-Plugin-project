"""Post-generation ordering policies, all gated by the same HC2 validator."""
from collections import Counter
from itertools import combinations
import json
from statistics import median
from time import perf_counter_ns
import argparse
from hs_support import *


def fixed_order(q,plan):
    done=0;order=[]
    while len(order)<len(plan['events']):
        i=next(i for i in range(len(plan['events'])) if not done&(1<<i) and plan['execution'][i]&done==plan['execution'][i])
        done|=1<<i;order.append(plan['events'][i]['id'])
    incoming={e['id'] for e in q['proposals']}
    return [name for name in order if name in incoming]


def relation_count(q,extra):
    plan=bs2.model.plan_context(q['history'],q['proposals'],q['edges']+extra)
    start=len(q['history']);mask=sum(1<<i for i in range(start,len(plan['events'])))
    return sum((plan['execution'][i]&mask).bit_count() for i in range(start,len(plan['events'])))


def plan_policy(q,policy):
    start=perf_counter_ns();attempts=[]
    def check(extra):
        result=invoke('full',dict(q,edges=q['edges']+extra))
        attempts.append(dict(extra_edges=extra,result=result));return result
    base=check([]);selected=[];decision=base
    if base['status'] in {'SAFE','CONFLICT'} and policy!='original':
        plan=bs2.model.plan_context(q['history'],q['proposals'],q['edges'])
        if policy in {'global_serial','structural_serial'}:
            order=fixed_order(q,plan);groups=None
            if policy=='structural_serial':
                components=bs2.component.components(q['initial'],plan)
                groups={e['id']:next(i for i,c in enumerate(components) if set(e['writes'])&c) for e in q['proposals']}
            for a,b in combinations(order,2):
                if groups is not None and groups[a]!=groups[b]:continue
                current=bs2.model.plan_context(q['history'],q['proposals'],q['edges']+selected)
                ids={e['id']:i for i,e in enumerate(current['events'])}
                if not current['execution'][ids[b]]&(1<<ids[a]):selected.append([a,b])
            if selected:decision=check(selected)
        elif base['status']=='CONFLICT':
            assert len(q['proposals'])<=3
            ids=[e['id'] for e in q['proposals']]
            options=[[a,b] for a in ids for b in ids if a!=b and [a,b] not in q['edges']]
            found=False
            for n in range(1,len(options)+1):
                for combo in combinations(options,n):
                    trial=list(combo);result=check(trial)
                    if result['status']=='SAFE':selected=trial;decision=result;found=True;break
                if found:break
    accepted=decision['status']=='SAFE'
    result=dict(policy=policy,status='PLANNED' if accepted else ('UNRESOLVED' if base['status']=='CONFLICT' else 'REJECTED'),
                base_label=base['status'],final_label=decision['status'],extra_edges=selected,
                checks=len(attempts),planning_ns=perf_counter_ns()-start,attempts=attempts)
    if base['status'] in {'SAFE','CONFLICT'}:
        result.update(original_ordered_pairs=relation_count(q,[]),ordered_pairs=relation_count(q,selected))
    if accepted:result['state']=decision['state']
    return result


def run(run_id,validated):
    source=OUT/validated;data=read(source/'inputs.json');out=freeze(run_id,dict(cases=data['ordering'],validation=validated))
    rows=[];policies=['original','global_serial','structural_serial','semantic_min_edges'];verification_count=0
    with (out/'records.jsonl').open('w',encoding='utf-8') as log:
        for i,case in enumerate(data['ordering']):
            q=case['query'];results={}
            for policy in policies:
                r=plan_policy(q,policy)
                # All failed smaller sets are independently replayed, so minimum/absence is checked too.
                for attempt in r['attempts']:
                    checked=dict(q,edges=q['edges']+attempt['extra_edges']);reference=bs2.independent(checked)
                    if not equal(reference,attempt['result']):save(out/'failure.json',dict(case=case,policy=policy,attempt=attempt,reference=reference));raise AssertionError('ordering replay mismatch')
                    verification_count+=1
                chosen=dict(q,edges=q['edges']+r['extra_edges']);sm=solve(chosen);ref=bs2.independent(chosen)
                if not equal(sm,ref):save(out/'failure.json',dict(case=case,policy=policy,smt=sm,reference=ref));raise AssertionError('ordering SMT mismatch')
                r.update(smt=sm,reference=ref);results[policy]=r
            record=dict(index=i,kind=case['kind'],name=case['name'],query=q,results=results)
            log.write(encode(record)+'\n');log.flush();rows.append(record)
            if i%10==0:print(f'order policies {i+1}/{len(data["ordering"])}',flush=True)
    summary=dict(status='pass',entries=len(rows),policies={},all_attempt_replay_checks=verification_count,smt_selected_checks=len(rows)*len(policies))
    for policy in policies:
        records=[row['results'][policy] for row in rows];accepted=[r for r in records if r['status']=='PLANNED']
        summary['policies'][policy]=dict(statuses=dict(Counter(r['status'] for r in records)),final_labels=dict(Counter(r['final_label'] for r in records)),
            checks=sum(r['checks'] for r in records),median_planning_ms=median(r['planning_ns'] for r in records)/1e6,
            accepted_extra_edges=sum(len(r['extra_edges']) for r in accepted),accepted_extra_ordered_pairs=sum(r['ordered_pairs']-r['original_ordered_pairs'] for r in accepted))
    summary['semantic_advantages']=[dict(name=r['name'],over=p) for r in rows for p in ['global_serial','structural_serial'] if r['results']['semantic_min_edges']['status']=='PLANNED' and r['results'][p]['status']!='PLANNED']
    summary['common_accept']={}
    for p in ['global_serial','structural_serial']:
        common=[r for r in rows if r['results']['semantic_min_edges']['status']==r['results'][p]['status']=='PLANNED']
        summary['common_accept'][p]=dict(entries=len(common),fixed_extra_ordered_pairs=sum(r['results'][p]['ordered_pairs']-r['results'][p]['original_ordered_pairs'] for r in common),
              semantic_extra_ordered_pairs=sum(r['results']['semantic_min_edges']['ordered_pairs']-r['results']['semantic_min_edges']['original_ordered_pairs'] for r in common))
    save(out/'summary.json',summary);print(json.dumps(summary),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);parser.add_argument('--validated',required=True);args=parser.parse_args();run(args.run_id,args.validated)
