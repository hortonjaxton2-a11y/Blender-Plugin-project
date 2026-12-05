"""Independent ground-truth semantic + numerical oracle & counterfactual undo oracle for AB1.

Does NOT call Room._run_hc2_v02_policy, summary_detect, or cegar_plan_guarded.
Enumerates all execution-compatible schedules / order ideals directly from definitions.
"""
import copy
from fractions import Fraction as F
import itertools
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'plugin-v0.2/co_design_v2'))

import core
import guard
import hc2_engine


def _collect_refs(op):
    refs = set()
    for c_obj in op.get('creates', {}).values():
        refs |= hc2_engine.expr_deps(c_obj.get('expr'))
    for c_patch in op.get('changes', {}).values():
        if 'expr' in c_patch and c_patch['expr'] is not None:
            refs |= hc2_engine.expr_deps(c_patch['expr'])
    return refs


def _independent_poset_all_linearizations_safe(initial_x, history_x, proposals_x, edges):
    """Independent BFS over ALL execution order ideals (no poly_summary / no Z3 / no summary_detect)."""
    plan = hc2_engine.build_poset(history_x, proposals_x, edges)
    settled = hc2_engine.settle_x(initial_x)
    events = plan['events']
    effects = hc2_engine.prepare_effects(settled, events, plan['sequences'], plan['causal'], plan['history_size'])
    n = len(events)
    exec_masks = plan['execution']
    full_mask = (1 << n) - 1

    # BFS over order ideals from 0 to full_mask; by prefix state uniqueness, successful ideals have unique x-state!
    states_by_mask = {0: settled}
    queue = [0]
    while queue:
        mask = queue.pop(0)
        cur_state = states_by_mask[mask]
        for idx in range(n):
            bit = 1 << idx
            if (mask & bit) or ((exec_masks[idx] & mask) != exec_masks[idx]):
                continue
            try:
                nxt_state = hc2_engine.step_x(cur_state, events[idx])
            except ValueError:
                return False, None
            issue = hc2_engine._check_effect_step(cur_state, nxt_state, mask, idx, events, effects)
            if issue is not None:
                return False, None
            nxt_mask = mask | bit
            if nxt_mask not in states_by_mask:
                states_by_mask[nxt_mask] = nxt_state
                queue.append(nxt_mask)
            else:
                if states_by_mask[nxt_mask] != nxt_state:
                    return False, None
    if full_mask not in states_by_mask:
        return False, None
    return True, states_by_mask[full_mask]


