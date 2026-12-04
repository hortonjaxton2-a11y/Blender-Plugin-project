"""Audit recorded PCOMP1 evidence without launching Blender or rerunning experiments."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import ast
import hashlib
import json
import re
import zipfile

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/peer-compare-v1/2026-11-30'
STUDY = ROOT / 'study/peer-comparison-2026-11-30'


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def close(a, b):
    return len(a) == len(b) and all(abs(x-y) < 1e-5 for x, y in zip(a, b))


def stable(value):
    # Only run-specific timestamps and Room UUIDs are excluded.
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items() if k not in ('tc', 'session')}
    if isinstance(value, list):
        return [stable(v) for v in value]
    return value


receipt = {'status': 'checking', 'checked_at': datetime.now(timezone(timedelta(hours=8))).isoformat(),
           'scope': 'Audit of existing targeted runs; no new experiment or statistical accuracy claim.'}
source_hashes = {}
for name in ['source-manifest.json', 'protocol-harness-manifest.json', 'semantic-input-manifest.json',
             'topology-input-manifest.json', 'binding/source-manifest.json']:
    manifest = read(OUT / name)
    for rel, digest in manifest.get('files', manifest).items():
        assert sha(ROOT / rel) == digest, rel
        source_hashes[rel] = digest

# Dynamic HC2 imports are absent from sys.modules. Verify their owning files
# against the independently saved, earlier HC2 freeze before copying them here.
hc_lock = read(ROOT / 'results/binding-semantics-v2/2026-11-30/validated-fixed/plan.lock.json')['sources']
hc_dependencies = ['experiments/history-v1/admission.py', 'experiments/history-v1/oracle.py',
                   'experiments/semantic-v2/detector.py', 'experiments/semantic-v2/reference.py']
for rel in hc_dependencies:
    digest = sha(ROOT / rel)
    assert digest == hc_lock[rel], rel
    source_hashes[rel] = digest

originals = read(STUDY / 'source-manifest.json')
assert sha(Path(originals['source'])) == originals['sha256']
for item in originals['files']:
    assert sha(ROOT / item['path']) == item['sha256'], item['path']
receipt['peer_original_files_unchanged'] = len(originals['files'])
package_rel = next(k for k in source_hashes if k.endswith('c1_collab_20261127-2332.zip'))
with zipfile.ZipFile(ROOT / package_rel) as archive:
    members = [name for name in archive.namelist() if name.endswith('.py')]
    assert len(members) == 9
    for name in members:
        assert (OUT / 'runtime' / name).read_bytes() == archive.read(name), name
receipt['peer_runtime_modules_match_zip'] = len(members)

native = {}
for version in ['4.5.15', '5.2.3']:
    folder = OUT / ('native-' + version)
    env = read(folder / 'environment.json')
    summary = read(folder / 'summary.json')
    assert env['register_unregister'] and summary['registration']
    assert env['blender'] == summary['blender'] == version + ' LTS'
    assert all(Path(p).resolve().parent == (OUT / 'runtime/c1_collab').resolve() for p in env['modules'].values())
    config = read(folder / 'config.json')
    original = (Path(config['tests']) / 'test_undo.py').read_text(encoding='utf-8')
    for strategy in ['C1C2RDB', 'C1C2RDBTOE']:
        generated = (folder / ('test_undo-' + strategy + '.py')).read_text(encoding='utf-8')
        assert generated == original.replace('sreg, "C1C2RDB")', f'sreg, "{strategy}")')
        raw = read(folder / ('undo-' + strategy + '.json'))
        assert len(raw['scenarios']) == 10 and all(r['ok'] for r in raw['scenarios'].values())
        assert not raw['fail'] and raw['n_fail'] == 0
        assert len(raw['stress']) == 4
        assert all(r['rounds'] == r['converged_checks'] == 4 and r['fail'] == 0 for r in raw['stress'].values())
        assert summary[strategy]['passed_scenarios'] == 10
    recovered = read(folder / 'recover.json')
    assert recovered == summary['recover'] and recovered['converged_all']
    c = recovered['counts']
    assert (c['generated'], c['lost'], c['restore_try'], c['restore:remapped'], c['restored_sent'],
            c['restored_kept'], c['restored_dropped_again'], c['converged']) == (32, 10, 10, 4, 4, 3, 1, 2)
    exit_name = 'exit-code-retry.txt' if version == '4.5.15' else 'exit-code.txt'
    assert int((folder / exit_name).read_text(encoding='utf-8-sig')) == 0
    native[version] = {'registration': True, 'undo_scenarios_per_strategy': 10,
                       'stress_meshes_per_strategy': 4, 'stress_rounds_per_mesh': 4, 'recover_counts': c}
receipt['native'] = native
receipt['retained_startup_failure'] = int((OUT / 'native-4.5.15/exit-code.txt').read_text(encoding='utf-8-sig'))
assert receipt['retained_startup_failure'] == -1073741790

tcp = read(OUT / 'tcp-initial/summary.json')
assert tcp['status'] == 'pass' and len(tcp['checks']) == len(tcp['steps']) == 7
assert tcp['server_version'] == 5 and all(v == 0 for v in tcp['exit_codes'].values())
initial = tcp['steps'][0]['state']
vid = min(initial['vertices'], key=int)
for step, dx in [(1, .75), (2, .5), (3, .75)]:
    target = list(initial['vertices'][vid])
    target[0] += dx
    assert close(tcp['steps'][step]['state']['vertices'][vid], target)
last = tcp['steps'][-1]['state']
target = list(initial['vertices'][vid]); target[0] += .75; target[2] += .2
assert close(last['vertices'][vid], target)
for name in ['alice', 'bob']:
    client = read(OUT / 'tcp-initial' / name / 'final.json')
    assert client['version'] == 5 and not client['pending'] and client['state'] == last
    assert (OUT / 'tcp-initial' / name / 'final.blend').stat().st_size > 0
server = read(OUT / 'tcp-initial/server.json')
assert server['version'] == 5 and server['final']['add_v'] == last['vertices']
assert server['final']['add_f'] == last['faces']
edges = {tuple(sorted(e)) for e in server['final']['add_e']}
for face in last['faces'].values():
    edges.update(tuple(sorted((face[i], face[(i+1) % len(face)]))) for i in range(len(face)))
assert sorted(map(list, edges)) == last['edges']
receipt['tcp'] = {k: tcp[k] for k in ['status', 'checks', 'blenders', 'server_version', 'exit_codes']}

assert int((OUT / 'ours-core-exit.txt').read_text(encoding='utf-8-sig')) == 0
assert int((OUT / 'ours-integration-exit.txt').read_text(encoding='utf-8-sig')) == 0
core_log = (OUT / 'ours-core.log').read_text(encoding='utf-8-sig')
assert 'Ran 17 tests' in core_log and core_log.strip().endswith('OK')
integration = read(OUT / 'ours-integration-initial/summary.json')
assert integration['ok'] and len(integration['checks']) == 12 and integration['final_revision'] == 19
receipt['ours'] = {'core_tests': 17, 'integration_checks': integration['checks'], 'final_revision': 19}

semantic_rows = []
for version in ['4.5.15', '5.2.3']:
    assert int((OUT / ('semantic-' + version + '-exit.txt')).read_text(encoding='utf-8-sig')) == 0
    rows = read(OUT / ('semantic-' + version + '.json'))['rows']
    assert len(rows) == 8
    observed = []
    for row in rows:
        peer, ours = row['peer'], row['ours']
        assert peer['converged']
        if row['case'] == 'relative_translations':
            assert len(peer['kept']) == 2 and not peer['dropped']
            target = row['targets'][0]
            assert abs(peer['actual']['vertices'][target][0] - row['initial']['vertices'][target][0] - .75) < 1e-5
            assert ours['applicability'] == 'not_applicable_as_relative_operation'
            continue
        peer_effects = [close(peer['actual']['vertices'][k], want) for k, want in zip(row['targets'], row['requested_values'])]
        ids = sorted(row['initial']['vertices'], key=int)
        ours_effects = [close(ours['mesh']['vertices'][ids.index(k)], want) for k, want in zip(row['targets'], row['requested_values'])]
        assert peer_effects == peer['requested_value_satisfied']
        assert ours_effects == ours['requested_value_satisfied']
        assert [r['type'] for r in ours['responses']] == ['commit', 'reject']
        expected = {'different_vertices': (2, 2, 1), 'different_values': (2, 1, 1), 'equal_values': (1, 2, 2)}[row['case']]
        assert (len(peer['kept']), sum(peer_effects), sum(ours_effects)) == expected
        if row['case'] == 'different_values':
            assert peer_effects[row['order'][-1]] and ours_effects[row['order'][0]]
        if row['case'] == 'equal_values':
            assert len(peer['dropped']) == 1 and peer['why'][peer['dropped'][0]][0] == 'merge'
        observed.append({'case': row['case'], 'order': row['order'], 'peer_kept': len(peer['kept']),
                         'peer_final_values_satisfied': sum(peer_effects), 'ours_final_values_satisfied': sum(ours_effects)})
    semantic_rows.append(rows)
assert stable(semantic_rows[0]) == stable(semantic_rows[1])
receipt['semantic'] = {'cases': 4, 'orders_each': 2, 'versions': 2,
                       'same_results_excluding_only_session_uuid_and_proposal_timestamp': True,
                       'absolute_patch_diagnostics': observed}

topologies = []
for version in ['4.5.15', '5.2.3']:
    assert int((OUT / ('topology-' + version + '-exit.txt')).read_text(encoding='utf-8-sig')) == 0
    rows = read(OUT / ('topology-' + version + '.json'))['rows']
    assert len(rows) == 2
    for row in rows:
        assert all(row['checks'].values())
        added = {k: v for k, v in row['actual']['vertices'].items() if k not in row['initial']['vertices']}
        assert len(added) == 4 and all(any(close(v, want) for v in added.values()) for want in row['expected_cap'])
        assert all(close(row['actual']['vertices'][k], v) for k, v in row['expected_base'].items())
        assert row['merged']['counts']['c1_replay_ok'] == 1
        assert not row['merged']['counts'].get('drd_rederive', 0)
    topologies.append(rows)
assert all(a['actual'] == b['actual'] for a, b in zip(*topologies))
receipt['topology'] = {'cases': 1, 'orders_each': 2, 'versions': 2, 'checks_all_true': True,
                       'tested_path': 'C1 replay; not the DRD rederive branch'}

bindings = read(OUT / 'binding/results.json')
assert len(bindings) == 7 and read(OUT / 'binding/summary.json')['status'] == 'pass'
assert int((OUT / 'binding-exit.txt').read_text(encoding='utf-8-sig')) == 0
for row in bindings:
    a, b = row['candidate'], row['independent']
    assert a['status'] == b['status'] == row['expected']
    if a['status'] == 'SAFE':
        assert a['state'] == b['state']
by_name = {r['name']: r['candidate'] for r in bindings}
assert by_name['takeover_follow']['state']['a']['x'] == 2
assert by_name['freeze_after_binding']['state']['a']['x'] == 1
assert by_name['freeze_after_binding']['state']['b']['x'] == 2
assert by_name['three_binding_cycle']['witness']['reason'] == 'cyclic region'
receipt['binding'] = {'queries': 7, 'pair_subsets_safe': 3, 'triple_conflict': True,
                      'candidate_reference_agree': True, 'peer_model': 'not applicable'}

# Delivery snapshots are explicitly later than the experiments. Their earlier
# hashes above remain the provenance for frozen inputs and implementation files.
for path in (ROOT / 'experiments/peer-compare-v1').glob('*'):
    if path.is_file():
        if path.suffix == '.py':
            ast.parse(path.read_text(encoding='utf-8'))
        source_hashes[path.relative_to(ROOT).as_posix()] = sha(path)
for rel in ['plugin/tests/test_core.py', 'plugin/tests/integration.py',
            'experiments/incremental-baselines-v1/memo_control.py']:
    source_hashes[rel] = sha(ROOT / rel)
snapshots = {}
for rel, digest in source_hashes.items():
    target = OUT / 'delivery-sources' / (digest + Path(rel).suffix)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        assert sha(target) == digest, str(target)
    else:
        target.write_bytes((ROOT / rel).read_bytes())
    snapshots[rel] = target.relative_to(ROOT).as_posix()
save(OUT / 'delivery-source-manifest.json', {'snapshot_time': receipt['checked_at'], 'files': source_hashes,
                                           'snapshots': snapshots,
                                           'note': 'Delivery copy; original run manifests retained. HC2 dynamic imports checked against earlier HC2 lock.'})
receipt['delivery_source_files'] = len(source_hashes)

broken, local_links = [], 0
for doc in [STUDY / 'README.md', STUDY / 'runtime-comparison.md']:
    for href in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
        if '://' in href or href.startswith('#'):
            continue
        target = (doc.parent / href.split('#', 1)[0]).resolve()
        if target == OUT / 'delivery-verification.json':
            continue
        local_links += 1
        if not target.exists():
            broken.append(str(target))
assert not broken, broken
receipt['report_local_links'] = local_links
state = (ROOT / '.research/STATE.md').read_text(encoding='utf-8')
receipt['state_revision'] = int(re.search(r'revision：(\d+)', state).group(1))
receipt['state_mentions_runtime_report'] = 'runtime-comparison.md' in state
assert receipt['state_mentions_runtime_report']

outputs = {}
for path in OUT.rglob('*'):
    if not path.is_file() or any(part in path.parts for part in ['delivery-source-snapshot', 'delivery-sources']):
        continue
    if path.name in ('delivery-verification.json', 'delivery-output-manifest.json'):
        continue
    if path.suffix in ('.json', '.log', '.txt', '.blend'):
        outputs[path.relative_to(ROOT).as_posix()] = sha(path)
for path in [STUDY / 'README.md', STUDY / 'runtime-comparison.md', ROOT / '.research/STATE.md']:
    outputs[path.relative_to(ROOT).as_posix()] = sha(path)
save(OUT / 'delivery-output-manifest.json', {'files': outputs})
receipt['recorded_artifacts'] = len(outputs)
receipt['status'] = 'pass'
save(OUT / 'delivery-verification.json', receipt)
assert read(OUT / 'delivery-verification.json')['status'] == 'pass'
print(json.dumps({k: receipt[k] for k in ['status', 'peer_original_files_unchanged', 'peer_runtime_modules_match_zip',
                                       'delivery_source_files', 'recorded_artifacts', 'report_local_links', 'state_revision']}, ensure_ascii=False))
