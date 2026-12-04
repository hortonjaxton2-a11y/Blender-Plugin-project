"""Compare the frozen CoDesign baseline with SR1; standard library only."""
import argparse
from collections import Counter
from datetime import datetime, timezone, timedelta
from fractions import Fraction
import hashlib
import importlib.util
from itertools import permutations
import json
from pathlib import Path
import platform
import sys

from cases import finite_cases, manual_cases
from reference import assess

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / 'plugin/co_design/core.py'
EXPECTED_BASELINE_SHA256 = '7f4fd181543c836d5305fce6ca6b59148b5669bc56e35bc009e3dce8623cf76d'


def jsonable(value):
    if isinstance(value, Fraction):
        return value.numerator if value.denominator == 1 else str(value)
    if isinstance(value, dict):
        return {key: jsonable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [jsonable(item) for item in value]
    return value


def encode(value):
    return json.dumps(jsonable(value), ensure_ascii=False, sort_keys=True)


def integer(value):
    if value != int(value) or abs(value) > 1_000_000:
        raise ValueError('comparison corpus left the exact small-integer intersection')
    return int(value)


def wire_patch(row):
    result = {}
    for key, value in row.items():
        if key in ('x', 'y'):
            result['location.' + key] = integer(value)
        elif key == 'binding':
            result[key] = None if value is None else {
                'source': value['source'], 'weight': integer(value['weight']), 'bias': integer(value['bias'])}
        elif key == 'name':
            result[key] = value
        else:
            raise ValueError('unsupported wire field')
    return result


def wire_object(row):
    result = {f'{kind}.{axis}': (1 if kind == 'scale' else 0)
              for kind in ('location', 'rotation', 'scale') for axis in 'xyz'}
    result.update({'name': row['name'], 'color': [0.3, 0.5, 0.8, 1], 'binding': None,
                   'mesh': {'vertices': [[0, 0, 0], [1, 0, 0], [0, 1, 0]], 'edges': [], 'faces': [[0, 1, 2]]}})
    result.update(wire_patch(row))
    return result


def wire_operation(op, base, identity):
    result = {'id': identity, 'base': base}
    if 'creates' in op:
        result['creates'] = {oid: wire_object(row) for oid, row in op['creates'].items()}
    if 'changes' in op:
        result['changes'] = {oid: wire_patch(row) for oid, row in op['changes'].items()}
    if 'deletes' in op:
        result['deletes'] = list(op['deletes'])
    return result


def project(state):
    result = {}
    for oid, row in state.items():
        b = row['binding']
        result[oid] = {'x': integer(row['location.x']), 'y': integer(row['location.y']), 'name': row['name'],
                       'binding': None if b is None else {'source': b['source'], 'weight': integer(b['weight']),
                                                         'bias': integer(b['bias'])}}
    return result


def candidate_orders(core, item, reference):
    outcomes = []
    for order in permutations(range(len(item['operations']))):
        room = core.Room()
        seed = room.submit(wire_operation({'creates': item['initial']}, 0, 'seed'), 'setup')
        assert seed['type'] == 'commit', seed
        for i, op in enumerate(item['history']):
            response = room.submit(wire_operation(op, room.revision, f'prefix_{i}'), 'setup')
            assert response['type'] == 'commit', response
        base = room.revision
        replies = [room.submit(wire_operation(item['operations'][i], base, f'op_{i}'), f'user_{i}') for i in order]
        accepted = all(reply['type'] == 'commit' for reply in replies)
        final = project(room.state)
        if reference['status'] == 'SAFE':
            label = ('accepted_safe' if final == reference['state'] else 'state_mismatch') if accepted else 'over_coordination'
        else:
            label = 'unsafe_accept' if accepted else 'rejected_conflict'
        outcomes.append({'order': order, 'classification': label, 'responses': [r['type'] for r in replies],
                         'rejections': [{'position': i, 'reason': r['reason'], 'witnesses': r.get('witnesses', [])}
                                        for i, r in enumerate(replies) if r['type'] != 'commit'], 'final': final})
    return outcomes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT / 'results/semantic-reference/2026-11-24')
    args = parser.parse_args()
    digest = hashlib.sha256(BASELINE.read_bytes()).hexdigest()
    if digest != EXPECTED_BASELINE_SHA256:
        raise SystemExit('Baseline changed: freeze and document a new comparison before running.')
    spec = importlib.util.spec_from_file_location('codesign_frozen_core', BASELINE)
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    counts, status_counts, corpus_counts = Counter(), Counter(), Counter()
    generator_stats = {'initial_states': 0, 'valid_operations': 0, 'individually_invalid_operations': 0}
    witnesses = {}
    manual_passed, cases_count = 0, 0
    record_hash = hashlib.sha256()
    files = [Path(__file__).parent / name for name in ('CONTRACT.md', 'reference.py', 'cases.py', 'run.py', 'test_reference.py')]
    frozen = {str(path.relative_to(ROOT)).replace('\\', '/'): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
    frozen['plugin/co_design/core.py'] = digest
    (out / 'inputs.lock.json').write_text(encode(frozen) + '\n', encoding='utf8')
    with (out / 'cases.jsonl').open('w', encoding='utf8', newline='\n') as stream:
        for corpus, items in (('manual', manual_cases()), ('finite', finite_cases(generator_stats))):
            for item in items:
                result = assess(item['initial'], item['history'], item['operations'])
                if item['expected'] is not None:
                    assert result['status'] == item['expected'], (item['name'], result)
                    manual_passed += 1
                orders = candidate_orders(core, item, result) if result['status'] in ('SAFE', 'CONFLICT') else []
                record = {'corpus': corpus, **item, 'reference': result, 'candidate': orders}
                line = encode(record) + '\n'
                stream.write(line)
                record_hash.update(line.encode('utf8'))
                cases_count += 1
                corpus_counts[corpus] += 1
                status_counts[result['status']] += 1
                for observation in orders:
                    label = observation['classification']
                    counts[label] += 1
                    if label in ('unsafe_accept', 'state_mismatch', 'over_coordination'):
                        # Smallest serialized witness seen in this finite corpus, not a global minimality proof.
                        if label not in witnesses or len(line) < len(encode(witnesses[label])):
                            witnesses[label] = record
    summary = {'experiment': 'SR1-v1', 'run_at': datetime.now(timezone(timedelta(hours=8))).isoformat(),
               'python': sys.version, 'executable': sys.executable, 'platform': platform.platform(),
               'cases': cases_count, 'manual_labels_passed': manual_passed, 'corpora': dict(corpus_counts),
               'reference_statuses': dict(status_counts), 'candidate_order_outcomes': dict(counts),
               'generator': generator_stats, 'records_sha256': record_hash.hexdigest(),
               'input_hashes': frozen,
               'limits': ['SR1 snapshot-effect contract only', 'shared-base groups only', 'finite corpus, no proof',
                          'no Blender/network execution', 'exact small-integer comparison, no floating-point generalization']}
    (out / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    (out / 'witnesses.json').write_text(json.dumps(jsonable(witnesses), ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(encode({key: summary[key] for key in ('cases', 'manual_labels_passed', 'corpora', 'reference_statuses',
                                              'candidate_order_outcomes', 'generator', 'records_sha256')}))


if __name__ == '__main__':
    main()
