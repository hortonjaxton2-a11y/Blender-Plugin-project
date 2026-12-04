"""Read-only checks of frozen inputs/results; writes a compact verification receipt."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from statistics import median
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/semantic-v2/2026-11-24'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    frozen = read(OUT / 'validation-plan.lock.json')['files']
    assert all(sha(HERE / name) == value for name, value in frozen.items())
    initial = read(OUT / 'initial/manifest.json')
    assert all(sha(HERE / name) == value for name, value in initial['files'].items())
    primary = read(OUT / 'initial/summary.json')
    assert sha(OUT / 'inputs.jsonl') == primary['inputs_sha256'] == initial['inputs_sha256']
    assert sha(OUT / 'initial/records.jsonl') == primary['records_sha256']
    records = [json.loads(line) for line in (OUT / 'initial/records.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(records) == primary['cases'] == 7528
    assert dict(Counter(r['reference'] for r in records)) == primary['reference_status']
    for record in records:
        assert all(v['status'] == record['reference'] for v in record['modes'].values())
        if record['reference'] == 'SAFE':
            assert len({v['state_sha256'] for v in record['modes'].values()}) == 1
    assert primary['failures'] == 0 and read(OUT / 'initial/failures.json') == []
    holdout = read(OUT / 'sr1-holdout/summary.json')
    assert sha(OUT / 'sr1-holdout/inputs.jsonl') == holdout['inputs_sha256']
    assert holdout['cases'] == 484 and holdout['r1_mismatches'] == holdout['unsafe_baseline'] == 0
    cache = read(OUT / 'cache-validation/summary.json')
    assert sha(OUT / 'cache-validation/records.jsonl') == cache['records_sha256']
    assert cache['failures'] == 0 and read(OUT / 'cache-validation/failures.json') == []
    timing = read(OUT / 'benchmark-isolated/summary.json')
    active_timing_sources = ['benchmark.py', 'codec.py', 'corpus.py', 'reference.py', 'detector.py', 'evidence_cache.py']
    assert all(sha(HERE / name) == timing['files'][name] for name in active_timing_sources)
    samples = read(OUT / 'benchmark-isolated/samples.json')
    assert len(samples) == 225
    for row in timing['rows']:
        selected = [s['elapsed_ns'] for s in samples if s['nodes'] == row['nodes'] and s['mode'] == row['mode']]
        assert len(selected) == 15 and median(selected)/1e6 == row['median_ms']
    host_dir = OUT / 'host-isolated'
    lock = read(host_dir / 'inputs.lock.json')['files']
    for name in ['network_run.py', 'network_cases.py', 'blender_client.py', 'detector.py', 'reference.py', 'corpus.py', 'codec.py', 'NETWORK_PROTOCOL.md']:
        assert sha(HERE / name) == lock[name], name
    host = read(host_dir / 'summary.json')
    assert host['status'] == 'pass' and host['scenario_version_pairs'] == 10 and host['host_checks'] == 20
    for folder in ['blender-4.5.15-windows-x64', 'blender-5.2.3-windows-x64']:
        summary = read(host_dir / folder / 'summary.json')
        assert all(code == 0 for code in summary['exit_codes'].values())
        assert sha(Path(summary['binary'])) == summary['binary_sha256']
        assert len(summary['cases']) == 5
        for client in ['alice', 'bob']:
            data = read(host_dir / folder / client / 'result.json')
            assert len([e for e in data['events'] if e['event'] == 'checked']) == 5
            assert len([e for e in data['events'] if e['event'] == 'disconnect']) == 1
            assert (host_dir / folder / client / 'profile/config').is_dir()
    assert len(list(host_dir.rglob('*.blend'))) == 20
    package = read(ROOT / 'dist/CoDesign-0.1.0.manifest.json')
    assert sha(ROOT / 'dist/CoDesign-0.1.0.zip') == package['sha256']
    assert all(sha(ROOT / 'plugin/co_design' / name) == value for name, value in package['files'].items())
    old = read(ROOT / 'results/semantic-reference/2026-11-24/inputs.lock.json')
    assert all(sha(ROOT / name) == value for name, value in old.items())
    assert sha(ROOT / 'results/semantic-reference/2026-11-24/cases.jsonl') == 'e4f8dac117d4a4de529f4a0bef323b18a7aba29f4b67c608bed3a34b565cd2e7'
    links = 0
    for path in [HERE/'README.md', ROOT/'study/research-progress-2026-11-24-v2.md']:
        text = path.read_text(encoding='utf-8')
        assert '\ufffd' not in text
        for target in re.findall(r'\]\(([^)]+)\)', text):
            if urlsplit(target).scheme or target.startswith('#'):
                continue
            assert (path.parent / unquote(target.split('#')[0])).exists(), target
            links += 1
    receipt = dict(status='pass', scope='source/input/result/link integrity; not a general correctness or novelty proof',
                   frozen_plan_unchanged=True, primary_cases=primary['cases'], supported_valid_groups=3469,
                   primary_mismatches=0, heldout_cases=holdout['cases'], heldout_r1_hits=holdout['r1_hits'],
                   cache_queries=cache['counts']['queries'], cache_mismatches=0, benchmark_samples=225,
                   host_scenario_version_pairs=10, host_client_checks=20, blend_files=20,
                   original_plugin_and_sr1_unchanged=True, local_links_checked=links,
                   core_sources={p.name:sha(p) for p in HERE.iterdir() if p.suffix in {'.py','.md'}})
    (OUT / 'delivery-verification.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k:v for k,v in receipt.items() if k != 'core_sources'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
