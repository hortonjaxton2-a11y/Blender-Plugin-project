"""Self-contained HC2-M1 dependency conflict summary detector & witness-guided CEGAR planner.

Works out-of-the-box with zero external packages (`poly_summary`), and automatically activates
exact single-state order-ideal Z3 fallback (`exact_summary`) when `z3` or `CODESIGN_Z3_PATH` is available.
"""
import copy
from fractions import Fraction
import os
import sys

try:
    from .codec import to_fraction
except ImportError:
    from codec import to_fraction

_Z3_CACHE = None


def get_optional_z3():
    """Load z3-solver if installed or configured via CODESIGN_Z3_PATH; return None otherwise."""
    global _Z3_CACHE
    if _Z3_CACHE is not None:
        return _Z3_CACHE if _Z3_CACHE is not False else None
    extra = os.environ.get('CODESIGN_Z3_PATH', '').strip()
    if extra and extra not in sys.path and os.path.isdir(extra):
        sys.path.insert(0, extra)
    try:
        import z3  # type: ignore
        _Z3_CACHE = z3
        return z3
    except Exception:
        _Z3_CACHE = False
        return None


class Rejected(Exception):
    def __init__(self, status, detail):
        super().__init__(str(detail))
        self.status = status
        self.detail = detail


def norm_expr(expr, valid_keys=None):
    if expr is None:
        return None
    if not isinstance(expr, dict) or expr.get('kind') not in {'affine', 'select'}:
        raise ValueError('驱动表达式格式无效')
    if expr['kind'] == 'affine':
        if set(expr) != {'kind', 'terms', 'bias'}:
            raise ValueError('仿射表达式字段无效')
        terms = expr['terms']
        if not isinstance(terms, (list, tuple)) or not (1 <= len(terms) <= 2):
            raise ValueError('仿射表达式仅支持 1 至 2 个输入源')
        norm_terms = []
        seen = set()
        for item in terms:
            if not isinstance(item, (list, tuple)) or len(item) != 2 or not isinstance(item[0], str):
                raise ValueError('仿射源定义无效')
            src, w = item[0], to_fraction(item[1])
            if src in seen or (valid_keys is not None and src not in valid_keys):
                raise ValueError('仿射源重复或不存在')
            seen.add(src)
            norm_terms.append([src, w])
        return dict(kind='affine', terms=norm_terms, bias=to_fraction(expr['bias']))
    if set(expr) != {'kind', 'control', 'threshold', 'low', 'high'}:
        raise ValueError('select 表达式字段无效')
    ctrl, lo, hi = expr['control'], expr['low'], expr['high']
    if any(not isinstance(r, str) for r in (ctrl, lo, hi)):
        raise ValueError('select 引用对象必须为字符串 ID')
    if valid_keys is not None and any(r not in valid_keys for r in (ctrl, lo, hi)):
        raise ValueError('select 引用对象不存在')
    return dict(kind='select', control=ctrl, threshold=to_fraction(expr['threshold']), low=lo, high=hi)


def expr_deps(expr):
    if expr is None:
        return set()
    if expr['kind'] == 'affine':
        return {s for s, _ in expr['terms']}
    return {expr['control'], expr['low'], expr['high']}


def settle_x(x_state):
    """Evaluate acyclic x_state in exact Fraction arithmetic; raise ValueError on cycle or missing ref."""
    out = {k: dict(x=to_fraction(v['x']), expr=norm_expr(v.get('expr'), set(x_state))) for k, v in x_state.items()}
    visiting, done = set(), set()

    def visit(k):
        if k in done:
            return
        if k in visiting:
            raise ValueError('依赖图形成环（含零权重环亦禁止）')
        visiting.add(k)
        e = out[k]['expr']
        if e is not None:
            for s in expr_deps(e):
                if s not in out or s == k:
                    raise ValueError('依赖源不存在或自环')
                visit(s)
            if e['kind'] == 'affine':
                out[k]['x'] = e['bias'] + sum(w * out[s]['x'] for s, w in e['terms'])
            else:
                chosen = e['low'] if out[e['control']]['x'] < e['threshold'] else e['high']
                out[k]['x'] = out[chosen]['x']
        visiting.remove(k)
        done.add(k)

    for k in sorted(out):
        visit(k)
    return out


def step_x(state, event):
    cur = {k: dict(x=v['x'], expr=copy.deepcopy(v['expr'])) for k, v in state.items()}
    for key, patch in event['writes'].items():
        if key not in cur:
            raise ValueError(f'未知对象: {key}')
        if 'x' in patch and patch.get('expr', cur[key]['expr']) is not None:
            raise ValueError('绑定中的 X 由驱动求值，需先显式解绑再直接赋值')
        if patch.get('expr', False) is None and cur[key]['expr'] is not None and 'x' not in patch:
            raise ValueError('解除绑定必须携带显式冻结数值')
        if 'expr' in patch:
            cur[key]['expr'] = norm_expr(patch['expr'], set(cur))
        if 'x' in patch:
            cur[key]['x'] = to_fraction(patch['x'])
    return settle_x(cur)


