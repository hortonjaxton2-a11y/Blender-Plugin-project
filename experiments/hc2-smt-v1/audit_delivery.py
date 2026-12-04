"""Reconcile frozen sources, inputs, raw records and reporting; no experiment rerun."""
import ast
from collections import Counter
from datetime import datetime,timezone,timedelta
import hashlib
from itertools import combinations
from pathlib import Path
import re
from statistics import median
import zipfile
from hs_support import *


def main():
    snapshots=0;preserved={}
    for run in ['validated-initial','measured','ordering']:
        folder=OUT/run;lock=read(folder/'plan.lock.json')
        assert sha(folder/'inputs.json')==lock['inputs_sha256']
        for relative,digest in lock['sources'].items():
            assert sha(ROOT/relative)==digest,(run,relative,'live source')
            assert sha(folder/'source-snapshot'/relative)==digest,(run,relative,'snapshot')
            snapshots+=1
        for relative,digest in lock['preserved'].items():assert sha(ROOT/relative)==digest;preserved[relative]=digest
        assert sha(ROOT/lock['dependency']['path'])==lock['dependency']['sha256']
    wheel=ROOT/lock['dependency']['path'];installed=ROOT/'tools/research-smt/python';dependency_files=0
    with zipfile.ZipFile(wheel) as archive:
        for name in archive.namelist():
            if name.startswith('z3/') and not name.endswith('/'):
                assert (installed/name).read_bytes()==archive.read(name),name
                dependency_files+=1
    imports={node.module for node in ast.walk(ast.parse((HERE/'encoding.py').read_text(encoding='utf-8'))) if isinstance(node,ast.ImportFrom)}
    assert imports=={'copy','fractions','itertools','time','solver_env'}
    assert z3.get_version()==(4,15,4,0)
    data=read(OUT/'validated-initial/inputs.json');records=[decode(s) for s in (OUT/'validated-initial/records.jsonl').read_text(encoding='utf-8').splitlines()]
    summary=read(OUT/'validated-initial/summary.json')
    assert len(records)==len(data['unique'])==summary['unique']
    entries=data['manual']+data['generated']+data['inherited']
    assert len(entries)==len(data['mapping'])==summary['source_entries']
    assert len({key(r['query']) for r in entries})==len(records)
    for entry,mapping in zip(entries,data['mapping']):
        assert (entry['name'],entry['kind'])==(mapping['name'],mapping['kind'])
        assert key(entry['query'])==key(data['unique'][mapping['unique_index']]['query'])
        if 'expected' in entry:assert records[mapping['unique_index']]['smt']['status']==entry['expected']
    for path,digest in data['sources'].items():assert sha(Path(path))==digest
    for i,(row,record) in enumerate(zip(data['unique'],records)):
        assert record['index']==i and key(row['query'])==key(record['query'])
        assert equal(record['smt'],record['reference']) and equal(record['candidate'],record['reference'])
    assert dict(Counter(r['smt']['status'] for r in records))==summary['labels']
    assert sum(bool(r['smt']['checks']) for r in records)==summary['solver_case_count']
    assert dict(Counter(c['result'] for r in records for c in r['smt']['checks']))==summary['solver_queries']
    formulas=read(OUT/'validated-initial/formula-readback.json')
    assert len(formulas)==summary['formula_readbacks']
    for row in formulas:assert sha(OUT/'validated-initial'/row['file'])==row['sha256'] and row['expected']==row['actual']
    guards=read(OUT/'validated-initial/guards.json');assert len(guards)==summary['type_guards']
    assert all(r['statuses']==['UNKNOWN']*3 for r in guards)
    measured=read(OUT/'measured/inputs.json');cost=read(OUT/'measured/summary.json')
    samples=[decode(s) for s in (OUT/'measured/samples.jsonl').read_text(encoding='utf-8').splitlines()]
    assert measured['queries']==data['cost'] and len(samples)==len(data['cost'])*3*3==cost['samples']
    assert cost['unique_inputs']==len({key(r['query']) for r in data['cost']})
    modes=['full','components_fresh','smt']
    assert len({(s['index'],s['repeat'],s['mode']) for s in samples})==len(samples)
    median_ns={(i,m):median(s['elapsed_ns'] for s in samples if s['index']==i and s['mode']==m) for i in range(len(data['cost'])) for m in modes}
    by_key={key(r['query']):r['reference']['status'] for r in records}
    for s in samples:
        assert s['status']==by_key[key(data['cost'][s['index']]['query'])]
        if s['mode']=='smt':assert s['build_ns']+s['solver_ns']+s['other_ns']==s['elapsed_ns'] and min(s['build_ns'],s['solver_ns'],s['other_ns'])>=0
    for kind,rows in cost['groups'].items():
        ids=[i for i,r in enumerate(data['cost']) if r['kind']==kind]
        for mode,r in rows.items():
            ratios=[median_ns[i,mode]/median_ns[i,'components_fresh'] for i in ids]
            assert r==dict(entries=len(ids),median_ms=median(median_ns[i,mode] for i in ids)/1e6,paired_ratio_median=median(ratios),slower_than_components=sum(x>1 for x in ratios))
    orders=[decode(s) for s in (OUT/'ordering/records.jsonl').read_text(encoding='utf-8').splitlines()];os=read(OUT/'ordering/summary.json')
    assert read(OUT/'ordering/inputs.json')['cases']==data['ordering'] and len(orders)==os['entries']
    checks=0
    for row,original in zip(orders,data['ordering']):
        assert row['query']==original['query']
        for policy,result in row['results'].items():
            assert equal(result['smt'],result['reference']) and result['checks']==len(result['attempts']);checks+=result['checks']
            if result['status']=='PLANNED':assert result['reference']['status']=='SAFE' and result['state']==result['reference']['state']
        semantic=row['results']['semantic_min_edges']
        if semantic['base_label']=='CONFLICT':
            ids=[e['id'] for e in row['query']['proposals']];options=[[a,b] for a in ids for b in ids if a!=b and [a,b] not in row['query']['edges']]
            tested={tuple(tuple(e) for e in a['extra_edges']) for a in semantic['attempts']}
            upper=len(semantic['extra_edges'])-1 if semantic['status']=='PLANNED' else len(options)
            for n in range(1,upper+1):assert all(tuple(tuple(e) for e in c) in tested for c in combinations(options,n))
            assert all(a['result']['status']!='SAFE' for a in semantic['attempts'][:-1])
    assert checks==os['all_attempt_replay_checks'] and len(orders)*4==os['smt_selected_checks']
    for policy,stats in os['policies'].items():
        selected=[r['results'][policy] for r in orders];accepted=[r for r in selected if r['status']=='PLANNED']
        assert stats['statuses']==dict(Counter(r['status'] for r in selected))
        assert stats['checks']==sum(r['checks'] for r in selected)
        assert stats['accepted_extra_ordered_pairs']==sum(r['ordered_pairs']-r['original_ordered_pairs'] for r in accepted)
    documents=[ROOT/'study/research-progress-2026-11-30-smt-ordering.md',HERE/'README.md',HERE/'PROOF_NOTES.md',HERE/'PROTOCOL.md']
    links=[];receipt=OUT/'delivery-verification.json'
    for document in documents:
        for match in re.finditer(r'\]\(([^)]+)\)',document.read_text(encoding='utf-8')):
            target=match.group(1).split('#')[0]
            if not target or '://' in target:continue
            path=(document.parent/target).resolve()
            if path!=receipt:assert path.exists(),(document,target)
            links.append(dict(document=document.relative_to(ROOT).as_posix(),target=target))
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8')
    assert '- revision：37' in state and 'research-progress-2026-11-30-smt-ordering.md' in state
    artifacts={p.relative_to(ROOT).as_posix():sha(p) for folder in ['validated-initial','measured','ordering'] for p in (OUT/folder).rglob('*') if p.is_file() and 'source-snapshot' not in p.parts}
    artifacts.update({p.relative_to(ROOT).as_posix():sha(p) for p in documents+list(HERE.glob('*.py'))+[OUT/'analysis.json',ROOT/'.research/STATE.md',ROOT/'study/research-progress-2026-11-24.md']})
    result=dict(status='pass',created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),state_revision=37,
         source_snapshots=snapshots,dependency_files=dependency_files,local_links=len(links),validation_inputs=len(records),validation_source_entries=len(entries),
         formula_readbacks=len(formulas),type_guards=len(guards),timed_calls=len(samples),ordering_inputs=len(orders),ordering_replay_checks=checks,ordering_smt_checks=len(orders)*4,
         preserved=preserved,artifacts=artifacts,links=links)
    save(receipt,result);assert read(receipt)['status']=='pass';print(encode({k:v for k,v in result.items() if k not in {'preserved','artifacts','links'}}))


if __name__=='__main__':main()
