"""Unbounded subset/ideal baselines and phase-chain / cone-interval summary detector for ME1."""
from collections import deque
from copy import deepcopy
from fractions import Fraction
import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
DEPENDENCY = ROOT / 'tools/research-smt/oc1-python-20261202'
if str(DEPENDENCY) not in sys.path:
    sys.path.insert(0, str(DEPENDENCY))
import z3

_spec = importlib.util.spec_from_file_location('me_adm_hc', ROOT / 'experiments/history-v1/admission.py')
hc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hc)

DETECT_ABLATIONS = [
    'none',
    'ablate_drop_scheduled_overwrite_in_O_expr',
    'ablate_min_ideal_only_in_O_step_free',
    'ablate_single_probe_only_in_O_takeover',
]


def norm_expr(expr):
    if expr is None:
        return None
    if expr['kind'] == 'affine':
        return dict(kind='affine', terms=[[s, Fraction(w)] for s, w in expr['terms']], bias=Fraction(expr['bias']))
    return dict(kind='select', control=expr['control'], threshold=Fraction(expr['threshold']),
                low=expr['low'], high=expr['high'])


def expr_deps(expr):
    if expr is None:
        return set()
    if expr['kind'] == 'affine':
        return {s for s, _ in expr['terms']}
    return {expr['control'], expr['low'], expr['high']}


def _z3_rat(val):
    f = Fraction(val)
    return z3.RealVal(f'{f.numerator}/{f.denominator}')


def build_plan_unbounded(history, proposals, edges=()):
    """Identical context/schedule validation to engine.plan_context, with LIMIT=5 lifted."""
    events, sequences, causal = hc.contexts(history, proposals)
    lookup = {e['id']: i for i, e in enumerate(events)}
    execution = list(causal)
    for edge in edges:
        if not isinstance(edge, (list, tuple)) or len(edge) != 2 or edge[0] not in lookup or edge[1] not in lookup:
            raise hc.Rejected('INVALID_SCHEDULE', 'unknown scheduling endpoint')
        a, b = (lookup[name] for name in edge)
        if a >= len(history) and b < len(history):
            raise hc.Rejected('INVALID_SCHEDULE', 'cannot execute before committed history')
        execution[b] |= (1 << a)
    n = len(events)
    for k in range(n):
        bit = 1 << k
        mk = execution[k]
        for i in range(n):
            if execution[i] & bit:
                execution[i] |= mk
    if any(mask & (1 << i) for i, mask in enumerate(execution)):
        raise hc.Rejected('UNSCHEDULABLE', 'cyclic causal/scheduling constraints')
    return dict(events=events, sequences=sequences, causal=causal, execution=execution, history_size=len(history))


def _check_effect_step(before, after, done_before, next_idx, events, effects):
    advanced = done_before | (1 << next_idx)
    for owner, key, field, value, removed_by in effects:
        if not (advanced & owner) or (advanced & removed_by):
            continue
        owner_event = events[owner.bit_length() - 1]
        ordinary = (field == 'x' and 'expr' not in owner_event['writes'][key])
        if ordinary and after[key]['expr'] is not None:
            if (done_before & owner) and before[key]['expr'] is None and after[key]['x'] != value:
                return dict(kind='binding_takeover_value_mismatch', owner=owner_event['id'], object=key)
            continue
        if after[key][field] != value:
            return dict(kind='active_effect_lost', owner=owner_event['id'], object=key, field=field)
    return None