def classify_batch_ground_truth(committed_states, committed_events, head_rev, batch_items):
    """Independently classify a batch of proposals at head_rev into:
    - GT_UNSUPPORTED_FCURVE
    - GT_SAFE_0EDGE
    - GT_COORDINABLE_KEDGE (with exact min_edges >= 1)
    - GT_NUMERIC_HAZARD (semantically SAFE/PLANNED over Q, but fails step-by-step FP1/FP2 guard)
    - GT_TRUE_CONFLICT
    """
    normalized = []
    for item in batch_items:
        try:
            op = core._normalize_op_envelope(item['op'])
        except ValueError:
            return dict(label='GT_TRUE_CONFLICT', min_edges=None)
        meta = item.get('sidecar') or {}
        insp = item.get('inspection')
        if meta.get('driver_mapping', 'identity') != 'identity' or (insp is not None and not insp.get('mapping_supported', True)):
            return dict(label='GT_UNSUPPORTED_FCURVE', min_edges=None)
        normalized.append(dict(op=op, client=item['client']))

    if any(r['op']['base'] > head_rev for r in normalized):
        return dict(label='GT_TRUE_CONFLICT', min_edges=None)
    min_base = min(r['op']['base'] for r in normalized)
    while True:
        older = [e['op']['base'] for e in committed_events if e['revision'] > min_base and e['op']['base'] < min_base]
        if not older:
            break
        min_base = min(older)
    if min_base not in committed_states:
        return dict(label='GT_TRUE_CONFLICT', min_edges=None)

    # Validate each proposal in its generating context
    by_id = {r['op']['id']: r for r in normalized}
    for row in normalized:
        op = row['op']
        st = copy.deepcopy(committed_states[op['base']])
        p_chain = []
        cur_p = op['parent']
        seen = {op['id']}
        try:
            while cur_p is not None:
                if cur_p in seen:
                    return dict(label='GT_TRUE_CONFLICT', min_edges=None)
                seen.add(cur_p)
                if cur_p in by_id:
                    prow = by_id[cur_p]
                    if prow['client'] != row['client'] or prow['op']['base'] > op['base']:
                        return dict(label='GT_TRUE_CONFLICT', min_edges=None)
                    p_chain.insert(0, prow['op'])
                    cur_p = prow['op']['parent']
                else:
                    hm = [e for e in committed_events if e['op']['id'] == cur_p]
                    if not hm or hm[0]['client'] != row['client']:
                        return dict(label='GT_TRUE_CONFLICT', min_edges=None)
                    if hm[0]['revision'] > op['base']:
                        p_chain.insert(0, hm[0]['op'])
                    break
            for pop in p_chain:
                st = core.apply_scene_op(st, pop)
            core.apply_scene_op(st, op)
        except ValueError:
            return dict(label='GT_TRUE_CONFLICT', min_edges=None)

    hist_slice = [e for e in committed_events if e['revision'] > min_base]

    # Check non-x orthogonality independently
    all_items = [
        dict(id=e['op']['id'], base=e['op']['base'], parent=e['op'].get('parent'), op=e['op'], rev=e['revision'])
        for e in hist_slice
    ] + [
        dict(id=r['op']['id'], base=r['op']['base'], parent=r['op'].get('parent'), op=r['op'], rev=None)
        for r in normalized
    ]
    idx_map = {x['id']: i for i, x in enumerate(all_items)}
    obs = [set() for _ in all_items]
    for i, it in enumerate(all_items):
        for j, er in enumerate(all_items):
            if er['rev'] is not None and er['rev'] <= it['base']:
                obs[i].add(j)
        cp = it['parent']
        while cp is not None and cp in idx_map:
            pj = idx_map[cp]
            obs[i].add(pj)
            obs[i].update(obs[pj])
            cp = all_items[pj]['parent']
    for i in range(len(all_items)):
        for j in range(i + 1, len(all_items)):
            if i in obs[j] or j in obs[i]:
                continue
            oi, oj = all_items[i]['op'], all_items[j]['op']
            di, dj = set(oi.get('deletes', [])), set(oj.get('deletes', []))
            ti = set(oi.get('creates', {})) | set(oi.get('changes', {})) | di
            tj = set(oj.get('creates', {})) | set(oj.get('changes', {})) | dj
            ri, rj = _collect_refs(oi), _collect_refs(oj)
            if (di & (tj | rj)) or (dj & (ti | ri)):
                if di != dj or (di & rj) or (dj & ri):
                    return dict(label='GT_TRUE_CONFLICT', min_edges=None)
            for oid in set(oi.get('changes', {})) & set(oj.get('changes', {})):
                pi, pj = oi['changes'][oid], oj['changes'][oid]
                for f in (set(pi) & set(pj)) - {'location.x', 'expr'}:
                    if pi[f] != pj[f]:
                        return dict(label='GT_TRUE_CONFLICT', min_edges=None)

    base_scene = copy.deepcopy(committed_states[min_base])
    for e in hist_slice:
        for oid, obj in e['op'].get('creates', {}).items():
            if oid not in base_scene:
                base_scene[oid] = core.normalize_object(dict(obj, expr=None), set(base_scene) | {oid})
    for r in normalized:
        for oid, obj in r['op'].get('creates', {}).items():
            if oid not in base_scene:
                base_scene[oid] = core.normalize_object(dict(obj, expr=None), set(base_scene) | {oid})

    initial_x = guard.extract_x_substate(base_scene)
    slice_ids = {e['op']['id'] for e in hist_slice} | {r['op']['id'] for r in normalized}
    history_x = []
    for e in hist_slice:
        ev_x = core._project_to_x_envelope(e['op'], e['client'])
        ev_x['base'] = e['op']['base'] - min_base
        if ev_x['parent'] is not None and ev_x['parent'] not in slice_ids:
            ev_x['parent'] = None
        for oid, obj in e['op'].get('creates', {}).items():
            ce = hc2_engine.norm_expr(obj.get('expr'), set(initial_x))
            if ce is not None:
                ev_x['writes'][oid] = dict(expr=ce)
        history_x.append(ev_x)

    proposals_x = []
    for r in normalized:
        ev_x = core._project_to_x_envelope(r['op'], r['client'])
        ev_x['base'] = r['op']['base'] - min_base
        if ev_x['parent'] is not None and ev_x['parent'] not in slice_ids:
            ev_x['parent'] = None
        for oid, obj in r['op'].get('creates', {}).items():
            ce = hc2_engine.norm_expr(obj.get('expr'), set(initial_x))
            if ce is not None:
                ev_x['writes'][oid] = dict(expr=ce)
        proposals_x.append(ev_x)

    def check_scene_guard_for_order(order_ids):
        cur = copy.deepcopy(committed_states[head_rev])
        steps = []
        for eid in order_ids:
            try:
                cur = core.apply_scene_op(cur, by_id[eid]['op'])
            except ValueError:
                return False, None
            steps.append(copy.deepcopy(cur))
        g = guard.evaluate_step_sequence_guard(committed_states[head_rev], steps, order_ids)
        return g['accepted'], cur

    has_x = any(ev['writes'] for ev in history_x + proposals_x)
    if not has_x:
        order = [r['op']['id'] for r in normalized]
        g_ok, final_s = check_scene_guard_for_order(order)
        if not g_ok:
            return dict(label='GT_NUMERIC_HAZARD', min_edges=0)
        return dict(label='GT_SAFE_0EDGE', min_edges=0, final_state=final_s)

    base_edges = hc2_engine.fixed_past_edges(history_x, proposals_x)
    base_plan = hc2_engine.build_poset(history_x, proposals_x, base_edges)
    h_len = len(history_x)
    cand_edges = []
    for i in range(len(proposals_x)):
        for j in range(len(proposals_x)):
            if i != j:
                ui, vj = h_len + i, h_len + j
                if not (base_plan['execution'][vj] & (1 << ui)) and not (base_plan['execution'][ui] & (1 << vj)):
                    cand_edges.append([proposals_x[i]['id'], proposals_x[j]['id']])

    # Exhaustive search by edge count d = 0, 1, ..., len(cand_edges)
    found_sem_min_d = None
    found_sem_order = None
    for d in range(len(cand_edges) + 1):
        for subset in itertools.combinations(cand_edges, d):
            all_edges = base_edges + list(subset)
            try:
                ok_sem, _ = _independent_poset_all_linearizations_safe(initial_x, history_x, proposals_x, all_edges)
            except hc2_engine.Rejected:
                continue
            if ok_sem:
                found_sem_min_d = d
                found_sem_order = hc2_engine.choose_canonical_order(history_x, proposals_x, all_edges)
                break
        if found_sem_min_d is not None:
            break

    if found_sem_min_d is None:
        return dict(label='GT_TRUE_CONFLICT', min_edges=None)

    g_ok, final_s = check_scene_guard_for_order(found_sem_order)
    if not g_ok:
        return dict(label='GT_NUMERIC_HAZARD', min_edges=found_sem_min_d)
    return dict(
        label=('GT_SAFE_0EDGE' if found_sem_min_d == 0 else 'GT_COORDINABLE_KEDGE'),
        min_edges=found_sem_min_d,
        final_state=final_s,
    )


