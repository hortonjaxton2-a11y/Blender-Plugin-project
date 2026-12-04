"""Offline probe of the exact OS3 observed queries; no host or network launch."""
from collections import Counter
from os4_support import *
from os4_search import search,MODES
from os4_verify import coverage
from os3_verify import coverage as previous_coverage


def run():
    source=previous.OUT/'observed/inputs.json';data=read(source)
    out=freeze('observed',dict(entries=data['entries'],sources={**data['sources'],source.relative_to(ROOT).as_posix():sha(source)},
        protocol=(HERE/'OBSERVED_PROTOCOL.md').read_text(encoding='utf-8')))
    rows=[];cache={};uses=[]
    for entry in data['entries']:
        q=entry['query'];k=key(q)
        if k not in cache:
            ref=exact(q);results={m:search(q,m,True) for m in MODES};covered={}
            for m,r in results.items():
                assert (r['status'],r['min_edges'],r['base_label'])==(ref['status'],ref['min_edges'],ref['base_label'])
                if r['status']=='PLANNED':assert equal(bs2.independent(dict(q,edges=q['edges']+r['extra_edges'])),dict(status='SAFE',state=r['state']))
                covered[m]=(previous_coverage if m=='values_staged' else coverage)(q,r['domains'])
            cache[k]=len(rows);rows.append(dict(index=len(rows),query=q,reference=ref,results=results,coverage=covered))
        index=cache[k]
        if 'original' in entry:assert equal(rows[index]['reference']['attempts'][0]['result'],entry['original'])
        uses.append(dict(entry=len(uses),index=index,source=entry['source'],group=entry['group']))
    groups={}
    for scope in ['all','previous_actual','hc2_native']:
        selected=[u for u in uses if scope=='all' or u['source']==scope]
        groups[scope]=dict(calls=len(selected),unique=len({u['index'] for u in selected}),
            base_labels=dict(Counter(rows[u['index']]['reference']['base_label'] for u in selected)),
            domain_calls={m:sum(bool(rows[u['index']]['results'][m]['domains']) for u in selected) for m in MODES},
            head_calls={m:sum(any(d.get('condition',{}).get('head_used',False) for d in rows[u['index']]['results'][m]['domains']) for u in selected) for m in MODES},
            exclusion_calls={m:sum((rows[u['index']]['results'][m]['certificate'] or {}).get('kind') in {'variable_binding_entry_exclusion','conditioned_binding_entry_exclusion'} for u in selected) for m in MODES})
    save(out/'records.json',rows);save(out/'uses.json',uses)
    summary=dict(status='pass',calls=len(uses),unique=len(rows),mode_comparisons=len(rows)*len(MODES),groups=groups,new_host_runs=0,timing=False)
    save(out/'summary.json',summary);print(encode(summary))


if __name__=='__main__':run()
