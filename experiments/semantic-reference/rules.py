"""Experimental rule R1. Requires a validated common generating snapshot
and individually legal operations in the exact SR1 model.

Only a sufficient condition; None means DEFER, not conflict or safe.
Independent from the reference evaluator and candidate footprints.
"""


def zero_unbind_rule(state, base, operations):
    if len(operations) != 2:
        return None
    actions = []
    for op in operations:
        if set(op) != {'base', 'changes'} or op['base'] != base or len(op['changes']) != 1:
            return None
        oid, patch = next(iter(op['changes'].items()))
        if oid not in state:
            return None
        actions.append((oid, patch))
    for (target, removal), (source, assignment) in (actions, actions[::-1]):
        b = state[target]['binding']
        if (removal == {'binding': None} and set(assignment) == {'x'}
                and type(assignment['x']) is int and abs(assignment['x']) <= 1_000_000
                and target != source and b is not None and b['source'] == source
                and b['weight'] == 0 and state[source]['binding'] is None):
            return {'rule': 'R1_zero_weight_unbind', 'source': source, 'target': target,
                    'observed_weight': 0, 'preserved_target_x': state[target]['x']}
    return None
