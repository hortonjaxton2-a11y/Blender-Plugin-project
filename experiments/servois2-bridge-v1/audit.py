"""Recompute retained results and verify the external build without rerunning trials."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from hashlib import sha256, sha512
from pathlib import Path
from statistics import median
import json
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/servois2-bridge-v1/2026-12-02'
RUNTIME = ROOT / 'tools/servois2-runtime-v1'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    dependency_lock = read(RUNTIME / 'dependencies.lock.json')
    for item in dependency_lock['downloads']:
        data = (RUNTIME / 'downloads' / item['name']).read_bytes()
        assert len(data) == item['size'] and sha512(data).hexdigest() == item['sha512']
    assert sha(RUNTIME / 'downloads/yaml-3.1.0.tbz') == dependency_lock['yaml_sha256']
    author = ROOT / 'references/algorithm-baselines/servois2-atva2023-v1'
    lock = read(author / 'source.lock.json')
    assert sha(author / lock['archive_file']) == lock['sha256']
    differences = []
    for path, expected in lock['files'].items():
        assert sha(author / 'source' / path) == expected, path
        if path.startswith('servois2/'):
            build = RUNTIME / 'build' / path
            if sha(build) != expected:
                differences.append(path)
    assert differences == ['servois2/src/provers.ml'], differences
    original = (author / 'source/servois2/src/provers.ml').read_bytes()
    expected = original.replace(b'"/usr/local/bin/z3"', ('"' + str(RUNTIME / 'sysroot/usr/bin/z3') + '"').encode())
    assert (RUNTIME / 'build/servois2/src/provers.ml').read_bytes() == expected
    runtime_files = {}
    linked = {}
    for relative in ('build/servois2/src/_build/default/run.exe', 'sysroot/usr/bin/z3',
                     'sysroot/usr/bin/ocamlc', 'sysroot/usr/bin/dune', 'sysroot/usr/bin/menhir'):
        path = RUNTIME / relative
        runtime_files[relative] = sha(path)
        result = subprocess.run(['ldd', str(path)], capture_output=True, text=True)
        linked[relative] = dict(exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr)
        for file in re.findall(r'(/[^\s()]+)', result.stdout):
            path = Path(file)
            if path.is_file():
                runtime_files[str(path.resolve())] = sha(path.resolve())
    save(OUT / 'runtime-verification.json', dict(status='pass', author_files=len(lock['files']),
         dependency_packages=len(dependency_lock['downloads']), build_source_differences=differences,
         executable_and_linked_hashes=runtime_files, dynamic_links=linked,
         dependency_versions=dependency_lock['packages'],
         yaml_meta=(RUNTIME / 'local/lib/yaml/META').read_text()))
    snapshot_count = 0
    for name in ('mapped-1', 'mapped-exact', 'mapped-returns'):
        folder = OUT / name
        for path, expected in read(folder / 'source-manifest.json').items():
            assert sha(folder / 'snapshot' / path) == expected, (name, path)
            if name == 'mapped-returns': assert sha(ROOT / path) == expected, path
            snapshot_count += 1
        assert read(folder / 'plan.lock.json')['executable_sha256'] == runtime_files['build/servois2/src/_build/default/run.exe']
    folder = OUT / 'mapped-returns'
    rows = read(folder / 'records.json'); inputs = read(folder / 'inputs.json')
    assert len(rows) == len(inputs) == 86
    assert len({json.dumps(row['query'], sort_keys=True) for row in inputs}) == 86
    assert all(row['hc2'] == row['oracle'] for row in rows)
    assert all('expected' not in source or source['expected'] == result['hc2'] for source, result in zip(inputs, rows))
    statuses = dict(Counter(row['hc2'] for row in rows))
    assert statuses == {'SAFE': 19, 'CONFLICT': 67}
    modes = ('strict', 'equal_bad_allowed', 'validity_returns')
    for index, row in enumerate(rows):
        for mode in modes:
            item = row[mode]
            assert item['exit_code'] == 0 and item['timeout'] is False
            assert item['stdout'] == item['parsed'] in ('true', 'false')
            assert item['pipeline_seconds'] >= item['seconds'] + item['mapping_seconds'] > 0
            assert (folder / 'cases' / f'{index:03d}-{mode}.stdout.txt').read_text().strip() == item['stdout']
            spec = read(folder / 'cases' / f'{index:03d}-{mode}.yml')
            if mode == 'validity_returns':
                assert '(not bad_1)' not in spec['states_equal']['definition']
                assert all(method['return'] == [dict(name='ok', type='Bool')] for method in spec['methods'])
        assert row['strict']['stdout'] == row['validity_returns']['stdout'] == str(row['hc2'] == 'SAFE').lower()
    differences = [row['name'] for row in rows if row['strict']['stdout'] != row['equal_bad_allowed']['stdout']]
    assert len(differences) == 15 and all(row['equal_bad_allowed']['stdout'] == 'true' for row in rows if row['name'] in differences)
    guards = read(folder / 'domain-guards.json')
    assert len(guards) == 7 and all(row['result'] == 'declined' for row in guards)
    summary = read(folder / 'summary.json')
    assert summary['cases'] == summary['unique_inputs'] == 86 and summary['external_calls'] == 258
    assert summary['false_safe_under_equal_bad'] == differences and summary['statuses'] == statuses
    smoke = read(OUT / 'smoke-1/records.json')
    assert len(smoke) == 4 and all(r['exit_code'] == 0 and not r['timeout'] for r in smoke)
    assert [r['stdout'] for r in smoke[-2:]] == ['true', 'false']
    failed = read(OUT / 'mapped-1/records.json')
    assert len(failed) == 12 and failed[-1]['name'] == 'rational_binding'
    assert failed[-1]['strict']['exit_code'] == failed[-1]['equal_bad_allowed']['exit_code'] == 2
    earlier = read(OUT / 'mapped-exact/records.json')
    assert len(earlier) == 86 and all(r['strict']['stdout'] == str(r['hc2'] == 'SAFE').lower() for r in earlier)
    premise = read(OUT / 'antecedent-check/records.json')
    assert len(premise) == 86
    for row in premise:
        assert row['author']['exit_code'] == row['exit_code'] == 0
        assert not row['author']['timeout'] and row['antecedent_stdout'] == 'sat'
        target = OUT / 'antecedent-check' / f'{row["index"]:03d}-antecedent.smt2'
        assert target.read_text().count('(assert ') == 1
    assert (OUT / 'antecedent-check/nonvacuity.py').read_bytes() == Path(__file__).with_name('nonvacuity.py').read_bytes()
    analysis = dict(status='pass', unique_inputs=86, primary_external_checks=86, three_mode_calls=258,
                    statuses=statuses, false_safe_ablation=15, boundaries=7, nonvacuous_inputs=86,
                    timing_design='single sweep, fixed mode order; no comparative performance claim',
                    current_wrapper_process_start_and_imports_included=False, mode_timings={})
    for mode in modes:
        analysis['mode_timings'][mode] = dict(
            queries=86,
            median_pipeline_ms=median(r[mode]['pipeline_seconds'] for r in rows)*1000,
            max_pipeline_ms=max(r[mode]['pipeline_seconds'] for r in rows)*1000,
            median_author_process_ms=median(r[mode]['seconds'] for r in rows)*1000,
            median_mapping_ms=median(r[mode]['mapping_seconds'] for r in rows)*1000)
    save(OUT / 'analysis.json', analysis)
    artifact_hashes = {}
    for path in OUT.rglob('*'):
        if path.is_file() and path.name != 'delivery-verification.json' and 'snapshot' not in path.parts:
            artifact_hashes[path.relative_to(ROOT).as_posix()] = sha(path)
    for path in Path(__file__).parent.iterdir():
        if path.is_file(): artifact_hashes[path.relative_to(ROOT).as_posix()] = sha(path)
    previous = read(ROOT / 'results/joint-entry-v1/2026-12-01/delivery-verification.json')
    preserved = 0
    prior_sources = set(); prior_protected = set()
    for stage in ('validated-final', 'observed', 'measured', 'native'):
        plan = read(ROOT / 'results/joint-entry-v1/2026-12-01' / stage / 'plan.lock.json')
        for path, expected in plan['sources'].items():
            assert sha(ROOT / path) == expected, path
            prior_sources.add(path)
        for path, expected in plan['preserved'].items():
            assert sha(ROOT / path) == expected, path
            prior_protected.add(path)
    mutable = {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}
    for path, expected in previous['artifacts'].items():
        if path in mutable: continue
        assert sha(ROOT / path) == expected, ('prior artifact changed', path)
        preserved += 1
    state_path = ROOT / '.research/STATE.md'
    state = state_path.read_text(encoding='utf-8')
    old_state = ROOT / '.research/verification/STATE-before-2026-12-02-sv1-rev45.md'
    assert sha(old_state) == previous['artifacts']['.research/STATE.md']
    assert sha(ROOT / '.research/verification/progress-before-2026-12-02-sv1.md') == previous['artifacts']['study/research-progress-2026-11-24.md']
    for prefix in ('- 比较支线状态：', '- 本对话的比较学习支线：'):
        old = next(line for line in old_state.read_text(encoding='utf-8').splitlines() if line.startswith(prefix))
        new = next(line for line in state.splitlines() if line.startswith(prefix))
        assert old == new, prefix
    assert '- revision：46' in state
    report = ROOT / 'study/research-progress-2026-12-02-servois2.md'
    docs = [report, Path(__file__).with_name('README.md')]
    links = 0
    for doc in docs:
        for target in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if target.startswith(('http://', 'https://', '#')): continue
            assert (doc.parent / target).resolve().is_file(), (doc, target)
            links += 1
    for path in [state_path, report, ROOT / 'study/research-progress-2026-11-24.md', old_state]:
        artifact_hashes[path.relative_to(ROOT).as_posix()] = sha(path)
    receipt = dict(status='pass', created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
                   author_archive_files=len(lock['files']), dependency_archives=73,
                   snapshots=snapshot_count, final_inputs=86, final_external_calls=258, smoke_calls=4,
                   prior_successful_exploratory_calls=172, retained_failed_attempt_calls=24,
                   additional_author_diagnostic_calls=86, direct_z3_nonvacuity_checks=86,
                   state_revision=46, preserved_prior_artifacts=preserved, verified_local_links=links,
                   preserved_prior_sources=len(prior_sources), preserved_prior_protected=len(prior_protected),
                   original_author_source_changed=False, build_copy_path_patch_only=True,
                   artifacts=artifact_hashes, unresolved_old_fallbacks=23,
                   limits='No full HC2 mapping, new Blender experiment, cache enablement or novelty finding in SV1')
    save(OUT / 'delivery-verification.json', receipt)
    print(json.dumps(analysis, ensure_ascii=False, indent=2))


if __name__ == '__main__': main()