def oracle_verify_undo(committed_states, committed_events, undone_revisions, target_revision, requester):
    """Independent brute-force counterfactual suffix-replay oracle for Restricted Collaborative Undo."""
    if type(target_revision) is not int or (target_revision - 1) not in committed_states:
        return dict(allowed=False, reason='outside_window')
    if target_revision in undone_revisions:
        return dict(allowed=False, reason='already_undone')
    matches = [e for e in committed_events if e['revision'] == target_revision]
    if not matches or matches[0]['client'] != requester:
        return dict(allowed=False, reason='ownership_or_missing')
    t_op = matches[0]['op']
    t_creates = set(t_op.get('creates', {}))
    t_deletes = set(t_op.get('deletes', []))
    t_changes = {oid: set(p.keys()) for oid, p in t_op.get('changes', {}).items()}
    suffix = [e for e in committed_events if e['revision'] > target_revision]

    for later in suffix:
        lop = later['op']
        for c_oid in t_creates:
            if c_oid in lop.get('changes', {}) or c_oid in lop.get('deletes', {}):
                return dict(allowed=False, reason='created_touched')
            if c_oid in _collect_refs(lop):
                return dict(allowed=False, reason='created_referenced')
        for d_oid in t_deletes:
            if d_oid in lop.get('creates', {}):
                return dict(allowed=False, reason='deleted_recreated')
        for oid, fset in t_changes.items():
            if oid in lop.get('deletes', []):
                return dict(allowed=False, reason='target_deleted')
            if oid in lop.get('changes', {}):
                lf = set(lop['changes'][oid].keys())
                if (fset & lf) or ('location.x' in fset and lop['changes'][oid].get('expr') is not None) or ('expr' in fset and 'location.x' in lf):
                    return dict(allowed=False, reason='field_superseded')

    cf = copy.deepcopy(committed_states[target_revision - 1])
    cf_steps, cf_ids = [], []
    for later in suffix:
        lrev = later['revision']
        lop = later['op']
        real_before = committed_states[lrev - 1]
        for oid, lpatch in lop.get('changes', {}).items():
            if lpatch.get('expr', False) is None and real_before[oid]['expr'] is not None:
                if oid not in cf or cf[oid]['location.x'] != lpatch['location.x']:
                    return dict(allowed=False, reason='freeze_premise_broken')
        try:
            nxt = core.apply_scene_op(cf, lop)
        except ValueError:
            return dict(allowed=False, reason='step_invalid')
        for oid, lpatch in lop.get('changes', {}).items():
            if lpatch.get('expr') is not None and real_before[oid]['expr'] is None:
                if real_before[oid]['location.x'] == committed_states[lrev][oid]['location.x']:
                    if cf[oid]['location.x'] != nxt[oid]['location.x']:
                        return dict(allowed=False, reason='takeover_premise_broken')
        cf = nxt
        cf_steps.append(copy.deepcopy(cf))
        cf_ids.append(lop['id'])

    if cf_steps:
        if not guard.evaluate_step_sequence_guard(committed_states[target_revision - 1], cf_steps, cf_ids)['accepted']:
            return dict(allowed=False, reason='cf_guard_failed')
    if not guard.evaluate_x_guard(guard.extract_x_substate(cf))['accepted']:
        return dict(allowed=False, reason='final_guard_failed')
    return dict(allowed=True, counterfactual_state=cf)
