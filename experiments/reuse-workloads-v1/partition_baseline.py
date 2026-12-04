"""Attribution control: fresh component decomposition, with no retained state."""
import argparse

from support import OUT,HERE,engine,closed_region,arguments,compact,digest,freeze,read,save,encode,decode,sha


def assess(initial,history,proposals,edges=()):
    work=engine.new_work()
    try:
        plan=engine.plan_context(history,proposals,edges)
        engine.hc.kernel.evaluate(initial,{},work)
        region=closed_region(initial,plan)
        selected=[i for i,e in enumerate(plan['events']) if set(e['writes'])&region]
        exterior=[i for i in range(len(plan['events'])) if i not in selected]
        inside=engine.projected_check(initial,plan,selected,region,work)
        if inside['status']=='SAFE':
            outside=engine.projected_check(initial,plan,exterior,initial.keys()-region,work)
            if outside['status']=='SAFE':
                return dict(status='SAFE',state={**inside['state'],**outside['state']},work=work)
    except (engine.hc.Rejected,ValueError):
        pass
    # Use the original classifier's label priority when a decomposition is not SAFE.
    result=engine.assess(initial,history,proposals,edges)
    for key,value in work.items():
        result['work'][key]=result['work'].get(key,0)+value
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);parser.add_argument('--validation-run',required=True);args=parser.parse_args()
    source=OUT/args.validation_run
    assert read(source/'summary.json')['status']=='pass'
    data=read(source/'inputs.json');fixtures={f['id']:f for f in data['fixtures']}
    streams={s['id']:s for s in data['streams']}
    tasks=[]
    for row in read(source/'cold-records.json'):
        f=fixtures[row['fixture']];tasks.append((f['id']+'-cold',f['initial'],f['seed'],row['reference']))
    for line in (source/'records.jsonl').read_text(encoding='utf-8').splitlines():
        row=decode(line);stream=streams[row['stream']];f=fixtures[stream['fixture']]
        tasks.append((row['stream']+':'+str(row['step']),f['initial'],stream['queries'][row['step']],row['reference']))
    for case,record in zip(data['lifecycle'],read(source/'lifecycle-records.json')):
        assert case['id']==record['id']
        for index,(q,row) in enumerate(zip(case['stages'],record['stages'])):
            tasks.append((case['id']+':stage'+str(index),case['initial'],q,row['reference']))
        for fault,row in zip(case['negative'],record['negative']):
            tasks.append((case['id']+':'+fault['name'],case['initial'],fault['query'],row['reference']))
    config=dict(validation_run=args.validation_run,inputs_sha256=sha(source/'inputs.json'),
                reference_hashes={n:sha(source/n) for n in ['records.jsonl','cold-records.json','lifecycle-records.json']},
                attribution_protocol=(HERE/'ATTRIBUTION_PROTOCOL.md').read_text(encoding='utf-8'),comparisons=len(tasks))
    out=freeze(args.run_id,config);rows=[];current={}
    try:
        for name,initial,q,expected in tasks:
            current=dict(name=name,initial=initial,query=q,expected=expected)
            result=assess(*arguments(initial,q));current['result']=result
            assert result['status']==expected['status']
            if result['status']=='SAFE':
                assert digest(result['state'])==expected['state_sha256']
            rows.append(dict(name=name,result=compact(result)))
            if len(rows)%400==0:
                print('PARTITION_CHECK',len(rows),'/',len(tasks),flush=True)
        save(out/'records.json',rows)
        summary=dict(status='pass',comparisons=len(rows),mismatches=0,scope='Attribution baseline against saved independent reference; no new independent sample count')
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),completed=len(rows),current=current));raise


if __name__=='__main__':
    main()