def build_poset(history, proposals, edges=()):
    events = list(history) + list(proposals)
    by_id = {}
    for i, e in enumerate(events):
        st = 'INVALID_HISTORY' if i < len(history) else 'INVALID'
        if set(e) != {'id', 'client', 'base', 'parent', 'writes'}:
            raise Rejected(st, 'unexpected envelope fields')
        if e['id'] in by_id or type(e['base']) is not int or e['base'] < 0:
            raise Rejected(st, 'invalid id/base')
        by_id[e['id']] = i

    sequences, causal = [], []
    for i, e in enumerate(events):
        st = 'INVALID_HISTORY' if i < len(history) else 'INVALID'
        if e['base'] > len(history):
            raise Rejected('WAIT', 'base revision ahead of history')
        prefix = list(range(e['base']))
        path = []
        cur_p = e['parent']
        seen = {i}
        while cur_p is not None:
            if cur_p not in by_id:
                raise Rejected('WAIT', f'missing parent {cur_p}')
            j = by_id[cur_p]
            if j in seen:
                raise Rejected(st, 'cyclic parent chain')
            seen.add(j)
            if events[j]['client'] != e['client'] or events[j]['base'] > e['base']:
                raise Rejected(st, 'parent client/base mismatch')
            if j < e['base']:
                break
            path.insert(0, j)
            cur_p = events[j]['parent']
        seq = prefix + path
        sequences.append(seq)
        causal.append(sum(1 << j for j in seq))

    execution = list(causal)
    for a_id, b_id in edges:
        if a_id not in by_id or b_id not in by_id:
            raise Rejected('INVALID_SCHEDULE', 'unknown scheduling endpoint')
        a, b = by_id[a_id], by_id[b_id]
        if a >= len(history) and b < len(history):
            raise Rejected('INVALID_SCHEDULE', 'proposal scheduled before history')
        execution[b] |= (1 << a)

    n = len(events)
    for k in range(n):
        bit = 1 << k
        mk = execution[k]
        for i in range(n):
            if execution[i] & bit:
                execution[i] |= mk
    if any(mask & (1 << i) for i, mask in enumerate(execution)):
        raise Rejected('UNSCHEDULABLE', 'cyclic schedule')
    return dict(events=events, sequences=sequences, causal=causal, execution=execution, history_size=len(history))


def prepare_effects(initial_settled, events, sequences, causal, history_size, prefix_checkpoints=None):
    """Prepare generating-context effects, accelerating committed prefixes via IS1 state checkpoints."""
    active = []
    for i, event in enumerate(events):
        try:
            seq = sequences[i]
            base_rev = event['base']
            if prefix_checkpoints is not None and base_rev in prefix_checkpoints and seq[:base_rev] == list(range(base_rev)):
                state = {k: dict(x=v['x'], expr=copy.deepcopy(v['expr'])) for k, v in prefix_checkpoints[base_rev].items()}
                tail = seq[base_rev:]
            else:
                state = {k: dict(x=v['x'], expr=copy.deepcopy(v['expr'])) for k, v in initial_settled.items()}
                tail = seq
            for j in tail:
                state = step_x(state, events[j])
            after = step_x(state, event)
        except ValueError as exc:
            raise Rejected('INVALID_HISTORY' if i < history_size else 'INVALID', str(exc)) from exc
        for key, fields in event['writes'].items():
            for field in fields:
                removed_by = 0
                for j, later in enumerate(events):
                    if causal[j] & (1 << i):
                        patch = later['writes'].get(key, {})
                        if field in patch or (field == 'x' and 'expr' in patch and patch['expr'] is not None):
                            removed_by |= (1 << j)
                active.append((1 << i, key, field, copy.deepcopy(after[key][field]), removed_by))
    return active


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


def _toposort_mask(mask, exec_masks, count):
    done = 0
    order = []
    target_len = mask.bit_count()
    while len(order) < target_len:
        nxt = [i for i in range(count) if (mask & (1 << i)) and not (done & (1 << i)) and (exec_masks[i] & done) == exec_masks[i]]
        if not nxt:
            raise ValueError('mask is not an execution order ideal')
        pick = nxt[0]
        order.append(pick)
        done |= (1 << pick)
    return order


def _replay_witness_order(settled_init, seq_indices, events, effects):
    cur = copy.deepcopy(settled_init)
    done = 0
    for idx in seq_indices:
        try:
            nxt = step_x(cur, events[idx])
        except ValueError as exc:
            return dict(
                status='CONFLICT',
                witness=dict(kind='invalid_transition', event=events[idx]['id'], reason=str(exc),
                             prefix=[events[j]['id'] for j in seq_indices[:seq_indices.index(idx) + 1]],
                             ideal_mask=done, failed_idx=idx),
            )
        issue = _check_effect_step(cur, nxt, done, idx, events, effects)
        if issue is not None:
            return dict(
                status='CONFLICT',
                witness=dict(
                    **issue,
                    event=events[idx]['id'],
                    prefix=[events[j]['id'] for j in seq_indices[:seq_indices.index(idx) + 1]],
                    ideal_mask=done,
                    failed_idx=idx,
                ),
            )
        cur = nxt
        done |= (1 << idx)
    return dict(status='SAFE', state=cur)


