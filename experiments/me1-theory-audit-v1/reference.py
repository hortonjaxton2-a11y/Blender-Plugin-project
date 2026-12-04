"""Independent full-state prefix exploration: no imports from candidate algorithms."""
from copy import deepcopy
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('ta1_reference_hc', ROOT / 'experiments/history-v1/oracle.py')
hc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hc)


def closure(names, pairs):
    pred = {x: set() for x in names}
    for a, b in pairs:
        pred[b].add(a)
    changed = True
    while changed:
        changed = False
        for b in names:
            before = len(pred[b])
            pred[b].update(set().union(*(pred[a] for a in tuple(pred[b]))))
            changed |= len(pred[b]) != before
    return None if any(x in pred[x] for x in names) else pred


def prepare(q):
    names, views = hc.context_views(q['history'], q['proposals'])
    hist = {e['id'] for e in q['history']}
    pairs = [(a, b) for b in names for a in views[b]]
    for edge in q.get('edges', []):
        if not isinstance(edge, (tuple, list)) or len(edge) != 2 or any(x not in names for x in edge):
            raise hc.ContextError('INVALID_SCHEDULE', 'scheduling endpoint')
        a, b = edge
        if a not in hist and b in hist:
            raise hc.ContextError('INVALID_SCHEDULE', 'proposal precedes committed event')
        pairs.append((a, b))
    pred = closure(list(names), pairs)
    if pred is None:
        raise hc.ContextError('UNSCHEDULABLE', 'cyclic order')
    work = dict(nodes_evaluated=0, state_evaluations=0, orders=0)
    initial = hc.kernel.settle(q['initial'], work)
    effects = hc.generation(q['initial'], list(names.values()), names, views, work, hist)
    return dict(names=names, views=views, pred=pred, initial=initial, effects=effects, work=work)


def step_failure(before, after, done, event, prep):
    advanced = set(done) | {event['id']}
    for owner in advanced:
        for target, field, value in prep['effects'][owner]:
            if any(owner in prep['views'][later] and
                   (field in prep['names'][later]['writes'].get(target, {}) or
                    (field == 'x' and prep['names'][later]['writes'].get(target, {}).get('expr') is not None))
                   for later in advanced):
                continue
            ordinary = field == 'x' and set(prep['names'][owner]['writes'][target]) == {'x'}
            if ordinary and after[target]['expr'] is not None:
                if owner in done and before[target]['expr'] is None and after[target]['x'] != value:
                    return dict(kind='takeover_mismatch', owner=owner, target=target)
            elif after[target][field] != value:
                return dict(kind='active_effect_lost', owner=owner, target=target, field=field)
    return None


def walk(prep, allowed):
    """Explore each successful ordered prefix from its own preceding state."""
    allowed = set(allowed)
    states, failures, differences = {}, [], []
    counts = dict(successful_prefixes=0, checked_transitions=0, complete_orders=0)
    final = None

    def visit(order, state):
        nonlocal final
        subset = frozenset(order)
        counts['successful_prefixes'] += 1
        if subset in states and states[subset] != state:
            differences.append(dict(ideal=sorted(subset), order=list(order)))
        states[subset] = deepcopy(state)  # Observations only; never replay starts.
        if subset == allowed:
            counts['complete_orders'] += 1
            final = state
        for eid in sorted(allowed - subset):
            if not (prep['pred'][eid] & allowed) <= subset:
                continue
            event = prep['names'][eid]
            counts['checked_transitions'] += 1
            try:
                after = hc.step(state, event, prep['work'])
                fail = step_failure(state, after, subset, event, prep)
            except ValueError as exc:
                fail = dict(kind='illegal_step', reason=str(exc))
            if fail:
                failures.append(dict(fail, ideal=sorted(subset), next=eid, order=list(order)))
            else:
                visit(order + (eid,), after)

    visit((), prep['initial'])
    return dict(status='CONFLICT' if failures or differences else 'SAFE', state=final,
                failures=failures, state_differences=differences, unique_ideals=len(states), **counts)


