"""Audit saved evidence and frozen source identities, not general correctness."""
from collections import Counter
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/reactive-v1/2026-11-25'
SMT=ROOT/'results/semantic-smt/2026-11-25'
V2=ROOT/'experiments/semantic-v2'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen(directory,mapping):
    for name,expected in mapping.items():
        assert sha(directory/name)==expected,(directory,name,'changed frozen source')


def records(directory):
    summary=read(directory/'summary.json')
    assert sha(directory/'records.jsonl')==summary['records_sha256']
    rows=[json.loads(line) for line in (directory/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(rows)==summary['cases']
    return summary,rows


def main():
    # Original software and old contracts retain their identities.
    original=read(ROOT/'dist/CoDesign-0.1.0.manifest.json')
    assert sha(ROOT/'dist'/original['archive'])==original['sha256']
    frozen(ROOT/'plugin/co_design',original['files'])
    assert sha(ROOT/'results/semantic-reference/2026-11-24/cases.jsonl')=='e4f8dac117d4a4de529f4a0bef323b18a7aba29f4b67c608bed3a34b565cd2e7'
    frozen(V2,read(ROOT/'results/semantic-v2/2026-11-24/delivery-verification.json')['core_sources'])

    frozen(ROOT/'experiments/semantic-smt',read(SMT/'plan.lock.json')['sources'])
    manifest=read(SMT/'initial/manifest.json')
    assert sha(ROOT/'tools/research-smt/wheels'/manifest['wheel'])==manifest['wheel_sha256']
    smt,smt_rows=records(SMT/'initial')
    assert Counter(r['result']['status'] for r in smt_rows)==smt['status']
    assert Counter(r['result']['solver_status'] for r in smt_rows)==smt['solver_status']
    assert smt['solver_status']=={'not_called':4265,'sat':1306,'unsat':1957}
    assert smt['cases']==7528 and smt['mismatches']==0 and smt['solver_unknown']==0
    for row in smt_rows:
        assert not row['mismatch'] and row['reference_status']==row['result']['status']
        if row['result']['status']=='SAFE':
            assert row['result']['solver_status']=='unsat' and row['result']['state_constraints_status']=='sat'
    symbolic=read(SMT/'symbolic/results.json')['queries']
    assert Counter(row['result'] for row in symbolic)=={'sat':5,'unsat':5}
    for row in symbolic:
        assert row['expected']==row['result']
        if row['result']=='sat':
            assert row['reference_status']=='CONFLICT'
    for name,item in read(SMT/'symbolic/queries.lock.json').items():
        assert sha(SMT/'symbolic'/(name+'.smt2'))==item['sha256']
    assert len(read(SMT/'effect-sensitivity/results.json')['cases'])==8

    summary,primary=records(OUT/'initial')
    manifest=read(OUT/'initial/manifest.json')
    frozen(HERE,manifest['sources']);frozen(V2,manifest['kernels'])
    assert sha(ROOT/'results/semantic-v2/2026-11-24/inputs.jsonl')==manifest['source_sha256']
    assert sha(OUT/'initial/normalized-inputs.jsonl')==manifest['normalized_sha256']
    assert summary['cases']==7544 and summary['manual_passed']==16
    holdout,secondary=records(OUT/'holdout-initial')
    lock=read(OUT/'holdout-initial/plan.lock.json')
    frozen(HERE,lock['sources'])
    assert sha(OUT/'holdout-initial/inputs.jsonl')==lock['inputs_sha256']
    assert holdout['cases']==2000 and holdout['status']=={'SAFE':1363,'CONFLICT':637}
    for result,rows in [(summary,primary),(holdout,secondary)]:
        assert Counter(row['reference']['status'] for row in rows)==result['status']
        assert result['mismatches']==0
        for row in rows:
            assert row['reference']['status']==row['candidate']['status']
            if row['reference']['status']=='SAFE':
                assert row['reference']['state']==row['candidate']['state']
    assert summary['old_snapshot_to_reactive']['CONFLICT -> SAFE']==932
    assert Counter(p['plan']['status'] for p in summary['coordination_cases'])=={'COORDINATE':2,'UNRESOLVED':4}
    assert len(holdout['coordination_plans'])==48 and holdout['coordination_status']=={'SAFE':29,'UNRESOLVED':19}

    host=OUT/'host-isolated'
    lock=read(host/'inputs.lock.json')
    frozen(ROOT,lock['sources'])
    host_summary=read(host/'summary.json')
    assert host_summary['status']=='pass' and host_summary['host_checks']==28
    expected={case['name']:case['expected'] for case in lock['scenarios']}
    blends=0
    for directory in host.iterdir():
        if not directory.is_dir():
            continue
        run=read(directory/'summary.json')
        assert run['status']=='pass' and set(run['exit_codes'].values())=={0}
        assert sha(Path(run['binary']))==run['binary_sha256']
        assert {c['case']:c['status'] for c in run['cases']}==expected
        for case in run['cases']:
            assert case['duplicate_proposals_ignored']==1
            assert case['clients']['alice']['actual']==case['clients']['bob']['actual']
            for client,record in case['clients'].items():
                assert record['actual']==record['expected']
                assert record['status']==case['status']
                assert record['retained_proposal']==(case['status']!='SAFE')
                blend=directory/client/(case['case']+'.blend')
                assert blend.stat().st_size>0
                blends+=1
    assert blends==28
    assert not list(OUT.rglob('failure.json')) and not list(host.rglob('error.txt'))

    sys.path.insert(0,str(HERE))
    log=io.StringIO()
    tests=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromName('test_capture'))
    (OUT/'capture-tests.txt').write_text(log.getvalue(),encoding='utf-8')
    assert tests.wasSuccessful() and tests.testsRun==3
    documents=[HERE/'README.md',HERE/'PROOF_NOTES.md',ROOT/'experiments/semantic-smt/README.md',
               ROOT/'tools/research-smt/README.md',ROOT/'study/research-progress-2026-11-25.md']
    links=0
    for document in documents:
        for target in re.findall(r'\[[^\]]+\]\(([^)]+)\)',document.read_text(encoding='utf-8')):
            if '://' in target or target.startswith('#'):
                continue
            path=(document.parent/target.split('#')[0]).resolve()
            assert path.exists() or path==OUT/'delivery-verification.json',(document,target)
            links+=1
    state=(ROOT/'.research/STATE.md').read_text(encoding='utf-8')
    revision=int(re.search(r'^- revision：(\d+)$',state,re.M).group(1))
    assert revision>=23 and 'RR1' in state and '2026-11-25' in state
    result=dict(status='pass',checked_at=datetime.now().astimezone().isoformat(timespec='seconds'),
                scope='Frozen-source, input, result, host-artifact and document-link integrity; not a general proof or novelty review',
                smt_instances=7528,smt_queries=3263,symbolic_queries=10,reactive_reinterpreted=7544,
                reactive_fresh=2000,reactive_mismatches=0,capture_tests=tests.testsRun,
                host_scenario_version_pairs=host_summary['scenario_version_pairs'],host_client_checks=28,blend_files=blends,
                local_links_checked=links,original_plugin_sr1_sr2_unchanged=True,state_revision=revision,
                sources={p.relative_to(ROOT).as_posix():sha(p) for p in documents+list(HERE.glob('*.py'))},
                result_hashes={p.relative_to(ROOT).as_posix():sha(p) for p in OUT.rglob('summary.json')})
    (OUT/'delivery-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in {'sources','result_hashes'}},ensure_ascii=False),flush=True)


if __name__=='__main__':
    main()
