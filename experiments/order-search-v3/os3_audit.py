"""Reconcile locked code, raw results, independent checks, costs, and handoff."""
from collections import Counter,defaultdict
from datetime import datetime,timezone,timedelta
from itertools import combinations
import platform
import re
from statistics import median
import sys
import zipfile
from os3_support import *
from os3_search import MODES
from os3_verify import committed,coverage,contains


def main():
    runs=['reduced-protected','validated-initial','measured','observed'];snapshots=0;preserved={}
    for run in runs:
        folder=OUT/run;lock=read(folder/'plan.lock.json');assert sha(folder/'inputs.json')==lock['inputs_sha256']
        assert not (folder/'failure.json').exists()
        for p,digest in lock['sources'].items():
            assert sha(ROOT/p)==sha(folder/'source-snapshot'/p)==digest,(run,p);snapshots+=1
        for p,digest in lock['preserved'].items():assert sha(ROOT/p)==digest,p;preserved[p]=digest
        assert sha(ROOT/lock['dependency']['path'])==lock['dependency']['sha256']
    dependency_files=0
    with zipfile.ZipFile(ROOT/lock['dependency']['path']) as archive:
        for name in archive.namelist():
            if name.startswith('z3/') and not name.endswith('/'):
                assert (ROOT/'tools/research-smt/python'/name).read_bytes()==archive.read(name);dependency_files+=1
    prior=read(previous.OUT/'delivery-verification.json');prior_count=0
    for p,digest in prior['artifacts'].items():
        if p not in {'.research/STATE.md','study/research-progress-2026-11-24.md'}:assert sha(ROOT/p)==digest,p;prior_count+=1
    reduced=[decode(s) for s in (OUT/'reduced-protected/records.jsonl').read_text(encoding='utf-8').splitlines()];rs=read(OUT/'reduced-protected/summary.json')
    assert len(reduced)==rs['cases']==25
    assert sum(len(r['trace']) for r in reduced)==rs['deletion_trials']
    assert sum(len(r['changes']) for r in reduced)==rs['accepted_deletions']
    assert sum(not t['past_preserved'] for r in reduced for t in r['trace'])==rs['protected_rejections']
    assert sum(len(r['total_orders']) for r in reduced)==rs['smt_total_order_checks']
    for r in reduced:
        current=r['original'];last=-1;assert committed(current)
        for i,t in enumerate(r['trace']):
            assert committed(t['query'])==t['past_preserved']
            assert t['keep']==(t['past_preserved'] and t['status']=='UNRESOLVED' and t['base_label']=='CONFLICT')
            if t['keep']:current=t['query'];last=i
        assert current==r['reduced'] and committed(current) and len(r['trace'])-last-1==r['terminal_deletions']
        assert exact(current)['status']=='UNRESOLVED'
        assert all(equal(t['smt'],t['result']) and t['smt']['status']=='CONFLICT' for t in r['total_orders'])
    data=read(OUT/'validated-initial/inputs.json');summary=read(OUT/'validated-initial/summary.json')
    rows=[decode(s) for s in (OUT/'validated-initial/records.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(rows)==len(data['unique'])==summary['unique'] and len(data['entries'])==len(data['mapping'])==summary['source_entries']
    assert len({key(r['query']) for r in data['entries']})==len(rows)
    for entry,m in zip(data['entries'],data['mapping']):
        assert key(entry['query'])==key(rows[m['unique_index']]['query']) and (entry['kind'],entry['name'])==(m['kind'],m['name'])
        if 'expected' in entry:
            ref=rows[m['unique_index']]['reference'];assert (ref['status'],ref['min_edges'])==(entry['expected']['status'],entry['expected']['min_edges'])
    for p,digest in data['sources'].items():assert sha(ROOT/p)==digest
    for i,row in enumerate(rows):
        assert row['index']==i and key(row['query'])==key(data['unique'][i]['query']);ref=row['reference']
        if ref['base_label']=='CONFLICT':
            q=row['query'];ids=[e['id'] for e in q['proposals']];options=[[a,b] for a in ids for b in ids if a!=b and [a,b] not in q['edges']]
            tested={tuple(tuple(e) for e in a['extra_edges']) for a in ref['attempts']};upper=ref['min_edges']-1 if ref['status']=='PLANNED' else len(options)
            for n in range(1,upper+1):assert all(tuple(tuple(e) for e in c) in tested for c in combinations(options,n))
        for mode,r in row['results'].items():
            assert (r['status'],r['min_edges'],r['base_label'])==(ref['status'],ref['min_edges'],ref['base_label'])
            assert r['counts']['checks']==len(r['attempts'])
            assert all(s['reference']['status']=='CONFLICT' for s in r.get('skipped',[]))
            if r['certificate']:assert row['total_orders'] and all(t['result']['status']=='CONFLICT' for t in row['total_orders'])
            if mode!='rules_staged':assert coverage(row['query'],r['domains'])==row['domain_checks'][mode]
            cert=r['certificate']
            if cert and cert['kind']=='variable_binding_entry_exclusion':assert not contains(cert,cert['assignment'])
    assert sum(len(r['reference']['attempts']) for r in rows)==summary['reference_edge_checks']
    assert sum(len(s['attempts']) for r in rows for s in r['results'].values())==summary['attempt_replay_checks']
    assert sum(len(s.get('skipped',[])) for r in rows for s in r['results'].values())==summary['necessary_prune_checks']
    assert summary['statuses']==dict(Counter(r['reference']['status'] for r in rows))
    assert summary['checks_by_mode']=={m:sum(r['results'][m]['counts']['checks'] for r in rows) for m in MODES}
    for field in ['node_checks','entry_checks']:assert sum(c[field] for r in rows for c in r['domain_checks'].values())==summary['domain_'+field]
    proofs=read(OUT/'validated-initial/proof-checks.json');assert sum(p['verification']['necessary_reverse_checks'] for p in proofs)==summary['necessary_reverse_checks']
    smt=[decode(s) for s in (OUT/'validated-initial/smt-records.jsonl').read_text(encoding='utf-8').splitlines()];uses=read(OUT/'validated-initial/smt-uses.json')
    assert len(smt)==summary['smt_unique'] and len(uses)==summary['smt_uses'] and len({key(s['query']) for s in smt})==len(smt)
    assert {u['index'] for u in uses}==set(range(len(smt)))
    for use in uses:
        row=rows[use['case']];s=smt[use['index']];q=row['query'];assert s['index']==use['index']
        if use['role']=='total_order':
            t=next(t for t in row['total_orders'] if t['smt_index']==use['index']);expected=t['result'];edges=q['edges']+t['extra_edges']
        elif use['role']=='base':expected=row['reference']['attempts'][0]['result'];edges=q['edges']
        else:
            chosen=row['results'][use['role']];assert chosen['status']=='PLANNED';expected=dict(status='SAFE',state=chosen['state']);edges=q['edges']+chosen['extra_edges']
        assert key(s['query'])==key(dict(q,edges=edges)) and equal(s['result'],expected)
    measured=read(OUT/'measured/inputs.json');cost=read(OUT/'measured/summary.json');paired=read(OUT/'measured/paired.json')
    samples=[decode(s) for s in (OUT/'measured/samples.jsonl').read_text(encoding='utf-8').splitlines()];buckets=defaultdict(list)
    assert measured['cases']==data['unique'] and measured['validation_sha256']==sha(OUT/'validated-initial/summary.json')
    assert len(samples)==len(rows)*4*5==cost['samples'] and len({(s['index'],s['mode'],s['repeat']) for s in samples})==len(samples)
    for s in samples:
        r=rows[s['index']]['results'][s['mode']];assert s['status']==r['status'] and s['checks']==r['counts']['checks'];buckets[s['index'],s['mode']].append(s['elapsed_ns'])
    for p in paired:
        for m in MODES:
            assert p['median_ns'][m]==median(buckets[p['index'],m]);assert p['ratios'][m]==p['median_ns'][m]/p['median_ns']['rules_staged']
    for label,values in cost['groups'].items():
        scope,g=label.split('/');selected=[p for p in paired if (scope=='all' or p['kind']==scope) and (g=='all' or p['group']==g)]
        for m in MODES:assert values[m]==dict(inputs=len(selected),median_ms=median(p['median_ns'][m] for p in selected)/1e6,
            paired_ratio=median(p['ratios'][m] for p in selected),slower=sum(p['ratios'][m]>1 for p in selected),checks=sum(p['checks'][m] for p in selected))
    observed=read(OUT/'observed/inputs.json');observed_rows=read(OUT/'observed/records.json');observed_uses=read(OUT/'observed/uses.json');os=read(OUT/'observed/summary.json')
    assert len(observed['entries'])==len(observed_uses)==os['calls'] and len(observed_rows)==os['unique']==len({key(e['query']) for e in observed['entries']})
    for p,digest in observed['sources'].items():assert sha(ROOT/p)==digest
    for entry,use in zip(observed['entries'],observed_uses):assert key(entry['query'])==key(observed_rows[use['index']]['query'])
    for row in observed_rows:
        ref=row['reference']
        for m,r in row['results'].items():assert (r['status'],r['min_edges'],r['base_label'])==(ref['status'],ref['min_edges'],ref['base_label'])
    for scope,v in os['groups'].items():
        chosen=[u for u in observed_uses if scope=='all' or u['source']==scope];assert len(chosen)==v['calls']
        for m in MODES:
            assert sum(bool(observed_rows[u['index']]['results'][m].get('domains')) for u in chosen)==v['domain_calls'][m]
            assert sum((observed_rows[u['index']]['results'][m]['certificate'] or {}).get('kind')=='variable_binding_entry_exclusion' for u in chosen)==v['c5_calls'][m]
    analysis=read(OUT/'analysis.json');assert analysis['validation']==summary and analysis['cost']==cost and analysis['reduction']==rs and analysis['observed']==os
    assert analysis['smt_actual']==sum(bool(s['result'].get('checks')) for s in smt)==3000
    assert analysis['smt_checks']==dict(Counter(c['result'] for s in smt for c in s['result'].get('checks',[])))
    assert len(analysis['remaining'])==37
    pdf=ROOT/'papers/related-work-2026-12-01/CousotCousot-POPL77.pdf';assert pdf.read_bytes().startswith(b'%PDF')
    assert sha(pdf)=='5d2956eed13b2d40f6e15c2087fb870c3dea54a332fe46ee07cea608ca417238'
    documents=list(HERE.glob('*.md'))+[ROOT/'study/research-progress-2026-12-01-variable-input.md',ROOT/'study/literature-2026-12-01/README.md'];links=[]
    for doc in documents:
        for target in re.findall(r'\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            target=target.split('#')[0]
            if not target or '://' in target:continue
            path=(doc.parent/target).resolve()
            if path!=OUT/'delivery-verification.json':assert path.exists(),(doc,target)
            links.append(dict(document=doc.relative_to(ROOT).as_posix(),target=target))
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8');assert '- revision：42' in state and 'research-progress-2026-12-01-variable-input.md' in state and 'PCOMP1' in state
    files=[p for run in runs for p in (OUT/run).rglob('*') if p.is_file() and 'source-snapshot' not in p.parts]
    files+=documents+list(HERE.glob('*.py'))+[OUT/'analysis.json',OUT/'reduction-comparison.json',pdf,ROOT/'.research/STATE.md',ROOT/'study/research-progress-2026-11-24.md']
    files+=list((ROOT/'study/literature-2026-12-01').glob('*.png'))
    receipt=dict(status='pass',created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),state_revision=42,
        python_executable=sys.executable,python_version=sys.version,platform=platform.platform(),dependency=lock['dependency'],dependency_files=dependency_files,
        source_snapshots=snapshots,preserved=preserved,prior_artifacts_preserved=prior_count,mode_comparisons=summary['mode_comparisons'],
        smt_inputs=len(smt),smt_uses=len(uses),smt_actual=analysis['smt_actual'],timed_calls=len(samples),observed_calls=os['calls'],observed_unique=os['unique'],
        reduced_inputs=len(reduced),reduction_trials=rs['deletion_trials'],links=links,artifacts={p.relative_to(ROOT).as_posix():sha(p) for p in sorted(set(files))})
    save(OUT/'delivery-verification.json',receipt);print(encode({k:v for k,v in receipt.items() if k not in {'artifacts','preserved','links','dependency'}}))


if __name__=='__main__':main()
