"""Read-only IS1 delivery reconstruction; --seal writes the initial receipt once."""
from collections import Counter
from pathlib import Path
import sys
from common import ROOT, HERE, OUT, PRIOR, read, save, sha, decode, encode, semantic, digest

MUTABLE = ['.research/STATE.md', 'study/research-progress-2026-11-24.md']
BACKUPS = ['.research/verification/STATE-before-2026-12-04-is1-rev57.md',
           '.research/verification/plan-before-2026-12-04-is1-rev57.md']


def jsonlines(path):
    return [decode(line) for line in Path(path).read_text(encoding='utf-8').splitlines()]


def inspect():
    prior = read(PRIOR)
    preserved = {p: h for p, h in prior['artifacts'].items() if p not in MUTABLE}
    preserved[PRIOR.relative_to(ROOT).as_posix()] = sha(PRIOR)
    for p, h in preserved.items():
        assert sha(ROOT / p) == h, p
    for stage in ['validated', 'validated-final', 'measured']:
        folder = OUT / stage
        lock = read(folder / 'plan.lock.json')
        assert sha(folder / 'inputs.json') == lock['inputs_sha256']
        assert sha(PRIOR) == lock['prior_receipt_sha256']
        for p, h in lock['sources'].items():
            assert sha(folder / 'snapshot' / p) == h, p
            if stage != 'validated' or not p.startswith('experiments/prefix-checkpoint-v1/'):
                assert sha(ROOT / p) == h, p
        assert sha(ROOT / lock['dependency_lock']) == lock['dependency_sha256']
    assert (OUT / 'validated/failure.json').exists()
    v = OUT / 'validated-final'
    assert not (v / 'failure.json').exists()
    inputs, summary = read(v / 'inputs.json'), read(v / 'summary.json')
    rows = jsonlines(v / 'records.jsonl')
    counts = Counter(r['kind'] for r in rows)
    assert counts == dict(inherited=2106, inherited_comparison=2106, new=60, boundary=25)
    assert summary['counts']['inherited'] == len(inputs['inherited_unique']) == counts['inherited']
    inherited = [r for r in rows if r['kind'] == 'inherited']
    for item, row in zip(inputs['inherited_unique'], inherited):
        assert digest(item['query']) == row['query_sha256']
    comparisons = [r for r in rows if r['kind'] == 'inherited_comparison']
    variations = 0
    for row, comp in zip(inherited, comparisons):
        values = [semantic(row[m]) for m in ['baseline', 'cold', 'growth']]
        assert comp['name'] == row['name']
        if comp['byte_equal']:
            assert len({encode(x) for x in values}) == 1
        else:
            variations += 1
            for value, check in zip(values, comp['independently_valid_witnesses']):
                assert value['status'] == check['independent']['status'] == 'CONFLICT'
                assert value['witness'].pop('ideal_mask') == check['mask']
            assert len({encode(x) for x in values}) == 1
    assert variations == summary['counts']['inherited_witness_variation'] == 3
    expected = {}
    for r in rows:
        if r['kind'] == 'new':
            assert encode(semantic(r['baseline'])) == encode(semantic(r['cold'])) == encode(semantic(r['growth']))
            assert r['oracle']['status'] == r['baseline']['status'] == 'SAFE'
            assert r['oracle']['state'] == r['baseline']['state']
            expected[r['name']] = digest(semantic(r['baseline']))
        elif r['kind'] == 'boundary':
            assert encode(semantic(r['baseline'])) == encode(semantic(r['growth']))
    measured = OUT / 'measured'
    timings = jsonlines(measured / 'timings.jsonl')
    m = read(measured / 'summary.json')
    assert len(timings) == m['calls'] == 540
    assert len({(r['repeat'], r['name'], r['mode']) for r in timings}) == 540
    for r in timings:
        assert r['semantic_sha256'] == expected[r['name']]
    assert len(read(measured / 'memory.json')) == m['memory_flows'] == 36
    assert len(read(measured / 'preparation.json')) == m['preparation_calls'] == 360
    return preserved, dict(status='pass', inherited_unique=2106, inherited_byte_equal=2103,
                           inherited_valid_witness_variation=3, new_unique=60, new_oracle_pass=60,
                           boundary_checks=25, timed_calls=540, preparation_calls=360, memory_flows=36,
                           prior_preserved=len(preserved))


def main(seal=False):
    preserved, result = inspect()
    receipt = OUT / 'delivery-verification.json'
    if seal:
        assert not receipt.exists()
        old = read(PRIOR)
        for p, backup in zip(MUTABLE, BACKUPS):
            assert sha(ROOT / backup) == old['artifacts'][p], backup
        paths = [p for p in OUT.rglob('*') if p.is_file()]
        paths += list(HERE.glob('*.py')) + list(HERE.glob('*.md'))
        paths += [ROOT / p for p in MUTABLE + BACKUPS]
        paths += [ROOT / 'study/research-progress-2026-12-04-prefix-checkpoint.md']
        artifacts = dict(preserved)
        artifacts.update({p.relative_to(ROOT).as_posix(): sha(p) for p in paths})
        save(receipt, dict(result, artifacts=artifacts))
    else:
        saved = read(receipt)
        for p, h in saved['artifacts'].items():
            assert sha(ROOT / p) == h, p
        assert {k: saved[k] for k in result} == result
    print(encode(dict(result, artifacts=len(read(receipt)['artifacts']))))


if __name__ == '__main__':
    main('--seal' in sys.argv)
