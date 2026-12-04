"""Offline opportunity probe on recorded queries, not a new host execution."""
from collections import Counter
from os3_support import *
from os3_search import search,MODES
from os3_verify import coverage


def run():
    source=bs2.OUT/'validated-fixed/inputs.json';data=read(source);entries=[];sources={source.relative_to(ROOT).as_posix():sha(source)}
    for t in data['traces']:
        for i,c in enumerate(t['calls']):
            entries.append(dict(source='previous_actual',group=t['group'],name=t['name'],call=i,query=c['query'],provenance=c['provenance']))
    for file in sorted((bs2.OUT/'native').glob('*/summary.json')):
        sources[file.relative_to(ROOT).as_posix()]=sha(file)
        for s in read(file)['sessions']:
            for i,c in enumerate(s['calls']):
                entries.append(dict(source='hc2_native',group=file.parent.name,name=s['name'],mode=s['mode'],call=i,query=c['query'],original=c['result']))
    out=freeze('observed',dict(entries=entries,sources=sources,protocol=(HERE/'OBSERVED_PROTOCOL.md').read_text(encoding='utf-8')))
    rows=[];cache={};uses=[]
    for entry in entries:
        q=entry['query'];k=key(q)
        if k not in cache:
            ref=exact(q);results={m:search(q,m,True) for m in MODES}
            for m,r in results.items():
                assert (r['status'],r['min_edges'],r['base_label'])==(ref['status'],ref['min_edges'],ref['base_label'])
                if r['status']=='PLANNED':assert equal(bs2.independent(dict(q,edges=q['edges']+r['extra_edges'])),dict(status='SAFE',state=r['state']))
                if m!='rules_staged':coverage(q,r['domains'])
            cache[k]=len(rows);rows.append(dict(index=len(rows),query=q,reference=ref,results=results))
        index=cache[k];record=rows[index]
        if 'original' in entry:assert equal(record['reference']['attempts'][0]['result'],entry['original'])
        uses.append(dict(entry=len(uses),index=index,source=entry['source'],group=entry['group']))
    groups={}
    for scope in ['all','previous_actual','hc2_native']:
        selected=[u for u in uses if scope=='all' or u['source']==scope]
        groups[scope]=dict(calls=len(selected),unique=len({u['index'] for u in selected}),
            base_labels=dict(Counter(rows[u['index']]['reference']['base_label'] for u in selected)),
            domain_calls={m:sum(bool(rows[u['index']]['results'][m].get('domains')) for u in selected) for m in MODES},
            c5_calls={m:sum((rows[u['index']]['results'][m]['certificate'] or {}).get('kind')=='variable_binding_entry_exclusion' for u in selected) for m in MODES})
    save(out/'records.json',rows);save(out/'uses.json',uses)
    summary=dict(status='pass',calls=len(entries),unique=len(rows),mode_comparisons=len(rows)*len(MODES),groups=groups,new_host_runs=0,timing=False)
    save(out/'summary.json',summary);print(encode(summary))


if __name__=='__main__':run()
