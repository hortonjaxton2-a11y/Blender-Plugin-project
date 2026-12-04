"""Independent non-factorial reference oracles for ME1 (HC2-M1).

Strictly isolated: imports zero candidate summary, phase-chain, or CEGAR modules.
"""
from copy import deepcopy
from fractions import Fraction
import importlib.util
from itertools import combinations, permutations
from pathlib import Path
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[2]
DEPENDENCY = ROOT / 'tools/research-smt/oc1-python-20261202'
if str(DEPENDENCY) not in sys.path:
    sys.path.insert(0, str(DEPENDENCY))
import z3

_spec = importlib.util.spec_from_file_location('me_ref_hc', ROOT / 'experiments/history-v1/oracle.py')
hc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hc)


def _z3_rat(val):
    f = hc.kernel.number(val)
    return z3.RealVal(f'{f.numerator}/{f.denominator}')


def _norm_expr(expr):
    if expr is None:
        return None
    if not isinstance(expr, dict):
        raise hc.kernel.Unsupported('expression schema')
    if expr.get('kind') == 'affine' and set(expr) == {'kind', 'terms', 'bias'}:
        terms = expr['terms']
        if not isinstance(terms, (list, tuple)) or not 1 <= len(terms) <= 2 or any(not isinstance(t, (list, tuple)) or len(t) != 2 for t in terms):
            raise hc.kernel.Unsupported('affine arity')
        refs = [t[0] for t in terms]
        if any(not isinstance(r, str) for r in refs):
            raise hc.kernel.Unsupported('reference schema')
        if len(set(refs)) != len(refs):
            raise ValueError('duplicate input')
        return dict(kind='affine', terms=[[s, hc.kernel.number(w)] for s, w in terms], bias=hc.kernel.number(expr['bias']))
    if expr.get('kind') == 'select' and set(expr) == {'kind', 'control', 'threshold', 'low', 'high'}:
        refs = [expr['control'], expr['low'], expr['high']]
        if any(not isinstance(r, str) for r in refs):
            raise hc.kernel.Unsupported('reference schema')
        return dict(kind='select', control=refs[0], threshold=hc.kernel.number(expr['threshold']), low=refs[1], high=refs[2])
    raise hc.kernel.Unsupported('expression schema')


def _expr_deps(expr):
    if expr is None:
        return set()
    if expr['kind'] == 'affine':
        return {s for s, _ in expr['terms']}
    return {expr['control'], expr['low'], expr['high']}


def _prepare_independent(q):
    work = dict(nodes_evaluated=0, state_evaluations=0, orders=0)
    initial, history, proposals = q['initial'], q['history'], q['proposals']
    edges = q.get('edges', [])
    names, views = hc.context_views(history, proposals)
    predecessors = {k: set(v) for k, v in views.items()}
    historical = {e['id'] for e in history}
    for edge in edges:
        if not isinstance(edge, (list, tuple)) or len(edge) != 2 or edge[0] not in names or edge[1] not in names:
            return dict(early_status='INVALID_SCHEDULE', work=work)
        a, b = edge
        if a not in historical and b in historical:
            return dict(early_status='INVALID_SCHEDULE', work=work)
        predecessors[b].add(a)
    visiting, visited = set(), set()

    def visit(k):
        if k in visiting:
            return False
        if k in visited:
            return True
        visiting.add(k)
        if any(not visit(p) for p in predecessors[k]):
            return False
        visiting.remove(k)
        visited.add(k)
        return True

    if any(not visit(k) for k in names):
        return dict(early_status='UNSCHEDULABLE', work=work)
    settled_init = hc.kernel.settle(initial, work)
    events = history + proposals
    effects = hc.generation(initial, events, names, views, work, historical)
    return dict(
        early_status=None,
        work=work,
        settled_init=settled_init,
        names=names,
        views=views,
        predecessors=predecessors,
        historical=historical,
        events=events,
        effects=effects,
    )


