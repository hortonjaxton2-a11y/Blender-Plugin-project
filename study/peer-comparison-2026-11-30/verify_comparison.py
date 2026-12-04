"""Read-only source/result checks plus a bounded, pure-Python planner probe.

Does not import bpy, start Blender/network services, or modify either plugin.
Writes only comparison-verification.json beside this script.
"""
from pathlib import Path
import ast
import hashlib
import importlib.util
import itertools
import json
import random
import statistics
import sys
import zipfile
from datetime import datetime, timezone, timedelta

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent.parent
PEER = ROOT / 'references/peer-project/blender_collab_research_20261128_8678d673/blender_collab_research_20261128'


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


manifest = read(OUT / 'source-manifest.json')
assert sha(Path(manifest['source'])) == manifest['sha256']
for entry in manifest['files']:
    assert sha(ROOT / entry['path']) == entry['sha256'], entry['path']
syntax = []
for path in sorted((PEER / '02_code').rglob('*.py')):
    ast.parse(path.read_text(encoding='utf-8-sig'), filename=str(path))
    syntax.append(path.relative_to(PEER).as_posix())

receipt = read(ROOT / 'results/codesign-v0.1/delivery-verification.json')
our_zip = ROOT / 'dist/CoDesign-0.1.0.zip'
assert sha(our_zip) == receipt['package_sha256']
with zipfile.ZipFile(our_zip) as z:
    for name, digest in receipt['source_files'].items():
        source = ROOT / 'plugin/co_design' / name
        assert sha(source) == digest
        assert z.read('co_design/' + name) == source.read_bytes()

package = []
addon = PEER / '02_code/20261123_c1-prototype/dist/c1_collab_20261127-2332.zip'
with zipfile.ZipFile(addon) as z:
    for member in z.namelist():
        name = Path(member).name
        if name in ('sim_collab.py', 'plan_exact.py'):
            source = PEER / '02_code/20261123_value-sim/scripts' / name
        else:
            source = PEER / '02_code/20261123_c1-prototype' / ('c1_client.py' if name == '__init__.py' else name)
        data = z.read(member)
        ast.parse(data.decode('utf-8-sig'), filename=member)
        package.append({'member': member, 'source': source.relative_to(PEER).as_posix(),
                        'identical_bytes': data == source.read_bytes(),
                        'zip_sha256': hashlib.sha256(data).hexdigest(), 'source_sha256': sha(source)})

data_checks = {}
for label, folder, name in [('main', 'A_simulation_main', 'final9_main.jsonl'),
                          ('calibrated', 'C_simulation_calibrated', 'final9_calib.jsonl')]:
    rows = [json.loads(line) for line in (PEER / '03_results' / folder / name).read_text(encoding='utf-8').splitlines() if line.strip()]
    assert len(rows) == 540 and all('error' not in row for row in rows)
    assert {row['strategy'] for row in rows} == {'C1C2RDBTOE'}
    data_checks[label] = {
        'rows': len(rows), 'mean_loss_percent': statistics.mean(100 * (1 - r['counts'].get('kept', 0) / r['counts']['gen']) for r in rows),
        'mean_stale_exact_per_100_derivations': statistics.mean(100 * r['counts'].get('stale_exact', 0) / max(1, r['counts'].get('derive_committed', 0)) for r in rows),
        'aggregation': 'Arithmetic mean of per-run ratios; recalculated from supplied records, not rerun experiments.'}
fidelity = read(PEER / '03_results/G_system/capture_fidelity/fidelity_run8.json')
inplace = read(PEER / '03_results/G_system/scale/inplace_TO1.json')
data_checks['fidelity'] = {'blender': fidelity['blender'], 'cases': len(fidelity['ops']),
                           'passed': sum(x['ok'] for x in fidelity['ops']),
                           'max_deviation': max(x['compare']['max_dev'] for x in fidelity['ops'])}
data_checks['inplace'] = {'rounds': sum(x['rounds'] for x in inplace['rounds'].values()),
                          'matching_rounds': sum(x['ok'] for x in inplace['rounds'].values()), 'recorded_failures': inplace['fail']}
data_checks['c2_graph_record'] = read(PEER / '03_results/F_theory_checks/c2_check_run1.json')['summary']

# Only the reviewed pure planner module is executed; no Blender-dependent code.
sys.dont_write_bytecode = True
path = PEER / '02_code/20261123_value-sim/scripts/plan_exact.py'
spec = importlib.util.spec_from_file_location('peer_plan_probe', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
rng = random.Random(20261130)
for case in range(100):
    nodes = list(range(9))
    parents = {n: {p for p in nodes[:n] if p // 3 == n // 3 and rng.random() < .3} for n in nodes}
    conflicts = [(a, b) for a, b in itertools.combinations(nodes, 2) if a // 3 != b // 3 and rng.random() < .25]
    weights = {n: rng.choice([999, 1000]) for n in nodes}

    def feasible(keep):
        return all(parents[n] <= keep for n in keep) and all(not {a, b} <= keep for a, b in conflicts)

    best = max(sum(weights[n] for n in keep) for mask in range(1 << 9)
               if feasible(keep := {n for n in nodes if mask & (1 << n)}))
    keep, proven = module.exact_plan(nodes, parents, conflicts, weights.__getitem__, set())
    assert proven and feasible(keep) and sum(weights[n] for n in keep) == best, case
keep, proven = module.exact_plan([0, 1, 2], {}, [(0, 1), (1, 2), (0, 2)], lambda _: 1000, set(), limit=0)
assert proven is False

hs = ROOT / 'results/hc2-smt-v1/2026-11-30'
hs_summary = read(hs / 'validated-initial/summary.json')
hs_receipt = read(hs / 'delivery-verification.json')
os1 = ROOT / 'results/order-search-v1/2026-11-30'
os1_summary = read(os1 / 'validated-initial/summary.json')
os1_receipt = read(os1 / 'delivery-verification.json')
assert os1_summary['status'] == os1_receipt['status'] == 'pass'
matched = []
for name, digest in hs_receipt['artifacts'].items():
    if name.startswith('experiments/hc2-smt-v1/'):
        assert sha(ROOT / name) == digest, name
        matched.append(name)

result = {
    'checked_at': datetime.now(timezone(timedelta(hours=8))).isoformat(),
    'archive': {'sha256': manifest['sha256'], 'extracted_files_verified': len(manifest['files'])},
    'syntax': {'python_files_parsed': len(syntax), 'files': syntax},
    'ours': {'plugin_source_files_and_zip_match_historical_receipt': True,
             'historical_core_checks': receipt['core_test_count'], 'historical_host_checks': len(receipt['integration']['checks']),
             'hs1_result': hs_summary, 'hs1_source_files_match_receipt': matched,
             'os1_summary_read_at_closeout': os1_summary, 'os1_delivery_status': os1_receipt['status']},
    'peer_package': package, 'supplied_records': data_checks,
    'new_probe': {'seed': 20261130, 'instances': 100, 'nodes_per_instance': 9, 'users': 3,
                  'full_subset_optimum_matches': 100, 'zero_node_budget_returns_proven_false': not proven,
                  'scope': 'Supplied abstract conflict/dependency graph only; does not validate graph extraction, mesh semantics, or all inputs.'},
    'limitations': ['No plugin installed or modified; no Blender or network test run.',
                    'Peer results are supplied evidence; only listed arithmetic and consistency checks were repeated.'],
    'status': 'pass'
}
(OUT / 'comparison-verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({k: result[k] for k in ['checked_at', 'archive', 'supplied_records', 'new_probe', 'status']}, ensure_ascii=False, indent=2))
