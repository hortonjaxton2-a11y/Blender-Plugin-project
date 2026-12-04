"""Witness-guided ideal-blocking minimum-edge planner (cegar_plan) and unbounded staged baseline for ME1."""
from copy import deepcopy
from fractions import Fraction
from itertools import combinations, permutations
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'experiments/necessity-baseline-v1') not in sys.path:
    sys.path.insert(0, str(ROOT / 'experiments/necessity-baseline-v1'))
from nb_rules import necessary_orders, project

from me_summary import (
    build_plan_unbounded, exact_summary, norm_expr, expr_deps, hc, z3, _z3_rat
)


def _closure_with_extra(base_exec, extra_idx_pairs):
    n = len(base_exec)
    masks = list(base_exec)
    for a, b in extra_idx_pairs:
        if a == b:
            return None
        masks[b] |= (1 << a)
    for k in range(n):
        bit = 1 << k
        mk = masks[k]
        for i in range(n):
            if masks[i] & bit:
                masks[i] |= mk
    for i in range(n):
        if masks[i] & (1 << i):
            return None
    return tuple(masks)


def final_contradiction_unbounded(q, plan):
    events = plan['events']
    by_target = {}
    for i, event in enumerate(events):
        for target, patch in event['writes'].items():
            for field, value in patch.items():
                removed = any(
                    (plan['causal'][j] & (1 << i)) and (
                        field in later['writes'].get(target, {}) or
                        (field == 'x' and later['writes'].get(target, {}).get('expr') is not None)
                    )
                    for j, later in enumerate(events)
                )
                if not removed:
                    by_target.setdefault(target, []).append(dict(
                        owner=event['id'],
                        field=field,
                        value=norm_expr(value) if field == 'expr' else Fraction(value),
                        ordinary=(field == 'x' and 'expr' not in patch),
                    ))
    for target, rows in sorted(by_target.items()):
        defs = [r for r in rows if r['field'] == 'expr']
        for a, b in combinations(defs, 2):
            if a['value'] != b['value']:
                return dict(kind='final_definition_contradiction', target=target, effects=[a, b])
        forced_free = any(r['value'] is None for r in defs)
        never_bound = q['initial'][target]['expr'] is None and all(e['writes'].get(target, {}).get('expr') is None for e in events)
        hard = [r for r in rows if r['field'] == 'x' and (not r['ordinary'] or forced_free or never_bound)]
        for a, b in combinations(hard, 2):
            if a['value'] != b['value']:
                return dict(kind='final_value_contradiction', target=target, effects=[a, b])
    return None


def forced_definition_cycle_unbounded(q, plan):
    events = plan['events']
    definitions = {}
    written = set()
    for i, event in enumerate(events):
        for target, patch in event['writes'].items():
            if 'expr' not in patch:
                continue
            written.add(target)
            if not any((plan['causal'][j] & (1 << i)) and 'expr' in later['writes'].get(target, {})
                       for j, later in enumerate(events)):
                definitions.setdefault(target, []).append(norm_expr(patch['expr']))
    fixed = {}
    for target, row in q['initial'].items():
        if target not in written:
            fixed[target] = norm_expr(row['expr'])
        elif target in definitions and all(d == definitions[target][0] for d in definitions[target]):
            fixed[target] = definitions[target][0]
    visited = set()
    stack = []

    def visit(target):
        if target in stack:
            return stack[stack.index(target):] + [target]
        if target in visited or target not in fixed:
            return None
        stack.append(target)
        for src in sorted(expr_deps(fixed[target])):
            found = visit(src)
            if found:
                return found
        stack.pop()
        visited.add(target)
        return None

    for target in sorted(fixed):
        cyc = visit(target)
        if cyc:
            return dict(kind='forced_definition_cycle', cycle=cyc)
    return None


