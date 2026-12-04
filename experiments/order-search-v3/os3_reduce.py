"""Deletion reduction with the committed-history execution invariant retained."""
from copy import deepcopy
from os3_support import *
from os3_verify import committed


def run():
    source=previous.OUT/'reduced/inputs.json';data=read(source);out=freeze('reduced-protected',dict(cases=data['cases'],source_sha256=sha(source)))
    records=[];trials=0;blocked=0;smt_count=0
    with (out/'records.jsonl').open('w',encoding='utf-8') as log:
        for original in data['cases']:
            current=deepcopy(original['query']);assert committed(current);trace=[];changes=[]
            while True:
                accepted=False;last=[]
                for deletion,trial in candidates(current):
                    trials+=1;past=committed(trial)
                    decision=exact(trial) if past else dict(status='PROTECTED',base_label=None)
                    keep=past and decision['base_label']=='CONFLICT' and decision['status']=='UNRESOLVED'
                    item=dict(deletion=deletion,query=trial,past_preserved=past,status=decision['status'],base_label=decision['base_label'],keep=keep)
                    blocked+=not past;trace.append(item);last.append(item)
                    if keep:current=trial;changes.append(deletion);accepted=True;break
                if not accepted:break
            totals=total_orders(current)
            for t in totals:
                smt=solve(dict(current,edges=current['edges']+t['extra_edges']));smt_count+=1
                assert equal(smt,t['result']) and smt['status']=='CONFLICT';t['smt']=smt
            assert totals and committed(current) and all(not t['keep'] for t in last)
            r=dict(source_index=original['index'],name=original['name'],original=original['query'],reduced=current,changes=changes,trace=trace,
                   terminal_deletions=len(last),total_orders=totals)
            log.write(encode(r)+'\n');log.flush();records.append(r)
            print(f'protected reduction {len(records)}/{len(data["cases"])}',flush=True)
    summary=dict(status='pass',cases=len(records),deletion_trials=trials,protected_rejections=blocked,
        accepted_deletions=sum(len(r['changes']) for r in records),smt_total_order_checks=smt_count,unique_reduced=len({key(r['reduced']) for r in records}))
    save(out/'summary.json',summary);print(encode(summary))


if __name__=='__main__':run()
