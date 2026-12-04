"""Audit the explicitly post-hoc whole-query memoization control."""
from collections import Counter
from datetime import datetime,timezone,timedelta
import random
from statistics import median

from ib_support import ROOT,HERE,OUT,read,save,decode,sha,digest,equal,encode


def main():
    folder=OUT/'memo-control';config=read(folder/'inputs.json');summary=read(folder/'summary.json');lock=read(folder/'plan.lock.json')
    assert summary['status']=='pass' and not (folder/'failure.json').exists() and config['posthoc']
    assert config['protocol']==(HERE/'MEMO_CONTROL.md').read_text(encoding='utf-8')
    assert sha(folder/'inputs.json')==lock['inputs_sha256']
    for name,value in lock['sources'].items():assert sha(ROOT/name)==sha(folder/'source-snapshot'/name)==value,name
    source=OUT/'validated'
    assert config['inputs_sha256']==sha(source/'inputs.json') and config['records_sha256']==sha(source/'records.jsonl')
    data=read(source/'inputs.json');old={(r['kind'],r['name']):r for r in [decode(s) for s in (source/'records.jsonl').read_text(encoding='utf-8').splitlines()]}
    checks=read(folder/'checks.json');assert len(checks)==803 and len({(r['kind'],r['name']) for r in checks})==803
    for row in checks:
        assert equal(row['reference'],old[(row['kind'],row['name'])]['reference']) and equal(row['result'],row['reference'])
    assert dict(Counter(r['reference']['status'] for r in checks))==summary['labels']
    guards=read(folder/'guards.json');assert len(guards)==4
    assert [r['result']['status'] for r in guards]==['UNKNOWN','UNKNOWN','SAFE','UNKNOWN']
    samples=[decode(s) for s in (folder/'samples.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(samples)==1080 and summary['timed_queries']==4320
    rng=random.Random(config['order_seed']);order=[]
    for stream in data['streams']:
        for repeat in range(5):
            modes=list(config['modes']);rng.shuffle(modes);order.extend((stream['name'],repeat,m) for m in modes)
    assert [(r['stream'],r['repeat'],r['mode']) for r in samples]==order
    lookup={(r['stream'],r['repeat'],r['mode']):r for r in samples}
    for row in samples:
        assert len(row['calls'])==4 and row['growth_ns']==sum(c['ns'] for c in row['calls'][:3]) and row['ns']==sum(c['ns'] for c in row['calls'])
        for i,c in enumerate(row['calls']):
            ref=old[('main',row['stream']+':'+str(i))]['reference']
            assert c['ns']>0 and c['status']==ref['status']
            assert c['state_sha256']==(digest(ref['state']) if ref['status']=='SAFE' else None)
    analysis=read(folder/'analysis.json');assert analysis['samples_sha256']==sha(folder/'samples.jsonl')
    for row in analysis['streams']:
        for scope,field in [('growth','growth_ns'),('all','ns'),('last',None)]:
            def cost(i,m):
                item=lookup[(row['name'],i,m)];return item[field] if field else item['calls'][3]['ns']
            for pair,value in row['ratios'][scope].items():
                a,b=pair.split('/');assert value==median(cost(i,a)/cost(i,b) for i in range(5))
    for scope,values in analysis['medians'].items():
        for pair,value in values.items():
            assert value==median(r['ratios'][scope][pair] for r in analysis['streams'])
            assert analysis['slower'][scope][pair]==sum(r['ratios'][scope][pair]>1 for r in analysis['streams'])
    prior=read(OUT/'delivery-verification.json');assert prior['status']=='pass'
    result=dict(status='pass',checked_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),state_revision=prior['state_revision'],
                independent_new_inputs=0,additional_mode_comparisons=803,interface_guards=4,timed_flows=1080,timed_queries=4320,
                frozen_sources=len(lock['sources']),main_receipt_sha256=sha(OUT/'delivery-verification.json'),
                audit_source_sha256=sha(HERE/'audit_memo.py'),
                results={p.relative_to(ROOT).as_posix():sha(p) for p in folder.glob('*.json*')},
                scope='Post-main attribution only; stored independent oracle results; separate paired timing session')
    save(OUT/'memo-control-verification.json',result)
    print(encode({k:v for k,v in result.items() if k!='results'}))


if __name__=='__main__':main()