def _iter_toposorts(events, preds_map, max_orders):
    ids = [e['id'] for e in events]
    id_set = set(ids)
    in_deg = {eid: len(preds_map[eid] & id_set) for eid in ids}
    children = {eid: [] for eid in ids}
    for eid in ids:
        for p in preds_map[eid] & id_set:
            children[p].append(eid)
    by_id = {e['id']: e for e in events}
    ready = sorted([eid for eid, d in in_deg.items() if d == 0])
    chosen = []
    emitted = [0]

    def backtrack(avail):
        if len(chosen) == len(ids):
            emitted[0] += 1
            yield [by_id[x] for x in chosen]
            return
        for idx, eid in enumerate(avail):
            chosen.append(eid)
            nxt = avail[:idx] + avail[idx + 1:]
            newly = []
            for ch in children[eid]:
                in_deg[ch] -= 1
                if in_deg[ch] == 0:
                    newly.append(ch)
            nxt_sorted = sorted(nxt + newly)
            for res in backtrack(nxt_sorted):
                yield res
                if emitted[0] > max_orders:
                    return
            for ch in children[eid]:
                in_deg[ch] += 1
            chosen.pop()
            if emitted[0] > max_orders:
                return

    yield from backtrack(ready)


def _replay_toposorts(initial, events, views, preds_map, effects, work, max_orders):
    seen = {}
    final = None
    count = 0
    for order in _iter_toposorts(events, preds_map, max_orders):
        count += 1
        if count > max_orders:
            return dict(status='BUDGET_EXCEEDED', orders_checked=max_orders)
        work['orders'] += 1
        state = hc.kernel.settle(initial, work)
        done = []
        for event in order:
            previous = state
            try:
                state = hc.step(state, event, work)
            except ValueError as exc:
                return dict(status='CONFLICT', witness=dict(kind='illegal_prefix', event=event['id'], reason=str(exc)))
            prior_ids = {item['id'] for item in done}
            done.append(event)
            for owner in done:
                for target, field, value in effects[owner['id']]:
                    replaced = any(
                        owner['id'] in views[later['id']] and (
                            field in later['writes'].get(target, {}) or
                            (field == 'x' and later['writes'].get(target, {}).get('expr') is not None)
                        )
                        for later in done
                    )
                    if replaced:
                        continue
                    value_only = field == 'x' and set(owner['writes'][target]) == {'x'}
                    if value_only and state[target]['expr'] is not None:
                        entering = previous[target]['expr'] is None and owner['id'] in prior_ids
                        if entering and value != state[target]['x']:
                            return dict(status='CONFLICT', witness=dict(kind='incompatible_binding_entry', owner=owner['id'], object=target))
                    elif state[target][field] != value:
                        return dict(status='CONFLICT', witness=dict(kind='active_effect_lost', owner=owner['id'], object=target, field=field))
            subset = frozenset(item['id'] for item in done)
            if subset in seen and seen[subset] != state:
                return dict(status='CONFLICT', witness='inconsistent subset')
            seen[subset] = deepcopy(state)
        final = state
    return dict(status='SAFE', state=final) if final is not None else dict(status='UNSCHEDULABLE')


def topo_replay_oracle(q, max_orders=10000):
    """Exact topological linear-extension replay without k! non-topological waste."""
    try:
        prep = _prepare_independent(q)
        if prep['early_status']:
            return dict(status=prep['early_status'], work=prep['work'])
        hist = q['history']
        hist_ids = {e['id'] for e in hist}
        hist_preds = {e['id']: prep['predecessors'][e['id']] & hist_ids for e in hist}
        old = _replay_toposorts(q['initial'], hist, prep['views'], hist_preds, prep['effects'], prep['work'], max_orders)
        if old['status'] == 'BUDGET_EXCEEDED':
            return dict(old, work=prep['work'])
        if old['status'] != 'SAFE':
            return dict(status='INVALID_HISTORY', witness=old, work=prep['work'])
        full = _replay_toposorts(q['initial'], prep['events'], prep['views'], prep['predecessors'], prep['effects'], prep['work'], max_orders)
        return dict(full, contexts=prep['views'], work=prep['work'])
    except hc.ContextError as exc:
        return dict(status=exc.status, witness=exc.detail)
    except hc.kernel.Unsupported as exc:
        return dict(status='UNKNOWN', witness=str(exc))
    except ValueError as exc:
        return dict(status='INVALID_HISTORY', witness=str(exc))


