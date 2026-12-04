"""Derive reporting tables without rerunning any experiment."""
from collections import Counter
from statistics import median
from hs_support import *


def main():
    records=[decode(s) for s in (OUT/'validated-initial/records.jsonl').read_text(encoding='utf-8').splitlines()]
    ordering=[decode(s) for s in (OUT/'ordering/records.jsonl').read_text(encoding='utf-8').splitlines()]
    data=dict(validation=read(OUT/'validated-initial/summary.json'),cost=read(OUT/'measured/summary.json'),ordering=read(OUT/'ordering/summary.json'))
    data['new_labels']={kind:dict(Counter(r['smt']['status'] for r in records if r['kind']==kind)) for kind in ['manual_new','generated_new']}
    data['ordering_cost_detail']={}
    for mode in data['ordering']['policies']:
        rows=[r['results'][mode] for r in ordering];conflicts=[r for r in rows if r['base_label']=='CONFLICT']
        data['ordering_cost_detail'][mode]=dict(total_ms=sum(r['planning_ns'] for r in rows)/1e6,
            conflict_median_ms=median(r['planning_ns'] for r in conflicts)/1e6,max_ms=max(r['planning_ns'] for r in rows)/1e6,
            unresolved_checks=sum(r['checks'] for r in rows if r['status']=='UNRESOLVED'))
    data['resolved_examples']=[dict(name=r['name'],extra_edges=r['results']['semantic_min_edges']['extra_edges']) for r in ordering if r['results']['original']['status']!='PLANNED' and r['results']['semantic_min_edges']['status']=='PLANNED']
    save(OUT/'analysis.json',data)


if __name__=='__main__':main()