def static_obligations_unbounded(q, plan):
    """Extract O1-O4 static UNRESOLVED certificates and O1 necessary precedence pairs for arbitrary k."""
    fc = final_contradiction_unbounded(q, plan)
    if fc:
        return fc, []
    cyc = forced_definition_cycle_unbounded(q, plan)
    if cyc:
        return cyc, []

    events = plan['events']
    idx_of = {e['id']: i for i, e in enumerate(events)}
    h_size = plan['history_size']

    o1_raw = necessary_orders(*project(q))
    req_pairs = []
    for r in o1_raw:
        bi, ai = idx_of[r['before']], idx_of[r['after']]
        # Proposal cannot be scheduled before committed history unless already in base execution (impossible)
        if bi >= h_size and ai < h_size and not (plan['execution'][ai] & (1 << bi)):
            return dict(kind='history_blocks_necessary_order', requirement=r), []
        req_pairs.append((bi, ai, r['fact']))

    rel_req = _closure_with_extra(plan['execution'], [(bi, ai) for bi, ai, _ in req_pairs])
    if rel_req is None:
        return dict(kind='initial_support_order_cycle', count=len(req_pairs)), []

    # Check if any history -> proposal requirement (bi < h_size <= ai) is unreachable via proposal-only edges
    for bi, ai, fact in req_pairs:
        if not (plan['execution'][ai] & (1 << bi)):
            if bi < h_size and ai >= h_size:
                # Needs some proposal z >= h_size with bi <_{base} z and z != ai (and not ai <_{req} z)
                bridges = [z for z in range(h_size, len(events)) if z != ai and (plan['execution'][z] & (1 << bi)) and not (rel_req[z] & (1 << ai))]
                if not bridges:
                    return dict(kind='unreachable_history_prerequisite', before=events[bi]['id'], after=events[ai]['id'], target=fact), []

    # O2 + O3 + O4
    initial_free, actions = project(q)
    initial_set = set(initial_free)
    added_free = {f for a in actions for f in a['add']}
    n = len(events)
    down_req = [rel_req[i] | (1 << i) for i in range(n)]
    up_req = [0] * n
    for i in range(n):
        for j in range(n):
            if down_req[j] & (1 << i):
                up_req[i] |= (1 << j)

    settled_init = hc.kernel.evaluate(q['initial'], {}, hc.kernel.new_work())
    obj_keys = sorted(settled_init)

    for target in obj_keys:
        if target not in initial_set or target in added_free:
            continue
        touched = [(i, e, e['writes'][target]) for i, e in enumerate(events) if target in e['writes']]
        raw = [(i, e, Fraction(p['x'])) for i, e, p in touched if set(p) == {'x'}]
        binders = [(i, e, norm_expr(p['expr'])) for i, e, p in touched if set(p) == {'expr'} and p['expr'] is not None]
        if not raw:
            continue
        frontier = [(i, e, v) for i, e, v in raw if not any((plan['causal'][j] & (1 << i)) for j, _, _ in raw)]
        f_vals = sorted({v for _, _, v in frontier})
        if len(f_vals) > 1:
            return dict(kind='free_frontier_values_disagree', target=target,
                        frontier=[e['id'] for _, e, _ in frontier], values=f_vals), []

        # O4: transition entry exclusion over all minimal candidate first binders
        if len(f_vals) == 1 and binders:
            v_star = f_vals[0]
            min_binders = [
                (bi, b, eb) for bi, b, eb in binders
                if not any(oi != bi and (rel_req[bi] & (1 << oi)) for oi, _, _ in binders)
            ]
            if min_binders:
                all_excluded = True
                for bi, b, eb in min_binders:
                    live = [i for i, _, _ in frontier if not (plan['causal'][bi] & (1 << i))]
                    if not live:
                        all_excluded = False
                        break
                    # When bi is the FIRST binder on `target`, all raw writes precede bi (by O1), and no other binder precedes bi
                    low_b = (down_req[bi] & ~(1 << bi))
                    for ri, _, _ in raw:
                        low_b |= down_req[ri]
                    other_b_up = 0
                    for oi, _, _ in binders:
                        if oi != bi:
                            other_b_up |= up_req[oi]
                    high_b = ((1 << n) - 1) & ~up_req[bi] & ~other_b_up
                    if (low_b & ~high_b) != 0:
                        # bi cannot actually execute before all other binders
                        continue
                    if not _can_binder_hit_value(settled_init, events, rel_req, down_req, bi, eb, v_star, low_b, high_b):
                        continue
                    all_excluded = False
                    break
                if all_excluded:
                    return dict(kind='transition_entry_exclusion', target=target,
                                min_binders=[b['id'] for _, b, _ in min_binders]), []

    return None, req_pairs