def _tarjan_cyclic(adj, nodes):
    index = 0
    indices, lowlink, on_stack = {}, {}, set()
    stack = []
    cyclic = False

    def strong(v):
        nonlocal index, cyclic
        indices[v] = lowlink[v] = index
        index += 1
        stack.append(v)
        on_stack.add(v)
        for w in adj.get(v, ()):
            if w not in nodes:
                continue
            if w == v:
                cyclic = True
            if w not in indices:
                strong(w)
                lowlink[v] = min(lowlink[v], lowlink[w])
            elif w in on_stack:
                lowlink[v] = min(lowlink[v], indices[w])
        if lowlink[v] == indices[v]:
            comp = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                comp.append(w)
                if w == v:
                    break
            if len(comp) > 1:
                cyclic = True

    for n in nodes:
        if n not in indices:
            strong(n)
    return cyclic


def _check_poset_summary(settled_init, events, exec_masks, causal_masks, effects, count, allow_smt=True):
    down = [(exec_masks[i] | (1 << i)) & ((1 << count) - 1) for i in range(count)]
    full_mask = (1 << count) - 1
    canon_order = _toposort_mask(full_mask, exec_masks, count)
    canon_res = _replay_witness_order(settled_init, canon_order, events, effects)
    if canon_res['status'] != 'SAFE':
        return canon_res
    final_state = canon_res['state']

    expr_writers = {k: [] for k in settled_init}
    binders_by_obj = {k: [] for k in settled_init}
    unbinders_by_obj = {k: [] for k in settled_init}
    ord_x_writers = {k: [] for k in settled_init}
    all_x_writers = {k: [] for k in settled_init}

    for i in range(count):
        w = events[i]['writes']
        for k, p in w.items():
            if 'expr' in p:
                ne = norm_expr(p['expr'], set(settled_init))
                expr_writers[k].append((i, ne))
                if ne is not None:
                    binders_by_obj[k].append((i, ne))
                else:
                    unbinders_by_obj[k].append(i)
            if 'x' in p:
                val = to_fraction(p['x'])
                all_x_writers[k].append((i, val))
                if 'expr' not in p:
                    ord_x_writers[k].append((i, val))

    effect_removed = {}
    for owner, key, field, value, removed_by in effects:
        idx = owner.bit_length() - 1
        if idx < count:
            effect_removed[(idx, key, field)] = (value, removed_by & full_mask)

    # 1. O_expr: non-causal scheduled/concurrent expr overwrite
    for k, ws in expr_writers.items():
        for u, eu in ws:
            _, rem_u = effect_removed[(u, k, 'expr')]
            for w_idx, ew in ws:
                if u == w_idx:
                    continue
                ideal_uw = down[u] | down[w_idx]
                if not (down[u] & (1 << w_idx)):
                    if not (ideal_uw & rem_u) and ew != eu:
                        seq = _toposort_mask(ideal_uw & ~(1 << w_idx), exec_masks, count) + [w_idx]
                        res = _replay_witness_order(settled_init, seq, events, effects)
                        assert res['status'] == 'CONFLICT'
                        return res

    # Helper: expression at any order ideal mask (well-defined once O_expr holds)
    def expr_at_mask(k, mask):
        present = [(u, eu) for u, eu in expr_writers[k] if mask & (1 << u)]
        if not present:
            return norm_expr(settled_init[k]['expr'], set(settled_init))
        for u, eu in reversed(present):
            if not any((u != v) and (down[v] & (1 << u)) for v, _ in present):
                return eu
        return present[-1][1]

    # 2. O_step_free: ordinary x write when target can be bound at pre-ideal
    for k, ows in ord_x_writers.items():
        init_bound = settled_init[k]['expr'] is not None
        for u, _ in ows:
            pre_min = exec_masks[u] & full_mask
            if expr_at_mask(k, pre_min) is not None:
                seq = _toposort_mask(pre_min, exec_masks, count) + [u]
                return _replay_witness_order(settled_init, seq, events, effects)
            for b, _ in binders_by_obj[k]:
                if b == u or (down[b] & (1 << u)):
                    continue
                cand = pre_min | down[b]
                if not (cand & (1 << u)) and expr_at_mask(k, cand) is not None:
                    # Check if an unbinder is forced after b in cand
                    seq = _toposort_mask(cand, exec_masks, count) + [u]
                    return _replay_witness_order(settled_init, seq, events, effects)
            if init_bound and not unbinders_by_obj[k]:
                seq = _toposort_mask(pre_min, exec_masks, count) + [u]
                return _replay_witness_order(settled_init, seq, events, effects)

    # 3. O_free_x: concurrent/scheduled free x conflict when target remains free
    for k, xws in all_x_writers.items():
        for u, vu in xws:
            if (u, k, 'x') not in effect_removed:
                continue
            _, rem_u = effect_removed[(u, k, 'x')]
            for w_idx, vw in xws:
                if u == w_idx or (down[u] & (1 << w_idx)):
                    continue
                ideal_uw = down[u] | down[w_idx]
                if not (ideal_uw & rem_u) and vw != vu and expr_at_mask(k, ideal_uw) is None:
                    seq = _toposort_mask(ideal_uw & ~(1 << w_idx), exec_masks, count) + [w_idx]
                    res = _replay_witness_order(settled_init, seq, events, effects)
                    assert res['status'] == 'CONFLICT'
                    return res

    # 4. Acyclicity check (union graph fast check + SMT/UNKNOWN fallback if union graph has transient cycle)
    union_adj = {k: set() for k in settled_init}
    for k in settled_init:
        ie = norm_expr(settled_init[k]['expr'], set(settled_init))
        if ie is not None:
            for s in expr_deps(ie):
                union_adj[k].add(s)
        for _, ne in binders_by_obj[k]:
            for s in expr_deps(ne):
                union_adj[k].add(s)

    if _tarjan_cyclic(union_adj, set(settled_init)):
        z3 = get_optional_z3() if allow_smt else None
        if z3 is None:
            return dict(status='UNKNOWN_GUARD', reason='potential_transient_cycle_requires_smt')
        s_cyc = z3.Solver()
        s_cyc.set('timeout', 10000)
        in_i = [z3.Bool(f'i_{idx}') for idx in range(count)]
        for idx in range(count):
            for p_idx in range(count):
                if p_idx != idx and (exec_masks[idx] & (1 << p_idx)):
                    s_cyc.add(z3.Implies(in_i[idx], in_i[p_idx]))
        keys = sorted(settled_init)
        in_c = {k: z3.Bool(f'c_{k}') for k in keys}
        s_cyc.add(z3.Or([in_c[k] for k in keys]))
        for k in keys:
            ws = expr_writers[k]
            init_e = norm_expr(settled_init[k]['expr'], set(settled_init))

            def active_deps_z3(e_obj):
                deps = expr_deps(e_obj)
                if not deps:
                    return z3.BoolVal(False)
                return z3.Or([in_c[d] for d in deps])

            no_w = z3.And([z3.Not(in_i[z]) for z, _ in ws]) if ws else z3.BoolVal(True)
            branches_z3 = [z3.And(no_w, active_deps_z3(init_e))]
            for z, ez in ws:
                blk = [
                    in_i[z2] for z2, ez2 in ws
                    if z2 != z and ((down[z2] & (1 << z)) or (not (down[z] & (1 << z2)) and ez2 == ez and z2 > z))
                ]
                win = z3.And(in_i[z], z3.Not(z3.Or(blk)) if blk else z3.BoolVal(True))
                branches_z3.append(z3.And(win, active_deps_z3(ez)))
            s_cyc.add(z3.Implies(in_c[k], z3.Or(branches_z3)))
        rc = s_cyc.check()
        if rc == z3.unknown:
            return dict(status='UNKNOWN', reason='z3_unknown_cycle_ideal')
        if rc == z3.sat:
            m = s_cyc.model()
            wit_mask = sum((1 << idx) for idx in range(count) if z3.is_true(m.eval(in_i[idx], model_completion=True)))
            return _replay_witness_order(settled_init, _toposort_mask(wit_mask, exec_masks, count), events, effects)

    # 5. O_takeover: check every (ordinary x write u, binder b) pair on target k
    def _eval_linear_poly(target_e, base_mask, opt_mask):
        """Propagate collapsed linear form beta + sum alpha_r * r when definitions in cone are fixed between base_mask & opt_mask."""
        cone_fixed = {}
        visiting = set()

        def build(node):
            if node in cone_fixed:
                return cone_fixed[node]
            if node in visiting:
                return None
            visiting.add(node)
            # Check if expr on node can vary between base_mask and opt_mask
            e_base = expr_at_mask(node, base_mask)
            for z, ez in expr_writers[node]:
                if (opt_mask & (1 << z)) and not (base_mask & (1 << z)) and ez != e_base:
                    visiting.remove(node)
                    return None
            if e_base is None:
                visiting.remove(node)
                cone_fixed[node] = (Fraction(0), {node: Fraction(1)})
                return cone_fixed[node]
            if e_base['kind'] == 'affine':
                beta = e_base['bias']
                coeffs = {}
                for src, w in e_base['terms']:
                    if w == 0:
                        continue
                    sub = build(src)
                    if sub is None:
                        visiting.remove(node)
                        return None
                    s_beta, s_coeffs = sub
                    beta += w * s_beta
                    for r_node, r_c in s_coeffs.items():
                        coeffs[r_node] = coeffs.get(r_node, Fraction(0)) + w * r_c
                        if coeffs[r_node] == 0:
                            del coeffs[r_node]
                visiting.remove(node)
                cone_fixed[node] = (beta, coeffs)
                return cone_fixed[node]
            # select: check if control interval strictly determines branch
            ctrl_form = build(e_base['control'])
            if ctrl_form is None:
                visiting.remove(node)
                return None
            c_lo, c_hi = _form_bounds(ctrl_form, base_mask, opt_mask)
            if c_lo is None:
                visiting.remove(node)
                return None
            tau = e_base['threshold']
            if c_hi < tau:
                chosen = build(e_base['low'])
            elif c_lo >= tau:
                chosen = build(e_base['high'])
            else:
                visiting.remove(node)
                return None
            visiting.remove(node)
            cone_fixed[node] = chosen
            return chosen

        def _form_bounds(form, b_m, o_m):
            beta, coeffs = form
            lo = hi = beta
            for r_node, c_val in coeffs.items():
                cand_vals = set()
                # Possible free values of r_node across ideals I with b_m <= I <= o_m
                present_b = [(z, vz) for z, vz in all_x_writers[r_node] if b_m & (1 << z)]
                if not present_b:
                    cand_vals.add(settled_init[r_node]['x'])
                else:
                    for z, vz in present_b:
                        if not any((z2 != z) and (down[z2] & (1 << z)) for z2, _ in present_b):
                            cand_vals.add(vz)
                for z, vz in all_x_writers[r_node]:
                    if (o_m & (1 << z)) and not (b_m & (1 << z)):
                        cand_vals.add(vz)
                r_min, r_max = min(cand_vals), max(cand_vals)
                if c_val >= 0:
                    lo += c_val * r_min
                    hi += c_val * r_max
                else:
                    lo += c_val * r_max
                    hi += c_val * r_min
            return lo, hi

        # Evaluate target_e right after b executes
        if target_e['kind'] == 'affine':
            beta = target_e['bias']
            coeffs = {}
            for src, w in target_e['terms']:
                if w == 0:
                    continue
                sub = build(src)
                if sub is None:
                    return None
                s_b, s_c = sub
                beta += w * s_b
                for rn, rc in s_c.items():
                    coeffs[rn] = coeffs.get(rn, Fraction(0)) + w * rc
                    if coeffs[rn] == 0:
                        del coeffs[rn]
            return (beta, coeffs), _form_bounds((beta, coeffs), base_mask, opt_mask)
        ctrl_f = build(target_e['control'])
        if ctrl_f is None:
            return None
        clo, chi = _form_bounds(ctrl_f, base_mask, opt_mask)
        if clo is None:
            return None
        tau = target_e['threshold']
        if chi < tau:
            sub = build(target_e['low'])
        elif clo >= tau:
            sub = build(target_e['high'])
        else:
            return None
        if sub is None:
            return None
        return sub, _form_bounds(sub, base_mask, opt_mask)

    for k, ows in ord_x_writers.items():
        for u, vu in ows:
            _, rem_u = effect_removed[(u, k, 'x')]
            for b, eb in binders_by_obj[k]:
                if b == u or (down[u] & (1 << b)):
                    continue
                base_m = down[u] | (exec_masks[b] & full_mask)
                if base_m & (1 << b):
                    continue
                if (base_m | (1 << b)) & rem_u:
                    continue
                # If another binder runs in base_m without unbinding before b, target is not free before b
                if expr_at_mask(k, base_m) is not None and not any(
                    (ub not in [x for x in range(count) if base_m & (1 << x)]) and not (down[ub] & (1 << b))
                    for ub in unbinders_by_obj[k]
                ):
                    continue

                # Probe minimal ideal base_m + b first!
                probe_seq = _toposort_mask(base_m, exec_masks, count) + [b]
                probe_res = _replay_witness_order(settled_init, probe_seq, events, effects)
                if probe_res['status'] != 'SAFE':
                    return probe_res

                # Compute optional events that neither include b nor retire u nor depend on b
                opt_m = base_m
                for e_idx in range(count):
                    if e_idx == b or (down[e_idx] & (1 << b)):
                        continue
                    ideal_try = base_m | down[e_idx]
                    if (ideal_try & (1 << b)) or (ideal_try & rem_u):
                        continue
                    opt_m |= down[e_idx]

                # Single-event probes for each optional event
                for e_idx in range(count):
                    if (opt_m & (1 << e_idx)) and not (base_m & (1 << e_idx)):
                        p_m = base_m | down[e_idx]
                        if not (p_m & (1 << b)) and not (p_m & rem_u):
                            pr = _replay_witness_order(settled_init, _toposort_mask(p_m, exec_masks, count) + [b], events, effects)
                            if pr['status'] != 'SAFE':
                                return pr

                # Polynomial linear-form zero-variation check
                poly_info = _eval_linear_poly(eb, base_m, opt_m)
                if poly_info is not None:
                    (_, _), (lo_v, hi_v) = poly_info
                    if lo_v == hi_v == vu:
                        continue

                # Coupled multi-write or undecided select guard -> use optional Z3 single-state ideal solver if available
                z3 = get_optional_z3() if allow_smt else None
                if z3 is None:
                    return dict(status='UNKNOWN_GUARD', reason='coupled_or_threshold_takeover_guard')

                def _z3_rat(val):
                    fv = to_fraction(val)
                    return z3.RealVal(f'{fv.numerator}/{fv.denominator}')

                s_tk = z3.Solver()
                s_tk.set('timeout', 15000)
                in_i = [z3.Bool(f'ti_{idx}') for idx in range(count)]
                for idx in range(count):
                    if base_m & (1 << idx):
                        s_tk.add(in_i[idx])
                    if not (opt_m & (1 << idx)):
                        s_tk.add(z3.Not(in_i[idx]))
                    for p_idx in range(count):
                        if p_idx != idx and (exec_masks[idx] & (1 << p_idx)):
                            s_tk.add(z3.Implies(in_i[idx], in_i[p_idx]))
                for idx in range(count):
                    if rem_u & (1 << idx):
                        s_tk.add(z3.Not(in_i[idx]))

                # Target k must be free in pre-ideal I
                ws_k = expr_writers[k]
                if ws_k:
                    no_wk = z3.And([z3.Not(in_i[z]) for z, _ in ws_k])
                    free_cases = [no_wk] if settled_init[k]['expr'] is None else []
                    for z, ez in ws_k:
                        if ez is None:
                            blk = [
                                in_i[z2] for z2, ez2 in ws_k
                                if z2 != z and ((down[z2] & (1 << z)) or (not (down[z] & (1 << z2)) and ez2 == ez and z2 > z))
                            ]
                            free_cases.append(z3.And(in_i[z], z3.Not(z3.Or(blk)) if blk else z3.BoolVal(True)))
                    s_tk.add(z3.Or(free_cases) if free_cases else z3.BoolVal(False))
                elif settled_init[k]['expr'] is not None:
                    continue

                # Single-state real variables right after b executes on I U {b}
                xv = {node: z3.Real(f'x_{node}') for node in settled_init}

                def in_after(idx):
                    return z3.BoolVal(True) if idx == b else in_i[idx]

                def eval_expr_z3(e_obj):
                    if e_obj['kind'] == 'affine':
                        acc = _z3_rat(e_obj['bias'])
                        for src, w in e_obj['terms']:
                            acc = acc + _z3_rat(w) * xv[src]
                        return acc
                    return z3.If(xv[e_obj['control']] < _z3_rat(e_obj['threshold']), xv[e_obj['low']], xv[e_obj['high']])

                def free_val_z3(node):
                    xws_n = [(z, vz) for z, vz in all_x_writers[node] if z != b or ('x' in events[b]['writes'].get(node, {}))]
                    if not xws_n:
                        return _z3_rat(settled_init[node]['x'])
                    expr_acc = _z3_rat(settled_init[node]['x'])
                    for z, vz in xws_n:
                        blk = [
                            in_after(z2) for z2, vz2 in xws_n
                            if z2 != z and ((down[z2] & (1 << z)) or (not (down[z] & (1 << z2)) and vz2 == vz and z2 > z))
                        ]
                        win = z3.And(in_after(z), z3.Not(z3.Or(blk)) if blk else z3.BoolVal(True))
                        expr_acc = z3.If(win, _z3_rat(vz), expr_acc)
                    return expr_acc

                for node in settled_init:
                    if node == k:
                        s_tk.add(xv[k] == eval_expr_z3(eb))
                        continue
                    ws_n = expr_writers[node]
                    init_en = norm_expr(settled_init[node]['expr'], set(settled_init))
                    no_wn = z3.And([z3.Not(in_after(z)) for z, _ in ws_n]) if ws_n else z3.BoolVal(True)
                    s_tk.add(z3.Implies(no_wn, xv[node] == (free_val_z3(node) if init_en is None else eval_expr_z3(init_en))))
                    for z, ez in ws_n:
                        blk = [
                            in_after(z2) for z2, ez2 in ws_n
                            if z2 != z and ((down[z2] & (1 << z)) or (not (down[z] & (1 << z2)) and ez2 == ez and z2 > z))
                        ]
                        win = z3.And(in_after(z), z3.Not(z3.Or(blk)) if blk else z3.BoolVal(True))
                        s_tk.add(z3.Implies(win, xv[node] == (free_val_z3(node) if ez is None else eval_expr_z3(ez))))

                s_tk.add(xv[k] != _z3_rat(vu))
                rt = s_tk.check()
                if rt == z3.unknown:
                    return dict(status='UNKNOWN', reason='z3_unknown_takeover_ideal')
                if rt == z3.sat:
                    m = s_tk.model()
                    wit_i = sum((1 << idx) for idx in range(count) if z3.is_true(m.eval(in_i[idx], model_completion=True)))
                    return _replay_witness_order(settled_init, _toposort_mask(wit_i, exec_masks, count) + [b], events, effects)

    return dict(status='SAFE', state=final_state)


