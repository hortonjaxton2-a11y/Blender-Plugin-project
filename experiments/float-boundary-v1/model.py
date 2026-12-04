"""Fixed FP1 inputs and independent exact error-envelope calculation."""
from fractions import Fraction as F
import struct

EPS = F(1, 100000)
U32, U64, TINY = F(1, 2**24), F(1, 2**53), F(1, 2**149)
WEIGHTS = [F(1, 3), F(1, 6), F(2, 7)]


def f32(value):
    return struct.unpack('f', struct.pack('f', float(value)))[0]


def aff(terms, bias):
    return dict(kind='affine', terms=terms, bias=bias)


def cases():
    rows = []
    for w in WEIGHTS:
        for depth in [1, 4, 16, 64]:
            for scale in [F(-7, 3), F(1, 10), F(1000, 7), F(1000000, 3)]:
                state = {'a': dict(x=scale, expr=None), 'b': dict(x=scale / 7, expr=None)}
                for j in range(depth):
                    state[f't{j}'] = dict(x=0, expr=aff([['a' if j == 0 else f't{j-1}', w], ['b', F(2, 7)]], F(1, 6)))
                rows.append(dict(name=f'affine-{len(rows)}', family='affine', depth=depth,
                                 initial=state, output=f't{depth-1}'))
    deltas = [F(0)] + [s * F(1, 10**k) for k in range(1, 11) for s in [-1, 1]]
    for tau in WEIGHTS + [F(1), F(1000, 7)]:
        for depth in [0, 4, 16]:
            for delta in deltas:
                target = tau + delta
                state = {'c': dict(x=target, expr=None), 'lo': dict(x=F(-2, 7), expr=None),
                         'hi': dict(x=F(5, 3), expr=None)}
                control = 'c'
                for j in range(depth):
                    w = WEIGHTS[j % len(WEIGHTS)]
                    name = f't{j}'
                    state[name] = dict(x=0, expr=aff([[control, w]], (1 - w) * target))
                    control = name
                state['out'] = dict(x=0, expr=dict(kind='select', control=control, threshold=tau, low='lo', high='hi'))
                rows.append(dict(name=f'select-{len(rows)}', family='select', depth=depth,
                                 threshold=tau, delta=delta, initial=state, output='out'))
    return rows


def predictions(case):
    values, bounds, guards, done = {}, {}, {}, set()
    state = case['initial']
    def visit(key):
        if key in done:
            return
        row = state[key]
        e = row['expr']
        if e is None:
            value = F(row['x'])
            double = F.from_float(float(value))
            bound = abs(double - value) + U32 * abs(double) + TINY
        elif e['kind'] == 'affine':
            for src, w in e['terms']:
                visit(src)
            value = F(e['bias']) + sum(F(w) * values[src] for src, w in e['terms'])
            b = F.from_float(float(e['bias']))
            pre = abs(b - e['bias'])
            magnitude = abs(b)
            for src, w in e['terms']:
                wc = F.from_float(float(w))
                pre += abs(wc) * bounds[src] + abs(wc - w) * abs(values[src])
                magnitude += abs(wc) * (abs(values[src]) + bounds[src])
            m = 2 * len(e['terms']) + 2
            pre += (m * U64 / (1 - m * U64)) * magnitude
            bound = pre + U32 * (abs(value) + pre) + TINY
        else:
            for src in [e['control'], e['low'], e['high']]:
                visit(src)
            delta = values[e['control']] - e['threshold']
            guard = bounds[e['control']] + abs(F.from_float(float(e['threshold'])) - e['threshold'])
            stable = abs(delta) > guard
            chosen = e['low'] if delta < 0 else e['high']
            value = values[chosen]
            guards[key] = dict(stable=stable, gap=delta, guard=guard, branch=chosen)
            possible = [chosen] if stable else [e['low'], e['high']]
            bound = max(abs(values[src] - value) + bounds[src] for src in possible)
            bound += U32 * (abs(value) + bound) + TINY
        values[key], bounds[key] = value, bound
        done.add(key)
    for key in state:
        visit(key)
    return dict(values=values, bounds=bounds, guards=guards,
                accepted=all(g['stable'] for g in guards.values()) and bounds[case['output']] <= EPS)
