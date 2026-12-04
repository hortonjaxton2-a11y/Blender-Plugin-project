"""SR1 full-state reference. No candidate code, footprints, slicing or cache."""
from copy import deepcopy
from fractions import Fraction
from itertools import permutations


class Unsupported(ValueError):
    pass


def scalar(value):
    if type(value) not in (int, Fraction):
        raise Unsupported('SR1 requires exact integer/rational inputs')
    return Fraction(value)


def settle(state):
    """Copy and evaluate every object by repeated topological passes."""
    result = deepcopy(state)
    if len(result) > 4:
        raise Unsupported('SR1 supports at most four objects')
    for oid, row in result.items():
        if not isinstance(oid, str) or not oid:
            raise ValueError('invalid object identity')
        if set(row) != {'x', 'y', 'name', 'binding'}:
            raise Unsupported('unsupported object fields')
        row['x'], row['y'] = scalar(row['x']), scalar(row['y'])
        if not isinstance(row['name'], str) or not row['name']:
            raise ValueError('invalid name')
        b = row['binding']
        if b is not None:
            if set(b) != {'source', 'weight', 'bias'}:
                raise Unsupported('unsupported binding')
            if b['source'] not in result:
                raise ValueError('dangling reference')
            b['weight'], b['bias'] = scalar(b['weight']), scalar(b['bias'])
    pending, done = set(result), set()
    while pending:
        ready = [oid for oid in sorted(pending)
                 if result[oid]['binding'] is None
                 or result[oid]['binding']['source'] in done]
        if not ready:
            raise ValueError('structural cycle (including zero weight)')
        for oid in ready:
            b = result[oid]['binding']
            if b is not None:
                result[oid]['x'] = b['weight'] * result[b['source']]['x'] + b['bias']
            pending.remove(oid)
            done.add(oid)
    return result


def apply(state, op):
    if set(op) - {'base', 'creates', 'changes', 'deletes'}:
        raise Unsupported('unsupported operation')
    creates, changes, deletes = op.get('creates', {}), op.get('changes', {}), op.get('deletes', [])
    groups = (set(creates), set(changes), set(deletes))
    if not any(groups) or any(groups[i] & groups[j] for i in range(3) for j in range(i)):
        raise ValueError('empty operation or overlapping targets')
    if set(creates) & set(state) or (set(changes) | set(deletes)) - set(state):
        raise ValueError('create-existing or modify-missing object')
    result = deepcopy(state)
    for oid in deletes:
        del result[oid]
    result.update(deepcopy(creates))
    for oid, patch in changes.items():
        if not patch:
            raise ValueError('empty patch')
        if set(patch) - {'x', 'y', 'name', 'binding'}:
            raise Unsupported('unsupported patch fields')
        if 'x' in patch and state[oid]['binding'] is not None and patch.get('binding', True) is not None:
            raise ValueError('bound x requires explicit unbind')
        result[oid].update(deepcopy(patch))
    return settle(result)


def replay(initial, history):
    """Retain all snapshots, replaying the entire causal prefix on each call."""
    snapshots = [settle(initial)]
    for index, op in enumerate(history):
        if op.get('base') != index:
            raise Unsupported('prefix must be a sequential accepted history')
        snapshots.append(apply(snapshots[-1], op))
    return snapshots


def obligations(before, after, op):
    """SR1 effects from full before/after values, never graph reachability."""
    required = {}
    for oid in op.get('deletes', []):
        required[oid, '$exists'] = False
    for oid in op.get('creates', {}):
        required[oid, '$exists'] = True
        for key, value in after[oid].items():
            required[oid, key] = deepcopy(value)
    for oid, patch in op.get('changes', {}).items():
        required[oid, '$exists'] = True
        for key in patch:
            required[oid, key] = deepcopy(after[oid][key])
        if 'binding' in patch:
            required[oid, 'x'] = after[oid]['x']
    for oid in before.keys() & after.keys():
        if before[oid]['x'] != after[oid]['x']:
            required[oid, 'x'] = after[oid]['x']
    return required


def check_effects(final, requirements):
    for owner, required in enumerate(requirements):
        for (oid, field), expected in sorted(required.items()):
            actual = (oid in final) if field == '$exists' else final.get(oid, {}).get(field, '<absent>')
            if actual != expected:
                return {'kind': 'effect_lost', 'operation': owner, 'object': oid,
                        'field': field, 'expected': expected, 'actual': actual}
    return None


def assess(initial, history, operations):
    """SAFE/CONFLICT are relative to CONTRACT.md, not general human intent."""
    if not 2 <= len(operations) <= 3 or any(
            type(op.get('base')) is not int or op['base'] != len(history) for op in operations):
        return {'status': 'UNKNOWN', 'witness': {'kind': 'unsupported_context_or_group_size'}}
    try:
        snapshots = replay(initial, history)
        base = snapshots[-1]
        standalone = [apply(base, op) for op in operations]
    except Unsupported as exc:
        return {'status': 'UNKNOWN', 'witness': {'kind': 'unsupported', 'detail': str(exc)}}
    except ValueError as exc:
        return {'status': 'INVALID', 'witness': {'kind': 'invalid_prefix_or_operation', 'detail': str(exc)}}
    requirements = [obligations(base, state, op) for state, op in zip(standalone, operations)]
    final_states, first_failure = [], None
    for order in permutations(range(len(operations))):
        current = base
        try:
            for index in order:
                current = apply(current, operations[index])
        except Unsupported as exc:
            return {'status': 'UNKNOWN', 'witness': {'kind': 'unsupported_composition', 'detail': str(exc)}}
        except ValueError as exc:
            if first_failure is None:
                first_failure = {'kind': 'illegal_sequence', 'order': order,
                                 'operation': index, 'detail': str(exc)}
            continue
        failure = check_effects(current, requirements)
        if failure and first_failure is None:
            first_failure = {'order': order, **failure}
        if final_states and current != final_states[0] and first_failure is None:
            first_failure = {'kind': 'order_dependent_state', 'order': order}
        final_states.append(current)
    if first_failure:
        return {'status': 'CONFLICT', 'witness': first_failure}
    return {'status': 'SAFE', 'state': final_states[0], 'snapshots_replayed': len(snapshots)}
