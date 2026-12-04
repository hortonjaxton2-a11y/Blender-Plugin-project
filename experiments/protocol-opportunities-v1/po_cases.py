"""Fixed short workflows; no detector imports or result-based selection."""
from copy import deepcopy

MEMBERS = ['alice', 'bob', 'charlie']
DELIVERIES = ['normal', 'reordered', 'recovery']
ORDER_SEED = 2026120305
REPEATS = 5


def affine(source, weight=1):
    return dict(kind='affine', terms=[[source, weight]], bias=0)


def event(name, client, target, base=0, parent=None, **fields):
    return dict(id=name, client=client, base=base, parent=parent, writes={target: fields})


def scene(count):
    result = {key: dict(x=value, expr=None) for key, value in dict(a=0, b=2, c=2, z=4, t=0, u=0).items()}
    result['t']['expr'] = dict(kind='affine', terms=[['a', 1], ['b', 1]], bias=0)
    result['u']['expr'] = dict(kind='affine', terms=[['t', 1], ['c', 1]], bias=0)
    for i in range(count - 6):
        result[f'n{i:02d}'] = dict(x=0, expr=affine('u' if i < 2 else f'n{i-2:02d}', -1 if i % 3 == 0 else 1))
    return result


def round_spec(events, expected='COMMITTED', late=None):
    return dict(events=events, expected=expected, late=late)


def workflows():
    e = event
    ordinary = [e('r1-a', 'alice', 'a', x=1), e('r1-b', 'bob', 'b', x=3), e('r1-c', 'charlie', 'c', x=3)]
    linked = [e('r1-a', 'alice', 'a', expr=affine('b')), e('r1-b', 'bob', 'b', x=3), e('r1-c', 'charlie', 'c', x=3)]
    late = e('late-z', 'charlie', 'z', parent='r1-c', x=5)
    stale = e('late-a', 'charlie', 'a', parent='r1-c', x=2)
    return [
        ('independent_adjustments', [round_spec(ordinary), round_spec([
            e('r2-a', 'alice', 'a', base=3, x=2), e('r2-b', 'bob', 'b', base=3, x=4)])]),
        ('binding_then_source_follow', [round_spec(linked), round_spec([
            e('r2-b', 'bob', 'b', base=3, x=4), e('r2-c', 'charlie', 'c', base=3, x=4)])]),
        ('local_revisions_then_link', [round_spec([
            e('r1-a0', 'alice', 'a', x=1), e('r1-a1', 'alice', 'a', parent='r1-a0', x=2),
            e('r1-b', 'bob', 'a', expr=affine('b'))]), round_spec([
            e('r2-b', 'bob', 'b', base=3, x=4), e('r2-c', 'charlie', 'c', base=3, x=3)])]),
        ('freeze_then_source_follow', [round_spec(linked), round_spec([
            e('r2-a', 'alice', 'a', base=3, expr=None, x=3), e('r2-b', 'bob', 'b', base=3, x=4)])]),
        ('source_definition_then_edit', [round_spec([
            e('r1-a', 'alice', 'a', expr=affine('b')), e('r1-b', 'bob', 'b', expr=affine('c')),
            e('r1-c', 'charlie', 'c', x=3)]), round_spec([
            e('r2-a', 'alice', 'a', base=3, expr=affine('b', 2)), e('r2-c', 'charlie', 'c', base=3, x=4)])]),
        ('competing_assignment_agreement', [round_spec([
            e('r1-a', 'alice', 'a', x=1), e('r1-b', 'bob', 'a', x=2), e('r1-c', 'charlie', 'c', x=3)], 'ABORTED'),
            round_spec([e('r2-a', 'alice', 'a', x=2), e('r2-b', 'bob', 'a', x=2), e('r2-c', 'charlie', 'c', x=3)]),
            round_spec([e('r3-b', 'bob', 'b', base=3, x=4)])]),
        ('late_independent_edit', [round_spec(ordinary, late=late), round_spec([late]),
            round_spec([e('r3-a', 'alice', 'a', base=4, x=2)])]),
        ('late_conflicting_edit_then_new_intent', [round_spec(ordinary, late=stale), round_spec([stale], 'ABORTED'),
            round_spec([e('r3-c', 'charlie', 'a', base=3, x=2)])]),
    ]


def corpus():
    rows = []
    for task, rounds in workflows():
        for nodes in [8, 32]:
            for delivery in DELIVERIES:
                rows.append(dict(name=f'{task}-{nodes}-{delivery}', group='scripted_workflow', task=task,
                    nodes=nodes, delivery=delivery, initial=scene(nodes), history=[], rounds=deepcopy(rounds)))
    controls = [
        ('three_binding_cycle', [round_spec([event('p', 'alice', 'a', expr=affine('b')),
            event('q', 'bob', 'b', expr=affine('c')), event('r', 'charlie', 'c', expr=affine('a'))], 'ABORTED')]),
        ('same_values_wrong_entry', [round_spec([event('p', 'alice', 'a', x=1), event('q', 'bob', 'a', x=1),
            event('r', 'charlie', 'a', expr=affine('b'))], 'ABORTED')]),
        ('different_live_values', [round_spec([event('p', 'alice', 'a', x=1), event('q', 'bob', 'a', x=2),
            event('r', 'charlie', 'a', expr=affine('b'))], 'ABORTED')]),
        ('six_event_bound', deepcopy(workflows()[0][1]) + [round_spec([event('r3-c', 'charlie', 'c', base=5, x=4)], 'ABORTED')]),
    ]
    rows.extend(dict(name=task, group='targeted_control', task=task, nodes=8, delivery='normal',
                     initial=scene(8), history=[], rounds=rounds) for task, rounds in controls)
    assert len(rows) == 52
    return rows
