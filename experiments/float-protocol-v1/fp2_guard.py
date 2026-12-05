"""Step-by-step FP1 numerical/mapping guard and clean-room independent reference verifier for FP2."""
from copy import deepcopy
from fractions import Fraction as F
import importlib.util
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[2]

_fp1_spec = importlib.util.spec_from_file_location('fp2_ext_fp1_model', ROOT / 'experiments/float-boundary-v1/model.py')
fp1_model = importlib.util.module_from_spec(_fp1_spec)
_fp1_spec.loader.exec_module(fp1_model)

EPS = fp1_model.EPS
U32 = fp1_model.U32
U64 = fp1_model.U64
TINY = fp1_model.TINY
f32 = fp1_model.f32


def evaluate_state_guard(state, protected_outputs=None):
    """Evaluate exact rational values, FP1 error bounds, and select branch stability on a single state."""
    keys = sorted(state.keys())
    assert keys, 'empty state'
    protected = sorted(protected_outputs) if protected_outputs is not None else keys
    assert set(protected) <= set(keys)
    raw = fp1_model.predictions(dict(initial=state, output=protected[0]))
    unstable_selects = sorted(k for k, g in raw['guards'].items() if not g['stable'])
    exceeded_outputs = sorted(k for k in protected if raw['bounds'][k] > EPS)
    accepted = (not unstable_selects) and (not exceeded_outputs)
    if accepted:
        subreason = 'ok'
    elif unstable_selects and exceeded_outputs:
        subreason = 'select_guard_band_and_error_bound'
    elif unstable_selects:
        subreason = 'select_guard_band'
    else:
        subreason = 'error_bound_exceeds_eps'
    return dict(
        accepted=accepted,
        subreason=subreason,
        values=raw['values'],
        bounds=raw['bounds'],
        guards=raw['guards'],
        unstable_selects=unstable_selects,
        exceeded_outputs=exceeded_outputs,
        protected_outputs=protected,
        eps=EPS,
    )


def evaluate_sequence_guard(base_state, step_states, order, protected_outputs=None):
    """Check base state S_0 and EVERY intermediate/final committed step S_1..S_m."""
    assert len(step_states) == len(order)
    step_checks = []
    base_eval = evaluate_state_guard(base_state, protected_outputs)
    step_checks.append(dict(step_index=0, event_id=None, **base_eval))
    for idx, (ev_id, st) in enumerate(zip(order, step_states), 1):
        ev_eval = evaluate_state_guard(st, protected_outputs)
        step_checks.append(dict(step_index=idx, event_id=ev_id, **ev_eval))
    failed = [row for row in step_checks if not row['accepted']]
    final_ok = step_checks[-1]['accepted']
    if not failed:
        return dict(
            accepted=True,
            failed_step=None,
            failed_event=None,
            subreason='ok',
            intermediate_only_violation=False,
            final_state_accepted=True,
            steps=step_checks,
        )
    first = failed[0]
    intermediate_only = (first['step_index'] < len(order)) and final_ok
    return dict(
        accepted=False,
        failed_step=first['step_index'],
        failed_event=first['event_id'],
        subreason=('intermediate_step_' + first['subreason']) if intermediate_only else first['subreason'],
        intermediate_only_violation=intermediate_only,
        final_state_accepted=final_ok,
        unstable_selects=first['unstable_selects'],
        exceeded_outputs=first['exceeded_outputs'],
        steps=step_checks,
    )