def _can_binder_hit_value(settled_init, events, rel_req, down_req, bi, eb, v_star, low_i, high_i):
    """1-state order-ideal feasibility check: can S(I | {bi})[target].x == v_star for some ideal I in [low_i, high_i]?"""
    n = len(events)
    high_after = high_i | (1 << bi)
    obj_keys = sorted(settled_init)
    s = z3.Solver()
    s.set(timeout=5000, random_seed=0)
    in_i = {}
    for idx in range(n):
        if low_i & (1 << idx):
            in_i[idx] = z3.BoolVal(True)
        elif not (high_i & (1 << idx)):
            in_i[idx] = z3.BoolVal(False)
        else:
            in_i[idx] = z3.Bool(f'o4i_{idx}')
    for idx in range(n):
        if (high_i & ~low_i) & (1 << idx):
            for d in range(n):
                if d != idx and (rel_req[idx] & (1 << d)):
                    s.add(z3.Implies(in_i[idx], in_i[d]))

    def in_after(idx):
        return z3.BoolVal(True) if idx == bi else in_i[idx]

    xv = {k: z3.Real(f'o4x_{ki}') for ki, k in enumerate(obj_keys)}

    def eval_ex(ex):
        if ex['kind'] == 'affine':
            return _z3_rat(ex['bias']) + z3.Sum([_z3_rat(w) * xv[src] for src, w in ex['terms']])
        return z3.If(xv[ex['control']] < _z3_rat(ex['threshold']), xv[ex['low']], xv[ex['high']])

    target_name = next(k for k in events[bi]['writes'] if events[bi]['writes'][k].get('expr') is not None)
    for k in obj_keys:
        if k == target_name:
            s.add(xv[k] == eval_ex(eb))
            continue
        ws = [(i, norm_expr(events[i]['writes'][k]['expr'])) for i in range(n)
              if (high_after & (1 << i)) and k in events[i]['writes'] and 'expr' in events[i]['writes'][k]]
        wxs = [(i, Fraction(events[i]['writes'][k]['x'])) for i in range(n)
               if (high_after & (1 << i)) and k in events[i]['writes'] and 'x' in events[i]['writes'][k]]

        def free_choices():
            opts = []
            no_wx = z3.And([z3.Not(in_after(i)) for i, _ in wxs]) if wxs else z3.BoolVal(True)
            opts.append((no_wx, _z3_rat(settled_init[k]['x'])))
            # Over-approximate incomparable distinct free writes permissively (any maximal in I can win) so UNSAT is 100% sound!
            for i, cv in wxs:
                later = [in_after(j) for j, _ in wxs if j != i and (down_req[j] & (1 << i))]
                opts.append((z3.And(in_after(i), z3.Not(z3.Or(later)) if later else z3.BoolVal(True)), _z3_rat(cv)))
            return z3.Or([z3.And(cond, xv[k] == val) for cond, val in opts])

        init_e = norm_expr(settled_init[k]['expr'])
        e_opts = []
        no_w = z3.And([z3.Not(in_after(i)) for i, _ in ws]) if ws else z3.BoolVal(True)
        e_opts.append(z3.And(no_w, free_choices() if init_e is None else (xv[k] == eval_ex(init_e))))
        for i, ez in ws:
            later = [in_after(j) for j, _ in ws if j != i and (down_req[j] & (1 << i))]
            cond = z3.And(in_after(i), z3.Not(z3.Or(later)) if later else z3.BoolVal(True))
            e_opts.append(z3.And(cond, free_choices() if ez is None else (xv[k] == eval_ex(ez))))
        s.add(z3.Or(e_opts))

    s.add(xv[target_name] == _z3_rat(v_star))
    return s.check() != z3.unsat