def _smt_check_event_set(settled_init, events, views, preds_map, effects, check_confluence=True, timeout_ms=60000):
    """Encode symbolic n-step execution traces directly in Z3 without k! or 2^k enumeration."""
    n = len(events)
    if n == 0:
        return dict(status='SAFE', state=deepcopy(settled_init), smt_calls=0, solver_ns=0)

    obj_keys = sorted(settled_init)
    ids = [e['id'] for e in events]
    idx_of = {eid: i for i, eid in enumerate(ids)}

    # Build per-object finite expression catalog (tag 0 is always None)
    catalogs = {}
    tag_of = {}
    expr_mutated = {}
    for v in obj_keys:
        cat = [None]
        init_e = _norm_expr(settled_init[v]['expr'])
        if init_e is not None:
            cat.append(init_e)
        mut = False
        for ev in events:
            if v in ev['writes'] and 'expr' in ev['writes'][v]:
                mut = True
                ne = _norm_expr(ev['writes'][v]['expr'])
                if ne not in cat:
                    cat.append(ne)
        catalogs[v] = cat
        expr_mutated[v] = mut
        tag_of[v] = lambda e_norm, c=cat: c.index(e_norm)

    # Identify vertices that have both incoming and outgoing potential edges in catalog union (only these can lie on any cycle)
    pot_out = {v: set() for v in obj_keys}
    pot_in = {v: set() for v in obj_keys}
    for dst in obj_keys:
        for ex in catalogs[dst]:
            for src in _expr_deps(ex):
                pot_out[src].add(dst)
                pot_in[dst].add(src)
    core_v = set(obj_keys)
    peeled = True
    while peeled:
        peeled = False
        for v in list(core_v):
            if not (pot_in[v] & core_v) or not (pot_out[v] & core_v):
                core_v.remove(v)
                peeled = True
    core_keys = sorted(core_v)
    n_core = len(core_keys)

    # Precompute retirement indices within `events` for each event's explicit effects
    ev_effects = []
    for i, ev in enumerate(events):
        items = []
        for target, field, val in effects[ev['id']]:
            ret = []
            for j, later in enumerate(events):
                if ev['id'] in views[later['id']]:
                    patch = later['writes'].get(target, {})
                    if field in patch or (field == 'x' and patch.get('expr') is not None):
                        ret.append(j)
            ordinary = (field == 'x' and set(ev['writes'][target]) == {'x'})
            norm_val = tag_of[target](_norm_expr(val)) if field == 'expr' else _z3_rat(val)
            items.append((target, field, norm_val, ordinary, ret))
        ev_effects.append(items)

    def build_trace(prefix_name, solver, upto_var=None):
        """Build symbolic ordering + state evolution variables; enforce valid settled steps up to `upto_var`."""
        pos = [z3.Int(f'{prefix_name}_pos_{i}') for i in range(n)]
        at = [z3.Int(f'{prefix_name}_at_{t}') for t in range(n)]
        for i in range(n):
            solver.add(pos[i] >= 0, pos[i] < n)
        solver.add(z3.Distinct(pos))
        for t in range(n):
            solver.add(at[t] >= 0, at[t] < n)
            for i in range(n):
                solver.add((at[t] == i) == (pos[i] == t))
        for i, eid in enumerate(ids):
            for p_id in preds_map[eid]:
                if p_id in idx_of:
                    solver.add(pos[idx_of[p_id]] < pos[i])

        etag = []
        for t in range(n + 1):
            row_e = {}
            for vi, v in enumerate(obj_keys):
                if expr_mutated[v]:
                    row_e[v] = z3.Int(f'{prefix_name}_etag_{t}_{vi}')
                else:
                    row_e[v] = z3.IntVal(tag_of[v](_norm_expr(settled_init[v]['expr'])))
            etag.append(row_e)
        xval = [{v: z3.Real(f'{prefix_name}_x_{t}_{vi}') for vi, v in enumerate(obj_keys)} for t in range(n + 1)]

        for v in obj_keys:
            init_t = tag_of[v](_norm_expr(settled_init[v]['expr']))
            if expr_mutated[v]:
                solver.add(etag[0][v] == init_t)
            solver.add(xval[0][v] == _z3_rat(settled_init[v]['x']))

        step_illegal = []
        raw_next_etag = []
        raw_free_x = []

        for t in range(n):
            # Step legality of event at[t] applied to state t
            ill_clauses = []
            nxt_etag_t = {}
            nxt_fx_t = {}
            for i, ev in enumerate(events):
                for v, patch in ev['writes'].items():
                    if 'x' in patch and 'expr' not in patch:
                        ill_clauses.append(z3.And(at[t] == i, etag[t][v] != 0))
                    if 'expr' in patch and patch['expr'] is None and 'x' not in patch:
                        ill_clauses.append(z3.And(at[t] == i, etag[t][v] != 0))
            step_illegal.append(z3.Or(ill_clauses) if ill_clauses else z3.BoolVal(False))

            for v in obj_keys:
                e_cases = etag[t][v]
                x_cases = xval[t][v]
                for i, ev in enumerate(events):
                    patch = ev['writes'].get(v)
                    if patch:
                        if 'expr' in patch:
                            e_cases = z3.If(at[t] == i, tag_of[v](_norm_expr(patch['expr'])), e_cases)
                        if 'x' in patch:
                            x_cases = z3.If(at[t] == i, _z3_rat(patch['x']), x_cases)
                nxt_etag_t[v] = e_cases
                nxt_fx_t[v] = x_cases
                if expr_mutated[v]:
                    solver.add(etag[t + 1][v] == e_cases)
            raw_next_etag.append(nxt_etag_t)
            raw_free_x.append(nxt_fx_t)

        def edge_active(step_idx, src, dst):
            if not expr_mutated[dst]:
                init_e = _norm_expr(settled_init[dst]['expr'])
                return z3.BoolVal(init_e is not None and src in _expr_deps(init_e))
            clauses = []
            for tag_idx, expr in enumerate(catalogs[dst]):
                if expr is not None and src in _expr_deps(expr):
                    clauses.append(etag[step_idx][dst] == tag_idx)
            return z3.Or(clauses) if clauses else z3.BoolVal(False)

        def settled_constraints(step_idx, cond):
            if n_core > 0:
                ranks = {v: z3.Int(f'{prefix_name}_rk_{step_idx}_{vi}') for vi, v in enumerate(core_keys)}
                for v in core_keys:
                    solver.add(z3.Implies(cond, z3.And(ranks[v] >= 0, ranks[v] < n_core)))
                    for s in core_keys:
                        ea = edge_active(step_idx, s, v)
                        if not z3.is_false(ea):
                            solver.add(z3.Implies(z3.And(cond, ea), ranks[s] < ranks[v]))
            for v in obj_keys:
                if not expr_mutated[v]:
                    init_e = _norm_expr(settled_init[v]['expr'])
                    if init_e is None:
                        rhs = raw_free_x[step_idx - 1][v]
                    elif init_e['kind'] == 'affine':
                        rhs = _z3_rat(init_e['bias']) + z3.Sum([_z3_rat(w) * xval[step_idx][s] for s, w in init_e['terms']])
                    else:
                        rhs = z3.If(
                            xval[step_idx][init_e['control']] < _z3_rat(init_e['threshold']),
                            xval[step_idx][init_e['low']],
                            xval[step_idx][init_e['high']],
                        )
                    solver.add(z3.Implies(cond, xval[step_idx][v] == rhs))
                    continue
                # Value equation for each catalog entry of mutated v
                solver.add(z3.Implies(z3.And(cond, etag[step_idx][v] == 0), xval[step_idx][v] == raw_free_x[step_idx - 1][v]))
                for tag_idx, expr in enumerate(catalogs[v]):
                    if expr is None:
                        continue
                    if expr['kind'] == 'affine':
                        rhs = _z3_rat(expr['bias']) + z3.Sum([_z3_rat(w) * xval[step_idx][s] for s, w in expr['terms']])
                    else:
                        rhs = z3.If(
                            xval[step_idx][expr['control']] < _z3_rat(expr['threshold']),
                            xval[step_idx][expr['low']],
                            xval[step_idx][expr['high']],
                        )
                    solver.add(z3.Implies(z3.And(cond, etag[step_idx][v] == tag_idx), xval[step_idx][v] == rhs))

        for t in range(n):
            guard = (t < upto_var) if upto_var is not None else z3.BoolVal(True)
            solver.add(z3.Implies(guard, z3.Not(step_illegal[t])))
            settled_constraints(t + 1, guard)

        return dict(pos=pos, at=at, etag=etag, xval=xval, step_illegal=step_illegal,
                    edge_active=edge_active, settled_constraints=settled_constraints)

    total_solver_ns = 0
    smt_calls = 0

    # Query 1: Single-trace first-failure counterexample
    s1 = z3.Solver()
    s1.set(timeout=timeout_ms, random_seed=0)
    fail_step = z3.Int('fail_step')
    s1.add(fail_step >= 0, fail_step < n)
    tr = build_trace('t1', s1, upto_var=fail_step)

    fail_Step_Options = []
    for t in range(n):
        is_f = (fail_step == t)
        # Option B: G^{(t+1)} has a directed cycle (only possible within core_keys)
        if n_core == 0:
            has_cycle = z3.BoolVal(False)
        else:
            in_c = {v: z3.Bool(f'cyc_{t}_{vi}') for vi, v in enumerate(core_keys)}
            cyc_conds = [z3.Or([in_c[v] for v in core_keys])]
            for v in core_keys:
                incoming = []
                for s in core_keys:
                    ea = tr['edge_active'](t + 1, s, v)
                    if not z3.is_false(ea):
                        incoming.append(z3.And(ea, in_c[s]))
                cyc_conds.append(z3.Implies(in_c[v], z3.Or(incoming) if incoming else z3.BoolVal(False)))
            has_cycle = z3.And(cyc_conds)

        # Option C: step t is legal, state t+1 is acyclic & settled, and an unretired effect / takeover fails
        settled_ok = z3.Bool(f'settled_ok_{t}')
        tr['settled_constraints'](t + 1, z3.And(is_f, settled_ok))
        eff_bad = []
        for i in range(n):
            in_done = (tr['pos'][i] <= t)
            in_prior = (tr['pos'][i] < t)
            for target, field, norm_val, ordinary, ret in ev_effects[i]:
                unretired = z3.And([tr['pos'][r] > t for r in ret]) if ret else z3.BoolVal(True)
                active_here = z3.And(in_done, unretired)
                if field == 'expr':
                    eff_bad.append(z3.And(active_here, tr['etag'][t + 1][target] != norm_val))
                elif ordinary:
                    eff_bad.append(z3.And(active_here, tr['etag'][t + 1][target] == 0, tr['xval'][t + 1][target] != norm_val))
                    eff_bad.append(z3.And(
                        in_prior, unretired,
                        tr['etag'][t][target] == 0,
                        tr['etag'][t + 1][target] != 0,
                        tr['xval'][t + 1][target] != norm_val,
                    ))
                else:
                    eff_bad.append(z3.And(active_here, tr['xval'][t + 1][target] != norm_val))
        eff_disj = z3.Or(eff_bad) if eff_bad else z3.BoolVal(False)

        fail_Step_Options.append(z3.And(
            is_f,
            z3.Or(
                tr['step_illegal'][t],
                z3.And(z3.Not(tr['step_illegal'][t]), has_cycle),
                z3.And(z3.Not(tr['step_illegal'][t]), settled_ok, eff_disj),
            ),
        ))
    s1.add(z3.Or(fail_Step_Options))

    t0 = perf_counter_ns()
    r1 = s1.check()
    total_solver_ns += perf_counter_ns() - t0
    smt_calls += 1
    if r1 == z3.unknown:
        return dict(status='UNKNOWN', reason='z3_unknown_single_trace', smt_calls=smt_calls, solver_ns=total_solver_ns)
    if r1 == z3.sat:
        m = s1.model()
        f_idx = m.eval(fail_step, model_completion=True).as_long()
        order_ids = [ids[m.eval(tr['at'][step], model_completion=True).as_long()] for step in range(n)]
        return dict(status='CONFLICT', witness=dict(kind='smt_trace_counterexample', fail_step=f_idx, order=order_ids),
                    smt_calls=smt_calls, solver_ns=total_solver_ns)

    # Query 2: Optional two-trace prefix-confluence check (verifies subset determinism directly without Theorem 1)
    if check_confluence and n >= 2:
        s2 = z3.Solver()
        s2.set(timeout=timeout_ms, random_seed=0)
        ta = build_trace('ca', s2, upto_var=None)
        tb = build_trace('cb', s2, upto_var=None)
        diff_options = []
        for m_len in range(1, n + 1):
            same_set = z3.And([(ta['pos'][i] < m_len) == (tb['pos'][i] < m_len) for i in range(n)])
            state_diff = z3.Or(
                [ta['etag'][m_len][v] != tb['etag'][m_len][v] for v in obj_keys] +
                [ta['xval'][m_len][v] != tb['xval'][m_len][v] for v in obj_keys]
            )
            diff_options.append(z3.And(same_set, state_diff))
        s2.add(z3.Or(diff_options))
        t0 = perf_counter_ns()
        r2 = s2.check()
        total_solver_ns += perf_counter_ns() - t0
        smt_calls += 1
        if r2 == z3.unknown:
            return dict(status='UNKNOWN', reason='z3_unknown_confluence', smt_calls=smt_calls, solver_ns=total_solver_ns)
        if r2 == z3.sat:
            return dict(status='CONFLICT', witness=dict(kind='smt_subset_confluence_counterexample'),
                        smt_calls=smt_calls, solver_ns=total_solver_ns)

    # All traces SAFE: compute exact final state on one topological order
    first_order = next(_iter_toposorts(events, preds_map, 1))
    dummy_work = dict(nodes_evaluated=0, state_evaluations=0, orders=0)
    final_state = deepcopy(settled_init)
    for ev in first_order:
        final_state = hc.step(final_state, ev, dummy_work)
    return dict(status='SAFE', state=final_state, smt_calls=smt_calls, solver_ns=total_solver_ns)


