"""Metamorphic cross-context checks, always compared to fresh full semantics."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from codec import encode
from corpus import affine, generated, manual, node
from evidence_cache import EvidenceCache
import detector
import reference


def main():
    root = Path(__file__).resolve().parents[2]
    output = root / 'results/semantic-v2/2026-11-24/cache-validation'
    output.mkdir(parents=True, exist_ok=False)
    counts, reasons = Counter(), Counter()
    failures, records = [], []
    items = manual() + list(generated())[:300]
    for item in items:
        oracle = reference.assess(item['initial'], item['history'], item['operations'])
        if oracle['status'] not in {'SAFE', 'CONFLICT'}:
            counts['skipped_invalid_or_unknown_seeds'] += 1
            continue
        work = dict(nodes_evaluated=0, state_evaluations=0)
        base = reference.settle(item['initial'], work)
        for operation in item['history']:
            base = reference.apply(base, operation, work)
        base['outside'] = node()
        operations = [dict(o, base=0) for o in item['operations']]
        initial_cache = EvidenceCache()
        seed = initial_cache.assess(base, operations, 0)
        affected, boundary = seed['region'], seed['boundary']
        key = affected[0]
        changes = [
            ('unrelated_value', {'outside': node(71)}, True),
            ('new_zero_outgoing_edge', {'outside': node(expr=affine((key, 0)))}, False),
            ('region_changed', {key: node(base[key]['x'] + 7)}, False),
            ('outside_cycle', {'outside': node(expr=affine(('outside', 0)))}, False),
        ]
        if boundary:
            b = boundary[0]
            changes.append(('boundary_changed', {b: node(base[b]['x'] + 11)}, False))
        for i, (name, patch, expected_hit) in enumerate(changes):
            cache = EvidenceCache()
            cache.assess(base, operations, 0)
            context = deepcopy(base)
            context.update(patch)
            revision = 20 + i
            result = cache.assess(context, [dict(o, base=revision) for o in operations], revision)
            fresh = detector.assess(context, [], operations)
            ref = reference.assess(context, [], operations)
            mismatch = result['status'] != ref['status'] or fresh['status'] != ref['status']
            mismatch |= ref['status'] == 'SAFE' and (result.get('state') != ref['state'] or fresh.get('state') != ref['state'])
            mismatch |= result['cache_hit'] != expected_hit
            counts['queries'] += 1
            counts['hits'] += result['cache_hit']
            counts[result['status']] += 1
            reasons[result['cache_reason']] += 1
            record = dict(seed=item['name'], mutation=name, initial=context, operations=operations,
                          cache_status=result['status'], reference_status=ref['status'], hit=result['cache_hit'],
                          reason=result['cache_reason'], mismatch=bool(mismatch))
            records.append(encode(record))
            if mismatch:
                failures.append(dict(record=record, reference=ref, cached=result, fresh=fresh))
    text = '\n'.join(records) + '\n'
    (output / 'records.jsonl').write_text(text, encoding='utf-8', newline='\n')
    summary = dict(counts=counts, miss_or_hit_reasons=reasons, failures=len(failures),
                   records_sha256=hashlib.sha256(text.encode()).hexdigest(),
                   scope='post-primary-run metamorphic validation; not independent holdout or broad performance evidence')
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    (output / 'failures.json').write_text(encode(failures) + '\n', encoding='utf-8')
    print(encode(summary))
    assert not failures, 'Retained cache failures'


if __name__ == '__main__':
    main()
