"""Account for real call order and separate static component hits from event reuse."""
from collections import Counter
from runtime import OUT,ROOT,read,save,decode,typed,sha,model,component
from bs_cases import actual_traces


def main():
    source=OUT/'validated-fixed';data=read(source/'inputs.json')
    refs={r['name']:r for r in [decode(line) for line in (source/'records.jsonl').read_text(encoding='utf-8').splitlines()] if r['kind']=='actual'}
    reextracted,_=actual_traces();assert reextracted==data['traces'],'source extraction changed'
    rows=[];groups={}
    for t in data['traces']:
        seen=set();previous=None
        for i,c in enumerate(t['calls']):
            if c['reset_before']:seen=set();previous=None
            q=c['query'];identity=typed((model.CONTRACT,q['epoch'],q['initial'],q['history'],q['proposals'],q['edges']))
            event_ids={e['id'] for e in q['history']+q['proposals']}
            row=dict(trace=t['name'],group=t['group'],canonical=t['canonical'],index=i,site=c['site'],action=c['action'],
                     reset_before=c['reset_before'],exact_repeat=identity in seen,
                     provenance=c['provenance'],source_sha256=sha(ROOT/c['provenance']['file']))
            result=refs[t['name']+':'+str(i)]['results'];cf=result['cf1'];pc=result['prefix']
            details=cf.get('components',[])
            try:
                plan=model.plan_context(q['history'],q['proposals'],q['edges'])
                partition={tuple(sorted(part)) for part in component.components(q['initial'],plan)}
            except (model.hc.Rejected,ValueError,TypeError):partition=set()
            row.update(prefix_hit=pc.get('reuse_kind')=='prefix',regional_hit=pc.get('reuse_kind')=='regional',
                       cf_hit=cf.get('cache_hit',False),exact_memo_hit=result['exact_memo'].get('cache_hit',False),
                       cf_event_components=sum(x['reused'] and bool(x['events']) for x in details),
                       cf_static_components=sum(x['reused'] and not x['events'] for x in details),
                       status=refs[t['name']+':'+str(i)]['reference']['status'])
            if previous is None:kind='reset_or_first'
            elif q['epoch']!=previous['query']['epoch']:kind='epoch_change'
            elif q['initial']!=previous['query']['initial']:kind='initial_change'
            elif identity in seen:kind='exact_repeat'
            elif event_ids==previous['events'] and len(q['history'])>len(previous['query']['history']):kind='history_role_advance'
            elif event_ids>previous['events']:kind='event_set_growth'
            elif event_ids==previous['events']:kind='same_events_other_change'
            else:kind='other_event_change'
            row['transition']=kind
            row['partition_same_as_previous']=None if previous is None or not partition or not previous['partition'] else partition==previous['partition']
            growth='not_growth'
            if kind=='event_set_growth':
                added=[e for e in q['history']+q['proposals'] if e['id'] not in previous['events']]
                if not partition or not previous['partition']:growth='unclassified_structure'
                elif any(sum(set(old)<=set(new) for old in previous['partition'])>1 for new in partition):growth='component_merge'
                elif any(e['parent'] is not None for e in added):growth='local_parent_chain'
                else:
                    old_targets={key for e in previous['query']['history']+previous['query']['proposals'] for key in e['writes']}
                    touched={key for e in added for key in e['writes']}
                    flags=[bool(set(part)&old_targets) for part in partition if set(part)&touched]
                    growth='independent_event_component' if flags and not any(flags) else 'existing_event_component' if flags and all(flags) else 'mixed_components'
            row['growth_class']=growth
            seen.add(identity);previous=dict(query=q,events=event_ids,partition=partition);rows.append(row)
    for name in ['all_records','protocol_main','protocol_control','native']:
        selected=rows if name=='all_records' else [r for r in rows if r['canonical'] and r['group']==name]
        groups[name]=dict(queries=len(selected),transitions=dict(Counter(r['transition'] for r in selected)),
                         growth_classes=dict(Counter(r['growth_class'] for r in selected if r['growth_class']!='not_growth')),
                         **{k:sum(r[k] for r in selected) for k in ['exact_repeat','exact_memo_hit','prefix_hit','regional_hit','cf_hit','cf_event_components','cf_static_components']})
    save(OUT/'opportunities.json',dict(status='pass',records=rows,groups=groups,
         inputs_sha256=sha(source/'inputs.json'),records_sha256=sha(source/'records.jsonl'),
         note='Transitions are metadata descriptions, not a new enablement rule; native mode/version replicas are not independent samples.'))
    print(groups)


if __name__=='__main__':main()