def verify_sequence_guard_independent(base_state, step_states, order, protected_outputs=None):
    """Clean-room topological-order reference verifier (imports zero fp1_model/evaluate_state_guard helpers)."""
    eps_ref = F(1, 100000)
    u32_ref, u64_ref, tiny_ref = F(1, 1 << 24), F(1, 1 << 53), F(1, 1 << 149)

    def ref_single(st):
        keys = sorted(st.keys())
        prot = sorted(protected_outputs) if protected_outputs is not None else keys
        indeg = {k: 0 for k in keys}
        users = {k: [] for k in keys}
        for k, row in st.items():
            e = row['expr']
            if e is not None:
                deps = [s for s, _ in e['terms']] if e['kind'] == 'affine' else [e['control'], e['low'], e['high']]
                for s in deps:
                    indeg[k] += 1
                    users[s].append(k)
        queue = [k for k in keys if indeg[k] == 0]
        topo = []
        while queue:
            cur = queue.pop(0)
            topo.append(cur)
            for nxt in users[cur]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    queue.append(nxt)
        assert len(topo) == len(keys), 'cyclic state in reference guard'
        vals, bnds, grds = {}, {}, {}
        for k in topo:
            e = st[k]['expr']
            if e is None:
                v = F(st[k]['x'])
                d64 = F.from_float(float(v))
                b = abs(d64 - v) + u32_ref * abs(d64) + tiny_ref
            elif e['kind'] == 'affine':
                v = F(e['bias']) + sum(F(w) * vals[s] for s, w in e['terms'])
                b64 = F.from_float(float(e['bias']))
                pre = abs(b64 - F(e['bias']))
                mag = abs(b64)
                for s, w in e['terms']:
                    w64 = F.from_float(float(w))
                    pre += abs(w64) * bnds[s] + abs(w64 - F(w)) * abs(vals[s])
                    mag += abs(w64) * (abs(vals[s]) + bnds[s])
                m = 2 * len(e['terms']) + 2
                pre += (m * u64_ref / (1 - m * u64_ref)) * mag
                b = pre + u32_ref * (abs(v) + pre) + tiny_ref
            else:
                assert e['kind'] == 'select'
                tau = F(e['threshold'])
                gap = vals[e['control']] - tau
                g = bnds[e['control']] + abs(F.from_float(float(tau)) - tau)
                st_ok = abs(gap) > g
                ch = e['low'] if gap < 0 else e['high']
                v = vals[ch]
                grds[k] = dict(stable=st_ok, gap=gap, guard=g, branch=ch)
                poss = [ch] if st_ok else [e['low'], e['high']]
                inner = max(abs(vals[s] - v) + bnds[s] for s in poss)
                b = inner + u32_ref * (abs(v) + inner) + tiny_ref
            vals[k], bnds[k] = v, b
        unstable = sorted(k for k, g in grds.items() if not g['stable'])
        exceeded = sorted(k for k in prot if bnds[k] > eps_ref)
        return dict(accepted=(not unstable and not exceeded), values=vals, bounds=bnds,
                    guards=grds, unstable_selects=unstable, exceeded_outputs=exceeded)

    all_states = [(0, None, base_state)] + [(i + 1, order[i], step_states[i]) for i in range(len(order))]
    ref_steps = []
    for idx, eid, st in all_states:
        r = ref_single(st)
        ref_steps.append(dict(step_index=idx, event_id=eid, **r))
    bad = [s for s in ref_steps if not s['accepted']]
    return dict(
        accepted=not bad,
        failed_step=None if not bad else bad[0]['step_index'],
        failed_event=None if not bad else bad[0]['event_id'],
        final_state_accepted=ref_steps[-1]['accepted'],
        steps=ref_steps,
    )


def verify_host_observation(actual_floats, state, guard_eval, mapping_supported=True, require_accepted=False):
    """Compare Blender evaluated floats against exact rational values, FP1 bounds, f32 representability, and branch choice."""
    errors = {}
    branches = {}
    f32_ok = True
    for k, val in actual_floats.items():
        if struct.unpack('f', struct.pack('f', val))[0] != val:
            f32_ok = False
        errors[k] = abs(F.from_float(val) - guard_eval['values'][k])
        e = state[k]['expr']
        if e is not None and e['kind'] == 'select':
            chosen = e['low'] if actual_floats[e['control']] < float(e['threshold']) else e['high']
            ideal_branch = guard_eval['guards'][k]['branch']
            branches[k] = dict(actual=chosen, ideal=ideal_branch, equal=(chosen == ideal_branch),
                               value_matches_branch=(val == actual_floats[chosen] if mapping_supported else None))
    bounds_cover = all(errors[k] <= guard_eval['bounds'][k] for k in actual_floats)
    max_error = max(errors.values()) if errors else F(0)
    prot_max_error = max(errors[k] for k in guard_eval['protected_outputs'])
    if mapping_supported:
        assert f32_ok, 'host value not binary32 representable'
        assert bounds_cover, dict(errors=errors, bounds=guard_eval['bounds'])
        assert all(b['value_matches_branch'] for b in branches.values()), branches
    if require_accepted:
        assert mapping_supported and guard_eval['accepted']
        assert prot_max_error <= EPS, (prot_max_error, EPS)
        assert all(b['equal'] for b in branches.values()), branches
    return dict(
        f32_equal=f32_ok,
        bounds_cover=bounds_cover,
        max_error=max_error,
        protected_max_error=prot_max_error,
        errors=errors,
        branches=branches,
    )