def bitmask_2k(q, max_k=16):
    """Uncapped O(2^k) bitmask iteration baseline (exact model.py explore up to max_k)."""
    work = hc.kernel.new_work()
    work.update(subsets=0, transitions=0)
    k = len(q['history']) + len(q['proposals'])
    if k > max_k:
        return dict(status='BUDGET_EXCEEDED', reason=f'k={k}>{max_k}', work=work)
    try:
        plan = build_plan_unbounded(q['history'], q['proposals'], q.get('edges', ()))
        settled = hc.kernel.evaluate(q['initial'], {}, work)
        events = plan['events']
        effects = hc.prepare_effects(q['initial'], events, plan['sequences'], plan['causal'], plan['history_size'], work)

        def run_dp(count):
            states = {0: settled}
            for done in range(1 << count):
                if done not in states:
                    continue
                work['subsets'] += 1
                before = states[done]
                for i in range(count):
                    if (done & (1 << i)) or (plan['execution'][i] & done) != plan['execution'][i]:
                        continue
                    work['transitions'] += 1
                    advanced = done | (1 << i)
                    try:
                        after = hc.step(before, events[i], work)
                    except ValueError as exc:
                        return dict(status='CONFLICT', witness=dict(kind='illegal_prefix', next_id=events[i]['id'], reason=str(exc)))
                    err = _check_effect_step(before, after, done, i, events, effects)
                    if err:
                        return dict(status='CONFLICT', witness=err)
                    if advanced in states and states[advanced] != after:
                        return dict(status='CONFLICT', witness=dict(kind='subset_order_difference', subset_mask=advanced))
                    states[advanced] = after
            if (1 << count) - 1 not in states:
                return dict(status='INVALID', witness='no causally closed complete order')
            return dict(status='SAFE', state=states[(1 << count) - 1])

        old = run_dp(plan['history_size'])
        if old['status'] != 'SAFE':
            return dict(status='INVALID_HISTORY', witness=old, work=work)
        res = run_dp(len(events))
        return dict(res, work=work)
    except hc.Rejected as exc:
        return dict(status=exc.status, witness=exc.detail, work=work)
    except hc.kernel.OutsideModel as exc:
        return dict(status='UNKNOWN', witness=str(exc), work=work)
    except ValueError as exc:
        return dict(status='INVALID_HISTORY', witness=str(exc), work=work)


def ideal_bfs(q, max_ideals=50000):
    """Stronger general baseline: traverses ONLY reachable order ideals via BFS queue."""
    work = hc.kernel.new_work()
    work.update(subsets=0, transitions=0)
    try:
        plan = build_plan_unbounded(q['history'], q['proposals'], q.get('edges', ()))
        settled = hc.kernel.evaluate(q['initial'], {}, work)
        events = plan['events']
        effects = hc.prepare_effects(q['initial'], events, plan['sequences'], plan['causal'], plan['history_size'], work)

        def run_bfs(count):
            full_mask = (1 << count) - 1
            exec_masks = [plan['execution'][i] & full_mask for i in range(count)]
            states = {0: settled}
            queue = deque([0])
            while queue:
                done = queue.popleft()
                work['subsets'] += 1
                before = states[done]
                for i in range(count):
                    if (done & (1 << i)) or (exec_masks[i] & done) != exec_masks[i]:
                        continue
                    work['transitions'] += 1
                    advanced = done | (1 << i)
                    try:
                        after = hc.step(before, events[i], work)
                    except ValueError as exc:
                        return dict(status='CONFLICT', witness=dict(kind='illegal_prefix', ideal_mask=done, next_idx=i, next_id=events[i]['id'], reason=str(exc)))
                    err = _check_effect_step(before, after, done, i, events, effects)
                    if err:
                        return dict(status='CONFLICT', witness=dict(err, ideal_mask=done, next_idx=i))
                    if advanced in states:
                        if states[advanced] != after:
                            return dict(status='CONFLICT', witness=dict(kind='subset_order_difference', subset_mask=advanced))
                    else:
                        if len(states) >= max_ideals:
                            return dict(status='BUDGET_EXCEEDED', ideals_explored=len(states))
                        states[advanced] = after
                        queue.append(advanced)
            if full_mask not in states:
                return dict(status='INVALID', witness='no causally closed complete order')
            return dict(status='SAFE', state=states[full_mask])

        old = run_bfs(plan['history_size'])
        if old['status'] == 'BUDGET_EXCEEDED':
            return dict(old, work=work)
        if old['status'] != 'SAFE':
            return dict(status='INVALID_HISTORY', witness=old, work=work)
        res = run_bfs(len(events))
        return dict(res, work=work)
    except hc.Rejected as exc:
        return dict(status=exc.status, witness=exc.detail, work=work)
    except hc.kernel.OutsideModel as exc:
        return dict(status='UNKNOWN', witness=str(exc), work=work)
    except ValueError as exc:
        return dict(status='INVALID_HISTORY', witness=str(exc), work=work)


