"""Exact rational S-expression evaluator for synthesized SMT-LIB2 phi/phi_tilde and 240 HC2 test instances."""
from copy import deepcopy
from fractions import Fraction
import random

SEED = 2026120321
VALUES = [Fraction(-3), Fraction(-3, 2), Fraction(-1), Fraction(-1, 2),
          Fraction(0), Fraction(1, 2), Fraction(1), Fraction(3, 2), Fraction(2), Fraction(4)]
WEIGHTS = [Fraction(-2), Fraction(-1), Fraction(-1, 2), Fraction(0), Fraction(1, 2), Fraction(1), Fraction(2)]


def parse_sexp(text):
    tokens = text.replace('(', ' ( ').replace(')', ' ) ').split()
    pos = 0
    def read_node():
        nonlocal pos
        tok = tokens[pos]; pos += 1
        if tok == '(':
            items = []
            while tokens[pos] != ')':
                items.append(read_node())
            pos += 1
            return tuple(items)
        if tok == 'true': return True
        if tok == 'false': return False
        try: return Fraction(int(tok))
        except ValueError: return tok
    ast = read_node()
    assert pos == len(tokens), (pos, len(tokens), text)
    return ast


def eval_ast(node, env):
    if isinstance(node, (bool, Fraction)):
        return node
    if isinstance(node, str):
        return Fraction(0) if node == 'rzero' else env[node]
    op = node[0]
    if op == 'not':
        return not eval_ast(node[1], env)
    if op == 'and':
        return all(eval_ast(arg, env) for arg in node[1:])
    if op == 'or':
        return any(eval_ast(arg, env) for arg in node[1:])
    if op == '=>':
        return (not eval_ast(node[1], env)) or eval_ast(node[2], env)
    if op == 'ite':
        return eval_ast(node[2], env) if eval_ast(node[1], env) else eval_ast(node[3], env)
    if op == '=':
        return eval_ast(node[1], env) == eval_ast(node[2], env)
    if op == '<':
        return eval_ast(node[1], env) < eval_ast(node[2], env)
    if op == '>':
        return eval_ast(node[1], env) > eval_ast(node[2], env)
    if op == '<=':
        return eval_ast(node[1], env) <= eval_ast(node[2], env)
    if op == '>=':
        return eval_ast(node[1], env) >= eval_ast(node[2], env)
    if op == '+':
        return sum((eval_ast(arg, env) for arg in node[1:]), Fraction(0))
    if op == '*':
        return eval_ast(node[1], env) * eval_ast(node[2], env)
    if op == '-':
        if len(node) == 2:
            return -eval_ast(node[1], env)
        return eval_ast(node[1], env) - eval_ast(node[2], env)
    raise ValueError(f'Unsupported operator: {op}')


def affine(terms, bias=Fraction(0)):
    return dict(kind='affine', terms=[[s, w] for s, w in terms], bias=bias)


def ev(eid, client, writes, base=0, parent=None):
    return dict(id=eid, client=client, base=base, parent=parent, writes=deepcopy(writes))


