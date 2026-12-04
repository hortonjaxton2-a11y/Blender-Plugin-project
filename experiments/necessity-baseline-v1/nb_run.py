"""Freeze NB1, execute independent bounded checks, and keep every result."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from itertools import permutations, product
from pathlib import Path
import sys
import traceback
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/necessity-baseline-v1/2026-12-03'
PRIOR = ROOT / 'results/servois2-history-v1/2026-12-03'
AE = ROOT / 'results/active-entry-v1/2026-12-03'
sys.path.insert(0, str(ROOT / 'experiments/active-entry-v1'))
from ae_support import bs2, read, save, encode, decode, key, sha, exact, oc1
import ae_n2_lean as n2
from nb_rules import necessary_orders, project
import nb_search as baseline
from nb_cases import manual


def query_key(q): return key({k: q[k] for k in ('initial', 'history', 'proposals', 'edges')})


def corpus():
    sources = [AE / 'validated/inputs.json', PRIOR / 'prepared/queries.json']
    entries = [dict(origin='AE1', name=r['name'], query=r['query']) for r in read(sources[0])['unique']]
    entries += [dict(origin='SV3', name=str(r['index']), query=r['query']) for r in read(sources[1])]
    entries += [dict(origin='NB1_manual', **r) for r in manual()]
    unique, mapping, seen = [], [], {}
    for row in entries:
        k = query_key(row['query'])
        if k not in seen: seen[k] = len(unique); unique.append(row)
        mapping.append(seen[k])
    return dict(entries=entries, unique=unique, mapping=mapping,
        source_hashes={p.relative_to(ROOT).as_posix(): sha(p) for p in sources},
        boolean_shapes=[[1, 3], [2, 2]], boolean_operations=['noop', 'require', 'delete', 'add', 'require-delete', 'require-add'])


def freeze(data):
    prior = read(PRIOR / 'validated/plan.lock.json')
    receipt = read(PRIOR / 'delivery-verification.json')
    preserved = {p: h for p, h in receipt['artifacts'].items()
                 if p not in {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}}
    preserved[(PRIOR / 'delivery-verification.json').relative_to(ROOT).as_posix()] = sha(PRIOR / 'delivery-verification.json')
    for p, h in {**prior['sources'], **preserved, **data['source_hashes']}.items(): assert sha(ROOT / p) == h, p
    for p, h in prior['dependency']['files'].items(): assert sha(ROOT / prior['dependency_path'] / p) == h, p
    paths = {ROOT / p for p in prior['sources']}
    paths.update(p for p in HERE.iterdir() if p.suffix in {'.py', '.md'})
    pending = [m for m in list(sys.modules.values()) if isinstance(m, ModuleType)]; visited = set()
    while pending:
        module = pending.pop()
        if id(module) in visited: continue
        visited.add(id(module)); location = getattr(module, '__file__', None)
        if not location: continue
        path = Path(location).resolve()
        if ROOT / 'experiments' not in path.parents or path.suffix != '.py': continue
        paths.add(path); pending.extend(v for v in vars(module).values() if isinstance(v, ModuleType))
    out = OUT / 'validated'; out.mkdir(parents=True, exist_ok=False)
    save(out / 'inputs.json', data)
    sources = {}
    for p in sorted(paths):
        relative = p.relative_to(ROOT); dest = out / 'snapshot' / relative
        dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(p.read_bytes()); sources[relative.as_posix()] = sha(p)
    evidence = {}
    for source in read(ROOT / 'study/n2-overlap-2026-12-03/local-sources.json').values():
        assert sha(ROOT / source['path']) == source['sha256']; evidence[source['path']] = source['sha256']
    for p in (ROOT / 'study/n2-overlap-2026-12-03').rglob('*'):
        if p.is_file(): evidence[p.relative_to(ROOT).as_posix()] = sha(p)
    save(out / 'plan.lock.json', dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        sources=sources, preserved=preserved, evidence=evidence, inputs_sha256=sha(out / 'inputs.json'),
        dependency_path=prior['dependency_path'], dependency=prior['dependency'], python=sys.version, executable=sys.executable))
    return out


def boolean_exhaustive():
    """Independent forward execution; extracted relations never control replay."""
    rows = []; operators = [(False, False, False), (True, False, False), (False, False, True),
                            (False, True, False), (True, False, True), (True, True, False)]
    for facts, steps in [(1, 3), (2, 2)]:
        stats = Counter()
        for bits in product([False, True], repeat=facts):
            initial = [str(i) for i, bit in enumerate(bits) if bit]
            for shape in product(range(6), repeat=facts*steps):
                actions = []
                for a in range(steps):
                    row = dict(id=str(a), pre=[], add=[], delete=[])
                    for f in range(facts):
                        for field, flag in zip(['pre', 'add', 'delete'], operators[shape[a*facts+f]]):
                            if flag: row[field].append(str(f))
                    actions.append(row)
                requirements = necessary_orders(initial, actions); legal = 0
                stats['worlds'] += 1; stats['requirements'] += len(requirements)
                for order in permutations(actions):
                    stats['orders'] += 1; state = set(initial); valid = True
                    for action in order:
                        if not set(action['pre']) <= state: valid = False; break
                        state.difference_update(action['delete']); state.update(action['add'])
                    if not valid: continue
                    legal += 1; pos = {a['id']: i for i, a in enumerate(order)}
                    assert all(pos[r['before']] < pos[r['after']] for r in requirements)
                stats['legal_orders'] += legal; stats['no_legal_order_worlds'] += legal == 0
        rows.append(dict(facts=facts, actions=steps, **stats))
    return rows


def check_orders(q, requirements):
    """Full HC2 interpreter, separate context construction and no rule pruning."""
    hc = bs2.oracle.hc; names, views = hc.context_views(q['history'], q['proposals'])
    initial, actions = project(q); abstract = {a['id']: a for a in actions}; rows = []; prefixes = 0
    work = dict(nodes_evaluated=0, state_evaluations=0, orders=0)
    for order in permutations(names):
        positions = {name: i for i, name in enumerate(order)}
        if any(positions[a] >= positions[b] for b in views for a in views[b]): continue
        if any(positions[a] >= positions[b] for a, b in q['edges']): continue
        state = hc.kernel.settle(q['initial'], work); facts = set(initial); failure = None
        for name in order:
            try: after = hc.step(state, names[name], work)
            except ValueError as exc: failure = str(exc); break
            action = abstract[name]
            assert set(action['pre']) <= facts, (name, 'projection omitted a valid step')
            facts.difference_update(action['delete']); facts.update(action['add'])
            assert facts == {k for k, row in after.items() if row['expr'] is None}, name
            state = after; prefixes += 1
        reversed_edges = [r for r in requirements if positions[r['before']] >= positions[r['after']]]
        if failure is None: assert not reversed_edges, (order, reversed_edges)
        rows.append(dict(order=list(order), locally_legal=failure is None, failure=failure, reversed=len(reversed_edges)))
    return dict(orders=rows, successful_prefixes=prefixes, legal_orders=sum(r['locally_legal'] for r in rows))


def validate():
    data = corpus(); out = freeze(data); results = []; counts = Counter(); status = Counter()
    try:
        boolean = boolean_exhaustive(); save(out / 'boolean.json', boolean)
        with (out / 'records.jsonl').open('w', encoding='utf-8') as log:
            for index, item in enumerate(data['unique']):
                q = item['query']; reference = exact(q)
                modes = dict(oc1=oc1.search(q, 'combined', True), n2=n2.search(q, True), prerequisite=baseline.search(q, True))
                for mode, r in modes.items():
                    assert all(r[k] == reference[k] for k in ['status', 'base_label', 'min_edges']), (index, mode, r, reference)
                    if r['status'] == 'PLANNED':
                        accepted = bs2.independent(dict(q, edges=q['edges'] + r['extra_edges']))
                        assert accepted['status'] == 'SAFE' and accepted['state'] == r['state'], (index, mode)
                        counts['accepted_plans_rechecked'] += 1
                    counts[mode + '_detector_calls'] += r['counts']['checks']
                required, n2_edges = [], []
                checked = dict(orders=[], successful_prefixes=0, legal_orders=0)
                if reference['base_label'] in {'SAFE', 'CONFLICT'}:
                    required = necessary_orders(*project(q))
                    plan = bs2.model.plan_context(q['history'], q['proposals'], q['edges'])
                    n2_edges = [r for r in n2.evidence(q, plan)[1] if r['kind'] == 'raw_assignment_before_sole_binding']
                    generic_edges = {(r['fact'], r['before'], r['after']) for r in required}
                    assert all((r['target'], r['before'], r['after']) in generic_edges for r in n2_edges), index
                    checked = check_orders(q, required)
                    counts['valid_inputs'] += 1
                    counts['no_locally_legal_order_inputs'] += checked['legal_orders'] == 0
                counts['n2_direct_inputs'] += bool(n2_edges); counts['n2_direct_requirements'] += len(n2_edges)
                counts['generic_direct_inputs'] += bool(required); counts['generic_direct_requirements'] += len(required)
                counts['n2_used_inputs'] += any(r['kind'] == 'raw_assignment_before_sole_binding' for r in modes['n2']['necessary'])
                counts['generic_used_inputs'] += any(r['kind'] == baseline.KIND for r in modes['prerequisite']['necessary'])
                counts['full_orders'] += len(checked['orders']); counts['locally_legal_orders'] += checked['legal_orders']
                counts['successful_prefixes'] += checked['successful_prefixes']; counts['reference_edge_attempts'] += len(reference['attempts'])
                status[reference['status']] += 1
                record = dict(index=index, source=item, reference=reference, results=modes,
                    generic_requirements=required, n2_requirements=n2_edges, projection=checked)
                results.append(record); log.write(encode(record) + '\n'); log.flush()
                if index % 200 == 0: print(f'NB1 validated {index+1}/{len(data["unique"])}', flush=True)
        for entry, index in zip(data['entries'], data['mapping']):
            if 'expected' in entry:
                assert all(results[index]['reference'][k] == v for k, v in entry['expected'].items()), entry['name']
        restored = next(r for r in results if r['source']['name'] == 'restore_breaks_naive_order')
        initial, actions = project(restored['source']['query'])
        wrong = necessary_orders(initial, [dict(a, add=[]) for a in actions])
        witnesses = []
        for order in restored['projection']['orders']:
            positions = {name: i for i, name in enumerate(order['order'])}
            if order['locally_legal'] and any(positions[r['before']] >= positions[r['after']] for r in wrong): witnesses.append(order)
        assert witnesses and not restored['generic_requirements']
        save(out / 'ablation.json', dict(wrong_rule='ignore all restoring actions', wrong_requirements=wrong,
            correct_requirements=restored['generic_requirements'], witnesses=witnesses, query_index=restored['index']))
        old = {query_key(r['query']) for r in data['entries'] if r['origin'] != 'NB1_manual'}
        summary = dict(status='pass', unique_inputs=len(results), source_entries=len(data['entries']),
            source_counts=dict(Counter(r['origin'] for r in data['entries'])), new_distinct=sum(query_key(r['query']) not in old for r in data['unique']),
            comparisons=len(results)*3, statuses=dict(status), counts=dict(counts), boolean=boolean,
            ablation_false_rejection_orders=len(witnesses), performance_experiment=False)
        save(out / 'summary.json', summary); print(encode(summary), flush=True)
    except Exception as exc:
        save(out / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc(), completed=len(results))); raise


if __name__ == '__main__': validate()
