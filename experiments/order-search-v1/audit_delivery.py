"""Audit frozen OS1 records and links without rerunning the measured algorithms."""
from collections import Counter
from datetime import datetime,timezone,timedelta
from itertools import combinations
from pathlib import Path
import re
from statistics import median
import zipfile
from os_support import *
from search import MODES


def main():
    source_count=0;preserved={}
    for run in ['validated-initial','measured']:
        folder=OUT/run;lock=read(folder/'plan.lock.json')
        assert sha(folder/'inputs.json')==lock['inputs_sha256']
        for p,digest in lock['sources'].items():
            assert sha(ROOT/p)==sha(folder/'source-snapshot'/p)==digest,(run,p)
            source_count+=1
        for p,digest in lock['preserved'].items():assert sha(ROOT/p)==digest,p;preserved[p]=digest
        assert sha(ROOT/lock['dependency']['path'])==lock['dependency']['sha256']
    dependency_files=0
    with zipfile.ZipFile(ROOT/lock['dependency']['path']) as archive:
        for name in archive.namelist():
            if name.startswith('z3/') and not name.endswith('/'):
                assert (ROOT/'tools/research-smt/python'/name).read_bytes()==archive.read(name);dependency_files+=1
    old_receipt=read(hs.OUT/'delivery-verification.json');prior_artifacts=0
    mutable={'.research/STATE.md','study/research-progress-2026-11-24.md'}
    for p,digest in old_receipt['artifacts'].items():
        if p not in mutable:assert sha(ROOT/p)==digest,p;prior_artifacts+=1
    data=read(OUT/'validated-initial/inputs.json');summary=read(OUT/'validated-initial/summary.json')
    rows=[decode(s) for s in (OUT/'validated-initial/records.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(rows)==len(data['unique'])==summary['unique']
    assert len(data['entries'])==len(data['mapping'])==summary['source_entries']
    assert len({key(r['query']) for r in data['entries']})==len(rows)
    for row,mapping in zip(data['entries'],data['mapping']):
        assert row['name']==mapping['name'] and row['kind']==mapping['kind']
        assert key(row['query'])==key(rows[mapping['unique_index']]['query'])
        if 'expected' in row:
            ref=rows[mapping['unique_index']]['reference'];assert (ref['status'],ref['min_edges'])==(row['expected']['status'],row['expected']['min_edges'])
    for p,digest in data['sources'].items():assert sha(ROOT/p)==digest
    reference_checks=0;candidate_checks=0
    for i,(row,input_row) in enumerate(zip(rows,data['unique'])):
        assert row['index']==i and key(row['query'])==key(input_row['query'])
        ref=row['reference'];attempts=ref['attempts'];reference_checks+=len(attempts)
        if ref['base_label']=='CONFLICT':
            q=row['query'];ids=[e['id'] for e in q['proposals']];options=[[a,b] for a in ids for b in ids if a!=b and [a,b] not in q['edges']]
            upper=ref['min_edges']-1 if ref['status']=='PLANNED' else len(options)
            tested={tuple(tuple(e) for e in r['extra_edges']) for r in attempts}
            for n in range(1,upper+1):assert all(tuple(tuple(e) for e in c) in tested for c in combinations(options,n))
            if ref['status']=='UNRESOLVED':assert all(r['result']['status']!='SAFE' for r in attempts)
            else:assert all(r['result']['status']!='SAFE' for r in attempts[:-1])
        for m,r in row['results'].items():
            assert (r['status'],r['min_edges'],r['base_label'])==(ref['status'],ref['min_edges'],ref['base_label'])
            assert r['counts']['checks']==len(r['attempts']);candidate_checks+=len(r['attempts'])
            if r['status']=='PLANNED':assert len(r['extra_edges'])==r['min_edges']
            if r['certificate']:assert row['total_orders'] and all(t['result']['status']=='CONFLICT' for t in row['total_orders'])
    assert reference_checks==summary['reference_edge_checks'] and candidate_checks==summary['candidate_attempt_replay_checks']
    assert summary['statuses']==dict(Counter(r['reference']['status'] for r in rows))
    assert summary['checks_by_mode']=={m:sum(r['results'][m]['counts']['checks'] for r in rows) for m in MODES}
    smt=[decode(s) for s in (OUT/'validated-initial/smt-records.jsonl').read_text(encoding='utf-8').splitlines()];uses=read(OUT/'validated-initial/smt-uses.json')
    assert len(smt)==summary['smt_unique'] and len(uses)==summary['smt_uses']
    assert len({key(s['query']) for s in smt})==len(smt) and {u['index'] for u in uses}==set(range(len(smt)))
    for use in uses:
        r=rows[use['case']];s=smt[use['index']];assert s['index']==use['index'];q=r['query']
        if use['role']=='total_order':
            t=next(t for t in r['total_orders'] if t['smt_index']==use['index']);expected=t['result'];edges=q['edges']+t['extra_edges']
        elif use['role']=='base':expected=r['reference']['attempts'][0]['result'];edges=q['edges']
        else:
            chosen=r['results'][use['role']];assert chosen['status']=='PLANNED';expected=dict(status='SAFE',state=chosen['state']);edges=q['edges']+chosen['extra_edges']
        assert key(s['query'])==key(dict(q,edges=edges)) and equal(s['result'],expected)
    certs=read(OUT/'validated-initial/certificates.json');assert len(certs)==summary['certificate_count']
    assert all(c['verification']['status']=='pass' for c in certs)
    assert read(OUT/'validated-initial/closure-guards.json')==dict(status='pass',graph_cases=256)
    measured=read(OUT/'measured/inputs.json');cost=read(OUT/'measured/summary.json');paired=read(OUT/'measured/paired.json')
    samples=[decode(s) for s in (OUT/'measured/samples.jsonl').read_text(encoding='utf-8').splitlines()]
    assert measured['cases']==data['unique'] and measured['validation_sha256']==sha(OUT/'validated-initial/summary.json')
    assert len(samples)==len(rows)*4*5==cost['samples'];assert len({(s['index'],s['mode'],s['repeat']) for s in samples})==len(samples)
    for s in samples:
        expected=rows[s['index']]['results'][s['mode']]
        assert s['status']==expected['status'] and s['checks']==expected['counts']['checks']
    for p in paired:
        for m in MODES:
            assert p['median_ns'][m]==median(s['elapsed_ns'] for s in samples if s['index']==p['index'] and s['mode']==m)
            assert p['ratios_to_naive'][m]==p['median_ns'][m]/p['median_ns']['naive']
        assert p['effects_to_total']==p['median_ns']['effects_gate']/p['median_ns']['total_gate']
    for group,values in cost['groups'].items():
        selected=[p for p in paired if group=='all' or p['group']==group]
        for m in MODES:
            expected=dict(inputs=len(selected),median_ms=median(p['median_ns'][m] for p in selected)/1e6,
                paired_ratio_to_naive=median(p['ratios_to_naive'][m] for p in selected),slower_than_naive=sum(p['ratios_to_naive'][m]>1 for p in selected),checks=sum(p['checks'][m] for p in selected))
            assert values[m]==expected
        assert values['effects_vs_total']==dict(paired_ratio=median(p['effects_to_total'] for p in selected),slower=sum(p['effects_to_total']>1 for p in selected))
    analysis=read(OUT/'analysis.json');assert analysis['validation']==summary and analysis['cost']==cost
    assert len(analysis['remaining_without_effect_certificate'])==summary['statuses']['UNRESOLVED']-len(certs)
    documents=[HERE/'README.md',HERE/'PROTOCOL.md',HERE/'PROOF_NOTES.md',ROOT/'study/research-progress-2026-11-30-order-search.md']
    links=[];receipt=OUT/'delivery-verification.json'
    for doc in documents:
        for target in re.findall(r'\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            target=target.split('#')[0]
            if not target or '://' in target:continue
            path=(doc.parent/target).resolve()
            if path!=receipt:assert path.exists(),(doc,target)
            links.append(dict(document=doc.relative_to(ROOT).as_posix(),target=target))
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8');assert '- revision：38' in state and 'research-progress-2026-11-30-order-search.md' in state
    files=[p for run in ['validated-initial','measured'] for p in (OUT/run).rglob('*') if p.is_file() and 'source-snapshot' not in p.parts]
    files+=documents+list(HERE.glob('*.py'))+[OUT/'analysis.json',ROOT/'.research/STATE.md',ROOT/'study/research-progress-2026-11-24.md']
    result=dict(status='pass',created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),state_revision=38,source_snapshots=source_count,
        preserved_prior_artifacts=prior_artifacts,dependency_files=dependency_files,inputs=len(rows),mode_comparisons=len(rows)*4,reference_edge_checks=reference_checks,
        candidate_attempt_replay_checks=candidate_checks,smt_inputs=len(smt),smt_uses=len(uses),certificates=len(certs),graph_guards=256,timed_calls=len(samples),local_links=len(links),
        preserved=preserved,artifacts={p.relative_to(ROOT).as_posix():sha(p) for p in files},links=links)
    save(receipt,result);assert read(receipt)['status']=='pass';print(encode({k:v for k,v in result.items() if k not in {'preserved','artifacts','links'}}))


if __name__=='__main__':main()
