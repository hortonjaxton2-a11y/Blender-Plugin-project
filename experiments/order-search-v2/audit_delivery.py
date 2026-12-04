"""Reconcile frozen artifacts, candidate coverage, SMT uses and paired timings."""
from collections import Counter
from datetime import datetime,timezone,timedelta
from itertools import combinations
import re
from statistics import median
import zipfile
from os2_support import *
from staged import MODES


def main():
    snapshots=0;preserved={}
    for run in ['reduced','validated-initial','measured']:
        folder=OUT/run;lock=read(folder/'plan.lock.json');assert sha(folder/'inputs.json')==lock['inputs_sha256']
        for p,digest in lock['sources'].items():
            assert sha(ROOT/p)==sha(folder/'source-snapshot'/p)==digest,(run,p);snapshots+=1
        for p,digest in lock['preserved'].items():assert sha(ROOT/p)==digest,p;preserved[p]=digest
        assert sha(ROOT/lock['dependency']['path'])==lock['dependency']['sha256']
    dependency_files=0
    with zipfile.ZipFile(ROOT/lock['dependency']['path']) as archive:
        for name in archive.namelist():
            if name.startswith('z3/') and not name.endswith('/'):
                assert (ROOT/'tools/research-smt/python'/name).read_bytes()==archive.read(name);dependency_files+=1
    old_receipt=read(old.OUT/'delivery-verification.json');prior=0
    for p,digest in old_receipt['artifacts'].items():
        if p not in {'.research/STATE.md','study/research-progress-2026-11-24.md'}:assert sha(ROOT/p)==digest,p;prior+=1
    reduced=[decode(s) for s in (OUT/'reduced/records.jsonl').read_text(encoding='utf-8').splitlines()];rs=read(OUT/'reduced/summary.json')
    assert len(reduced)==rs['source_cases'] and sum(len(r['trace']) for r in reduced)==rs['deletion_trials']
    assert sum(len(r['changes']) for r in reduced)==rs['accepted_deletions']
    assert sum(len(r['total_orders']) for r in reduced)==rs['smt_total_order_checks']
    for r in reduced:
        current=r['original'];last_accept=-1
        for i,t in enumerate(r['trace']):
            assert t['keep']==(t['status']=='UNRESOLVED' and t['base_label']=='CONFLICT')
            if t['keep']:current=t['query'];last_accept=i
        assert current==r['reduced'] and len(r['trace'])-last_accept-1==r['terminal_deletions']
        assert r['total_orders'] and all(equal(t['smt'],t['result']) and t['smt']['status']=='CONFLICT' for t in r['total_orders'])
    data=read(OUT/'validated-initial/inputs.json');summary=read(OUT/'validated-initial/summary.json')
    rows=[decode(s) for s in (OUT/'validated-initial/records.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(rows)==len(data['unique'])==summary['unique'] and len(data['entries'])==len(data['mapping'])==summary['source_entries']
    assert len({key(r['query']) for r in data['entries']})==len(rows)
    for entry,m in zip(data['entries'],data['mapping']):
        assert (entry['kind'],entry['name'])==(m['kind'],m['name'])
        assert key(entry['query'])==key(rows[m['unique_index']]['query'])
        if 'expected' in entry:
            ref=rows[m['unique_index']]['reference'];assert (ref['status'],ref['min_edges'])==(entry['expected']['status'],entry['expected']['min_edges'])
    for p,digest in data['sources'].items():assert sha(ROOT/p)==digest
    reference_checks=0;attempts=0;prunes=0
    for i,(row,source) in enumerate(zip(rows,data['unique'])):
        assert row['index']==i and key(row['query'])==key(source['query']);ref=row['reference'];reference_checks+=len(ref['attempts'])
        if ref['base_label']=='CONFLICT':
            q=row['query'];ids=[e['id'] for e in q['proposals']];options=[[a,b] for a in ids for b in ids if a!=b and [a,b] not in q['edges']]
            tested={tuple(tuple(e) for e in a['extra_edges']) for a in ref['attempts']}
            upper=ref['min_edges']-1 if ref['status']=='PLANNED' else len(options)
            for n in range(1,upper+1):assert all(tuple(tuple(e) for e in c) in tested for c in combinations(options,n))
            prior_attempts=ref['attempts'][:-1] if ref['status']=='PLANNED' else ref['attempts']
            assert all(a['result']['status']!='SAFE' for a in prior_attempts)
        for mode,r in row['results'].items():
            assert (r['status'],r['min_edges'],r['base_label'])==(ref['status'],ref['min_edges'],ref['base_label'])
            assert r['counts']['checks']==len(r['attempts']);attempts+=len(r['attempts'])
            for s in r.get('skipped',[]):assert s['reference']['status']=='CONFLICT';prunes+=1
            if r['certificate']:assert row['total_orders'] and all(t['result']['status']=='CONFLICT' for t in row['total_orders'])
    assert reference_checks==summary['reference_edge_checks'] and attempts==summary['attempt_replay_checks'] and prunes==summary['necessary_prune_checks']
    assert summary['statuses']==dict(Counter(r['reference']['status'] for r in rows))
    assert summary['checks_by_mode']=={m:sum(r['results'][m]['counts']['checks'] for r in rows) for m in MODES}
    proofs=read(OUT/'validated-initial/proof-checks.json');assert sum(r['verification']['necessary_reverse_checks'] for r in proofs)==summary['necessary_reverse_checks']
    assert all(r['verification'].get('certificate',{}).get('status','pass')=='pass' for r in proofs)
    smt=[decode(s) for s in (OUT/'validated-initial/smt-records.jsonl').read_text(encoding='utf-8').splitlines()];uses=read(OUT/'validated-initial/smt-uses.json')
    assert len(smt)==summary['smt_unique'] and len(uses)==summary['smt_uses'] and len({key(s['query']) for s in smt})==len(smt)
    assert {u['index'] for u in uses}==set(range(len(smt)))
    for use in uses:
        row=rows[use['case']];s=smt[use['index']];q=row['query'];assert s['index']==use['index']
        if use['role']=='total_order':
            t=next(t for t in row['total_orders'] if t['smt_index']==use['index']);expected=t['result'];edges=q['edges']+t['extra_edges']
        elif use['role']=='base':expected=row['reference']['attempts'][0]['result'];edges=q['edges']
        else:
            selected=row['results'][use['role']];assert selected['status']=='PLANNED';expected=dict(status='SAFE',state=selected['state']);edges=q['edges']+selected['extra_edges']
        assert key(s['query'])==key(dict(q,edges=edges)) and equal(s['result'],expected)
    measured=read(OUT/'measured/inputs.json');cost=read(OUT/'measured/summary.json');paired=read(OUT/'measured/paired.json')
    samples=[decode(s) for s in (OUT/'measured/samples.jsonl').read_text(encoding='utf-8').splitlines()]
    assert measured['cases']==data['unique'] and measured['validation_sha256']==sha(OUT/'validated-initial/summary.json')
    assert len(samples)==len(rows)*4*5==cost['samples'] and len({(s['index'],s['mode'],s['repeat']) for s in samples})==len(samples)
    for s in samples:
        expected=rows[s['index']]['results'][s['mode']];assert s['status']==expected['status'] and s['checks']==expected['counts']['checks']
    for p in paired:
        for m in MODES:
            assert p['median_ns'][m]==median(s['elapsed_ns'] for s in samples if s['index']==p['index'] and s['mode']==m)
            assert p['ratios_to_dag'][m]==p['median_ns'][m]/p['median_ns']['dag_unique']
        assert p['staged_to_effects']==p['median_ns']['staged']/p['median_ns']['effects_gate'] and p['rules_to_staged']==p['median_ns']['rules_staged']/p['median_ns']['staged']
    for group,values in cost['groups'].items():
        selected=[p for p in paired if group=='all' or p['group']==group]
        for m in MODES:
            expected=dict(inputs=len(selected),median_ms=median(p['median_ns'][m] for p in selected)/1e6,paired_ratio_to_dag=median(p['ratios_to_dag'][m] for p in selected),
                slower_than_dag=sum(p['ratios_to_dag'][m]>1 for p in selected),checks=sum(p['checks'][m] for p in selected));assert values[m]==expected
        for comp in ['staged_to_effects','rules_to_staged']:assert values[comp]==dict(ratio=median(p[comp] for p in selected),slower=sum(p[comp]>1 for p in selected))
    analysis=read(OUT/'analysis.json');assert analysis['validation']==summary and analysis['cost']==cost and analysis['reduction']==rs
    diagnostic=read(OUT/'reduced-rule-checks.json');assert len(diagnostic)==len(reduced)
    for d in diagnostic:assert d['reference']['status']==d['result']['status']=='UNRESOLVED'
    documents=[HERE/'README.md',HERE/'PROTOCOL.md',HERE/'PROOF_NOTES.md',ROOT/'study/research-progress-2026-12-01-order-search.md'];receipt=OUT/'delivery-verification.json';links=[]
    for doc in documents:
        for target in re.findall(r'\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            target=target.split('#')[0]
            if not target or '://' in target:continue
            path=(doc.parent/target).resolve()
            if path!=receipt:assert path.exists(),(doc,target)
            links.append(dict(document=doc.relative_to(ROOT).as_posix(),target=target))
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8');assert '- revision：41' in state and 'research-progress-2026-12-01-order-search.md' in state and 'PCOMP1' in state
    files=[p for run in ['reduced','validated-initial','measured'] for p in (OUT/run).rglob('*') if p.is_file() and 'source-snapshot' not in p.parts]
    files+=documents+list(HERE.glob('*.py'))+[OUT/'analysis.json',OUT/'reduced-rule-checks.json',ROOT/'.research/STATE.md',ROOT/'study/research-progress-2026-11-24.md']
    result=dict(status='pass',created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),state_revision=41,source_snapshots=snapshots,
        prior_artifacts_preserved=prior,dependency_files=dependency_files,reduced_inputs=len(reduced),reduction_trials=rs['deletion_trials'],inputs=len(rows),mode_comparisons=len(rows)*4,
        reference_edge_checks=reference_checks,attempt_replay_checks=attempts,necessary_prune_checks=prunes,necessary_reverse_checks=summary['necessary_reverse_checks'],
        smt_inputs=len(smt),smt_uses=len(uses),timed_calls=len(samples),local_links=len(links),preserved=preserved,artifacts={p.relative_to(ROOT).as_posix():sha(p) for p in files},links=links)
    save(receipt,result);assert read(receipt)['status']=='pass';print(encode({k:v for k,v in result.items() if k not in {'preserved','artifacts','links'}}))


if __name__=='__main__':main()
