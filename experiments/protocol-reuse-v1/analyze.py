"""Paired whole-trace descriptive summaries, without treating calls as samples."""
import argparse
from statistics import median

from common import OUT,MODES,read,save,sha
from run import read_rows


def analyze(run_id):
    directory=OUT/run_id;config=read(directory/'inputs.json');summary=read(directory/'summary.json')
    assert summary['status']=='pass'
    data=read(OUT/config['observed']/'inputs.json');cases={c['name']:c for c in data['main']}
    rows=read_rows(directory/'samples.jsonl');lookup={(r['name'],r['repeat'],r['mode']):r for r in rows}
    traces=[]
    for name,case in cases.items():
        item=dict(name=name,kind=case['kind'],nodes=case['nodes'],shape=case['shape'],delivery=case['delivery'],modes={})
        for mode in MODES:
            group=[lookup[(name,r,mode)] for r in range(config['repeats'])]
            item['modes'][mode]=dict(total_ms=median(r['ns'] for r in group)/1e6,detector_ms=median(r['detector_ns'] for r in group)/1e6,
                                     prefix_hits=median(sum(c['reuse']=='prefix' for c in r['calls']) for r in group),
                                     nodes_evaluated=median(sum(c['nodes'] for c in r['calls']) for r in group))
        ratios={}
        for baseline in ['original','full','fresh_partition','regional','exact_memo']:
            for metric in ['ns','detector_ns']:
                ratios['prefix/'+baseline+':'+metric]=median(lookup[(name,r,'prefix')][metric]/lookup[(name,r,baseline)][metric] for r in range(config['repeats']))
        item['paired_ratios']=ratios;traces.append(item)
    groups=[]
    for field in ['kind','nodes','shape','delivery']:
        for value in sorted({c[field] for c in cases.values()},key=str):
            selected=[r for r in traces if r[field]==value]
            groups.append(dict(field=field,value=value,traces=len(selected),
                               paired_ratios={key:median(r['paired_ratios'][key] for r in selected) for key in selected[0]['paired_ratios']}))
    result=dict(status='pass',samples_sha256=sha(directory/'samples.jsonl'),traces=traces,groups=groups,
                medians={key:median(r['paired_ratios'][key] for r in traces) for key in traces[0]['paired_ratios']},
                slower_trace_counts={key:sum(r['paired_ratios'][key]>1 for r in traces) for key in traces[0]['paired_ratios']},
                scope='Median of within-trace paired ratios; descriptive, five repeats, correlated synthetic traces')
    save(directory/'analysis.json',result)
    from common import encode
    print(encode({k:v for k,v in result.items() if k not in {'traces','groups'}}))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);args=parser.parse_args();analyze(args.run_id)