def cegar_plan(q, capture=False):
    """Conflict-guided ideal-blocking minimum-edge planner (Theorem 3) for arbitrary k and p."""
    counts = dict(checks=0, equivalent_hits=0, clauses_learned=0, branches_explored=0, lb_prunes=0)
    memo = {}
    attempts = []

    def eval_extra(extra_pairs, rel=None, stage='cegar'):
        if rel is not None and rel in memo:
            counts['equivalent_hits'] += 1
            return memo[rel]
        extra_ids = [[events[a]['id'], events[b]['id']] for a, b in extra_pairs]
        res = exact_summary(dict(q, edges=list(q.get('edges', ())) + extra_ids))
        counts['checks'] += 1
        if rel is not None:
            memo[rel] = res
        if capture:
            attempts.append(dict(extra_edges=extra_ids, stage=stage, status=res['status']))
        return res

    base = exact_summary(q)
    counts['checks'] += 1
    if capture:
        attempts.append(dict(extra_edges=[], stage='base', status=base['status']))

    def finish(status, extra_pairs=None, decision=None, certificate=None):
        extra_ids = [[plan['events'][a]['id'], plan['events'][b]['id']] for a, b in (extra_pairs or [])] if extra_pairs else []
        out = dict(
            status=status,
            base_label=base['status'],
            extra_edges=extra_ids,
            min_edges=len(extra_ids) if status == 'PLANNED' else None,
            counts=counts,
            certificate=certificate,
        )
        if status == 'PLANNED':
            out['state'] = (decision or base)['state']
        if capture:
            out['attempts'] = attempts
        return out

    if base['status'] == 'SAFE':
        return finish('PLANNED', [], base)
    if base['status'] != 'CONFLICT':
        return finish('REJECTED')

    plan = build_plan_unbounded(q['history'], q['proposals'], q.get('edges', ()))
    events = plan['events']
    n = len(events)
    h = plan['history_size']
    base_rel = tuple(plan['execution'])
    memo[base_rel] = base

    cert, req_pairs = static_obligations_unbounded(q, plan)
    if cert:
        return finish('UNRESOLVED', certificate=cert)

    p_indices = list(range(h, n))
    options = [
        (a, b) for a in p_indices for b in p_indices
        if a != b and not (base_rel[b] & (1 << a)) and not (base_rel[a] & (1 << b))
    ]
    options_set = set(options)

    clauses = []

    def add_global_clause(c_set):
        c = frozenset(c_set & options_set)
        if not c:
            return False
        for existing in clauses:
            if existing <= c:
                return True
        clauses[:] = [ex for ex in clauses if not (c < ex)]
        clauses.append(c)
        counts['clauses_learned'] += 1
        return True

    def witness_to_clause(wit):
        k1 = wit['ideal_mask']
        e_star = wit['next_idx']
        k2 = k1 | (1 << e_star)
        return {
            (a, b) for (a, b) in options
            if ((not (k2 & (1 << a))) and (k2 & (1 << b)))
            or (a == e_star and (k1 & (1 << b)))
        }

    # Seed global clauses from base witness and O1 cut obligations
    if not add_global_clause(witness_to_clause(base['witness'])):
        return finish('UNRESOLVED', certificate=dict(kind='unblockable_base_ideal'))

    down_base = [base_rel[i] | (1 << i) for i in range(n)]
    up_base = [0] * n
    for i in range(n):
        for j in range(n):
            if down_base[j] & (1 << i):
                up_base[i] |= (1 << j)

    unsat_o1 = [(bi, ai) for bi, ai, _ in req_pairs if not (base_rel[ai] & (1 << bi))]
    for bi, ai in unsat_o1:
        ky = down_base[ai]
        ux = up_base[bi]
        c_in = {(a, b) for (a, b) in options if not (ky & (1 << a)) and (ky & (1 << b))}
        c_out = {(a, b) for (a, b) in options if (ux & (1 << a)) and not (ux & (1 << b))}
        if not add_global_clause(c_in) or not add_global_clause(c_out):
            return finish('UNRESOLVED', certificate=dict(kind='unblockable_o1_cut'))

    def disjoint_lb(unsat_list):
        if not unsat_list:
            return 0
        ordered = sorted(unsat_list, key=len)
        used = set()
        lb = 0
        for c in ordered:
            if not (c & used):
                lb += 1
                used |= c
        return lb

    def first_unsat_o1_local_clause(rel):
        for bi, ai in unsat_o1:
            if not (rel[ai] & (1 << bi)):
                ky = rel[ai] | (1 << ai)
                return [
                    (a, b) for (a, b) in options
                    if not (ky & (1 << a)) and (ky & (1 << b)) and not (rel[a] & (1 << b)) and not (rel[b] & (1 << a))
                ]
        return None

    # Stage 1: Exact d = 1 check over intersection of all initial global clauses
    d1_candidates = set(options)
    for c in clauses:
        d1_candidates &= c
    for e_pair in sorted(d1_candidates):
        rel1 = _closure_with_extra(base_rel, [e_pair])
        if rel1 is None:
            continue
        if any(not (rel1[ai] & (1 << bi)) for bi, ai in unsat_o1):
            continue
        r1 = eval_extra([e_pair], rel1, 'd1')
        if r1['status'] == 'SAFE':
            return finish('PLANNED', [e_pair], r1)
        if r1['status'] != 'CONFLICT':
            return finish('UNKNOWN')
        if not add_global_clause(witness_to_clause(r1['witness'])):
            return finish('UNRESOLVED', certificate=dict(kind='unblockable_learned_ideal'))

    # Stage 2: Unbounded clause-driven feasibility search (learns global clauses; proves UNRESOLVED or yields upper bound UB)
    infeasible_flag = [False]

    def dfs_feasible(chosen, chosen_set, rel):
        while True:
            unsat = [c for c in clauses if not (c & chosen_set)]
            if not unsat:
                loc = first_unsat_o1_local_clause(rel)
                if loc is None:
                    res = eval_extra(chosen, rel, 'feasible_probe')
                    if res['status'] == 'SAFE':
                        return chosen, res
                    if res['status'] != 'CONFLICT':
                        return 'ABORT_UNKNOWN', res
                    if not add_global_clause(witness_to_clause(res['witness'])):
                        infeasible_flag[0] = True
                        return None
                    # Loop again: newly learned global clause MUST be unsatisfied by chosen_set!
                    continue
                branch_edges = loc
            else:
                target_c = min(unsat, key=len)
                branch_edges = [
                    (a, b) for (a, b) in sorted(target_c)
                    if not (rel[a] & (1 << b)) and not (rel[b] & (1 << a))
                ]
            if not branch_edges:
                return None
            for edge in branch_edges:
                counts['branches_explored'] += 1
                nxt_rel = _closure_with_extra(rel, [edge])
                if nxt_rel is None:
                    continue
                found = dfs_feasible(chosen + [edge], chosen_set | {edge}, nxt_rel)
                if infeasible_flag[0]:
                    return None
                if found is not None:
                    return found
                # Re-check if a newly learned global clause already invalidates our earlier choices? No, chosen_set simply hasn't hit it yet; next edge might!
            return None

    feas = dfs_feasible([], set(), base_rel)
    if feas is None or infeasible_flag[0]:
        return finish('UNRESOLVED', certificate=dict(kind='cegar_clauses_infeasible', clauses=len(clauses)))
    if feas[0] == 'ABORT_UNKNOWN':
        return finish('UNKNOWN')

    ub_edges, ub_res = feas
    # Greedy subset minimization on ub_edges to tighten upper bound UB immediately
    cur_edges = list(ub_edges)
    cur_res = ub_res
    changed = True
    while changed and len(cur_edges) > 2:
        changed = False
        for drop_i in range(len(cur_edges)):
            trial_e = cur_edges[:drop_i] + cur_edges[drop_i + 1:]
            t_rel = _closure_with_extra(base_rel, trial_e)
            if t_rel is None or any(not (t_rel[ai] & (1 << bi)) for bi, ai in unsat_o1):
                continue
            if any(not (c & set(trial_e)) for c in clauses):
                continue
            tr = eval_extra(trial_e, t_rel, 'ub_shrink')
            if tr['status'] == 'SAFE':
                cur_edges, cur_res = trial_e, tr
                changed = True
                break
            elif tr['status'] == 'CONFLICT':
                if not add_global_clause(witness_to_clause(tr['witness'])):
                    break

    # Check if d=1 became possible? Already exhaustively checked d=1! So if len(cur_edges) <= 2, it is guaranteed optimal!
    if len(cur_edges) <= 2:
        return finish('PLANNED', cur_edges, cur_res)

    # Stage 3: Bounded minimum-hitting-set IDDFS for d = 2 .. len(cur_edges) - 1
    def search_exact_d(depth_limit, chosen, chosen_set, rel):
        rem = depth_limit - len(chosen)
        unsat = [c for c in clauses if not (c & chosen_set)]
        lb = disjoint_lb(unsat)
        if lb > rem:
            counts['lb_prunes'] += 1
            return None
        if not unsat:
            loc = first_unsat_o1_local_clause(rel)
            if loc is not None:
                if rem == 0:
                    return None
                for edge in loc:
                    counts['branches_explored'] += 1
                    nxt_rel = _closure_with_extra(rel, [edge])
                    if nxt_rel is not None:
                        ans = search_exact_d(depth_limit, chosen + [edge], chosen_set | {edge}, nxt_rel)
                        if ans is not None or infeasible_flag[0]:
                            return ans
                return None
            # All global clauses and O1 satisfied with len(chosen) <= depth_limit!
            res = eval_extra(chosen, rel, f'iddfs_d{depth_limit}')
            if res['status'] == 'SAFE':
                return chosen, res
            if res['status'] != 'CONFLICT':
                return 'ABORT_UNKNOWN', res
            if not add_global_clause(witness_to_clause(res['witness'])):
                infeasible_flag[0] = True
                return None
            # Newly learned clause was missed by chosen_set; if rem > 0 we can still extend chosen!
            if rem == 0:
                return None
            return search_exact_d(depth_limit, chosen, chosen_set, rel)

        if rem == 0:
            return None
        target_c = min(unsat, key=len)
        candidates = [
            (a, b) for (a, b) in sorted(target_c)
            if (a, b) not in chosen_set and not (rel[a] & (1 << b)) and not (rel[b] & (1 << a))
        ]
        # Symmetry-free branching on target_c: if branch i (adding edge e_i) fails, subsequent branches may exclude e_i!
        excluded_here = set()
        for edge in candidates:
            counts['branches_explored'] += 1
            nxt_rel = _closure_with_extra(rel, [edge])
            if nxt_rel is not None:
                # Filter out branches that use an already-excluded edge? Keep simple & 100% complete first:
                ans = search_exact_d(depth_limit, chosen + [edge], chosen_set | {edge}, nxt_rel)
                if ans is not None or infeasible_flag[0]:
                    return ans
            excluded_here.add(edge)
        return None

    for d in range(2, len(cur_edges)):
        ans = search_exact_d(d, [], set(), base_rel)
        if ans is not None:
            if ans[0] == 'ABORT_UNKNOWN':
                return finish('UNKNOWN')
            return finish('PLANNED', ans[0], ans[1])

    return finish('PLANNED', cur_edges, cur_res)