def trace_smt_oracle(q, check_confluence=True, timeout_ms=20000):
    """Independent symbolic trace Z3 oracle for arbitrary event count k."""
    try:
        prep = _prepare_independent(q)
        if prep['early_status']:
            return dict(status=prep['early_status'], work=prep['work'], smt_calls=0, solver_ns=0)
        hist = q['history']
        hist_ids = {e['id'] for e in hist}
        hist_preds = {e['id']: prep['predecessors'][e['id']] & hist_ids for e in hist}
        old = _smt_check_event_set(prep['settled_init'], hist, prep['views'], hist_preds, prep['effects'],
                                   check_confluence=check_confluence, timeout_ms=timeout_ms)
        if old['status'] == 'UNKNOWN':
            return old
        if old['status'] != 'SAFE':
            return dict(status='INVALID_HISTORY', witness=old, smt_calls=old['smt_calls'], solver_ns=old['solver_ns'])
        full = _smt_check_event_set(prep['settled_init'], prep['events'], prep['views'], prep['predecessors'], prep['effects'],
                                    check_confluence=check_confluence, timeout_ms=timeout_ms)
        return dict(full, contexts=prep['views'], smt_calls=old['smt_calls'] + full['smt_calls'],
                    solver_ns=old['solver_ns'] + full['solver_ns'])
    except hc.ContextError as exc:
        return dict(status=exc.status, witness=exc.detail, smt_calls=0, solver_ns=0)
    except hc.kernel.Unsupported as exc:
        return dict(status='UNKNOWN', witness=str(exc), smt_calls=0, solver_ns=0)
    except ValueError as exc:
        return dict(status='INVALID_HISTORY', witness=str(exc), smt_calls=0, solver_ns=0)


