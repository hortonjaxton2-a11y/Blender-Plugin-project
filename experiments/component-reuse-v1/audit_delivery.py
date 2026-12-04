"""Reconcile CF1 evidence and costs without reexecuting scientific experiments."""
from collections import Counter
from datetime import datetime,timezone,timedelta
import random
import re
from statistics import median

from shared import ROOT,HERE,OUT,MODES,read,save,sha,digest,encode,decode,equal


def main():
    snapshots=0
    for name in ['validated-fair','measured-fair']:
        folder=OUT/name;lock=read(folder/'plan.lock.json')
        assert read(folder/'summary.json')['status']=='pass' and not (folder/'failure.json').exists()
        assert sha(folder/'inputs.json')==lock['inputs_sha256']
        for source,value in lock['sources'].items():
            assert sha(ROOT/source)==sha(folder/'source-snapshot'/source)==value,(name,source)
            snapshots+=1
    for name in ['validated','measured']:
        folder=OUT/name;lock=read(folder/'plan.lock.json')
        assert read(folder/'summary.json')['status']=='pass' and not (folder/'failure.json').exists()
        assert sha(folder/'inputs.json')==lock['inputs_sha256']
        for source,value in lock['sources'].items():
            assert sha(folder/'source-snapshot'/source)==value
            if source not in {'experiments/component-reuse-v1/cf_cache.py','experiments/component-reuse-v1/PROTOCOL.md'}:
                assert sha(ROOT/source)==value
            snapshots+=1
    assert read(OUT/'validated/inputs.json')==read(OUT/'validated-fair/inputs.json')
    data=read(OUT/'validated-fair/inputs.json');summary=read(OUT/'validated-fair/summary.json')
    rows=[decode(line) for line in (OUT/'validated-fair/records.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(data['streams'])==48 and len(data['negative'])==144 and len(data['regression'])==119
    assert len(rows)==407 and summary['mode_comparisons']==2442 and summary['mismatches']==0
    expected={};counts=Counter();labels=Counter();kinds=Counter();seen=set()
    for row in rows:
        kind=row['kind'];name=row['name'];identity=(kind,name);assert identity not in seen;seen.add(identity)
        kinds[kind]+=1;labels[kind+':'+row['reference']['status']]+=1
        for mode,result in row['results'].items():
            assert equal(row['reference'],result),(kind,name,mode)
            key=kind+':'+mode
            counts[key+':comparisons']+=1;counts[key+':hits']+=int(result.get('cache_hit',False))
            counts[key+':nodes']+=result['work']['nodes_evaluated']
            if result['status']=='SAFE':counts[key+':reused_components']+=sum(c['reused'] for c in result.get('components',[]))
            if mode.startswith('components') and result['cache_reason']=='component_proofs':
                groups=result['components'];nodes=[n for c in groups for n in c['nodes']]
                assert len(nodes)==len(set(nodes)) and set(nodes)==set(row['initial'])
                events=[e for c in groups for e in c['events']]
                assert len(events)==len(set(events)) and set(events)=={e['id'] for e in row['query']['history']+row['query']['proposals']}
                for event in row['query']['history']+row['query']['proposals']:
                    owner=next(c for c in groups if event['id'] in c['events'])
                    assert set(event['writes'])<=set(owner['nodes'])
                if mode=='components_fresh':assert not result['cache_hit'] and not any(c['reused'] for c in groups)
        if kind=='main':expected[name]=row
    assert counts==summary['counts'] and labels==summary['labels'] and kinds=={'main':144,'negative':144,'regression':119}
    assert counts['main:components_cached:hits']==72 and counts['main:components_cached:reused_components']==180
    assert all(counts['main:'+mode+':hits']==0 for mode in ['full','fresh_partition','regional','prefix','components_fresh'])
    for stream in data['streams']:
        for i,q in enumerate(stream['queries']):
            row=expected[stream['name']+':'+str(i)]
            assert row['query']==q and row['initial']==stream['initial']
            if stream['profile']=='connected':assert not row['results']['components_cached']['cache_hit']
    for name,value in data['regression_sources'].items():assert sha(ROOT/name)==value
    guards=read(OUT/'validated-fair/guards.json');assert len(guards)==4
    for row in guards:
        if row['reference'] is not None:assert equal(row['reference'],row['result'])
        else:assert row['name']=='wrong_contract' and row['result']['status']=='UNKNOWN'
    assert [r['result']['status'] for r in guards]==['UNKNOWN','UNKNOWN','UNKNOWN','SAFE']

    timing=OUT/'measured-fair';config=read(timing/'inputs.json');samples=[decode(line) for line in (timing/'samples.jsonl').read_text(encoding='utf-8').splitlines()]
    assert config['inputs_sha256']==sha(OUT/'validated-fair/inputs.json') and config['records_sha256']==sha(OUT/'validated-fair/records.jsonl')
    assert config['repeats']==5 and config['modes']==MODES
    order=[];rng=random.Random(config['order_seed'])
    for stream in data['streams']:
        for repeat in range(5):
            modes=list(MODES);rng.shuffle(modes);order.extend((stream['name'],repeat,mode) for mode in modes)
    assert [(r['stream'],r['repeat'],r['mode']) for r in samples]==order and len(samples)==1440
    for row in samples:
        assert len(row['calls'])==3 and row['ns']==sum(c['ns'] for c in row['calls'])
        for call in row['calls']:
            old=expected[row['stream']+':'+str(call['step'])]['results'][row['mode']]
            assert call['ns']>0 and call['status']==old['status'] and call['hit']==old.get('cache_hit',False)
            assert call['nodes']==old['work']['nodes_evaluated']
            assert call['state_sha256']==digest(old['state'])
            assert call['reused_components']==sum(c['reused'] for c in old.get('components',[]))
    analysis=read(timing/'analysis.json');assert analysis['samples_sha256']==sha(timing/'samples.jsonl')
    lookup={(r['stream'],r['repeat'],r['mode']):r for r in samples}
    for row in analysis['streams']:
        for mode,value in row['ratios'].items():
            assert value==median(lookup[(row['name'],r,'components_cached')]['ns']/lookup[(row['name'],r,mode)]['ns'] for r in range(5))
        for mode,value in row['median_ms'].items():assert value==median(lookup[(row['name'],r,mode)]['ns'] for r in range(5))/1e6
    for mode,value in analysis['medians'].items():
        assert value==median(r['ratios'][mode] for r in analysis['streams'])
        assert analysis['slower_counts'][mode]==sum(r['ratios'][mode]>1 for r in analysis['streams'])
    for group in analysis['groups']:
        selected=[r for r in analysis['streams'] if r['profile']==group['profile']]
        for mode,value in group['ratios'].items():assert value==median(r['ratios'][mode] for r in selected)
    previous_path=ROOT/'results/host-prefix-v1/2026-11-26/delivery-verification.json';previous=read(previous_path)
    for section in ['current_sources','results','blends']:
        for name,value in previous[section].items():assert sha(ROOT/name)==value,('prior host artifact changed',name)
    review_path=ROOT/'.research/verification/2026-11-27-plan-audit.json';review=read(review_path)
    assert review['status']=='pass' and review['unique_files_checked']==320 and not review['differences']
    for item in review['receipts']:assert sha(ROOT/item['path'])==item['sha256']
    plugin=read(ROOT/'dist/CoDesign-0.1.0.manifest.json')
    assert sha(ROOT/'dist'/plugin['archive'])==plugin['sha256']
    for name,value in plugin['files'].items():assert sha(ROOT/'plugin/co_design'/name)==value
    docs=list(HERE.glob('*.md'))+[ROOT/'study/research-progress-2026-11-27-components.md'];links=0
    for doc in docs:
        for target in re.findall(r'\[[^\]]+\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            if '://' in target or target.startswith('#'):continue
            p=(doc.parent/target.split('#')[0]).resolve();assert p.exists() or p==OUT/'delivery-verification.json',(doc,target)
            links+=1
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8')
    result=dict(status='pass',checked_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
                state_revision=int(re.search(r'^- revision：(\d+)$',state,re.M).group(1)),sources_checked=snapshots,links_checked=links,
                streams=48,main_queries=144,new_negative_queries=144,inherited_queries=119,comparisons=2442,guard_checks=4,
                main_hit_queries=72,reused_components=180,stream_mode_repeats=1440,timed_queries=4320,
                previous_host_receipt_sha256=sha(previous_path),prior_review_sha256=sha(review_path),plugin_preserved=True,
                scope='Unchanged contract, independent full reference, fresh-component ablation; no novelty/native/performance-generalization claim',
                current_sources={p.relative_to(ROOT).as_posix():sha(p) for p in list(HERE.glob('*.py'))+docs},
                results={p.relative_to(ROOT).as_posix():sha(p) for run in ['validated','measured','validated-fair','measured-fair'] for p in (OUT/run).glob('*.json*')})
    save(OUT/'delivery-verification.json',result);print(encode({k:v for k,v in result.items() if k not in {'current_sources','results'}}))


if __name__=='__main__':main()
