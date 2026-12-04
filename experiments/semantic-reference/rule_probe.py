"""Post-baseline exploratory R1 study. Does not replace or relabel SR1."""
import argparse
from collections import Counter
import hashlib
import importlib.util
from itertools import permutations
import json
from pathlib import Path

from rules import zero_unbind_rule
from run import BASELINE, EXPECTED_BASELINE_SHA256, ROOT, encode, project, wire_operation


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--results', type=Path, default=ROOT / 'results/semantic-reference/2026-11-24')
    args = parser.parse_args()
    folder = args.results.resolve()
    source = folder / 'cases.jsonl'
    baseline_summary = json.loads((folder / 'summary.json').read_text(encoding='utf8'))
    if hashlib.sha256(source.read_bytes()).hexdigest() != baseline_summary['records_sha256']:
        raise SystemExit('Baseline records changed')
    if hashlib.sha256(BASELINE.read_bytes()).hexdigest() != EXPECTED_BASELINE_SHA256:
        raise SystemExit('Baseline source changed')
    spec = importlib.util.spec_from_file_location('codesign_frozen_core', BASELINE)
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    counts, records, errors = Counter(), [], []
    for line in source.read_text(encoding='utf8').splitlines():
        item = json.loads(line)
        if item['reference']['status'] not in ('SAFE', 'CONFLICT'):
            counts['outside_comparison'] += 1
            continue
        room = core.Room()
        seed = room.submit(wire_operation({'creates': item['initial']}, 0, 'seed'), 'setup')
        assert seed['type'] == 'commit'
        for i, op in enumerate(item['history']):
            response = room.submit(wire_operation(op, room.revision, f'prefix_{i}'), 'setup')
            assert response['type'] == 'commit'
        for i, op in enumerate(item['operations']):
            core.apply_edit(room.state, wire_operation(op, room.revision, f'local_{i}'))
        # Candidate-owned snapshot reconstructed with the original interpreter, not the reference.
        evidence = zero_unbind_rule(project(room.state), len(item['history']), item['operations'])
        if evidence is None:
            counts['defer'] += 1
            continue
        counts['rule_safe_groups'] += 1
        record = {'name': item['name'], 'initial': item['initial'], 'operations': item['operations'],
                  'evidence': evidence, 'reference': item['reference']['status'], 'orders': []}
        for order in permutations(range(len(item['operations']))):
            state = room.state
            try:
                for index in order:
                    state = core.apply_edit(state, wire_operation(item['operations'][index], room.revision, str(index)))
                matches = item['reference']['status'] == 'SAFE' and project(state) == item['reference']['state']
            except ValueError:
                matches = False
            counts['rule_orders'] += 1
            counts['matching_orders' if matches else 'violations'] += 1
            record['orders'].append({'order': order, 'matches_reference': matches})
            if not matches:
                errors.append(item['name'])
        counts['previously_rejected_orders'] += sum(o['classification'] == 'over_coordination' for o in item['candidate'])
        records.append(record)
    files = [Path(__file__).parent / name for name in ('rules.py', 'rule_probe.py', 'test_rules.py')]
    result = {'stage': 'exploratory rule chosen after baseline inspection; not held-out validation',
              'baseline_records_sha256': baseline_summary['records_sha256'], 'counts': dict(counts),
              'source_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
              'records': records, 'errors': errors,
              'limits': 'R1 is a pairwise sufficient rule on valid snapshots; not an integrated multi-operation server or novelty claim.'}
    (folder / 'rule-r1.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(encode({'counts': result['counts'], 'errors': errors}))
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
