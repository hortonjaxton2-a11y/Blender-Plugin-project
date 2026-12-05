"""Self-contained FP1/FP2 forward error-envelope & select threshold guard for CoDesign 0.2."""
from fractions import Fraction as F
import struct

EPS = F(1, 100000)
U32 = F(1, 1 << 24)
U64 = F(1, 1 << 53)
TINY = F(1, 1 << 149)


def extract_x_substate(scene_state):
    """Project full CoDesign 0.2 scene objects onto HC2-M1 {oid: {'x': Fraction, 'expr': expr}}."""
    sub = {}
    for oid, obj in scene_state.items():
        sub[oid] = dict(x=F(obj['location.x']), expr=obj.get('expr'))
    return sub


def evaluate_x_guard(x_state, protected_outputs=None):
    """Evaluate exact Fraction values, binary64->binary32 error bounds, and select branch stability."""
    keys = sorted(x_state.keys())
    if not keys:
        return dict(
            accepted=True, subreason='ok', values={}, bounds={}, guards={},
            unstable_selects=[], exceeded_outputs=[], protected_outputs=[], eps=EPS,
        )
    protected = sorted(protected_outputs) if protected_outputs is not None else keys
    values, bounds, guards, visiting, done = {}, {}, {}, set(), set()

    def visit(key):
        if key in done:
            return
        if key in visiting:
            raise ValueError(f'依赖成环: {key}')
        visiting.add(key)
        row = x_state[key]
        e = row['expr']
        if e is None:
            val = F(row['x'])
            d64 = F.from_float(float(val))
            bnd = abs(d64 - val) + U32 * abs(d64) + TINY
        elif e['kind'] == 'affine':
            for src, _ in e['terms']:
                visit(src)
            val = F(e['bias']) + sum(F(w) * values[src] for src, w in e['terms'])
            b64 = F.from_float(float(e['bias']))
            pre = abs(b64 - F(e['bias']))
            mag = abs(b64)
            for src, w in e['terms']:
                w64 = F.from_float(float(w))
                pre += abs(w64) * bounds[src] + abs(w64 - F(w)) * abs(values[src])
                mag += abs(w64) * (abs(values[src]) + bounds[src])
            m = 2 * len(e['terms']) + 2
            pre += (m * U64 / (1 - m * U64)) * mag
            bnd = pre + U32 * (abs(val) + pre) + TINY
        elif e['kind'] == 'select':
            for src in (e['control'], e['low'], e['high']):
                visit(src)
            tau = F(e['threshold'])
            gap = values[e['control']] - tau
            grd = bounds[e['control']] + abs(F.from_float(float(tau)) - tau)
            stable = abs(gap) > grd
            chosen = e['low'] if gap < 0 else e['high']
            val = values[chosen]
            guards[key] = dict(stable=stable, gap=gap, guard=grd, branch=chosen)
            poss = [chosen] if stable else [e['low'], e['high']]
            inner = max(abs(values[src] - val) + bounds[src] for src in poss)
            bnd = inner + U32 * (abs(val) + inner) + TINY
        else:
            raise ValueError('未知驱动表达式类型')
        visiting.remove(key)
        values[key], bounds[key] = val, bnd
        done.add(key)

    for k in keys:
        visit(k)

    unstable = sorted(k for k, g in guards.items() if not g['stable'])
    exceeded = sorted(k for k in protected if bounds[k] > EPS)
    accepted = (not unstable) and (not exceeded)
    if accepted:
        subreason = 'ok'
    elif unstable and exceeded:
        subreason = 'select_guard_band_and_error_bound'
    elif unstable:
        subreason = 'select_guard_band'
    else:
        subreason = 'error_bound_exceeds_eps'
    return dict(
        accepted=accepted,
        subreason=subreason,
        values=values,
        bounds=bounds,
        guards=guards,
        unstable_selects=unstable,
        exceeded_outputs=exceeded,
        protected_outputs=protected,
        eps=EPS,
    )


def evaluate_step_sequence_guard(base_scene_state, step_scene_states, order_ids):
    """Check base state and every intermediate/final step state."""
    checks = []
    b_sub = extract_x_substate(base_scene_state)
    checks.append(dict(step_index=0, event_id=None, **evaluate_x_guard(b_sub)))
    for idx, (eid, st) in enumerate(zip(order_ids, step_scene_states), 1):
        sub = extract_x_substate(st)
        checks.append(dict(step_index=idx, event_id=eid, **evaluate_x_guard(sub)))
    failed = [c for c in checks if not c['accepted']]
    final_ok = checks[-1]['accepted']
    if not failed:
        return dict(
            accepted=True,
            failed_step=None,
            failed_event=None,
            subreason='ok',
            intermediate_only_violation=False,
            final_state_accepted=True,
            steps=checks,
        )
    first = failed[0]
    inter_only = (first['step_index'] < len(order_ids)) and final_ok
    return dict(
        accepted=False,
        failed_step=first['step_index'],
        failed_event=first['event_id'],
        subreason=('intermediate_step_' + first['subreason']) if inter_only else first['subreason'],
        intermediate_only_violation=inter_only,
        final_state_accepted=final_ok,
        unstable_selects=first['unstable_selects'],
        exceeded_outputs=first['exceeded_outputs'],
        steps=checks,
    )


def verify_host_x_values(actual_x_floats, scene_state):
    """Verify live Blender location.x binary32 floats against exact Fraction state and FP1 bounds."""
    sub = extract_x_substate(scene_state)
    g = evaluate_x_guard(sub)
    errors = {}
    branches = {}
    f32_ok = True
    for oid, val in actual_x_floats.items():
        if struct.unpack('<f', struct.pack('<f', val))[0] != val:
            f32_ok = False
        errors[oid] = abs(F.from_float(val) - g['values'][oid])
        e = sub[oid]['expr']
        if e is not None and e['kind'] == 'select':
            chosen = e['low'] if actual_x_floats[e['control']] < float(e['threshold']) else e['high']
            ideal_b = g['guards'][oid]['branch']
            branches[oid] = dict(actual=chosen, ideal=ideal_b, equal=(chosen == ideal_b))
    bounds_cover = all(errors[k] <= g['bounds'][k] for k in actual_x_floats)
    max_err = max(errors.values()) if errors else F(0)
    return dict(
        guard=g,
        f32_equal=f32_ok,
        bounds_cover=bounds_cover,
        max_error=max_err,
        within_eps=(max_err <= EPS),
        branches_match=all(b['equal'] for b in branches.values()),
        errors=errors,
        branches=branches,
    )