def _poset_closure_sig(events, base_preds, extra_edges):
    ids = [e['id'] for e in events]
    idx = {eid: i for i, eid in enumerate(ids)}
    masks = [0] * len(ids)
    for eid in ids:
        i = idx[eid]
        for p in base_preds[eid]:
            if p in idx:
                masks[i] |= (1 << idx[p])
    for a, b in extra_edges:
        masks[idx[b]] |= (1 << idx[a])
    for k in range(len(ids)):
        bit = 1 << k
        mk = masks[k]
        for i in range(len(ids)):
            if masks[i] & bit:
                masks[i] |= mk
    if any(masks[i] & (1 << i) for i in range(len(ids))):
        return None
    return tuple(masks)


def ref_edge_enum_unbounded(q, oracle_fn=None):
    """Exact minimum-edge reference planner for arbitrary k and moderate p (e.g. p <= 4), deduplicated by poset closure."""
    oracle_fn = oracle_fn or (lambda qq: trace_smt_oracle(qq, check_confluence=False))
    prep = _prepare_independent(q)
    base = oracle_fn(q)
    if base['status'] == 'SAFE':
        return dict(status='PLANNED', min_edges=0, extra_edges=[], state=base['state'], base_label='SAFE', posets_checked=1)
    if base['status'] != 'CONFLICT':
        return dict(status='REJECTED', min_edges=None, base_label=base['status'], posets_checked=1)
    ids = [e['id'] for e in q['proposals']]
    options = [[a, b] for a in ids for b in ids if a != b and [a, b] not in q['edges']]
    base_sig = _poset_closure_sig(prep['events'], prep['predecessors'], [])
    memo = {base_sig: base}
    for size in range(1, len(options) + 1):
        for chosen in combinations(options, size):
            extra = list(chosen)
            sig = _poset_closure_sig(prep['events'], prep['predecessors'], extra)
            if sig is None:
                continue
            if sig not in memo:
                memo[sig] = oracle_fn(dict(q, edges=q['edges'] + extra))
            res = memo[sig]
            if res['status'] == 'SAFE':
                return dict(status='PLANNED', min_edges=size, extra_edges=extra, state=res['state'],
                            base_label='CONFLICT', posets_checked=len(memo))
    return dict(status='UNRESOLVED', min_edges=None, base_label='CONFLICT', posets_checked=len(memo))