def generate_instances():
    """Generate 240 exact-rational HC2 instances (40 per family T1-T6), half positive/boundary and half random."""
    rng = random.Random(SEED)
    rows = []

    # T1: rawp(vp) vs rawq(vq) unordered (mode='unordered': SAFE iff vp == vq)
    for i in range(40):
        xa = rng.choice(VALUES)
        vp = rng.choice(VALUES)
        vq = vp if i % 2 == 0 else rng.choice([v for v in VALUES if v != vp])
        q = dict(
            initial=dict(a=dict(x=xa, expr=None), b=dict(x=Fraction(0), expr=None)),
            history=[],
            proposals=[ev('p', 'alice', {'a': {'x': vp}}), ev('q', 'bob', {'a': {'x': vq}})],
            edges=[],
        )
        env = dict(xa=xa, m1_rawp_vp=vp, m2_rawq_vq=vq)
        rows.append(dict(index=len(rows), task='T1_raw_vs_raw', target_kind='unordered_safe', query=q, env=env))

    # T2: bindp(wp, bp) vs bindq(wq, bq) unordered (SAFE iff wp == wq and bp == bq; includes algebraic trap xb=0)
    for i in range(40):
        xa = rng.choice(VALUES)
        xb = Fraction(0) if i % 4 == 1 else rng.choice(VALUES)
        wp = rng.choice(WEIGHTS)
        bp = rng.choice(VALUES)
        if i % 2 == 0:
            wq, bq = wp, bp
        elif i % 4 == 1:
            # Algebraic trap: xb == 0, same bias, different weight -> algebraically equal at xb=0, structurally CONFLICT in HC2!
            wq = rng.choice([w for w in WEIGHTS if w != wp])
            bq = bp
        else:
            wq, bq = rng.choice(WEIGHTS), rng.choice(VALUES)
            if (wq, bq) == (wp, bp):
                bq = bp + Fraction(1)
        q = dict(
            initial=dict(a=dict(x=xa, expr=None), b=dict(x=xb, expr=None)),
            history=[],
            proposals=[ev('p', 'alice', {'a': {'expr': affine([('b', wp)], bp)}}),
                       ev('q', 'bob', {'a': {'expr': affine([('b', wq)], bq)}})],
            edges=[],
        )
        env = dict(xa=xa, xb=xb, m1_bindp_wp=wp, m1_bindp_bp=bp, m2_bindq_wq=wq, m2_bindq_bq=bq)
        rows.append(dict(index=len(rows), task='T2_bind_vs_bind', target_kind='unordered_safe', query=q, env=env))

    # T3: rawp(vp) vs bindq(wq, bq) unordered (ALWAYS CONFLICT without ordering edge)
    for i in range(40):
        xa, xb = rng.choice(VALUES), rng.choice(VALUES)
        wq, bq = rng.choice(WEIGHTS), rng.choice(VALUES)
        vp = wq * xb + bq if i % 2 == 0 else rng.choice(VALUES)
        q = dict(
            initial=dict(a=dict(x=xa, expr=None), b=dict(x=xb, expr=None)),
            history=[],
            proposals=[ev('p', 'alice', {'a': {'x': vp}}),
                       ev('q', 'bob', {'a': {'expr': affine([('b', wq)], bq)}})],
            edges=[],
        )
        env = dict(xa=xa, xb=xb, m1_rawp_vp=vp, m2_bindq_wq=wq, m2_bindq_bq=bq)
        rows.append(dict(index=len(rows), task='T3_raw_vs_bind_unordered', target_kind='unordered_safe', query=q, env=env))

    # T4: ordered takeover 1-input (PLANNED iff latchp == wq * xb + bq)
    for i in range(40):
        xa, xb = rng.choice(VALUES), rng.choice(VALUES)
        wq, bq = rng.choice(WEIGHTS), rng.choice(VALUES)
        if i % 2 == 0:
            latchp = wq * xb + bq
        else:
            latchp = rng.choice(VALUES)
            if latchp == wq * xb + bq:
                latchp += Fraction(1, 2)
        q = dict(
            initial=dict(a=dict(x=xa, expr=None), b=dict(x=xb, expr=None)),
            history=[],
            proposals=[ev('p', 'alice', {'a': {'x': latchp}}),
                       ev('q', 'bob', {'a': {'expr': affine([('b', wq)], bq)}})],
            edges=[],
        )
        env = dict(xa=latchp, xb=xb, latchp=latchp, m1_bindq_wq=wq, m1_bindq_bq=bq)
        rows.append(dict(index=len(rows), task='T4_takeover_1input', target_kind='planned_feasible', query=q, env=env))

    # T5: ordered takeover variable source {xba, xbb} (PLANNED iff latchp in {wq*xba+bq, wq*xbb+bq})
    for i in range(40):
        xba = rng.choice(VALUES)
        xbb = rng.choice([v for v in VALUES if v != xba])
        wq, bq = rng.choice(WEIGHTS), rng.choice(VALUES)
        v1, v2 = wq * xba + bq, wq * xbb + bq
        if i % 2 == 0:
            latchp = v1 if i % 4 == 0 else v2
        else:
            latchp = rng.choice(VALUES)
            while latchp in {v1, v2}:
                latchp += Fraction(1, 2)
        q = dict(
            initial=dict(a=dict(x=Fraction(0), expr=None), b=dict(x=xba, expr=None)),
            history=[],
            proposals=[ev('p', 'alice', {'a': {'x': latchp}}),
                       ev('q', 'bob', {'a': {'expr': affine([('b', wq)], bq)}}),
                       ev('srcw', 'charlie', {'b': {'x': xbb}})],
            edges=[],
        )
        env = dict(latchp=latchp, xba=xba, xbb=xbb, m1_checkvar_wq=wq, m1_checkvar_bq=bq)
        rows.append(dict(index=len(rows), task='T5_takeover_var_source', target_kind='planned_feasible', query=q, env=env))

    # T6: ordered takeover 2-input atomic sources {(xba, xca), (xbb, xcb)}
    for i in range(40):
        xba, xca = rng.choice(VALUES), rng.choice(VALUES)
        xbb = rng.choice([v for v in VALUES if v != xba])
        xcb = rng.choice([v for v in VALUES if v != xca])
        wq, uq, bq = rng.choice(WEIGHTS), rng.choice(WEIGHTS), rng.choice(VALUES)
        v1 = wq * xba + uq * xca + bq
        v2 = wq * xbb + uq * xcb + bq
        cross = wq * xba + uq * xcb + bq
        if i % 2 == 0:
            latchp = v1 if i % 4 == 0 else v2
        elif cross not in {v1, v2} and i % 4 == 1:
            # Cross-vector trap: achievable if sources varied independently, impossible under atomic (b, c) update!
            latchp = cross
        else:
            latchp = rng.choice(VALUES)
            while latchp in {v1, v2}:
                latchp += Fraction(1, 2)
        q = dict(
            initial=dict(a=dict(x=Fraction(0), expr=None), b=dict(x=xba, expr=None), c=dict(x=xca, expr=None)),
            history=[],
            proposals=[ev('p', 'alice', {'a': {'x': latchp}}),
                       ev('q', 'bob', {'a': {'expr': affine([('b', wq), ('c', uq)], bq)}}),
                       ev('srcpair', 'charlie', {'b': {'x': xbb}, 'c': {'x': xcb}})],
            edges=[],
        )
        env = dict(latchp=latchp, xba=xba, xca=xca, xbb=xbb, xcb=xcb,
                   m1_checkjoint_wq=wq, m1_checkjoint_uq=uq, m1_checkjoint_bq=bq)
        rows.append(dict(index=len(rows), task='T6_takeover_2input_atomic', target_kind='planned_feasible', query=q, env=env))

    assert len(rows) == 240
    return rows