def summary_detect(q, allow_smt=True, prefix_checkpoints=None):
    try:
        plan = build_poset(q['history'], q['proposals'], q.get('edges', ()))
        settled = settle_x(q['initial'])
        events = plan['events']
        effects = prepare_effects(settled, events, plan['sequences'], plan['causal'], plan['history_size'], prefix_checkpoints)
        if plan['history_size'] > 0:
            old = _check_poset_summary(settled, events, plan['execution'], plan['causal'], effects, plan['history_size'], allow_smt)
            if old['status'] in {'UNKNOWN', 'UNKNOWN_GUARD'}:
                return old
            if old['status'] != 'SAFE':
                return dict(status='INVALID_HISTORY', witness=old)
        return _check_poset_summary(settled, events, plan['execution'], plan['causal'], effects, len(events), allow_smt)
    except Rejected as exc:
        return dict(status=exc.status, witness=exc.detail)
    except ValueError as exc:
        return dict(status='INVALID_HISTORY', witness=str(exc))


def fixed_past_edges(history, proposals):
    h_ids = [e['id'] for e in history]
    p_ids = [e['id'] for e in proposals]
    return [[a, b] for a in h_ids for b in p_ids] + [[h_ids[i], h_ids[i + 1]] for i in range(len(h_ids) - 1)]


