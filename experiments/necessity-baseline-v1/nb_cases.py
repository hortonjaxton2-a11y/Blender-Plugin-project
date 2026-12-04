"""Twelve declared controls, without querying a detector or pruning rule."""
from copy import deepcopy


def manual():
    initial = {k: dict(x=v, expr=None) for k, v in dict(a=0, b=1, c=3).items()}
    bind = dict(kind='affine', terms=[['b', 1]], bias=0)
    def event(name, patch, parent=None, base=0):
        return dict(id=name, client='alice' if parent else name, base=base, parent=parent, writes=patch)
    def chain(events):
        for i, e in enumerate(events):
            e['client'] = 'alice'; e['parent'] = events[i-1]['id'] if i else None
        return events
    rows = []
    def add(name, events, status, count, state=None, history=(), edges=()):
        rows.append(dict(name=name, query=deepcopy(dict(initial=state or initial, history=list(history),
            proposals=events, edges=[list(e) for e in edges])), expected=dict(status=status, min_edges=count)))
    raw = lambda name, value=1: event(name, dict(a=dict(x=value)))
    binding = lambda name: event(name, dict(a=dict(expr=bind)))
    add('two_raw_single_bind', [raw('w1'), raw('w2'), binding('bind')], 'PLANNED', 2)
    add('wrong_entry_value', [raw('w1', 0), raw('w2', 0), binding('bind')], 'UNRESOLVED', None)
    add('two_binders_same_definition', [raw('w'), binding('b1'), binding('b2')], 'PLANNED', 2)
    restored = chain([binding('bind'), event('free', dict(a=dict(expr=None, x=1))), raw('raw', 2)])
    add('restore_breaks_naive_order', restored, 'PLANNED', 0)
    bound = deepcopy(initial); bound['a']['expr'] = bind
    add('initially_bound_restore', chain([event('free', dict(a=dict(expr=None, x=1))), raw('raw', 2)]), 'PLANNED', 0, bound)
    history = [binding('old')]
    events = chain([event('free', dict(a=dict(expr=None, x=1)), base=1), raw('raw', 2), binding('new')])
    for e in events: e['base'] = 1
    add('restore_and_rebind_with_history', events, 'PLANNED', 0, history=history, edges=[('old', e['id']) for e in events])
    atomic = raw('atomic'); atomic['writes']['c'] = dict(x=7)
    add('atomic_other_target', [atomic, raw('raw'), binding('bind')], 'PLANNED', 2)
    atomic = event('atomic', dict(a=dict(expr=None, x=1), c=dict(expr=bind)))
    events = chain([atomic, raw('raw', 2)]) + [event('other', dict(c=dict(x=1)))]
    add('atomic_restore_and_bind', events, 'PLANNED', 1, bound)
    add('uncaptured_unbind_is_not_restore', [event('free', dict(a=dict(expr=None))), binding('bind')], 'UNRESOLVED', None)
    add('initially_bound_raw_invalid', [raw('raw')], 'REJECTED', None, bound)
    add('six_events_remain_unknown', [event(f'e{i}', dict(b=dict(x=1))) for i in range(6)], 'REJECTED', None)
    add('execution_edge_not_observation', [raw('raw', 0), binding('bind')], 'UNRESOLVED', None, edges=[('raw', 'bind')])
    assert len(rows) == 12
    return rows