def structural_boundaries():
    """Three multi-event/control cases structurally outside fixed pairwise Real-equality synthesis."""
    s = dict(a=dict(x=Fraction(1), expr=None), b=dict(x=Fraction(1), expr=None),
             c=dict(x=Fraction(1), expr=None), gate=dict(x=Fraction(0), expr=None))
    return [
        dict(
            name='three_binding_cycle_pairwise_blind',
            reason='Every 2-operation subset is SAFE at initial state, but the 3-operation batch forms a structural cycle (caught by C3 in 1 check).',
            query=dict(
                initial=deepcopy(s),
                history=[],
                proposals=[ev('p', 'alice', {'a': {'expr': affine([('b', Fraction(1))])}}),
                           ev('q', 'bob', {'b': {'expr': affine([('c', Fraction(1))])}}),
                           ev('r', 'charlie', {'c': {'expr': affine([('a', Fraction(1))])}})],
                edges=[],
            ),
            expected_status='UNRESOLVED',
        ),
        dict(
            name='causal_history_retirement_four_events',
            reason='h(a=0) and r(a=1) conflict as an isolated pair, but p(views h, a=1) causally retires h before r and q(a=b=1) (handled by O2/O3/O4).',
            query=dict(
                initial=deepcopy(s),
                history=[ev('h', 'alice', {'a': {'x': Fraction(0)}})],
                proposals=[ev('p', 'alice', {'a': {'x': Fraction(1)}}, base=1),
                           ev('r', 'bob', {'a': {'x': Fraction(1)}}, base=0),
                           ev('q', 'charlie', {'a': {'expr': affine([('b', Fraction(1))])}}, base=0)],
                edges=[['h', 'p'], ['h', 'r'], ['h', 'q']],
            ),
            expected_status='PLANNED',
        ),
        dict(
            name='select_threshold_control_guard',
            reason='Piecewise select threshold (<) requires control-inequality branching beyond pure affine equality terms.',
            query=dict(
                initial=dict(a=dict(x=Fraction(0), expr=None), b=dict(x=Fraction(2), expr=None),
                             c=dict(x=Fraction(5), expr=None), gate=dict(x=Fraction(0), expr=None)),
                history=[],
                proposals=[ev('p', 'alice', {'a': {'x': Fraction(2)}}),
                           ev('q', 'bob', {'a': {'expr': dict(kind='select', control='gate', threshold=Fraction(0), low='b', high='c')}})],
                edges=[],
            ),
            expected_status='UNRESOLVED',
        ),
    ]