def choose_canonical_order(history, proposals, edges):
    plan = build_poset(history, proposals, edges)
    done = (1 << len(history)) - 1
    ordered = []
    while len(ordered) < len(proposals):
        elig = [
            i for i in range(len(history), len(plan['events']))
            if not (done & (1 << i)) and (plan['execution'][i] & done) == plan['execution'][i]
        ]
        if not elig:
            raise ValueError('no permitted execution order')
        pick = min(elig, key=lambda i: plan['events'][i]['id'])
        ordered.append(plan['events'][pick]['id'])
        done |= (1 << pick)
    return ordered


def _blocking_clause_from_witness(history, proposals, base_plan, witness):
    """Build TA1-verified necessary blocking clause C(I, e) over incomparable proposal pairs."""
    if not isinstance(witness, dict) or 'ideal_mask' not in witness or 'failed_idx' not in witness:
        return None
    i_mask = witness['ideal_mask']
    e_idx = witness['failed_idx']
    j_mask = i_mask | (1 << e_idx)
    h_len = len(history)
    events = base_plan['events']
    base_exec = base_plan['execution']

    def incomp_prop_edge(u, v):
        if u < h_len or v < h_len or u == v:
            return False
        if (base_exec[v] & (1 << u)) or (base_exec[u] & (1 << v)):
            return False
        return True

    clause = []
    # Direct edges from outside J into J, plus from e into I when e is a proposal
    for u in range(h_len, len(events)):
        for v in range(h_len, len(events)):
            if not incomp_prop_edge(u, v):
                continue
            outside_into_j = (not (j_mask & (1 << u))) and bool(j_mask & (1 << v))
            e_into_i = (u == e_idx) and bool(i_mask & (1 << v))
            if outside_into_j or e_into_i:
                edge = (events[u]['id'], events[v]['id'])
                if edge not in clause:
                    clause.append(edge)
    return sorted(clause)


