"""Recompute saved result counts and paired timings; never rerun old benchmarks."""
from collections import Counter,defaultdict
from pathlib import Path
from statistics import median
import sys

from integrity import ROOT,OUT,read,save,sha
sys.path.insert(0,str(ROOT/'experiments/order-search-v4'))
from os4_support import decode,key,equal,read as research_read

SOURCES={}


def data(path):
    p=ROOT/path;SOURCES[path]=sha(p);return research_read(p)


def lines(path):
    p=ROOT/path;SOURCES[path]=sha(p)
    with p.open(encoding='utf-8') as stream:return [decode(s) for s in stream]


def main():
    stages=[];prior=None
    for n in range(1,5):
        base=f'results/order-search-v{n}/'+('2026-11-30' if n==1 else '2026-12-01')
        inputs=data(base+'/validated-initial/inputs.json');summary=data(base+'/validated-initial/summary.json')
        rows=lines(base+'/validated-initial/records.jsonl');modes=list(rows[0]['results'])
        assert len(rows)==len(inputs['unique'])==summary['unique'] and len({key(r['query']) for r in rows})==len(rows)
        assert [r['index'] for r in rows]==list(range(len(rows)))
        for source,mapping in zip(inputs['entries'],inputs['mapping']):
            assert key(source['query'])==key(rows[mapping['unique_index']]['query'])
        assert len(inputs['entries'])==len(inputs['mapping'])==summary['source_entries']
        assert dict(Counter(r['kind'] for r in inputs['entries']))==summary['kinds']
        assert dict(Counter(r['reference']['status'] for r in rows))==summary['statuses']
        assert dict(Counter(r['reference']['base_label'] for r in rows))==summary['base_labels']
        assert len(rows)*4==summary.get('mode_comparisons',summary.get('four_mode_comparisons'))
        assert sum(len(r['reference']['attempts']) for r in rows)==summary['reference_edge_checks']
        assert {m:sum(r['results'][m]['counts']['checks'] for r in rows) for m in modes}==summary['checks_by_mode']
        attempt_count=sum(len(r['results'][m]['attempts']) for r in rows for m in modes)
        assert attempt_count==summary.get('attempt_replay_checks',summary.get('candidate_attempt_replay_checks'))
        for i,r in enumerate(rows):
            assert key(r['query'])==key(inputs['unique'][i]['query'])
            for mode,answer in r['results'].items():
                assert all(answer[k]==r['reference'][k] for k in ['status','base_label','min_edges'])
        current={key(r['query']):r for r in rows};inherited_checks=0
        if prior:
            assert set(prior)<=set(current)
            for k,r in prior.items():
                assert all(r['reference'][f]==current[k]['reference'][f] for f in ['status','base_label','min_edges'])
                inherited_checks+=1
        prior=current
        smt=lines(base+'/validated-initial/smt-records.jsonl');assert len(smt)==summary['smt_unique']
        assert len({key(r['query']) for r in smt})==len(smt)
        smt_uses=data(base+'/validated-initial/smt-uses.json');assert len(smt_uses)==summary['smt_uses']
        assert all(0<=u['index']<len(smt) for u in smt_uses)
        samples=lines(base+'/measured/samples.jsonl');cost=data(base+'/measured/summary.json');paired=data(base+'/measured/paired.json')
        assert len(samples)==cost['samples']==len(rows)*len(modes)*5 and len(paired)==len(rows)
        buckets=defaultdict(list);seen=set()
        for s in samples:
            identity=(s['repeat'],s['index'],s['mode']);assert identity not in seen;seen.add(identity)
            assert 0<=s['repeat']<5 and 0<=s['index']<len(rows) and s['mode'] in modes and s['elapsed_ns']>0
            r=rows[s['index']];assert s['status']==r['reference']['status'] and s['checks']==r['results'][s['mode']]['counts']['checks']
            buckets[s['index'],s['mode']].append(s['elapsed_ns'])
        assert all(len(v)==5 for v in buckets.values())
        for p in paired:
            assert p['median_ns']=={m:median(buckets[p['index'],m]) for m in modes}
            assert p['checks']=={m:rows[p['index']]['results'][m]['counts']['checks'] for m in modes}
        baseline=['naive','dag_unique','rules_staged','values_staged'][n-1]
        ratio_field=['ratios_to_naive','ratios_to_dag','ratios','ratios'][n-1]
        ratio_stat=['paired_ratio_to_naive','paired_ratio_to_dag','paired_ratio','paired_ratio'][n-1]
        slower_stat=['slower_than_naive','slower_than_dag','slower','slower'][n-1]
        for p in paired:
            assert p[ratio_field]=={m:p['median_ns'][m]/p['median_ns'][baseline] for m in modes}
            if n==1:assert p['effects_to_total']==p['median_ns']['effects_gate']/p['median_ns']['total_gate']
            if n==2:
                assert p['rules_to_staged']==p['median_ns']['rules_staged']/p['median_ns']['staged']
                assert p['staged_to_effects']==p['median_ns']['staged']/p['median_ns']['effects_gate']
        for scope_group,expected in cost['groups'].items():
            scope,group=scope_group.split('/') if n>=3 else ('all',scope_group)
            chosen=[p for p in paired if (scope=='all' or p['kind']==scope) and (group=='all' or p['group']==group)]
            for mode,item in expected.items():
                if mode in modes:
                    actual=dict(inputs=len(chosen),median_ms=median(p['median_ns'][mode] for p in chosen)/1e6,
                        checks=sum(p['checks'][mode] for p in chosen))
                    actual[ratio_stat]=median(p[ratio_field][mode] for p in chosen)
                    actual[slower_stat]=sum(p[ratio_field][mode]>1 for p in chosen)
                else:
                    field='effects_to_total' if mode=='effects_vs_total' else mode
                    actual={'paired_ratio' if n==1 else 'ratio':median(p[field] for p in chosen),'slower':sum(p[field]>1 for p in chosen)}
                assert actual==item,(n,scope_group,mode,actual,item)
        stages.append(dict(stage=f'OS{n}',source_entries=len(inputs['entries']),unique=len(rows),comparisons=len(rows)*4,
            inherited_semantics_checked=inherited_checks,timing_samples=len(samples),smt_unique=len(smt),smt_actual=sum(bool(r['result'].get('checks')) for r in smt),
            statuses=summary['statuses'],all_paired_ratios=cost['groups']['all/all' if n>=3 else 'all']))
    base='results/binding-semantics-v2/2026-11-30/validated-fixed'
    rows=lines(base+'/records.jsonl');summary=data(base+'/summary.json');counts=Counter();comparisons=0
    for r in rows:
        counts[r['kind']+':queries']+=1;counts[r['kind']+':'+r['reference']['status']]+=1
        for m,a in r['results'].items():
            assert equal(a,r['reference']);counts[r['kind']+':'+m+':hits']+=bool(a.get('cache_hit'));comparisons+=1
    assert dict(counts)==summary['counts'] and len(rows)==summary['queries'] and comparisons==summary['comparisons']
    hc2=dict(rows=len(rows),unique_inputs=len({key(r['query']) for r in rows}),comparisons=comparisons,
        queries_by_kind={k:v for k,v in counts.items() if k.endswith(':queries')},label_changes=summary['label_changes'])
    base='results/hc2-smt-v1/2026-11-30/validated-initial'
    rows=lines(base+'/records.jsonl');summary=data(base+'/summary.json');actual=sum(bool(r['smt'].get('checks')) for r in rows)
    assert len(rows)==len({key(r['query']) for r in rows})==summary['unique']
    assert dict(Counter(r['reference']['status'] for r in rows))==summary['labels']
    for r in rows:assert equal(r['reference'],r['candidate']) and equal(r['reference'],r['smt'])
    assert actual==summary['solver_case_count'] and len(rows)-actual==summary['not_called']
    hs1=dict(unique=len(rows),actual_smt=actual,early_return=len(rows)-actual,labels=summary['labels'])
    hosts=[]
    for base,count in [('results/host-prefix-v1/2026-11-26/reopened-host',168),('results/binding-semantics-v2/2026-11-30/reopened',48)]:
        summary=data(base+'/summary.json');assert summary['status']=='pass' and summary['files']==count
        versions=[]
        for version in ['blender-4.5.15-windows-x64','blender-5.2.3-windows-x64']:
            execution=data(base+'/'+version+'/execution.json');detail=data(base+'/'+version+'/summary.json')
            assert execution['exit_code']==0 and detail['status']=='pass'
            assert len(detail['records'])==detail['files']==count//2
            for row in detail['records']:assert sha(ROOT/row['path'])==row['sha256']
            versions.append(dict(version=version,exit_code=execution['exit_code'],files=detail['files'],status=detail['status']))
        hosts.append(dict(path=base,files=count,runs=versions))
    result=dict(status='pass',scope='Independent arithmetic and cross-record consistency checks on saved outputs; not a rerun of all historic experiments',
        order_search=stages,hc2=hc2,hs1=hs1,host_reopen_records=hosts,sources=SOURCES,script_sha256=sha(Path(__file__)))
    save(OUT/'accounting.json',result)
    print({k:v for k,v in result.items() if k not in ['sources','host_reopen_records','order_search']})
    print('OS1-4',[(s['unique'],s['timing_samples']) for s in stages])


if __name__=='__main__':main()
