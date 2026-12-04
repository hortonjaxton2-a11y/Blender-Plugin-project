"""Greedy deletion-minimal old witnesses, using only independent replay verdicts."""
import argparse
from copy import deepcopy
from os2_support import *


def candidates(q):
    for i,event in enumerate(q['proposals']):
        r=deepcopy(q);r['proposals'].pop(i);r['edges']=[e for e in r['edges'] if event['id'] not in e]
        yield dict(kind='proposal',id=event['id']),r
    if q['history']:
        r=deepcopy(q);event=r['history'].pop();r['edges']=[e for e in r['edges'] if event['id'] not in e]
        yield dict(kind='history_suffix',id=event['id']),r
    for i,edge in enumerate(q['edges']):
        r=deepcopy(q);r['edges'].pop(i);yield dict(kind='edge',edge=edge),r
    for group in ['history','proposals']:
        for i,event in enumerate(q[group]):
            for target,patch in event['writes'].items():
                for field in patch:
                    r=deepcopy(q);del r[group][i]['writes'][target][field]
                    if not r[group][i]['writes'][target]:del r[group][i]['writes'][target]
                    yield dict(kind='field',id=event['id'],target=target,field=field),r
    for target in sorted(q['initial']):
        r=deepcopy(q);del r['initial'][target];yield dict(kind='object',target=target),r


def run(run_id):
    analysis=read(old.OUT/'analysis.json');previous=[decode(s) for s in (old.OUT/'validated-initial/records.jsonl').read_text(encoding='utf-8').splitlines()]
    selected=[previous[r['index']] for r in analysis['remaining_without_effect_certificate']]
    out=freeze(run_id,dict(cases=[dict(index=r['index'],name=r['name'],query=r['query']) for r in selected],
        source_files={p.relative_to(ROOT).as_posix():sha(p) for p in [old.OUT/'analysis.json',old.OUT/'validated-initial/records.jsonl']}))
    records=[];trials=0;smt_checks=0
    with (out/'records.jsonl').open('w',encoding='utf-8') as log:
        for original in selected:
            current=deepcopy(original['query']);trace=[];changes=[]
            while True:
                accepted=False;last_round=[]
                for deletion,trial in candidates(current):
                    decision=exact(trial);trials+=1;keep=decision['base_label']=='CONFLICT' and decision['status']=='UNRESOLVED'
                    item=dict(deletion=deletion,query=trial,status=decision['status'],base_label=decision['base_label'],keep=keep)
                    trace.append(item);last_round.append(item)
                    if keep:current=trial;changes.append(deletion);accepted=True;break
                if not accepted:break
            totals=total_orders(current)
            for t in totals:
                smt=solve(dict(current,edges=current['edges']+t['extra_edges']));smt_checks+=1
                assert equal(smt,t['result']) and smt['status']=='CONFLICT';t['smt']=smt
            assert totals and all(not t['keep'] for t in last_round)
            record=dict(source_index=original['index'],name=original['name'],original=original['query'],reduced=current,changes=changes,trace=trace,
                        terminal_deletions=len(last_round),total_orders=totals)
            log.write(encode(record)+'\n');log.flush();records.append(record)
            print(f'reduced {len(records)}/{len(selected)}: {len(current["history"])+len(current["proposals"])} events, {len(current["initial"])} objects',flush=True)
    summary=dict(status='pass',source_cases=len(records),deletion_trials=trials,accepted_deletions=sum(len(r['changes']) for r in records),
        distinct_reduced_inputs=len({key(r['reduced']) for r in records}),smt_total_order_checks=smt_checks,
        dimensions=[dict(index=r['source_index'],events=len(r['reduced']['history'])+len(r['reduced']['proposals']),objects=len(r['reduced']['initial'])) for r in records])
    save(out/'summary.json',summary);print(encode(summary))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);args=parser.parse_args();run(args.run_id)