def cegar_plan_guarded(q, allow_smt=True, prefix_checkpoints=None):
    """Witness-guided minimum-edge planner with TA1 conservative UNKNOWN boundary."""
    checks = 0

    def detect_checked(edges):
        nonlocal checks
        checks += 1
        sub_q = dict(initial=q['initial'], history=q['history'], proposals=q['proposals'], edges=edges)
        res = summary_detect(sub_q, allow_smt=allow_smt, prefix_checkpoints=prefix_checkpoints)
        if res['status'] in {'UNKNOWN', 'UNKNOWN_GUARD', 'BUDGET_EXCEEDED'}:
            return ('INDETERMINATE', res)
        return ('OK', res)

    base_edges = list(q.get('edges', fixed_past_edges(q['history'], q['proposals'])))
    tag, base_res = detect_checked(base_edges)
    if tag == 'INDETERMINATE':
        return dict(status='UNKNOWN', min_edges=None, extra_edges=[], certificate=None,
                    detector_calls=checks, interrupted_decision=base_res)
    if base_res['status'] == 'SAFE':
        return dict(status='PLANNED', base_label='SAFE', min_edges=0, extra_edges=[],
                    state=base_res['state'], detector_calls=checks, certificate=None)
    if base_res['status'] != 'CONFLICT':
        return dict(status='REJECTED', base_label=base_res['status'], min_edges=None, extra_edges=[],
                    detector_calls=checks, certificate=dict(kind='invalid_base', detail=base_res.get('witness')))

    proposals = q['proposals']
    if len(proposals) <= 1:
        return dict(status='UNRESOLVED', base_label='CONFLICT', min_edges=None, extra_edges=[],
                    detector_calls=checks, certificate=dict(kind='single_proposal_conflict'))

    base_plan = build_poset(q['history'], proposals, base_edges)
    clauses = []
    c0 = _blocking_clause_from_witness(q['history'], proposals, base_plan, base_res.get('witness'))
    if c0 is not None:
        if not c0:
            return dict(status='UNRESOLVED', base_label='CONFLICT', min_edges=None, extra_edges=[],
                        detector_calls=checks, certificate=dict(kind='empty_blocking_clause', witness=base_res.get('witness')))
        clauses.append(c0)

    def disjoint_lb(cur_edges_set):
        unhit = [c for c in clauses if not any(e in cur_edges_set for e in c)]
        # Greedy disjoint packing lower bound
        used = set()
        lb = 0
        for c in sorted(unhit, key=len):
            if not any(e in used for e in c):
                lb += 1
                used.update(c)
        return lb, unhit

    h_len = len(q['history'])
    all_cand = []
    for i in range(len(proposals)):
        for j in range(len(proposals)):
            if i == j:
                continue
            ui, vj = h_len + i, h_len + j
            if not (base_plan['execution'][vj] & (1 << ui)) and not (base_plan['execution'][ui] & (1 << vj)):
                all_cand.append((proposals[i]['id'], proposals[j]['id']))
    all_cand.sort()

    seen_closures = {}

    def eval_edge_set(extra_tuple):
        try:
            pl = build_poset(q['history'], proposals, base_edges + [list(e) for e in extra_tuple])
        except Rejected:
            return ('CYCLIC', None)
        sig = tuple(pl['execution'])
        if sig in seen_closures:
            return seen_closures[sig]
        t, r = detect_checked(base_edges + [list(e) for e in extra_tuple])
        if t == 'INDETERMINATE':
            return ('INDETERMINATE', r)
        if r['status'] == 'CONFLICT':
            cl = _blocking_clause_from_witness(q['history'], proposals, base_plan, r.get('witness'))
            if cl is not None and cl not in clauses:
                clauses.append(cl)
        seen_closures[sig] = (r['status'], r)
        return seen_closures[sig]

    max_depth = len(all_cand)
    for target_d in range(1, max_depth + 1):
        found_sol = None
        aborted_unknown = None

        def dfs(chosen_set, chosen_list):
            nonlocal found_sol, aborted_unknown
            if aborted_unknown is not None or found_sol is not None:
                return
            if any(len(c) == 0 for c in clauses):
                return
            lb, unhit = disjoint_lb(chosen_set)
            if len(chosen_list) + lb > target_d:
                return
            if len(chosen_list) == target_d:
                if unhit:
                    return
                st, res = eval_edge_set(tuple(chosen_list))
                if st == 'INDETERMINATE':
                    aborted_unknown = res
                elif st == 'SAFE':
                    found_sol = ([[a, b] for a, b in chosen_list], res['state'])
                return

            branch_pool = min(unhit, key=len) if unhit else [e for e in all_cand if e not in chosen_set and (not chosen_list or e > chosen_list[-1])]
            for edge in branch_pool:
                if edge in chosen_set:
                    continue
                if not unhit and chosen_list and edge < chosen_list[-1]:
                    continue
                # Quick cycle filter
                try:
                    build_poset(q['history'], proposals, base_edges + [list(x) for x in chosen_list] + [list(edge)])
                except Rejected:
                    continue
                dfs(chosen_set | {edge}, chosen_list + [edge])
                if aborted_unknown is not None or found_sol is not None:
                    return

        dfs(set(), [])
        if aborted_unknown is not None:
            return dict(status='UNKNOWN', min_edges=None, extra_edges=[], certificate=None,
                        detector_calls=checks, interrupted_decision=aborted_unknown)
        if found_sol is not None:
            extra_e, final_st = found_sol
            return dict(status='PLANNED', base_label='CONFLICT', min_edges=len(extra_e),
                        extra_edges=extra_e, state=final_st, detector_calls=checks, certificate=None)
        if any(len(c) == 0 for c in clauses):
            return dict(status='UNRESOLVED', base_label='CONFLICT', min_edges=None, extra_edges=[],
                        detector_calls=checks, certificate=dict(kind='empty_blocking_clause'))

    return dict(status='UNRESOLVED', base_label='CONFLICT', min_edges=None, extra_edges=[],
                detector_calls=checks, certificate=dict(kind='search_exhausted_no_safe_extension'))