def verify_plan_optimality_independent(q, plan_res, oracle_fn=None):
    """Zero-trust independent verification of PLANNED (exact min_edges) or UNRESOLVED for p <= 6."""
    oracle_fn = oracle_fn or (lambda qq: trace_smt_oracle(qq, check_confluence=False))
    base = oracle_fn(q)
    assert plan_res['base_label'] == base['status'], (plan_res['base_label'], base['status'])
    if base['status'] == 'SAFE':
        assert plan_res['status'] == 'PLANNED' and plan_res['min_edges'] == 0 and plan_res['state'] == base['state']
        return dict(verified=True, kind='base_safe', oracle_calls=1)
    if base['status'] != 'CONFLICT':
        assert plan_res['status'] == 'REJECTED'
        return dict(verified=True, kind='rejected', oracle_calls=1)

    prep = _prepare_independent(q)
    ids = [e['id'] for e in q['proposals']]
    options = [[a, b] for a in ids for b in ids if a != b and [a, b] not in q['edges']]
    base_sig = _poset_closure_sig(prep['events'], prep['predecessors'], [])
    memo = {base_sig: base}

    if plan_res['status'] == 'PLANNED':
        d = plan_res['min_edges']
        assert d == len(plan_res['extra_edges']) >= 1
        accepted = oracle_fn(dict(q, edges=q['edges'] + plan_res['extra_edges']))
        assert accepted['status'] == 'SAFE' and accepted['state'] == plan_res['state']
        # Exhaustively verify no edge subset of size 1 .. d-1 is SAFE
        for smaller in range(1, d):
            for chosen in combinations(options, smaller):
                extra = list(chosen)
                sig = _poset_closure_sig(prep['events'], prep['predecessors'], extra)
                if sig is None:
                    continue
                if sig not in memo:
                    memo[sig] = oracle_fn(dict(q, edges=q['edges'] + extra))
                assert memo[sig]['status'] != 'SAFE', ('smaller_plan_exists', smaller, extra)
        return dict(verified=True, kind='planned_optimal', min_edges=d, oracle_calls=len(memo) + 1)

    assert plan_res['status'] == 'UNRESOLVED'
    # Monotonicity property: any SAFE extension extends to at least one SAFE proposal total order (<= p! = 720 for p=6)
    for perm in permutations(ids):
        chain = [[perm[i], perm[i + 1]] for i in range(len(perm) - 1)]
        sig = _poset_closure_sig(prep['events'], prep['predecessors'], chain)
        if sig is None:
            continue
        if sig not in memo:
            memo[sig] = oracle_fn(dict(q, edges=q['edges'] + chain))
        assert memo[sig]['status'] != 'SAFE', ('safe_total_order_exists', perm)
    return dict(verified=True, kind='unresolved_all_total_orders_fail', oracle_calls=len(memo))
