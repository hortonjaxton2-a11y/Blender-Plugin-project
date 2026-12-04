from corpus import affine, case, node, op, select


def scenarios():
    summed = {'a': node(1), 'b': node(2), 't': node(expr=affine(('a', -2), ('b', 1))),
              'd': node(expr=affine(('t', 2))), 'z': node()}
    switched = {'a': node(2), 'b': node(3), 'c': node(-1), 't': node(expr=select()), 'z': node()}
    records = [
        ('cancel_unbind', summed, [op('t', expr=None), {'base': 0, 'writes': {'a': {'x': 2}, 'b': {'x': 4}}}], 'SAFE', 'fragment'),
        ('control_conflict', switched, [op('a', x=8), op('c', x=1)], 'CONFLICT', 'normal'),
        ('inactive_parallel', switched, [op('a', x=8), op('b', x=9)], 'SAFE', 'reorder'),
        ('reconnect_after_commit', {**switched, 'b': node(2)}, [op('t', expr=None), op('c', x=1)], 'SAFE', 'reconnect'),
        ('stale_context', switched, [dict(op('a', x=8), base=-1), op('b', x=9)], 'UNKNOWN', 'normal'),
    ]
    return [dict(case(n, s, o, expected), schedule=schedule) for n, s, o, expected, schedule in records]
