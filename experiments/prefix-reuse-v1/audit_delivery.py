"""Audit corrected PC1 evidence and retain the earlier counterexamples."""
from collections import Counter
from datetime import datetime
import json
import re

from artifacts import ROOT,HERE,OUT,read,sha


def main():
    active=['corrected','guards-corrected','key-collision-fixed']
    old=['initial','guards','key-collision-before']
    snapshots=0;previous_cache_hashes=set()
    for run in active+old:
        directory=OUT/run;lock=read(directory/'plan.lock.json')
        assert sha(directory/'inputs.json')==lock['inputs_sha256']
        for name,value in lock['sources'].items():
            assert sha(directory/'source-snapshot'/name)==value
            if run in active or name!='experiments/prefix-reuse-v1/cache.py':
                assert sha(ROOT/name)==value,(run,name)
            else:
                previous_cache_hashes.add(value)
            snapshots+=1
        assert not list(directory.rglob('failure.json'))
        expected='counterexamples_confirmed' if run=='key-collision-before' else 'pass'
        assert read(directory/'summary.json')['status']==expected
    assert len(previous_cache_hashes)==1 and sha(HERE/'cache.py') not in previous_cache_hashes
    primary=OUT/'corrected';inputs=read(primary/'inputs.json');summary=read(primary/'summary.json');rows=read(primary/'records.json')
    assert len(inputs['fresh'])==96 and len(inputs['inherited'])==12 and len(rows)==1324
    assert sha(ROOT/'results/reuse-workloads-v1/2026-11-25/validation-initial/inputs.json')==inputs['inherited_input_sha256']
    assert read(OUT/'initial/inputs.json')==inputs
    counts=Counter();labels=Counter();work=Counter();names=set()
    for row in rows:
        assert row['name'] not in names;names.add(row['name'])
        ref,baseline,result=row['reference'],row['baseline'],row['result'];kind=row['kind']
        assert ref['status']==baseline['status']==result['status']
        if ref['status']=='SAFE':
            assert ref['state']==baseline['state']==result['state']
        counts[kind]+=1;counts[kind+':old_hits']+=int(baseline['cache_hit'])
        counts[kind+':new_hits']+=int(result['cache_hit']);counts[kind+':prefix_hits']+=int(result['reuse_kind']=='prefix')
        labels[kind+':'+ref['status']]+=1
        work[kind+':old_nodes']+=baseline['work']['nodes_evaluated'];work[kind+':new_nodes']+=result['work']['nodes_evaluated']
        if result['reuse_kind']=='prefix':
            assert ref['status']=='SAFE' and result['cache_hit'] and result['work']['nodes_evaluated']==0
        if kind in {'old_negative','new_negative'}:
            assert not result['cache_hit']
    assert counts==summary['counts'] and labels==summary['labels'] and work==summary['semantic_node_evaluations']
    assert counts['confirmation']==counts['confirmation:prefix_hits']==256
    assert counts['stronger_execution']==counts['stronger_execution:prefix_hits']==32
    assert (counts['history_regression:old_hits'],counts['history_regression:new_hits'],counts['history_regression:prefix_hits'])==(4,28,24)
    assert counts['new_negative']==832 and summary['mismatches']==0
    expected_names=set()
    for item in inputs['fresh']:
        expected_names.add(item['name']+':cold')
        source={e['id']:e for e in item['seed']['history']+item['seed']['proposals']}
        for order,sequence in enumerate(item['sequences']):
            previous=item['seed']['history']
            for stage,q in enumerate(sequence):
                expected_names.add(item['name']+f':order{order}:stage{stage}')
                assert q['history'][:len(previous)]==previous
                assert {e['id']:e for e in q['history']+q['proposals']}==source
                previous=q['history']
        if item['extra_restrictions']:
            expected_names.add(item['name']+':stronger_execution')
        expected_names.update(item['name']+':'+n['name'] for n in item['negative'])
    for item in inputs['inherited']:
        expected_names.update(item['id']+f':stage{i}' for i in range(4))
        expected_names.update(item['id']+':'+n['name'] for n in item['negative'])
    assert names==expected_names

    guards=OUT/'guards-corrected';guard_rows=read(guards/'records.json');guard_input=read(guards/'inputs.json')
    assert len(guard_rows)==8 and guard_input['protocol']==(HERE/'GUARD_PROTOCOL.md').read_text(encoding='utf-8')
    for row,case in zip(guard_rows,guard_input['cases']):
        assert row['name']==case['name'] and row['result']['status']==case['expected']
        assert row['result']['reuse_kind']==case['reuse']
        if row['reference'] is not None:
            assert row['reference']['status']==row['result']['status']
            if row['reference']['status']=='SAFE':
                assert row['reference']['state']==row['result']['state']
        else:
            assert row['name']=='wrong_contract' and row['result']['status']==row['baseline']['status']=='UNKNOWN'
    before=read(OUT/'key-collision-before/records.json');after=read(OUT/'key-collision-fixed/records.json')
    old_input=read(OUT/'key-collision-before/inputs.json');new_input=read(OUT/'key-collision-fixed/inputs.json')
    old_input.pop('expected_phase');new_input.pop('expected_phase');assert old_input==new_input
    assert len(before)==len(after)==2
    for first,last in zip(before,after):
        assert first['name']==last['name'] and first['changed_query_repr']==last['changed_query_repr']
        assert first['reference']['status']==last['reference']['status']=='UNKNOWN'
        assert first['result']['status']=='SAFE' and first['result']['cache_hit']
        assert last['result']['status']=='UNKNOWN' and not last['result']['cache_hit']

    previous=read(ROOT/'results/reuse-workloads-v1/2026-11-25/delivery-verification.json')
    for section in ['sources','results']:
        for name,value in previous[section].items():
            assert sha(ROOT/name)==value,('previous delivery changed',name)
    assert sha(ROOT/'results/reuse-workloads-v1/2026-11-25/analysis.json')==previous['analysis_sha256']
    plugin=read(ROOT/'dist/CoDesign-0.1.0.manifest.json')
    assert sha(ROOT/'dist'/plugin['archive'])==plugin['sha256']
    for name,value in plugin['files'].items():
        assert sha(ROOT/'plugin/co_design'/name)==value
    documents=list(HERE.glob('*.md'))+[ROOT/'study/research-progress-2026-11-26-prefix-reuse.md']
    links=0
    for doc in documents:
        for target in re.findall(r'\[[^\]]+\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            if '://' in target or target.startswith('#'):
                continue
            path=(doc.parent/target.split('#')[0]).resolve()
            assert path.exists() or path==OUT/'delivery-verification.json',(doc,target)
            links+=1
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8')
    revision=int(re.search(r'^- revision：(\d+)$',state,re.M).group(1))
    result=dict(status='pass',checked_at=datetime.now().astimezone().isoformat(timespec='seconds'),state_revision=revision,
                active_runs=active,archived_runs=old,source_snapshots_checked=snapshots,primary_comparisons=1324,
                fresh_models=96,confirmation_checks=256,stronger_execution_checks=32,new_negative_checks=832,
                history_checks=48,history_old_hits=4,history_new_hits=28,guard_checks=8,type_boundary_checks=2,
                preserved_counterexamples=2,local_links_checked=links,old_workload_and_plugin_preserved=True,
                scope='Corrected bounded-rule evidence; initial runs not counted again; no performance, host or novelty claim',
                current_sources={p.relative_to(ROOT).as_posix():sha(p) for p in list(HERE.glob('*.py'))+documents},
                results={p.relative_to(ROOT).as_posix():sha(p) for run in active+old for p in (OUT/run).glob('*.json')})
    (OUT/'delivery-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in {'current_sources','results'}},ensure_ascii=False))


if __name__=='__main__':
    main()