def _toposort_mask(mask, exec_masks, count):
    order = []
    done = 0
    rem = mask
    while rem:
        progressed = False
        for i in range(count):
            bit = 1 << i
            if (rem & bit) and (exec_masks[i] & mask & ~done) == 0:
                order.append(i)
                done |= bit
                rem &= ~bit
                progressed = True
                break
        assert progressed, 'mask was not downward-closed'
    return order


def _verify_sequence(settled_init, order_indices, events, effects, work):
    """Replay concrete sequence step-by-step; return (True, final_state) or (False, (done_mask, next_idx, detail))."""
    state = settled_init
    done = 0
    for idx in order_indices:
        before = state
        try:
            state = hc.step(before, events[idx], work)
        except ValueError as exc:
            return False, (done, idx, dict(kind='illegal_prefix', ideal_mask=done, next_idx=idx, next_id=events[idx]['id'], reason=str(exc)))
        err = _check_effect_step(before, state, done, idx, events, effects)
        if err:
            return False, (done, idx, dict(err, ideal_mask=done, next_idx=idx, next_id=events[idx]['id']))
        done |= (1 << idx)
    return True, state


def _tarjan_nontrivial_sccs(nodes, adj):
    index_counter = [0]
    index = {}
    lowlink = {}
    stack = []
    on_stack = set()
    nontrivial = []

    def strongconnect(v):
        index[v] = lowlink[v] = index_counter[0]
        index_counter[0] += 1
        stack.append(v)
        on_stack.add(v)
        for w in adj[v]:
            if w not in index:
                strongconnect(w)
                lowlink[v] = min(lowlink[v], lowlink[w])
            elif w in on_stack:
                lowlink[v] = min(lowlink[v], index[w])
        if lowlink[v] == index[v]:
            scc = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                scc.append(w)
                if w == v:
                    break
            if len(scc) > 1 or (len(scc) == 1 and scc[0] in adj[scc[0]]):
                nontrivial.append(scc)

    for v in nodes:
        if v not in index:
            strongconnect(v)
    return nontrivial


