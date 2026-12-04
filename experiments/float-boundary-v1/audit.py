"""FP1 raw-record reconstruction and immutable delivery seal."""
from fractions import Fraction as F
from pathlib import Path
import sys
from run import ROOT, HERE, OUT, PRIOR, read, save, sha, decode, encode, summarize
from model import cases, predictions, EPS

BASE = OUT.parent
MUTABLE = ['.research/STATE.md', 'study/research-progress-2026-11-24.md']
BACKUPS = ['.research/verification/STATE-before-2026-12-04-fp1-rev58.md',
           '.research/verification/plan-before-2026-12-04-fp1-rev58.md']


def inspect():
    old = read(PRIOR)
    preserved = {p: h for p, h in old['artifacts'].items() if p not in MUTABLE}
    preserved[PRIOR.relative_to(ROOT).as_posix()] = sha(PRIOR)
    for p, h in preserved.items():
        assert sha(ROOT / p) == h, p
    for folder in [BASE, BASE / 'verified', OUT]:
        lock = read(folder / 'plan.lock.json')
        assert sha(folder / 'inputs.json') == lock['inputs_sha256']
        assert sha(PRIOR) == lock['prior_receipt_sha256']
        for p, h in lock['sources'].items():
            assert sha(folder / 'snapshot' / p) == h, p
            if folder == OUT:
                assert sha(ROOT / p) == h, p
        for version, binary in lock['binaries'].items():
            assert sha(Path(binary['path'])) == binary['sha256']
    assert read(OUT / 'inputs.json') == cases()
    summary = read(OUT / 'summary.json')
    records = {}
    totals = dict(cases=0, objects=0, accepted=0, numeric_guard=0, unsupported_mapping=0, reopened=0)
    for version in ['4.5.15', '5.2.3']:
        for variant in ['default', 'identity']:
            folder = OUT / version / variant
            rows = [decode(line) for line in (folder / 'records.jsonl').read_text(encoding='utf-8').splitlines()]
            assert len(rows) == 363
            assert set(read(folder / 'exit-codes.json').values()) == {0}
            assert read(folder / 'environment.json')['version'].startswith(version)
            for case, row in zip(cases(), rows):
                assert row['name'] == case['name']
                pred = predictions(case)
                assert pred == row['predictions']
                errors = {k: abs(F.from_float(value) - pred['values'][k]) for k, value in row['actual'].items()}
                assert errors == row['errors'] and row['output_error'] == errors[case['output']]
                assert row['bounds_cover'] == all(errors[k] <= pred['bounds'][k] for k in errors)
                for key, branch in row['branches'].items():
                    e = case['initial'][key]['expr']
                    actual = e['low'] if row['actual'][e['control']] < float(e['threshold']) else e['high']
                    assert branch == dict(actual=actual, ideal=pred['guards'][key]['branch'],
                                          equal=actual == pred['guards'][key]['branch'])
                if variant == 'identity':
                    assert row['mapping_supported'] and row['bounds_cover']
                    assert all(not d['mapping_points'] and not d['modifiers'] for d in row['drivers'].values())
                if row['accepted']:
                    assert row['output_error'] <= EPS and all(x['equal'] for x in row['branches'].values())
            checks = read(folder / 'reopened.json')
            assert len(checks) == 8 and all(x['equal'] for x in checks)
            for check in checks:
                assert (folder / check['blend']).is_file()
            stats = summarize(folder)
            assert stats == read(folder / 'summary.json') == summary['results'][version][variant]
            if variant == 'identity':
                assert stats['accepted'] > 0
            for key in totals:
                totals[key] += stats[key]
            records[(version, variant)] = rows
    identity_differences = sum(a['actual'] != b['actual'] for a, b in
                               zip(records[('4.5.15', 'identity')], records[('5.2.3', 'identity')]))
    default_differences = sum(a['actual'] != b['actual'] for a, b in
                              zip(records[('4.5.15', 'default')], records[('5.2.3', 'default')]))
    return preserved, dict(status='pass', unique_scenes=363, final_totals=totals,
                           identity_cross_version_differences=identity_differences,
                           default_cross_version_differences=default_differences,
                           preserved_initial_failure=True, preserved_vacuous_identity_attempt=True,
                           prior_preserved=len(preserved))


def main(seal=False):
    preserved, result = inspect()
    receipt = BASE / 'delivery-verification.json'
    if seal:
        assert not receipt.exists()
        old = read(PRIOR)
        for p, b in zip(MUTABLE, BACKUPS):
            assert sha(ROOT / b) == old['artifacts'][p]
        paths = [p for p in BASE.rglob('*') if p.is_file()]
        paths += list(HERE.glob('*.py')) + list(HERE.glob('*.md'))
        paths += [ROOT / p for p in MUTABLE + BACKUPS]
        paths += [ROOT / 'study/research-progress-2026-12-04-float-boundary.md']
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
