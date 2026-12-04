"""Reconcile frozen sources, independent comparisons, paired costs and provenance."""
from collections import Counter
from datetime import datetime,timezone,timedelta
import random
import re
from statistics import median

from ib_support import ROOT,HERE,OUT,MODES,read,save,decode,sha,digest,equal,encode


def main():
    snapshots=0
    for name in ['validated','measured','memory']:
        folder=OUT/name;lock=read(folder/'plan.lock.json')
        assert read(folder/'summary.json')['status']=='pass' and not (folder/'failure.json').exists()
        assert sha(folder/'inputs.json')==lock['inputs_sha256']
        for source,value in lock['sources'].items():
            assert sha(ROOT/source)==sha(folder/'source-snapshot'/source)==value,(name,source)
            snapshots+=1
    data=read(OUT/'validated/inputs.json');summary=read(OUT/'validated/summary.json')
    rows=[decode(s) for s in (OUT/'validated/records.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(data['streams'])==72 and len(data['negative'])==108 and len(data['regression'])==407
    assert len(rows)==803 and summary['comparisons']==5621 and summary['mismatches']==0
    for name,value in data['inherited_sources'].items():assert sha(ROOT/name)==value
    labels=Counter();counts=Counter();lookup={}
    for row in rows:
        identity=(row['kind'],row['name']);assert identity not in lookup;lookup[identity]=row
        labels[row['kind']+':'+row['reference']['status']]+=1
        assert set(row['results'])==set(MODES)
        for mode,result in row['results'].items():
            assert equal(result,row['reference'])
            key=row['kind']+':'+mode;counts[key+':comparisons']+=1;counts[key+':hits']+=int(result.get('cache_hit',False))
            for stat,value in result['work'].items():counts[key+':'+stat]+=value
    assert dict(labels)==summary['labels'] and counts==summary['counts']
    for stream in data['streams']:
        for i,q in enumerate(stream['queries']):
            row=lookup[('main',stream['name']+':'+str(i))]
            assert row['query']==q and row['initial']==stream['initial']
    for case in data['negative']:
        row=lookup[('negative',case['name'])];assert row['query']==case['query'] and row['initial']==case['changed_initial']
    for case in data['regression']:
        row=lookup[('regression',case['name'])];assert row['query']==case['query'] and row['initial']==case['initial']
        assert equal(row['reference'],case['reference'])
    guards=read(OUT/'validated/guards.json');assert len(guards)==32
    for row in guards:
        if row['kind']=='layout_capacity':assert row['checks']==70 and row['layouts']==64 and row['status']=='pass'
        elif row['kind'].startswith('kernel:'):assert row['reference']==row['result']
        elif row['reference'] is not None:assert equal(row['reference'],row['result'])
        else:assert row['kind']=='wrong_contract' and row['result']['status']=='UNKNOWN'
    folder=OUT/'measured';config=read(folder/'inputs.json')
    assert config['inputs_sha256']==sha(OUT/'validated/inputs.json') and config['records_sha256']==sha(OUT/'validated/records.jsonl')
    samples=[decode(s) for s in (folder/'samples.jsonl').read_text(encoding='utf-8').splitlines()]
    rng=random.Random(config['order_seed']);order=[]
    for stream in data['streams']:
        for repeat in range(5):
            modes=list(MODES);rng.shuffle(modes);order.extend((stream['name'],repeat,m) for m in modes)
    assert len(samples)==2520 and [(r['stream'],r['repeat'],r['mode']) for r in samples]==order
    timed={}
    for row in samples:
        timed[(row['stream'],row['repeat'],row['mode'])]=row
        assert len(row['calls'])==4 and row['ns']==sum(c['ns'] for c in row['calls'])
        assert row['growth_ns']==sum(c['ns'] for c in row['calls'][:3])
        for c in row['calls']:
            old=lookup[('main',row['stream']+':'+str(c['step']))]['results'][row['mode']]
            assert c['ns']>0 and c['status']==old['status'] and c['work']==old['work'] and c['hit']==old.get('cache_hit',False)
            assert c['state_sha256']==(digest(old['state']) if old['status']=='SAFE' else None)
    analysis=read(folder/'analysis.json');assert analysis['samples_sha256']==sha(folder/'samples.jsonl')
    for row in analysis['streams']:
        for scope,field in [('growth','growth_ns'),('all','ns'),('last',None)]:
            def cost(i,m):
                item=timed[(row['name'],i,m)];return item[field] if field else item['calls'][3]['ns']
            for pair,value in row['ratios'][scope].items():
                a,b=pair.split('/');assert value==median(cost(i,a)/cost(i,b) for i in range(5))
            for mode,value in row['median_ms'][scope].items():assert value==median(cost(i,mode) for i in range(5))/1e6
    for group in analysis['groups']:
        selected=analysis['streams'] if group['by']=='all' else [r for r in analysis['streams'] if r[group['by']]==group['value']]
        assert len(selected)==group['streams']
        for scope in ['growth','all','last']:
            for pair,value in group['ratios'][scope].items():
                assert value==median(r['ratios'][scope][pair] for r in selected)
                assert group['slower'][scope][pair]==sum(r['ratios'][scope][pair]>1 for r in selected)
    memory=read(OUT/'memory/records.json');assert len(memory)==504
    assert read(OUT/'memory/inputs.json')['inputs_sha256']==sha(OUT/'validated/inputs.json')
    assert {(r['stream'],r['mode']) for r in memory}=={(s['name'],m) for s in data['streams'] for m in MODES}
    for row in memory:assert len(row['bytes_after_queries'])==4 and row['max_observed_bytes']==max(row['bytes_after_queries'])
    previous_path=ROOT/'results/component-reuse-v1/2026-11-27/delivery-verification.json';previous=read(previous_path)
    for category in ['current_sources','results']:
        for name,value in previous[category].items():assert sha(ROOT/name)==value,('prior CF1 changed',name)
    papers=read(ROOT/'study/incremental-review-2026-11-27/sources.json')
    for source in papers['sources']:assert sha(ROOT/source['path'])==source['sha256']
    assert len(papers['sources'])==3 and len(papers['visual_pages'])==6
    for name in papers['visual_pages']:assert (ROOT/name).exists()
    plugin=read(ROOT/'dist/CoDesign-0.1.0.manifest.json')
    assert sha(ROOT/'dist'/plugin['archive'])==plugin['sha256']
    for name,value in plugin['files'].items():assert sha(ROOT/'plugin/co_design'/name)==value
    docs=list(HERE.glob('*.md'))+[ROOT/'study/incremental-review-2026-11-27/README.md',ROOT/'study/research-progress-2026-11-27-incremental.md']
    links=0
    for path in docs:
        for target in re.findall(r'\[[^\]]+\]\(([^)]+)\)',path.read_text(encoding='utf-8')):
            if '://' in target or target.startswith('#'):continue
            p=(path.parent/target.split('#')[0]).resolve();assert p.exists() or p==OUT/'delivery-verification.json',(path,target)
            links+=1
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8')
    result=dict(status='pass',checked_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
                state_revision=int(re.search(r'^- revision：(\d+)$',state,re.M).group(1)),snapshots_checked=snapshots,links_checked=links,
                sources=3,new_main_queries=288,new_negative_queries=108,inherited_queries=407,comparisons=5621,guard_records=32,
                timed_flows=2520,timed_queries=10080,untimed_memory_flows=504,plugin_preserved=True,
                prior_cf1_receipt_sha256=sha(previous_path),
                current_sources={p.relative_to(ROOT).as_posix():sha(p) for p in list(HERE.glob('*.py'))+docs},
                results={p.relative_to(ROOT).as_posix():sha(p) for name in ['validated','measured','memory'] for p in (OUT/name).glob('*.json*')},
                literature_sources_sha256=sha(ROOT/'study/incremental-review-2026-11-27/sources.json'),
                scope='Project-owned incremental baselines; no original Adapton/DBSP execution or novelty certification')
    save(OUT/'delivery-verification.json',result)
    print(encode({k:v for k,v in result.items() if k not in ['current_sources','results']}))


if __name__=='__main__':main()