def basic_obligations(prep):
    """Literal set-based formulations of the three displayed conditions."""
    names, pred, effects = prep['names'], prep['pred'], prep['effects']
    all_ids = set(names)
    down = {i: pred[i] | {i} for i in names}
    violations = []
    for target in prep['initial']:
        expr = [(i, val) for i in names for key, field, val in effects[i] if key == target and field == 'expr']
        xs = [(i, val) for i in names for key, field, val in effects[i] if key == target and field == 'x']
        for field, entries in [('expr', expr), ('x', xs)]:
            for u, vu in entries:
                rem = {z for z in names if u in prep['views'][z] and
                       (field in names[z]['writes'].get(target, {}) or
                        (field == 'x' and names[z]['writes'].get(target, {}).get('expr') is not None))}
                for w, vw in entries:
                    if vu != vw and w not in down[u] and not ((down[u] | down[w]) & rem):
                        violations.append(dict(kind='O_expr' if field == 'expr' else 'O_free_x',
                                               target=target, u=u, w=w))

        def expr_at(ideal):
            maxima = [val for i, val in expr if i in ideal and
                      not any(j in ideal and i in pred[j] for j, _ in expr)]
            return maxima[0] if maxima else prep['initial'][target]['expr']

        if any(v['kind'] == 'O_expr' and v['target'] == target for v in violations):
            continue  # The second obligation is conditional on O_expr.
        for e in names:
            patch = names[e]['writes'].get(target, {})
            need_free = ('x' in patch and 'expr' not in patch) or ('expr' in patch and patch['expr'] is None and 'x' not in patch)
            if not need_free:
                continue
            imin = pred[e]
            imax = all_ids - {z for z in names if e in down[z]}
            probes = [imin] + [imin | down[b] for b, value in expr if value is not None and b in imax]
            for ideal in probes:
                if expr_at(ideal) is not None:
                    violations.append(dict(kind='O_step_free', target=target, event=e, ideal=sorted(ideal)))
    return violations


def explore(q):
    try:
        prep = prepare(q)
        hist = walk(prep, [e['id'] for e in q['history']])
        if hist['status'] != 'SAFE':
            return dict(status='INVALID_HISTORY', history=hist)
        result = walk(prep, list(prep['names']))
        result['obligation_violations'] = basic_obligations(prep)
        return result
    except hc.ContextError as exc:
        return dict(status=exc.status, reason=exc.detail)
    except hc.kernel.Unsupported as exc:
        return dict(status='UNKNOWN', reason=str(exc))
    except ValueError as exc:
        return dict(status='INVALID_HISTORY', reason=str(exc))


def edge_domains(q):
    """Every explicit proposal edge set, grouped by independent set closure."""
    prep = prepare(q)
    ids = list(prep['names'])
    ps = [e['id'] for e in q['proposals']]
    options = [(a, b) for a in ps for b in ps if a != b]
    base = [(a, b) for b in ids for a in prep['pred'][b]]
    groups, cycles = {}, 0
    for mask in range(1 << len(options)):
        edges = [edge for i, edge in enumerate(options) if mask & (1 << i)]
        pred = closure(ids, base + edges)
        if pred is None:
            cycles += 1
            continue
        key = tuple(tuple(sorted(pred[x])) for x in ids)
        if key not in groups:
            groups[key] = dict(edges=edges, masks=[], min_edges=len(edges))
        row = groups[key]
        row['masks'].append(mask)
        if len(edges) < row['min_edges']:
            row.update(edges=edges, min_edges=len(edges))
    return options, groups, cycles


def clause(failure, proposals):
    first = set(failure['ideal'])
    second = first | {failure['next']}
    ps = set(proposals)
    return {(a, b) for a in ps - second for b in ps & second} | {
        (failure['next'], b) for b in ps & first if failure['next'] in ps}