def staged_enum_unbounded(q, max_checks=1500):
    """Unbounded generalization of OS4/CB1 staged search (O1-O4 + d=1 + total_gate + d>=2 combinations)."""
    counts = dict(checks=0, cycles_skipped=0, equivalent_hits=0, total_orders=0, candidate_sets=0, necessary_prunes=0)
    memo = {}

    def call(extra_pairs, rel=None):
        if rel is not None and rel in memo:
            counts['equivalent_hits'] += 1
            return memo[rel]
        if counts['checks'] >= max_checks:
            return dict(status='BUDGET_EXCEEDED')
        extra_ids = [[events[a]['id'], events[b]['id']] for a, b in extra_pairs]
        res = exact_summary(dict(q, edges=list(q.get('edges', ())) + extra_ids))
        counts['checks'] += 1
        if rel is not None:
            memo[rel] = res
        return res

    base = exact_summary(q)
    counts['checks'] += 1
    if base['status'] == 'SAFE':
        return dict(status='PLANNED', base_label='SAFE', extra_edges=[], min_edges=0, state=base['state'], counts=counts, certificate=None)
    if base['status'] != 'CONFLICT':
        return dict(status='REJECTED', base_label=base['status'], extra_edges=[], min_edges=None, counts=counts, certificate=None)

    plan = build_plan_unbounded(q['history'], q['proposals'], q.get('edges', ()))
    events = plan['events']
    n = len(events)
    h = plan['history_size']
    base_rel = tuple(plan['execution'])
    memo[base_rel] = base

    cert, req_pairs = static_obligations_unbounded(q, plan)
    if cert:
        return dict(status='UNRESOLVED', base_label='CONFLICT', extra_edges=[], min_edges=None, counts=counts, certificate=cert)

    p_indices = list(range(h, n))
    options = [(a, b) for a in p_indices for b in p_indices if a != b and not (base_rel[b] & (1 << a))]
    unsat_o1 = [(bi, ai) for bi, ai, _ in req_pairs if not (base_rel[ai] & (1 << bi))]

    def rel_for(extra_pairs):
        rel = _closure_with_extra(base_rel, extra_pairs)
        if rel is None:
            counts['cycles_skipped'] += 1
            return None
        if any(not (rel[ai] & (1 << bi)) for bi, ai in unsat_o1):
            counts['necessary_prunes'] += 1
            return None
        return rel

    # Stage d = 1
    for chosen in combinations(options, 1):
        extra = list(chosen)
        counts['candidate_sets'] += 1
        rel = rel_for(extra)
        if rel is None:
            continue
        r = call(extra, rel)
        if r['status'] == 'BUDGET_EXCEEDED':
            return dict(status='BUDGET_EXCEEDED', base_label='CONFLICT', extra_edges=[], min_edges=None, counts=counts)
        if r['status'] == 'SAFE':
            extra_ids = [[events[a]['id'], events[b]['id']] for a, b in extra]
            return dict(status='PLANNED', base_label='CONFLICT', extra_edges=extra_ids, min_edges=1, state=r['state'], counts=counts, certificate=None)

    # Total-order feasibility gate
    feasible = False
    for order in permutations(p_indices):
        chain = list(zip(order, order[1:]))
        rel = rel_for(chain)
        if rel is None:
            continue
        counts['total_orders'] += 1
        r = call(chain, rel)
        if r['status'] == 'BUDGET_EXCEEDED':
            return dict(status='BUDGET_EXCEEDED', base_label='CONFLICT', extra_edges=[], min_edges=None, counts=counts)
        if r['status'] == 'SAFE':
            feasible = True
            break
    if not feasible:
        return dict(status='UNRESOLVED', base_label='CONFLICT', extra_edges=[], min_edges=None, counts=counts,
                    certificate=dict(kind='all_total_orders_fail', orders=counts['total_orders']))

    for size in range(2, len(options) + 1):
        for chosen in combinations(options, size):
            extra = list(chosen)
            counts['candidate_sets'] += 1
            rel = rel_for(extra)
            if rel is None:
                continue
            r = call(extra, rel)
            if r['status'] == 'BUDGET_EXCEEDED':
                return dict(status='BUDGET_EXCEEDED', base_label='CONFLICT', extra_edges=[], min_edges=None, counts=counts)
            if r['status'] == 'SAFE':
                extra_ids = [[events[a]['id'], events[b]['id']] for a, b in extra]
                return dict(status='PLANNED', base_label='CONFLICT', extra_edges=extra_ids, min_edges=size, state=r['state'], counts=counts, certificate=None)
    return dict(status='UNRESOLVED', base_label='CONFLICT', extra_edges=[], min_edges=None, counts=counts, certificate=None)