def _check_poset_summary(settled_init, events, exec_masks_raw, causal_masks_raw, effects, count, work, allow_smt, ablation, stats):
    if count == 0:
        return dict(status='SAFE', state=deepcopy(settled_init))
    full_mask = (1 << count) - 1
    exec_masks = [exec_masks_raw[i] & full_mask for i in range(count)]
    down = [exec_masks[i] | (1 << i) for i in range(count)]
    up = [0] * count
    for i in range(count):
        for j in range(count):
            if down[j] & (1 << i):
                up[i] |= (1 << j)
    imin = [exec_masks[i] for i in range(count)]
    imax = [full_mask & ~up[i] for i in range(count)]

    # Filter effects to events in 0..count-1
    local_effects = [
        (owner, key, field, val, rem & full_mask)
        for owner, key, field, val, rem in effects
        if (owner & full_mask)
    ]

    # Step 0: Replay one canonical topological sort -> catches immediate failures and produces canonical final_state!
    canon_order = _toposort_mask(full_mask, exec_masks, count)
    ok0, out0 = _verify_sequence(settled_init, canon_order, events, local_effects, work)
    if not ok0:
        stats['caught_step0'] += 1
        return dict(status='CONFLICT', witness=out0[2])
    final_state = out0

    obj_keys = sorted(settled_init)
    w_expr = {v: [] for v in obj_keys}
    w_x = {v: [] for v in obj_keys}
    rem_map = {}
    for owner, key, field, val, rem in local_effects:
        idx = owner.bit_length() - 1
        rem_map[(idx, key, field)] = rem
        if field == 'expr':
            w_expr[key].append((idx, norm_expr(val)))
        else:
            w_x[key].append((idx, Fraction(val), 'expr' not in events[idx]['writes'][key]))

    def fail_from_order(seq):
        ok, info = _verify_sequence(settled_init, seq, events, local_effects, work)
        assert not ok, ('expected_conflict_sequence_passed', seq)
        return dict(status='CONFLICT', witness=info[2])

    # Obligation 1: O_expr (exact O(k^2) bitmask check)
    for v in obj_keys:
        init_e = norm_expr(settled_init[v]['expr'])
        entries = w_expr[v]
        for u, eu in entries:
            rem_u = rem_map[(u, v, 'expr')]
            for w, ew in entries:
                if ew == eu:
                    continue
                if down[u] & (1 << w):  # w <= u -> if w != u then w < u
                    continue
                if ablation == 'ablate_drop_scheduled_overwrite_in_O_expr' and (down[w] & (1 << u)):
                    continue
                ideal = down[u] | down[w]
                if (ideal & rem_u) == 0:
                    stats['caught_O_expr'] += 1
                    seq = _toposort_mask(ideal & ~(1 << w), exec_masks, count) + [w]
                    return fail_from_order(seq)

    def expr_at_ideal(v, ideal_mask):
        best = None
        for z, ez in w_expr[v]:
            if not (ideal_mask & (1 << z)):
                continue
            # Check z is maximal in ideal_mask & w_expr[v]
            if not any((ideal_mask & (1 << z2)) and z2 != z and (down[z2] & (1 << z)) for z2, _ in w_expr[v]):
                return ez
            best = ez
        return norm_expr(settled_init[v]['expr']) if best is None else best

    def free_x_at_ideal(v, ideal_mask):
        for z, cz, _ in w_x[v]:
            if not (ideal_mask & (1 << z)):
                continue
            if not any((ideal_mask & (1 << z2)) and z2 != z and (down[z2] & (1 << z)) for z2, _, _ in w_x[v]):
                return cz
        return Fraction(settled_init[v]['x'])

    # Obligation 2: O_step_free (exact O(k^2) bitmask check)
    for e_idx in range(count):
        ev = events[e_idx]
        for v, patch in ev['writes'].items():
            needs_free = ('x' in patch and 'expr' not in patch) or (patch.get('expr', False) is None and 'x' not in patch)
            if not needs_free:
                continue
            if expr_at_ideal(v, imin[e_idx]) is not None:
                stats['caught_O_step_free'] += 1
                seq = _toposort_mask(imin[e_idx], exec_masks, count) + [e_idx]
                return fail_from_order(seq)
            if ablation == 'ablate_min_ideal_only_in_O_step_free':
                continue
            for b_idx, eb in w_expr[v]:
                if eb is not None and (imax[e_idx] & (1 << b_idx)):
                    ib = imin[e_idx] | down[b_idx]
                    if expr_at_ideal(v, ib) is not None:
                        stats['caught_O_step_free'] += 1
                        seq = _toposort_mask(ib, exec_masks, count) + [e_idx]
                        return fail_from_order(seq)

    # Obligation 3: O_free_x (exact O(k^2) bitmask check)
    for v in obj_keys:
        entries = w_x[v]
        for u, cu, _ in entries:
            rem_u = rem_map[(u, v, 'x')]
            for w, cw, _ in entries:
                if cw == cu or (down[u] & (1 << w)):
                    continue
                ideal = down[u] | down[w]
                if (ideal & rem_u) == 0:
                    stats['caught_O_free_x'] += 1
                    seq = _toposort_mask(ideal & ~(1 << w), exec_masks, count) + [w]
                    return fail_from_order(seq)

    # Helper: compute state S(ideal_mask) directly for an order ideal (assuming acyclic)
    def eval_ideal_state(ideal_mask):
        rows = {
            v: dict(x=free_x_at_ideal(v, ideal_mask), expr=deepcopy(expr_at_ideal(v, ideal_mask)))
            for v in obj_keys
        }
        return hc.kernel.evaluate(rows, {}, work)

    # Helper: reachable expressions on [low_mask, high_mask] for an object s (optionally forcing event force_b in ideal)
    def reachable_exprs(s, low_mask, high_mask):
        # Returns list of distinct normalized exprs s can take for I in [low_mask, high_mask]
        out = []
        init_e = norm_expr(settled_init[s]['expr'])
        all_ws = w_expr[s]
        # Can no event of w_expr[s] be in I?
        if not any(low_mask & (1 << z) for z, _ in all_ws):
            out.append(init_e)
        for z, ez in all_ws:
            if not (high_mask & (1 << z)):
                continue
            # z can be maximal in I & w_expr[s] iff no z2 with z < z2 is forced in low_mask
            if not any((low_mask & (1 << z2)) and z2 != z and (down[z2] & (1 << z)) for z2, _ in all_ws):
                if ez not in out:
                    out.append(ez)
        return out

    # Obligation 4: O_acyclic (Tarjan SCC on union graph of reachable non-None expressions, + SMT fallback if nontrivial SCC)
    adj_union = {v: set() for v in obj_keys}
    for v in obj_keys:
        for ez in reachable_exprs(v, 0, full_mask):
            if ez is not None:
                for src in expr_deps(ez):
                    adj_union[src].add(v)
    nontrivial_sccs = _tarjan_nontrivial_sccs(obj_keys, adj_union)
    if nontrivial_sccs:
        if not allow_smt:
            return dict(status='UNKNOWN_GUARD', reason='nontrivial_phase_scc', sccs=nontrivial_sccs)
        stats['smt_cycle_checks'] += 1
        s_cyc = z3.Solver()
        s_cyc.set(timeout=10000, random_seed=0)
        in_ev = [z3.Bool(f'ci_{i}') for i in range(count)]
        for i in range(count):
            for j in range(count):
                if i != j and (exec_masks[i] & (1 << j)):
                    s_cyc.add(z3.Implies(in_ev[i], in_ev[j]))
        in_c = {v: z3.Bool(f'cn_{vi}') for vi, v in enumerate(obj_keys)}
        s_cyc.add(z3.Or([in_c[v] for v in obj_keys]))

        def z3_has_edge(src, dst):
            clauses = []
            init_e = norm_expr(settled_init[dst]['expr'])
            ws = w_expr[dst]
            if init_e is not None and src in expr_deps(init_e):
                clauses.append(z3.And([z3.Not(in_ev[z]) for z, _ in ws]) if ws else z3.BoolVal(True))
            for z, ez in ws:
                if ez is not None and src in expr_deps(ez):
                    later_blockers = [
                        in_ev[z2] for z2, ez2 in ws
                        if z2 != z and ((down[z2] & (1 << z)) or (not (down[z] & (1 << z2)) and ez2 == ez and z2 > z))
                    ]
                    clauses.append(z3.And(in_ev[z], z3.Not(z3.Or(later_blockers)) if later_blockers else z3.BoolVal(True)))
            return z3.Or(clauses) if clauses else z3.BoolVal(False)

        for v in obj_keys:
            inc = []
            for s in obj_keys:
                he = z3_has_edge(s, v)
                if not z3.is_false(he):
                    inc.append(z3.And(he, in_c[s]))
            s_cyc.add(z3.Implies(in_c[v], z3.Or(inc) if inc else z3.BoolVal(False)))
        r_cyc = s_cyc.check()
        if r_cyc == z3.unknown:
            return dict(status='UNKNOWN', reason='z3_unknown_cycle_ideal')
        if r_cyc == z3.sat:
            m = s_cyc.model()
            ideal_wit = sum((1 << i) for i in range(count) if z3.is_true(m.eval(in_ev[i], model_completion=True)))
            return fail_from_order(_toposort_mask(ideal_wit, exec_masks, count))

    # Obligation 5: O_takeover (exact convex ideal intervals + collapsed affine linear form + boundary probes + 1-state Z3 fallback)
    for v in obj_keys:
        binders = [(b, eb) for b, eb in w_expr[v] if eb is not None]
        unbinders = [w for w, ew in w_expr[v] if ew is None]
        ordinaries = [(u, cu) for u, cu, is_ord in w_x[v] if is_ord]
        if not binders or not ordinaries:
            continue
        all_b_up = 0
        for b, _ in binders:
            all_b_up |= up[b]

        for u, cu in ordinaries:
            rem_u = rem_map[(u, v, 'x')]
            forf_rem = 0
            for r in range(count):
                if rem_u & (1 << r):
                    forf_rem |= up[r]
            for b, eb in binders:
                if rem_u & (1 << b):
                    continue
                base_low = imin[b] | down[u]
                base_high = imax[b] & ~forf_rem
                if (base_low & ~base_high) != 0:
                    continue

                # Enumerate exact free-phase intervals [low_I, high_I] where S(I)[v].expr == None
                intervals = set()
                if settled_init[v]['expr'] is None:
                    h0 = base_high & ~all_b_up
                    if (base_low & ~h0) == 0:
                        intervals.add((base_low, h0))
                for w in unbinders:
                    lw = base_low | down[w]
                    forb_after_w = 0
                    for b2, _ in binders:
                        if down[b2] & (1 << w):  # w < b2
                            forb_after_w |= up[b2]
                    hw = base_high & ~forb_after_w
                    if (lw & ~hw) == 0:
                        intervals.add((lw, hw))

                for low_i, high_i in sorted(intervals):
                    low_after = low_i | (1 << b)
                    high_after = high_i | (1 << b)

                    # 5a. Boundary probes I_low and I_high
                    st_low = eval_ideal_state(low_after)
                    if st_low[v]['x'] != cu:
                        stats['caught_takeover_probe'] += 1
                        return fail_from_order(_toposort_mask(low_i, exec_masks, count) + [b])
                    if high_i != low_i:
                        st_high = eval_ideal_state(high_after)
                        if st_high[v]['x'] != cu:
                            stats['caught_takeover_probe'] += 1
                            return fail_from_order(_toposort_mask(high_i, exec_masks, count) + [b])

                    # Find upstream cone of v across [low_after, high_after]
                    cone = {v}
                    todo = [v]
                    cone_exprs = {}
                    while todo:
                        cur = todo.pop()
                        rex = [eb] if cur == v else reachable_exprs(cur, low_after, high_after)
                        cone_exprs[cur] = rex
                        for ex in rex:
                            for src in expr_deps(ex):
                                if src not in cone:
                                    cone.add(src)
                                    todo.append(src)

                    # Single-event upstream probes I_w
                    var_mask = high_i & ~low_i
                    cone_events = [
                        e_i for e_i in range(count)
                        if (var_mask & (1 << e_i)) and (set(events[e_i]['writes']) & cone)
                    ]
                    for e_i in cone_events:
                        iw = low_i | (down[e_i] & ~low_i)
                        if iw != low_i and iw != high_i:
                            st_w = eval_ideal_state(iw | (1 << b))
                            if st_w[v]['x'] != cu:
                                stats['caught_takeover_probe'] += 1
                                return fail_from_order(_toposort_mask(iw, exec_masks, count) + [b])

                    if ablation == 'ablate_single_probe_only_in_O_takeover':
                        continue

                    if not cone_events:
                        stats['proved_safe_poly'] += 1
                        continue

                    # 5b. Topological interval & collapsed linear-form propagation on cone
                    # Topological order of cone
                    cone_adj = {s: set() for s in cone}
                    cone_in = {s: 0 for s in cone}
                    for dst in cone:
                        deps_all = set()
                        for ex in cone_exprs[dst]:
                            deps_all |= (expr_deps(ex) & cone)
                        cone_in[dst] = len(deps_all)
                        for src in deps_all:
                            cone_adj[src].add(dst)
                    q_topo = deque(sorted([s for s, d in cone_in.items() if d == 0]))
                    topo_cone = []
                    while q_topo:
                        s = q_topo.popleft()
                        topo_cone.append(s)
                        for ch in sorted(cone_adj[s]):
                            cone_in[ch] -= 1
                            if cone_in[ch] == 0:
                                q_topo.append(ch)

                    bounds = {}
                    lin_forms = {}  # node -> (bias: Fraction, coeffs: dict[free_node, Fraction]) or None
                    if len(topo_cone) == len(cone):
                        for s in topo_cone:
                            rex = cone_exprs[s]
                            if rex == [None]:
                                vals = {free_x_at_ideal(s, low_after)}
                                for z, cz, _ in w_x[s]:
                                    if (high_after & ~low_after) & (1 << z):
                                        vals.add(cz)
                                bounds[s] = (min(vals), max(vals), vals)
                                lin_forms[s] = (Fraction(0), {s: Fraction(1)})
                            elif len(rex) == 1:
                                ex = rex[0]
                                if ex['kind'] == 'affine':
                                    lo_acc = hi_acc = Fraction(ex['bias'])
                                    lf_bias = Fraction(ex['bias'])
                                    lf_coeffs = {}
                                    lf_ok = True
                                    for src, w_coeff in ex['terms']:
                                        slo, shi, _ = bounds[src]
                                        p1, p2 = w_coeff * slo, w_coeff * shi
                                        lo_acc += min(p1, p2)
                                        hi_acc += max(p1, p2)
                                        if lf_ok and lin_forms[src] is not None:
                                            sb, sc = lin_forms[src]
                                            lf_bias += w_coeff * sb
                                            for k_src, k_w in sc.items():
                                                lf_coeffs[k_src] = lf_coeffs.get(k_src, Fraction(0)) + w_coeff * k_w
                                        else:
                                            lf_ok = False
                                    bounds[s] = (lo_acc, hi_acc, None)
                                    lin_forms[s] = (lf_bias, {k: val for k, val in lf_coeffs.items() if val != 0}) if lf_ok else None
                                else:
                                    clo, chi, _ = bounds[ex['control']]
                                    thr = ex['threshold']
                                    if chi < thr:
                                        bounds[s] = bounds[ex['low']]
                                        lin_forms[s] = lin_forms[ex['low']]
                                    elif clo >= thr:
                                        bounds[s] = bounds[ex['high']]
                                        lin_forms[s] = lin_forms[ex['high']]
                                    else:
                                        llo, lhi, _ = bounds[ex['low']]
                                        hlo, hhi, _ = bounds[ex['high']]
                                        bounds[s] = (min(llo, hlo), max(lhi, hhi), None)
                                        lin_forms[s] = None
                            else:
                                # Dynamic expression switch inside cone across [low_after, high_after]
                                bounds[s] = None
                                lin_forms[s] = None
                                break

                    poly_safe = False
                    if bounds.get(v) is not None:
                        vlo, vhi, _ = bounds[v]
                        if vlo == vhi == cu:
                            poly_safe = True
                        elif lin_forms.get(v) is not None:
                            lf_b, lf_c = lin_forms[v]
                            indep_lo = indep_hi = lf_b
                            for f_src, coeff in lf_c.items():
                                flo, fhi, _ = bounds[f_src]
                                indep_lo += min(coeff * flo, coeff * fhi)
                                indep_hi += max(coeff * flo, coeff * fhi)
                            if indep_lo == indep_hi == cu:
                                poly_safe = True

                    if poly_safe:
                        stats['proved_safe_poly'] += 1
                        continue

                    if not allow_smt:
                        return dict(status='UNKNOWN_GUARD', reason='coupled_takeover_guard', target=v, binder=events[b]['id'], owner=events[u]['id'])

                    # 5c. Exact 1-State Order-Ideal Z3 Check on [low_i, high_i]
                    stats['smt_takeover_checks'] += 1
                    s_tk = z3.Solver()
                    s_tk.set(timeout=15000, random_seed=0)
                    in_i = {}
                    for e_idx in range(count):
                        if low_i & (1 << e_idx):
                            in_i[e_idx] = z3.BoolVal(True)
                        elif not (high_i & (1 << e_idx)):
                            in_i[e_idx] = z3.BoolVal(False)
                        else:
                            in_i[e_idx] = z3.Bool(f'ti_{e_idx}')
                    for e_idx in range(count):
                        if (high_i & ~low_i) & (1 << e_idx):
                            for d_idx in range(count):
                                if d_idx != e_idx and (exec_masks[e_idx] & (1 << d_idx)):
                                    s_tk.add(z3.Implies(in_i[e_idx], in_i[d_idx]))

                    def in_after(e_idx):
                        return z3.BoolVal(True) if e_idx == b else in_i[e_idx]

                    xv = {s: z3.Real(f'tx_{si}') for si, s in enumerate(cone)}
                    for s in cone:
                        ws = [item for item in w_expr[s] if (high_after & (1 << item[0]))]
                        wxs = [item for item in w_x[s] if (high_after & (1 << item[0]))]

                        def eval_expr_z3(ex):
                            if ex['kind'] == 'affine':
                                return _z3_rat(ex['bias']) + z3.Sum([_z3_rat(w_c) * xv[src] for src, w_c in ex['terms']])
                            return z3.If(xv[ex['control']] < _z3_rat(ex['threshold']), xv[ex['low']], xv[ex['high']])

                        def free_val_z3(node):
                            val_expr = _z3_rat(settled_init[node]['x'])
                            for z_idx, cz, _ in wxs:
                                blockers = [
                                    in_after(z2) for z2, cz2, _ in wxs
                                    if z2 != z_idx and ((down[z2] & (1 << z_idx)) or (not (down[z_idx] & (1 << z2)) and cz2 == cz and z2 > z_idx))
                                ]
                                win = z3.And(in_after(z_idx), z3.Not(z3.Or(blockers)) if blockers else z3.BoolVal(True))
                                val_expr = z3.If(win, _z3_rat(cz), val_expr)
                            return val_expr

                        if s == v:
                            s_tk.add(xv[v] == eval_expr_z3(eb))
                            continue

                        init_e = norm_expr(settled_init[s]['expr'])
                        no_ws = z3.And([z3.Not(in_after(z_idx)) for z_idx, _ in ws]) if ws else z3.BoolVal(True)
                        s_tk.add(z3.Implies(no_ws, xv[s] == (free_val_z3(s) if init_e is None else eval_expr_z3(init_e))))
                        for z_idx, ez in ws:
                            blockers = [
                                in_after(z2) for z2, ez2 in ws
                                if z2 != z_idx and ((down[z2] & (1 << z_idx)) or (not (down[z_idx] & (1 << z2)) and ez2 == ez and z2 > z_idx))
                            ]
                            win = z3.And(in_after(z_idx), z3.Not(z3.Or(blockers)) if blockers else z3.BoolVal(True))
                            s_tk.add(z3.Implies(win, xv[s] == (free_val_z3(s) if ez is None else eval_expr_z3(ez))))

                    s_tk.add(xv[v] != _z3_rat(cu))
                    r_tk = s_tk.check()
                    if r_tk == z3.unknown:
                        return dict(status='UNKNOWN', reason='z3_unknown_takeover_ideal')
                    if r_tk == z3.sat:
                        m = s_tk.model()
                        ideal_wit = sum((1 << e_idx) for e_idx in range(count) if z3.is_true(m.eval(in_i[e_idx], model_completion=True)))
                        stats['caught_takeover_smt'] += 1
                        return fail_from_order(_toposort_mask(ideal_wit, exec_masks, count) + [b])

    return dict(status='SAFE', state=final_state)


