"""Read-only SV2 evidence audit; --seal writes a new, non-overwriting receipt."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, permutations
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/servois2-multievent-v1/2026-12-03'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def decode(value):
    if isinstance(value, dict):
        if set(value) == {'$q'}: return Fraction(*value['$q'])
        return {key: decode(item) for key, item in value.items()}
    if isinstance(value, list): return [decode(item) for item in value]
    return value


def prefixes(query):
    names = [event['id'] for event in query['proposals']]
    parents = {name: {a for a, b in query['edges'] if b == name} for name in names}
    result = {}
    for count in range(len(names) + 1):
        for prefix in permutations(names, count):
            if any(not parents[name] <= set(prefix[:index]) for index, name in enumerate(prefix)):
                continue
            result[prefix] = [name for name in names if name not in prefix and parents[name] <= set(prefix)]
    return result


def process_files(folder, row):
    assert row['exit_code'] == 0 and not row['timeout'], row
    assert row['seconds'] >= 0
    stdout = (folder / row['stdout_file']).read_text(encoding='utf-8')
    stderr = (folder / row['stderr_file']).read_text(encoding='utf-8')
    process = read(folder / row['stdout_file'].replace('.stdout.txt', '.process.json'))
    assert process == row
    return stdout, stderr


def main(seal=False):
    folder = OUT / 'validated'
    rows, inputs, summary = read(folder / 'records.json'), read(folder / 'inputs.json'), read(folder / 'summary.json')
    plan = read(folder / 'plan.lock.json')
    assert sha(folder / 'inputs.json') == plan['input_sha256']
    assert len(rows) == len(inputs) == len({json.dumps(row['query'], sort_keys=True) for row in inputs}) == 150
    assert Counter(row['origin'] for row in rows) == {'sv2_manual': 16, 'sv2_generated': 48, 'sv1_inherited': 86}
    hashes = read(folder / 'source-manifest.json')
    for relative, digest in hashes.items():
        assert sha(ROOT / relative) == sha(folder / 'snapshot' / relative) == digest, relative
    counts = Counter()
    kinds = Counter()
    statuses = Counter()
    for row, case in zip(rows, inputs):
        raw = folder / f'{row["index"]:03d}'
        assert row['name'] == case['name']
        checks, contexts = read(raw / 'checks.json'), read(raw / 'prefixes.json')
        expected = prefixes(case['query'])
        assert {tuple(context['prefix']) for context in contexts} == set(expected)
        assert len(contexts) == len(expected) == row['prefixes']
        wanted = {(prefix, a, b, kind) for prefix, enabled in expected.items()
                  for a, b, kind in ([(name, 'probe', 'legality') for name in enabled]
                                    + [(a, b, 'swap') for a, b in combinations(enabled, 2)])}
        actual = {(tuple(c['prefix']), c['a'], c['b'], c['kind']) for c in checks}
        assert actual == wanted and len(checks) == len(wanted) == row['author_calls']
        for check in checks:
            stdout, stderr = process_files(raw, check['process'])
            values = re.findall(r'^Valid: (true|false)\s*$', stdout, re.M)
            assert values == [str(check['passed']).lower()]
            assert '(set-logic ALL)' in stdout and '(check-sat)' in stdout
            out, err = process_files(raw, check['nonvacuity']['process'])
            assert not err and out.strip() == check['nonvacuity']['result'] == 'sat'
            counts['author_calls'] += 1
            counts['nonvacuity'] += 1
            kinds[check['kind']] += 1
        for context in contexts:
            out, err = process_files(raw, context['process'])
            assert not err and out.split() == context['symbolic_check'] == ['sat', 'unsat']
            assert context['enabled'] == expected[tuple(context['prefix'])]
            counts['prefixes'] += 1
        status = 'SAFE' if all(c['passed'] for c in checks) else 'CONFLICT'
        assert status == row['full'] == row['hc2']['status'] == row['reference']['status']
        if status == 'SAFE': assert decode(row['hc2']['state']) == decode(row['reference']['state'])
        if 'expected' in case: assert status == case['expected']
        assert row['initial_only'] == ('SAFE' if all(c['passed'] for c in checks if not c['prefix']) else 'CONFLICT')
        assert row['pair_only'] == ('SAFE' if all(c['passed'] for c in checks if c['kind'] == 'swap') else 'CONFLICT')
        cost = row['cost']
        assert all(value >= 0 for value in cost.values())
        assert abs(cost['query_wall_seconds'] - sum(cost[key] for key in [
            'complete_query_seconds', 'offline_reference_seconds', 'offline_diagnostic_seconds', 'harness_seconds'])) < 1e-8
        statuses[status] += 1
    assert counts == {'author_calls': 1221, 'nonvacuity': 1221, 'prefixes': 1091}
    assert summary['statuses'] == statuses and summary['author_calls'] == counts['author_calls']
    guards = read(folder / 'domain-guards.json')
    assert len(guards) == 12 and all(row['status'] == 'OUTSIDE_DOMAIN' for row in guards)
    for mode in ['initial_only', 'pair_only']:
        assert summary[mode + '_false_safe'] == [row['name'] for row in rows if row[mode] == 'SAFE' and row['full'] == 'CONFLICT']
    assert 'three_binding_cycle' in summary['initial_only_false_safe']
    assert 'ordered_bad_entry_no_swappable_pair' in summary['pair_only_false_safe']
    pilot = read(OUT / 'pilot-2/summary.json')
    assert pilot['status'] == 'pass' and pilot['author_calls'] == 42
    failure = read(OUT / 'pilot-1/failure.json')
    assert failure['status'] == 'failed' and failure['author_calls'] == 0
    prior = read(ROOT / 'results/active-entry-v1/2026-12-03/delivery-verification.json')
    closure = read(OUT / 'reference-closure/source-closure.json')
    repeated = read(OUT / 'reference-closure/summary.json')
    assert repeated == dict(status='pass', source_paths=8, initially_unlisted=6, repeated_inputs=150,
        repeated_model_calls=300, repeated_prefixes=1091, new_inputs=0, new_author_calls=0,
        scope='provenance supplement and reference rerun; not additional experimental samples')
    assert sha(HERE / 'reference_closure.py') == closure['script_sha256']
    assert sha(ROOT / closure['prior_plan']) == closure['prior_plan_sha256'] == prior['artifacts'][closure['prior_plan']]
    for relative, entry in closure['sources'].items():
        assert sha(ROOT / relative) == entry['sha256']
        assert sha(OUT / 'reference-closure/snapshot' / relative) == entry['sha256']
        assert sha(ROOT / entry['prior_snapshot']) == prior['artifacts'][entry['prior_snapshot']] == entry['sha256']
    reread = read(OUT / 'reference-closure/records.json')
    assert len(reread) == 150 and sum(r['prefixes'] for r in reread) == 1091
    for a, b in zip(reread, rows): assert a['index'] == b['index'] and a['status'] == b['full']
    mutable = {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}
    for relative, digest in prior['artifacts'].items():
        if relative in mutable: continue
        assert sha(ROOT / relative) == digest, relative
    report = ROOT / 'study/research-progress-2026-12-03-servois2-multievent.md'
    for doc in [report, HERE / 'README.md', HERE / 'PROTOCOL.md']:
        for link in re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if '://' in link or link.startswith('#'): continue
            path = (doc.parent / link.split('#')[0]).resolve()
            assert path.exists() or path == OUT / 'delivery-verification.json', path
    state = (ROOT / '.research/STATE.md').read_text(encoding='utf-8')
    revision = int(re.search(r'- revision：(\d+)', state)[1])
    if seal:
        assert revision == 49
        assert '<!-- SV2_' not in report.read_text(encoding='utf-8')
        before = ROOT / '.research/verification/STATE-before-2026-12-03-sv2-rev48.md'
        oldplan = ROOT / '.research/verification/progress-before-2026-12-03-sv2.md'
        assert sha(before) == prior['artifacts']['.research/STATE.md']
        assert sha(oldplan) == prior['artifacts']['study/research-progress-2026-11-24.md']
        branch = lambda text: [line for line in text.splitlines() if line.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
        assert len(branch(state)) == 2 and branch(state) == branch(before.read_text(encoding='utf-8'))
        plantext = (ROOT / 'study/research-progress-2026-11-24.md').read_text(encoding='utf-8')
        for task in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9']:
            assert re.search(r'- \[ \] \*\*' + task + r'[:：]', plantext), task
    result = dict(status='pass', created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(), state_revision=revision,
        unique_inputs=150, new_inputs=64, statuses=statuses, counts=counts, checks_by_kind=kinds,
        initial_source_paths=len(hashes), verified_research_source_paths=len(set(hashes) | set(closure['sources'])),
        supplemental_reference_inputs=150, supplemental_reference_prefixes=1091, guards=12,
        prior_immutable_artifacts=len(prior['artifacts']) - len(mutable),
        separate_pilot_author_calls=42, retained_failure_before_author_calls=1,
        initial_only_false_safe=summary['initial_only_false_safe'], pair_only_false_safe=summary['pair_only_false_safe'],
        limits=summary['limits'])
    if seal:
        receipt = OUT / 'delivery-verification.json'
        assert not receipt.exists()
        artifacts = {path for path in OUT.rglob('*') if path.is_file() and '__pycache__' not in path.parts}
        artifacts.update(path for path in HERE.iterdir() if path.is_file() and path.suffix in {'.py', '.md'})
        artifacts.update([report, ROOT / '.research/STATE.md', ROOT / 'study/research-progress-2026-11-24.md', before, oldplan])
        result['artifacts'] = {path.relative_to(ROOT).as_posix(): sha(path) for path in sorted(artifacts)}
        receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print({key: value for key, value in result.items() if key != 'artifacts'}, flush=True)


if __name__ == '__main__':
    main('--seal' in sys.argv)
