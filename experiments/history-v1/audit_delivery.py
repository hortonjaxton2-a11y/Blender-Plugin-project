"""Audit HC1 saved evidence, source locks and preserved earlier deliveries."""
import ast
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import platform
import re
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/history-v1/2026-11-25'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_files(mapping):
    for name,expected in mapping.items():
        assert sha(ROOT/name)==expected,(name,'changed frozen file')


def main():
    primary=OUT/'initial'
    lock=read(primary/'plan.lock.json')
    verify_files(lock['sources'])
    assert sha(primary/'inputs.jsonl')==lock['inputs_sha256']
    summary=read(primary/'summary.json')
    assert sha(primary/'records.jsonl')==summary['records_sha256']
    inputs=[json.loads(line) for line in (primary/'inputs.jsonl').read_text(encoding='utf-8').splitlines()]
    records=[json.loads(line) for line in (primary/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(inputs)==len(records)==1236
    assert lock['manual']==summary['manual']==36 and lock['generated']==summary['generated']==1200
    counts={'manual':Counter(),'generated':Counter()}
    ablations=Counter()
    for case,row in zip(inputs,records):
        assert case['name']==row['name']
        ref,candidate=row['reference'],row['candidate']
        assert ref['status']==candidate['status']
        if ref['status']=='SAFE':
            assert ref['state']==candidate['state']
        if 'contexts' in ref and 'contexts' in candidate:
            assert ref['contexts']==candidate['contexts']
        key='manual' if case['expected'] is not None else 'generated'
        counts[key][ref['status']]+=1
        if key=='manual':
            assert ref['status']==case['expected']
        controls=row['ablations']
        if ref['status']=='SAFE' and controls['reject_stale']:
            ablations['safe_but_stale_policy_rejects']+=1
        if ref['status'] in {'CONFLICT','INVALID'} and controls['current_append_legal']:
            ablations['non_safe_but_current_append_legal']+=1
        if ref['status'] in {'CONFLICT','INVALID'} and controls['rewrite_base_status']=='SAFE':
            ablations['non_safe_but_rewrite_base_accepts']+=1
    assert counts==summary['status'] and ablations==summary['diagnostic_ablations']
    assert counts['generated']=={'SAFE':570,'CONFLICT':242,'INVALID':350,'WAIT':38}
    assert summary['mismatches']==0

    queue=OUT/'queue-initial'
    queue_lock=read(queue/'plan.lock.json')
    verify_files(queue_lock['files'])
    queue_summary=read(queue/'summary.json')
    assert sha(queue/'traces.json')==queue_summary['trace_sha256']
    traces=read(queue/'traces.json')
    assert len(traces)==queue_summary['scenarios']==4
    assert sum(len(t['messages']) for t in traces)==queue_summary['received_messages']==13
    for case,trace in zip(queue_lock['scenarios'],traces):
        assert case['name']==trace['name']
        assert [m['received'] for m in trace['messages']]==case['messages']
        assert [m['response']['status'] for m in trace['messages']]==case['expected']
        assert [e['id'] for e in trace['messages'][-1]['accepted_history']]==case['accepted']
        for message in trace['messages']:
            assert message['reference_status']=='SAFE'
    test_log=(queue/'tests.txt').read_text(encoding='utf-8')
    assert 'Ran 8 tests' in test_log and test_log.rstrip().endswith('OK')
    assert queue_summary['test_methods']==8 and queue_summary['compatible_delivery_permutations']==6
    assert not list(OUT.rglob('failure.json'))

    # These are source integrity checks, not a re-execution of old experiments.
    old=read(ROOT/'results/reactive-v1/2026-11-25/delivery-verification.json')
    verify_files(old['sources'])
    verify_files(old['result_hashes'])
    old_core=read(ROOT/'results/semantic-v2/2026-11-24/delivery-verification.json')['core_sources']
    verify_files({'experiments/semantic-v2/'+name:value for name,value in old_core.items()})
    original=read(ROOT/'dist/CoDesign-0.1.0.manifest.json')
    assert sha(ROOT/'dist'/original['archive'])==original['sha256']
    verify_files({'plugin/co_design/'+name:value for name,value in original['files'].items()})
    for filename,forbidden in [('oracle.py','admission'),('admission.py','oracle')]:
        tree=ast.parse((HERE/filename).read_text(encoding='utf-8'))
        imports=[]
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):
                imports.extend(alias.name for alias in node.names)
            elif isinstance(node,ast.ImportFrom):
                imports.append(node.module or '')
        assert forbidden not in imports

    documents=[HERE/'CONTRACT.md',HERE/'README.md',HERE/'PROOF_NOTES.md',ROOT/'study/research-progress-2026-11-25-history.md']
    links=0
    for doc in documents:
        for target in re.findall(r'\[[^\]]+\]\(([^)]+)\)',doc.read_text(encoding='utf-8')):
            if '://' in target or target.startswith('#'):
                continue
            target_path=(doc.parent/target.split('#')[0]).resolve()
            assert target_path.exists() or target_path==OUT/'delivery-verification.json',(doc,target)
            links+=1
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8')
    revision=int(re.search(r'^- revision：(\d+)$',state,re.M).group(1))
    result=dict(status='pass',checked_at=datetime.now().astimezone().isoformat(timespec='seconds'),
                python=sys.executable,python_version=platform.python_version(),state_revision=revision,
                cases=len(records),manual=36,generated=1200,valid_generated_compatibility_groups=812,mismatches=0,
                queue_scenarios=4,queue_received_messages=13,queue_test_methods=8,compatible_arrival_orders=6,
                local_links_checked=links,previous_rr1_sr2_plugin_preserved=True,
                scope='Bounded HC1 record/source/link integrity; in-memory queue tests; no HC1 Blender/network/general proof/novelty claim',
                sources={p.relative_to(ROOT).as_posix():sha(p) for p in documents+list(HERE.glob('*.py'))},
                results={p.relative_to(ROOT).as_posix():sha(p) for p in OUT.rglob('summary.json')})
    (OUT/'delivery-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in {'sources','results'}},ensure_ascii=False),flush=True)


if __name__=='__main__':
    main()
