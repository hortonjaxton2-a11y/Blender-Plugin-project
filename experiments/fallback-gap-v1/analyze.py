"""Evidence-backed diagnosis; reuse the independent full interpreter, not C6 decisions."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from itertools import permutations
from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'experiments/order-search-v4'))
import os4_support as s

OUT = ROOT / 'results/fallback-gap-v1/2026-12-01'


def order_relation(q, views):
    pred = {k: set(v) for k, v in views.items()}
    for a, b in q['edges']:
        pred[b].add(a)
    for _ in pred:
        for b in pred:
            pred[b].update(p for a in list(pred[b]) for p in pred[a])
    return pred


def features(q):
    events = q['history'] + q['proposals']
    hc = s.bs2.oracle.hc
    names, views = hc.context_views(q['history'], q['proposals'])
    pred = order_relation(q, views)
    pairs, multiple, correlated = [], [], []
    for target, row in q['initial'].items():
        touching = [e for e in events if target in e['writes']]
        assignments = [e for e in touching if set(e['writes'][target]) == {'x'}]
        bindings = [e for e in touching if set(e['writes'][target]) == {'expr'} and e['writes'][target]['expr'] is not None]
        for a, b in permutations(assignments, 2):
            if a['id'] not in views[b['id']] and b['id'] not in views[a['id']] and a['writes'][target]['x'] != b['writes'][target]['x']:
                if bindings:
                    multiple.append(dict(target=target, assignments=[a['id'], b['id']], bindings=[e['id'] for e in bindings]))
                    break
        if row['expr'] is not None or len(touching) != 2 or len(assignments) != 1 or len(bindings) != 1:
            continue
        a, b = assignments[0], bindings[0]
        if a['id'] in views[b['id']] or b['id'] in views[a['id']]:
            continue
        pair = dict(target=target, before=a['id'], after=b['id'], reverse_forced=b['id'] in pred[a['id']])
        pairs.append(pair)
        expr = b['writes'][target]['expr']
        sources = set(s.references(expr))
        for event in events:
            shared = sources & set(event['writes'])
            if event['id'] not in {a['id'], b['id']} and len(shared) >= 2:
                correlated.append(dict(**pair, atomic_event=event['id'], sources=sorted(shared)))
    historical = {e['id'] for e in q['history']}
    fenced = all(historical <= pred[e['id']] for e in q['proposals'])
    return dict(n1_pairs=pairs, target_multiwrite=multiple, atomic_sources=correlated,
                history_fenced=fenced, history_count=len(q['history']), proposals=len(q['proposals']),
                reverse_forced=any(p['reverse_forced'] for p in pairs))


def full_orders(q):
    """Diagnostic replay of individual event orders, preserving generation views."""
    hc = s.bs2.oracle.hc
    events = q['history'] + q['proposals']
    names, views = hc.context_views(q['history'], q['proposals'])
    work = dict(nodes_evaluated=0, state_evaluations=0, orders=0)
    effects = hc.generation(q['initial'], events, names, views, work, {e['id'] for e in q['history']})
    rows = []
    for order in permutations(events):
        ids = [e['id'] for e in order]
        pos = {key: i for i, key in enumerate(ids)}
        if any(pos[p] >= pos[e['id']] for e in events for p in views[e['id']]):
            continue
        if any(pos[a] >= pos[b] for a, b in q['edges']):
            continue
        edges = [list(p) for p in zip(ids, ids[1:])]
        result = s.bs2.oracle.replay(q['initial'], events, views, effects, q['edges'] + edges, work)
        rows.append(dict(order=ids, status=result['status'], witness=result.get('witness')))
    return rows


def binding_values(q, feature):
    """All structurally executable binding points, including prior effect failures."""
    hc = s.bs2.oracle.hc
    events = q['history'] + q['proposals']
    names, views = hc.context_views(q['history'], q['proposals'])
    work = dict(nodes_evaluated=0, state_evaluations=0, orders=0)
    values = []
    for order in permutations(events):
        pos = {e['id']: i for i, e in enumerate(order)}
        if any(pos[p] >= pos[e['id']] for e in events for p in views[e['id']]):
            continue
        if any(pos[a] >= pos[b] for a, b in q['edges']):
            continue
        state = hc.kernel.settle(q['initial'], work)
        for event in order:
            try:
                state = hc.step(state, event, work)
            except ValueError:
                break
            if event['id'] == feature['after']:
                values.append(dict(order=[e['id'] for e in order], value=state[feature['target']]['x'],
                                   sources={k: state[k]['x'] for k in feature['sources']}))
    return values


def run():
    OUT.mkdir(parents=True, exist_ok=False)
    previous = s.read(s.OUT / 'observed/plan.lock.json')
    paths = {ROOT / p for p in previous['sources']}
    paths.update(HERE.glob('*'))
    inputs = [s.OUT / p for p in ['analysis.json', 'observed/records.json', 'observed/uses.json',
                                 'observed/inputs.json', 'delivery-verification.json']]
    paths.update(inputs)
    paths.add(ROOT / '.research/STATE.md')
    hashes = {}
    for path in sorted(paths):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        target = OUT / 'snapshot' / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
        hashes[rel.as_posix()] = s.sha(path)
    s.save(OUT / 'plan.lock.json', dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
           inputs={p.relative_to(ROOT).as_posix(): s.sha(p) for p in inputs}, sources=hashes,
           dependency=previous['dependency'], python=sys.executable, python_version=sys.version))
    items = s.read(s.OUT / 'analysis.json')['remaining']
    classified = []
    for item in items:
        q = item['query']; f = features(q)
        ref = s.exact(q)
        assert ref['status'] == 'UNRESOLVED', item['index']
        orders = full_orders(q)
        assert orders
        counts = dict(Counter(r['status'] for r in orders))
        evidence = {}
        if f['reverse_forced']:
            category = 'necessary_order_contradiction'
            assert counts.get('SAFE', 0) == 0
        elif f['target_multiwrite']:
            category = 'concurrent_unequal_target_assignments_with_binding'
            assert counts.get('SAFE', 0) == 0
        elif f['atomic_sources']:
            category = 'cross_source_atomic_correlation'
            captures = binding_values(q, f['atomic_sources'][0])
            pair = f['atomic_sources'][0]
            assignment = next(e for e in q['proposals'] if e['id'] == pair['before'])['writes'][pair['target']]['x']
            actual = sorted({r['value'] for r in captures})
            assert assignment not in actual and counts.get('SAFE', 0) == 0
            assert any(d.get('assignment') == assignment and assignment in d.get('domain', []) for d in item['domains'])
            evidence = dict(assignment=assignment, actual_binding_values=actual, captures=captures)
        elif f['history_count'] and not f['history_fenced'] and counts.get('SAFE', 0) and counts.get('CONFLICT', 0):
            category = 'history_interleaving_outside_proposal_control'
            totals = s.total_orders(q)
            assert totals and all(r['result']['status'] == 'CONFLICT' for r in totals)
            evidence = dict(proposal_total_orders=totals)
        else:
            category = 'unclassified'
        classified.append(dict(index=item['index'], name=item['name'], kind=item['kind'], category=category,
                               features=f, query=q, full_order_counts=counts, orders=orders, evidence=evidence,
                               reference_attempts=len(ref['attempts'])))
    s.save(OUT / 'classification.json', classified)
    observed = s.read(s.OUT / 'observed/records.json'); uses = s.read(s.OUT / 'observed/uses.json')
    records = []
    for row in observed:
        q = row['query']
        try:
            f = features(q)
        except (s.bs2.oracle.hc.ContextError, ValueError, KeyError) as exc:
            f = dict(feature_error=str(exc))
        r = row['results']['entry_values']
        records.append(dict(index=row['index'], query_sha256=sha256(s.encode(q).encode()).hexdigest(), features=f, base_label=r['base_label'],
                            planner_status=r['status'], domain_calls=len(r['domains']),
                            exclusion=(r['certificate'] or {}).get('kind') == 'conditioned_binding_entry_exclusion',
                            certificate=(r['certificate'] or {}).get('kind'),
                            domains=r['domains']))
    def flags(r):
        f = r['features']
        return dict(n1=bool(f.get('n1_pairs')), reverse_forced=f.get('reverse_forced', False),
                    target_multiwrite=bool(f.get('target_multiwrite')), atomic_sources=bool(f.get('atomic_sources')),
                    unfenced_history=bool(f.get('history_count')) and not f.get('history_fenced', True),
                    three_proposals=f.get('proposals') == 3, domain_called=bool(r['domain_calls']), exclusion=r['exclusion'])
    groups = {}
    for group in ['all', 'previous_actual', 'hc2_native']:
        selected = [u for u in uses if group == 'all' or u['source'] == group]
        unique = sorted({u['index'] for u in selected})
        groups[group] = dict(calls=len(selected), unique=len(unique),
            call_flags=dict(Counter(k for u in selected for k, v in flags(records[u['index']]).items() if v)),
            unique_flags=dict(Counter(k for i in unique for k, v in flags(records[i]).items() if v)),
            call_base_labels=dict(Counter(records[u['index']]['base_label'] for u in selected)))
    s.save(OUT / 'observed.json', dict(records=records, uses=uses, groups=groups))
    summary = dict(status='pass', classified=len(classified), categories=dict(Counter(r['category'] for r in classified)),
                   full_order_checks=sum(len(r['orders']) for r in classified),
                   safe_full_orders=sum(r['full_order_counts'].get('SAFE', 0) for r in classified),
                   independent_edge_attempts=sum(r['reference_attempts'] for r in classified), observed=groups,
                   new_host_runs=0, new_timing_runs=0, new_rules=0)
    assert summary['classified'] == 42 and 'unclassified' not in summary['categories']
    assert len(observed) == 123 and len(uses) == 340
    s.save(OUT / 'summary.json', summary)
    assert all(s.sha(ROOT / p) == digest for p, digest in hashes.items())
    s.save(OUT / 'verification.json', dict(status='pass', unchanged_sources=len(hashes),
           artifacts={p.name: s.sha(p) for p in OUT.glob('*.json')}, dependency=previous['dependency']))
    print(s.encode(summary))


if __name__ == '__main__':
    run()
