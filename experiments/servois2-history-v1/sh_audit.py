"""Reconstruct SV3 evidence without rerunning author subprocesses; seal once."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from itertools import combinations, permutations
import re
import sys

from sh_support import ROOT, HERE, OUT, PRIOR, SV2, author, read, save, sha, key, verify_snapshot
from sh_bridge import Compiler, serialize


def process(folder, row):
    assert row['exit_code'] == 0 and not row['timeout'] and row['seconds'] >= 0
    recorded = read(folder / row['stdout_file'].replace('.stdout.txt', '.process.json'))
    assert recorded == row
    return (folder / row['stdout_file']).read_text(encoding='utf-8'), (folder / row['stderr_file']).read_text(encoding='utf-8')


def prefixes(q, oracle):
    _, views = oracle.hc.context_views(q['history'], q['proposals'])
    ids = [e['id'] for e in q['history'] + q['proposals']]
    parents = {name: set(views[name]) | {a for a, b in q['edges'] if b == name} for name in ids}
    result = {}
    for n in range(len(ids) + 1):
        for order in permutations(ids, n):
            if all(parents[e] <= set(order[:i]) for i, e in enumerate(order)):
                result[order] = [e for e in ids if e not in order and parents[e] <= set(order)]
    return result


def relation(q, oracle):
    names, views = oracle.hc.context_views(q['history'], q['proposals'])
    edges = {(a, b) for b, view in views.items() for a in view} | {tuple(e) for e in q['edges']}
    while True:
        grown = edges | {(a, d) for a, b in edges for c, d in edges if b == c}
        if grown == edges: break
        edges = grown
    return None if any((e, e) in edges for e in names) else frozenset(edges)


def main(seal=False):
    prepared, validated = OUT / 'prepared', OUT / 'validated'
    sources = set(); snapshots = 0
    for folder in [prepared, validated]:
        lock = verify_snapshot(folder); sources.update(lock['sources']); snapshots += len(lock['sources'])
        assert lock['prior_receipt'] == sha(PRIOR / 'delivery-verification.json')
        assert lock['sv2_receipt'] == sha(SV2 / 'delivery-verification.json')
    runtime = read(validated / 'plan.lock.json')['runtime']
    source_lock = read(ROOT / 'references/algorithm-baselines/servois2-atva2023-v1/source.lock.json')
    for path, digest in source_lock['files'].items():
        assert sha(ROOT / 'references/algorithm-baselines/servois2-atva2023-v1/source' / path) == digest
    assert runtime['author_files'] == len(source_lock['files']) == 186
    assert runtime['archive_sha256'] == source_lock['sha256'] and runtime['commit'] == source_lock['embedded_git_commit']
    postcheck = read(OUT / 'runtime-postcheck.json')
    assert postcheck['status'] == 'pass' and postcheck['runtime'] == runtime
    assert postcheck['script_sha256'] == sha(HERE / 'sh_runtime_audit.py')
    for path, digest in runtime['executable_and_linked_hashes'].items():
        if sys.platform != 'win32' or path in {'build/servois2/src/_build/default/run.exe', 'sysroot/usr/bin/z3'}:
            assert sha(author.RUNTIME / path) == digest
    assert runtime['dependency_lock_sha256'] == sha(author.RUNTIME / 'dependencies.lock.json')
    assert all(sha(prepared / (name + '.json')) == digest for name, digest in read(validated / 'inputs.json')['source_hashes'].items())
    queries = read(prepared / 'queries.json'); expected = read(prepared / 'records.json')
    rows = read(validated / 'records.json'); plan = read(prepared / 'inputs.json')
    summary = read(validated / 'summary.json'); pre = read(prepared / 'summary.json')
    assert summary['status'] == pre['status'] == 'pass'
    assert len(queries) == len(expected) == len(rows) == len({key(q['query']) for q in queries}) == 116
    oracle = author.load('sv3_audit_reference', 'experiments/binding-semantics-v2/oracle.py')
    counts = Counter(); statuses = Counter(); observed_origins = Counter(); costs = Counter(); histories = Counter()
    root_indices = set()
    for qrow, ref, row in zip(queries, expected, rows):
        index = qrow['index']; raw = validated / f'{index:03d}'; q = qrow['query']
        assert index == row['index'] == ref['index']
        assert read(raw / 'result.json') == {k: v for k, v in row.items() if k != 'index'}
        assert key(row['hc2']) == key(ref['hc2']) and key(row['reference']) == key(ref['reference'])
        assert row['full'] == ref['reference']['status'] == ref['hc2']['status']
        statuses[row['full']] += 1; observed_origins[qrow['origin']] += 1
        histories['with_history'] += bool(q['history'])
        histories['with_parent'] += any(e['parent'] is not None for e in q['history'] + q['proposals'])
        histories['five_events'] += len(q['history']) + len(q['proposals']) == 5
        contexts = read(raw / 'prefixes.json'); checks = read(raw / 'checks.json')
        allowed = prefixes(q, oracle); compiler = Compiler(q)
        assert set(allowed) == {tuple(p['prefix']) for p in contexts} and len(contexts) == len(allowed) == row['prefixes']
        wanted = {(p, a, 'probe', 'legality') for p, enabled in allowed.items() for a in enabled}
        wanted |= {(p, a, b, 'swap') for p, enabled in allowed.items() for a, b in combinations(enabled, 2)}
        assert wanted == {(tuple(c['prefix']), c['a'], c['b'], c['kind']) for c in checks}
        assert len(wanted) == len(checks) == row['author_calls']
        for i, context in enumerate(contexts):
            prefix = tuple(context['prefix']); assert context['enabled'] == allowed[prefix]
            assert (raw / f'prefix-{i:02d}.yml').read_text(encoding='utf-8') == serialize(compiler.spec(prefix))
            assert key(context['reference']) == key(ref['prefixes'][i]['reference'])
            assert context['symbolic'] == ref['prefixes'][i]['symbolic'] == ['sat', 'unsat']
            output, error = process(raw, context['process']); assert not error and output.split() == ['sat', 'unsat']
            counts['prefix_smt_calls'] += 1
        for check in checks:
            output, _ = process(raw, check['process'])
            assert re.findall(r'^Valid: (true|false)\s*$', output, re.M) == [str(check['passed']).lower()]
            output, error = process(raw, check['nonvacuity']['process'])
            assert not error and output.strip() == check['nonvacuity']['result'] == 'sat'
            counts['author_calls'] += 1; counts['nonvacuity'] += 1; counts[check['kind']] += 1
        assert row['full'] == ('SAFE' if all(c['passed'] for c in checks) else 'CONFLICT')
        counts['generations'] += len(ref['generation'])
        for name, seconds in row['cost'].items(): assert seconds >= 0; costs[name] += seconds
        assert abs(row['cost']['author_seconds'] - sum(c['process']['seconds'] for c in checks)) < 1e-9
    assert dict(statuses) == pre['statuses'] == summary['statuses']
    assert dict(observed_origins) == pre['origins']
    assert counts['author_calls'] == summary['author_calls'] == pre['expected_author_calls'] == 715
    assert counts['prefix_smt_calls'] == summary['prefixes'] == pre['prefixes'] == 725
    assert counts['generations'] == pre['generations'] == 365
    catalogs = read(prepared / 'catalogs.json'); planning = read(validated / 'planning.json')
    assert len(catalogs) == len(planning) == summary['planning_roots'] == 8
    for catalog, result in zip(catalogs, planning):
        q = catalog['root']['query']; ids = [e['id'] for e in q['proposals']]
        options = [(a, b) for a in ids for b in ids if a != b and [a, b] not in q['edges']]
        wanted = [tuple(chosen) for n in range(len(options) + 1) for chosen in combinations(options, n)]
        assert [tuple(map(tuple, t['extra_edges'])) for t in catalog['attempts']] == wanted
        relations = {}; minima = {}; feasible = []
        for attempt in catalog['attempts']:
            closed = relation(dict(q, edges=q['edges'] + attempt['extra_edges']), oracle)
            if closed is None: assert attempt['status'] == 'UNSCHEDULABLE'; continue
            rep = catalog['representatives'][attempt['representative']]
            assert relation(rep['query'], oracle) == closed
            assert rep['min_edges'] <= len(attempt['extra_edges'])
            minima[closed] = min(minima.get(closed, 999), len(attempt['extra_edges']))
        for rep in catalog['representatives']:
            closed = relation(rep['query'], oracle); assert closed not in relations; relations[closed] = rep
            assert rep['min_edges'] == minima[closed]
            index = rep['input_index']; root_indices.add(index)
            assert queries[index]['query'] == rep['query']
            if rows[index]['full'] == 'SAFE': feasible.append(rep)
        assert set(relations) == set(minima)
        assert result['author_safe_representatives'] == [r['input_index'] for r in feasible]
        assert result['status'] == ('PLANNED' if feasible else 'UNRESOLVED')
        assert result['min_edges'] == (min(r['min_edges'] for r in feasible) if feasible else None)
        for baseline in [catalog['reference'], *catalog['baseline'].values()]:
            assert all(result[k] == baseline[k] for k in ['status', 'min_edges'])
        if feasible:
            assert all(rows[r['input_index']]['reference']['state'] == catalog['reference']['state'] for r in feasible)
        counts['catalog_attempts'] += len(catalog['attempts']); counts['catalog_representatives'] += len(relations)
    assert counts['catalog_attempts'] == pre['catalog_attempts'] == 272
    assert counts['catalog_representatives'] == pre['catalog_representatives'] == len(root_indices) == 75
    guards = read(prepared / 'guards.json')
    assert len(guards) == pre['guarded'] == 11 and all(g['status'] == 'OUTSIDE_DOMAIN' for g in guards)
    assert guards[0]['hc2']['status'] == 'UNKNOWN'
    aliases = [alias for q in queries for alias in q['aliases']]
    assert len(plan['manual']) == 18 and len(plan['generated']) == 24
    assert sum(q['origin'] == 'generated' for q in queries) + sum(a['origin'] == 'generated' for a in aliases) == 24
    wrong_inputs = read(prepared / 'ablations.json'); wrong = read(validated / 'ablations.json'); wrong_costs = Counter()
    for qrow, row in zip(wrong_inputs, wrong):
        raw = validated / f'ablation-{row["index"]:02d}'; compiler = Compiler(qrow['query'], qrow['policy'])
        contexts, checks = read(raw / 'prefixes.json'), read(raw / 'checks.json'); allowed = prefixes(qrow['query'], oracle)
        assert len(contexts) == len(allowed) == row['prefixes']
        for i, context in enumerate(contexts):
            assert tuple(context['prefix']) in allowed
            assert (raw / f'prefix-{i:02d}.yml').read_text(encoding='utf-8') == serialize(compiler.spec(context['prefix']))
        wanted = {(p, a, 'probe', 'legality') for p, enabled in allowed.items() for a in enabled}
        wanted |= {(p, a, b, 'swap') for p, enabled in allowed.items() for a, b in combinations(enabled, 2)}
        assert wanted == {(tuple(c['prefix']), c['a'], c['b'], c['kind']) for c in checks}
        assert len(checks) == row['author_calls']
        for check in checks:
            output, _ = process(raw, check['process'])
            assert re.findall(r'^Valid: (true|false)\s*$', output, re.M) == [str(check['passed']).lower()]
            output, error = process(raw, check['nonvacuity']['process'])
            assert not error and output.strip() == 'sat'
            counts['ablation_author_calls'] += 1; counts['nonvacuity'] += 1
        assert row['full'] == ('SAFE' if all(c['passed'] for c in checks) else 'CONFLICT')
        assert row['full'] == qrow['expected_ablation'] and row['full'] != qrow['expected'] == row['reference']['status']
        for name, seconds in row['cost'].items(): assert seconds >= 0; wrong_costs[name] += seconds
    assert len(wrong) == summary['ablations'] == 4
    assert counts['ablation_author_calls'] == summary['ablation_author_calls']
    assert counts['nonvacuity'] == summary['author_nonvacuity_sat']
    for name, seconds in costs.items(): assert abs(summary['costs']['main'][name] - seconds) < 1e-8
    for name, seconds in wrong_costs.items(): assert abs(summary['costs']['ablations'][name] - seconds) < 1e-8
    prior = read(PRIOR / 'delivery-verification.json'); mutable = {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}
    backups = {'.research/STATE.md': ROOT / '.research/verification/STATE-before-2026-12-03-sv3-rev51.md',
        'study/research-progress-2026-11-24.md': ROOT / '.research/verification/plan-before-2026-12-03-sv3-rev51.md'}
    for path, backup in backups.items(): assert sha(backup) == prior['artifacts'][path], path
    for path, digest in prior['artifacts'].items():
        if path not in mutable: assert sha(ROOT / path) == digest, path
    assert not list(OUT.rglob('failure.json'))
    report = ROOT / 'study/research-progress-2026-12-03-servois2-history.md'; links = 0
    for doc in [HERE / 'README.md', HERE / 'PROTOCOL.md', report]:
        for link in re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if '://' in link or link.startswith('#'): continue
            assert (doc.parent / link.split('#')[0]).resolve().exists(), (doc, link); links += 1
    result = dict(status='pass', audited_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        unique_inputs=len(rows), origins=dict(observed_origins), statuses=dict(statuses), history_coverage=dict(histories),
        counts=dict(counts), ablation_cases=len(wrong), guarded=len(guards), source_paths=len(sources), source_snapshots=snapshots,
        author_files=runtime['author_files'], author_commit=runtime['commit'], prior_immutable_artifacts=len(prior['artifacts']) - len(mutable),
        links=links, scope='Record reconstruction plus file verification; no author rerun or new sample count',
        audit_source='Added after experiment; included in delivery receipt, not runtime snapshots')
    receipt = OUT / 'delivery-verification.json'
    if seal:
        assert not receipt.exists()
        state = (ROOT / '.research/STATE.md').read_text(encoding='utf-8')
        assert '- revision：52' in state and 'SV3含观察历史外部语义对照完成' in state
        branches = lambda t: [line for line in t.splitlines() if line.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
        assert branches(state) == branches(backups['.research/STATE.md'].read_text(encoding='utf-8'))
        master = (ROOT / 'study/research-progress-2026-11-24.md').read_text(encoding='utf-8')
        assert all(re.search(r'^- \[ \] \*\*' + p + r'：', master, re.M) for p in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9'])
        paths = {p for p in OUT.rglob('*') if p.is_file()}
        paths.update(p for p in HERE.iterdir() if p.is_file())
        paths.update([report, *(ROOT / p for p in mutable)])
        paths.update(backups.values())
        result['artifacts'] = {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(paths)}
        save(receipt, result)
    elif receipt.exists():
        saved = read(receipt)
        for p, h in saved['artifacts'].items():
            if p not in mutable: assert sha(ROOT / p) == h, p
        assert all(result[k] == saved[k] for k in result if k != 'audited_at')
    print(key({k: v for k, v in result.items() if k != 'artifacts'}), flush=True)


if __name__ == '__main__': main('--seal' in sys.argv)