def summary_assess(q, allow_smt=True, ablation='none'):
    """Phase-chain + cone-interval summary detector (`poly_summary` when allow_smt=False, `exact_summary` when True)."""
    assert ablation in DETECT_ABLATIONS
    work = hc.kernel.new_work()
    stats = dict(
        caught_step0=0, caught_O_expr=0, caught_O_step_free=0, caught_O_free_x=0,
        caught_takeover_probe=0, caught_takeover_smt=0, proved_safe_poly=0,
        smt_cycle_checks=0, smt_takeover_checks=0,
    )
    try:
        plan = build_plan_unbounded(q['history'], q['proposals'], q.get('edges', ()))
        settled = hc.kernel.evaluate(q['initial'], {}, work)
        events = plan['events']
        effects = hc.prepare_effects(q['initial'], events, plan['sequences'], plan['causal'], plan['history_size'], work)

        old = _check_poset_summary(settled, events, plan['execution'], plan['causal'], effects, plan['history_size'], work, allow_smt, ablation, stats)
        if old['status'] == 'UNKNOWN_GUARD' or old['status'] == 'UNKNOWN':
            return dict(old, work=work, stats=stats)
        if old['status'] != 'SAFE':
            return dict(status='INVALID_HISTORY', witness=old, work=work, stats=stats)

        res = _check_poset_summary(settled, events, plan['execution'], plan['causal'], effects, len(events), work, allow_smt, ablation, stats)
        readable = {e['id']: [events[j]['id'] for j in plan['sequences'][i]] for i, e in enumerate(events)}
        return dict(res, contexts=readable, work=work, stats=stats)
    except hc.Rejected as exc:
        return dict(status=exc.status, witness=exc.detail, work=work, stats=stats)
    except hc.kernel.OutsideModel as exc:
        return dict(status='UNKNOWN', witness=str(exc), work=work, stats=stats)
    except ValueError as exc:
        return dict(status='INVALID_HISTORY', witness=str(exc), work=work, stats=stats)


def poly_summary(q):
    return summary_assess(q, allow_smt=False, ablation='none')


def exact_summary(q):
    return summary_assess(q, allow_smt=True, ablation='none')