def naive_component_split_plan(q):
    """Ablation: decompose scene objects into disconnected dependency components, plan each locally, union edges."""
    all_events = q['history'] + q['proposals']
    parent_adj = {k: set() for k in q['initial']}
    for k, row in q['initial'].items():
        for src in expr_deps(norm_expr(row['expr'])):
            parent_adj[k].add(src)
            parent_adj[src].add(k)
    for ev in all_events:
        keys = list(ev['writes'])
        for k1 in keys:
            for k2 in keys:
                if k1 != k2:
                    parent_adj[k1].add(k2)
                    parent_adj[k2].add(k1)
            if 'expr' in ev['writes'][k1]:
                for src in expr_deps(norm_expr(ev['writes'][k1]['expr'])):
                    parent_adj[k1].add(src)
                    parent_adj[src].add(k1)

    seen_objs = set()
    comps = []
    for k in sorted(q['initial']):
        if k in seen_objs:
            continue
        comp = set()
        todo = [k]
        while todo:
            cur = todo.pop()
            if cur in comp:
                continue
            comp.add(cur)
            todo.extend(parent_adj[cur] - comp)
        seen_objs |= comp
        comps.append(sorted(comp))

    unioned_edges = []
    for comp in comps:
        comp_set = set(comp)
        # Project initial, history, proposals to `comp` (re-indexing base and dropping cross-component parent links)
        sub_init = {k: deepcopy(q['initial'][k]) for k in comp}
        sub_hist = []
        hist_idx_map = {}  # old hist index -> new sub_hist len after it
        for old_i, hev in enumerate(q['history']):
            w_sub = {k: deepcopy(v) for k, v in hev['writes'].items() if k in comp_set}
            if w_sub:
                p_id = hev['parent'] if (hev['parent'] and any(x['id'] == hev['parent'] for x in sub_hist)) else None
                new_base = sum(1 for x_i in range(hev['base']) if x_i in hist_idx_map)
                sub_hist.append(dict(id=hev['id'], client=hev['client'], base=new_base, parent=p_id, writes=w_sub))
                hist_idx_map[old_i] = len(sub_hist)
        kept_ids = {x['id'] for x in sub_hist}
        sub_props = []
        for pev in q['proposals']:
            w_sub = {k: deepcopy(v) for k, v in pev['writes'].items() if k in comp_set}
            if w_sub:
                # Reconnect parent to nearest ancestor inside this component if any
                p_cur = pev['parent']
                by_id = {x['id']: x for x in all_events}
                while p_cur is not None and p_cur not in kept_ids:
                    p_cur = by_id[p_cur]['parent']
                new_base = sum(1 for x_i in range(pev['base']) if x_i in hist_idx_map)
                sub_props.append(dict(id=pev['id'], client=pev['client'], base=new_base, parent=p_cur, writes=w_sub))
                kept_ids.add(pev['id'])
        if len(sub_props) <= 1:
            continue
        sub_edges = [e for e in q.get('edges', ()) if e[0] in kept_ids and e[1] in kept_ids]
        sub_res = cegar_plan(dict(initial=sub_init, history=sub_hist, proposals=sub_props, edges=sub_edges))
        if sub_res['status'] != 'PLANNED':
            return dict(status=sub_res['status'], extra_edges=[], min_edges=None)
        for e in sub_res['extra_edges']:
            if e not in unioned_edges:
                unioned_edges.append(e)

    chk = exact_summary(dict(q, edges=list(q.get('edges', ())) + unioned_edges))
    if chk['status'] == 'SAFE':
        return dict(status='PLANNED', extra_edges=unioned_edges, min_edges=len(unioned_edges), state=chk['state'])
    return dict(status='UNRESOLVED', extra_edges=[], min_edges=None)
