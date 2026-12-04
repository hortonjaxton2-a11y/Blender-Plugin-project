"""Read-only TA1 evidence audit; does not rerun the search experiment."""
import ast
from collections import Counter
import json
import re
from common import ROOT, HERE, OUT, PRIOR, MUTABLE, BACKUPS, read, sha

REPORT = ROOT / 'study/research-progress-2026-12-04-me1-theory-audit.md'


def audit(require_receipt=True):
    prior = read(PRIOR)
    immutable = {p: h for p, h in prior['artifacts'].items() if p not in MUTABLE}
    immutable[PRIOR.relative_to(ROOT).as_posix()] = sha(PRIOR)
    for p, h in immutable.items():
        assert sha(ROOT / p) == h, p
    for p, b in zip(MUTABLE, BACKUPS):
        assert sha(ROOT / b) == prior['artifacts'][p], b
    folder = OUT / 'primary'
    lock = read(folder / 'plan.lock.json')
    assert lock['prior_receipt_sha256'] == sha(PRIOR)
    assert lock['inputs_sha256'] == sha(folder / 'inputs.json')
    for p, h in lock['sources'].items():
        assert sha(ROOT / p) == h == sha(folder / 'snapshot' / p), p
    inputs, summary = read(folder / 'inputs.json'), read(folder / 'summary.json')
    assert summary['status'] == 'pass'
    detection = read(folder / 'detection.json')
    assert len(detection) == len(inputs['detection']) == 2056
    counts = Counter()
    total = Counter()
    for source, r in zip(inputs['detection'], detection):
        assert source['name'] == r['name']
        counts[r['reference']['status']] += 1
        assert r['reference']['status'] == r['exact']['status'] == r['poly']['status']
        if r['reference']['status'] == 'SAFE':
            assert r['reference']['state'] == r['exact']['state'] == r['poly']['state']
        assert not r['reference'].get('state_differences')
        assert not r['reference'].get('obligation_violations') or r['reference']['status'] == 'CONFLICT'
        for key in ['checked_transitions', 'complete_orders', 'successful_prefixes', 'unique_ideals']:
            total[key] += r['reference'].get(key, 0)
    assert counts == {'SAFE': 942, 'CONFLICT': 957, 'INVALID': 157}
    assert dict(total) == summary['detection']['totals']
    planning, plan_summary = read(folder / 'planning.json'), read(folder / 'planning-summary.json')
    totals = Counter()
    for p, s in zip(planning, plan_summary):
        assert p['name'] == s['name']
        groups = p['groups']
        safe = [mask for g in groups if g['status'] == 'SAFE' for mask in g['masks']]
        minimum = min((g['min_edges'] for g in groups if g['status'] == 'SAFE'), default=None)
        assert minimum == s['independent_min_edges'] == s['candidate']['min_edges']
        assert len(safe) == s['safe_direct_edge_sets']
        all_masks = [mask for g in groups for mask in g['masks']]
        assert len(all_masks) == len(set(all_masks))
        assert len(all_masks) + s['cyclic_subsets'] == s['edge_subsets'] == 4096
        for g in groups:
            assert min(mask.bit_count() for mask in g['masks']) == g['min_edges']
        for c in p['clauses']:
            bits = sum(1 << i for i, e in enumerate(p['options']) if e in c['edges'])
            assert bits == c['mask'] and all(mask & bits for mask in safe)
        assert len(p['clauses']) * len(safe) == s['clause_safe_set_pairs']
        for k in ['edge_subsets', 'cyclic_subsets', 'unique_orders', 'safe_direct_edge_sets', 'global_clauses', 'clause_safe_set_pairs']:
            totals[k] += s[k]
    assert dict(totals) == dict(edge_subsets=49152, cyclic_subsets=44134, unique_orders=1618,
                               safe_direct_edge_sets=783, global_clauses=70, clause_safe_set_pairs=3562)
    assert len(read(folder / 'reductions.json')) == 40
    assert Counter(r['expected'] for r in read(folder / 'reductions.json')) == {'SAFE': 20, 'CONFLICT': 20}
    for r in read(folder / 'reductions.json'):
        assert r['candidate']['status'] == r['expected']
    injections = read(folder / 'unknown-injections.json')
    assert len(injections) == 59
    for r in injections:
        assert r['result']['status'] == 'UNKNOWN' and r['result']['min_edges'] is None and r['result']['certificate'] is None
    solvers = read(folder / 'unknown-solvers.json')
    assert len(solvers) == 2 and all(r['injected_solver_calls'] > 0 and r['result']['status'] == 'UNKNOWN' for r in solvers)
    regression = read(folder / 'regression.json')
    assert len(regression) == 90
    for r in regression:
        for m in r['modes'].values():
            for key in ['status', 'min_edges', 'state']:
                assert m['legacy'].get(key) == m['guarded'].get(key)
            if m['guarded']['status'] == 'PLANNED':
                assert m['independent_returned_plan']['status'] == 'SAFE'
                assert m['independent_returned_plan']['state'] == m['guarded']['state']
    for name in ['reference.py', 'cases.py']:
        tree = ast.parse((HERE / name).read_text(encoding='utf-8'))
        imports = [n.module or '' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        imports += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        assert not any(n.startswith(('me_summary', 'me_plan', 'guarded', 'nb_rules')) for n in imports)
    # A fresh independent replay of the concrete defect and its safe repair.
    import reference
    import guarded
    counter = read(folder / 'unknown-counterexample.json')
    q = counter['query']
    assert reference.explore(q)['status'] == 'CONFLICT'
    assert reference.explore(dict(q, edges=counter['independently_safe_repair']))['status'] == 'SAFE'
    assert counter['legacy']['status'] == 'UNRESOLVED'
    import me_summary
    def injected(query):
        return {'status': 'UNKNOWN'} if query['edges'] else me_summary.exact_summary(query)
    for mode in ['cegar', 'staged']:
        assert guarded.plan(q, mode, injected)['status'] == 'UNKNOWN'
    sources = read(OUT / 'sources.json')
    for p, h in sources['local_files'].items():
        assert sha(ROOT / p) == h
    links = 0
    for path in [REPORT, HERE / 'THEORY_REVIEW.md', HERE / 'PROTOCOL.md']:
        for target in re.findall(r'\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
            if target.startswith(('http:', 'https:', '#')):
                continue
            resolved = path.parent / target.split('#')[0]
            if not require_receipt and resolved.resolve() == (OUT / 'delivery-verification.json').resolve():
                continue
            assert resolved.exists(), (path.name, target)
            links += 1
    receipt_path = OUT / 'delivery-verification.json'
    assert receipt_path.exists() or not require_receipt
    if receipt_path.exists():
        receipt = read(receipt_path)
        for p, h in receipt['artifacts'].items():
            assert sha(ROOT / p) == h, p
    return dict(status='pass_with_inherited_disclosed_gaps', inherited_artifacts=len(immutable),
                new_detection=dict(counts), planning=dict(totals), unknown_injections=59,
                solver_sites=2, inherited_regression_pairs=180, local_links_checked=links,
                scope='finite independent audit and revised handwritten argument; not formal verification')


if __name__ == '__main__':
    print(json.dumps(audit(), ensure_ascii=False))
