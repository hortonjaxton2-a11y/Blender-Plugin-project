"""Small, executable lessons from the 2008/2013 papers; not a full OT engine.

Run with Python 3: python study_demo.py
Only the standard library is used. Original operation IDs and COT/LOT are
deliberately outside this introductory example.
"""

from copy import deepcopy


def reachable(source, target, parents):
    """Directed reachability for known existing nodes, with one input each."""
    visited = set()
    while target is not None and target not in visited:
        if source == target:
            return True
        visited.add(target)
        target = parents.get(target)
    return False


def propagate(values, parents, node, value):
    pending = [node]
    while pending:
        current = pending.pop()
        values[current] = value
        pending.extend(child for child, parent in parents.items() if parent == current)


def apply(values, parents, operation):
    """The paper's scalar DG operations; this teaching model rejects cycles."""
    kind, *args = operation
    if kind == 'CR':
        node, value = args
        assert node not in values
        values[node] = value
    elif kind == 'DL':
        node, = args
        assert node in values and node not in parents and node not in parents.values()
        del values[node]
    elif kind == 'UP':
        node, value = args
        assert node in values and node not in parents
        propagate(values, parents, node, value)
    elif kind == 'CN':
        source, target = args
        assert source in values and target in values and target not in parents
        assert not reachable(target, source, parents), 'Teaching scope: no cycles'
        parents[target] = source
        propagate(values, parents, target, values[source])
    elif kind == 'DC':
        source, target = args
        assert parents.get(target) == source
        del parents[target]  # Existing values are retained.
    else:
        raise ValueError(kind)


def net_difference(operations):
    """Algorithm 1 for an already valid, aligned structural operation sequence.

    Never pass arbitrary concurrent ORIGINAL operations here: COT/LOT must
    first produce the correct transformed sequence. Figure 3 demonstrates why.
    """
    removed_nodes, removed_edges, added_nodes, added_edges = set(), set(), set(), set()
    for kind, *args in operations:
        if kind == 'CR':
            added_nodes.add(args[0])
        elif kind == 'DL':
            node = args[0]
            if node in added_nodes:
                added_nodes.remove(node)
            else:
                removed_nodes.add(node)
        elif kind == 'CN':
            edge = tuple(args)
            if edge in removed_edges:
                removed_edges.remove(edge)
            else:
                added_edges.add(edge)
        elif kind == 'DC':
            edge = tuple(args)
            if edge in added_edges:
                added_edges.remove(edge)
            else:
                removed_edges.add(edge)
        elif kind not in ('UP', 'I'):
            raise ValueError(kind)
    return removed_nodes, removed_edges, added_nodes, added_edges


def prior_reachable(source, target, current_nodes, parents, difference):
    """Algorithms 8/9 idea: query historical edges without copying the graph."""
    removed_nodes, removed_edges, added_nodes, added_edges = difference
    old_parent = {target: source for source, target in removed_edges}
    assert len(old_parent) == len(removed_edges), 'Historical graph needs one input'

    def exists(node):
        return node in removed_nodes or (node in current_nodes and node not in added_nodes)

    if not exists(source) or not exists(target):
        return False
    visited = set()
    while target is not None and target not in visited:
        if source == target:
            return True
        visited.add(target)
        parent = parents.get(target)
        if parent is not None and (parent, target) not in added_edges:
            target = parent
        else:
            target = old_parent.get(target)
    return False


def demo():
    checks = []
    initial = ({'A': 1, 'B': 1, 'C': 1}, {'B': 'A', 'C': 'B'})
    site1, site2 = deepcopy(initial), deepcopy(initial)
    cuts = [('DC', 'B', 'C'), ('DC', 'A', 'B')]
    for op in [('UP', 'A', 2)] + cuts:
        apply(*site1, op)
    for op in cuts + [('UP', 'A', 2)]:
        apply(*site2, op)
    assert site1 == ({'A': 2, 'B': 2, 'C': 2}, {})
    assert site2 == ({'A': 2, 'B': 1, 'C': 1}, {})
    checks.append('Figure 2: equal edges, divergent attribute values')
    print('Figure 2 site 1:', site1[0])
    print('Figure 2 site 2:', site2[0])

    assert not reachable('A', 'C', site2[1])
    checks.append('Current graph misses the historical A -> C relation')
    difference = net_difference(cuts)
    assert difference == (set(), {('A', 'B'), ('B', 'C')}, set(), set())
    assert prior_reachable('A', 'C', set(site2[0]), site2[1], difference)
    checks.append('Difference restores historical reachability')

    # This explicit repair is ONLY the expected effect for Figure 2, not general OT.
    for node in ('A', 'B', 'C'):
        apply(*site2, ('UP', node, 2))
    assert site1 == site2
    checks.append('Figure 2 target effect is reachable by explicit mini-operations')

    empty = (set(), set(), set(), set())
    for operations in [
        [('CR', 'X', 0), ('DL', 'X')],
        [('CN', 'A', 'B'), ('DC', 'A', 'B')],
        [('DC', 'A', 'B'), ('CN', 'A', 'B')],
        [('UP', 'A', 9)],
    ]:
        assert net_difference(operations) == empty
    checks.append('Create/delete and connect/disconnect cancellation; UP ignored')

    # Figure 3: O5 loses to O2. Its empty transformed list is a supplied fixture.
    # A general COT/LOT implementation must COMPUTE that list, which this demo does not.
    naive = net_difference(cuts + [('CN', 'A', 'B')])
    corrected = net_difference(cuts)
    assert naive[1] == {('B', 'C')}
    assert not prior_reachable('A', 'C', {'A', 'B', 'C'}, {}, naive)
    assert prior_reachable('A', 'C', {'A', 'B', 'C'}, {}, corrected)
    checks.append('Figure 3: original versus supplied transformed history differs')

    rewiring = net_difference([('DC', 'A', 'B'), ('CN', 'C', 'B')])
    assert prior_reachable('A', 'B', {'A', 'B', 'C'}, {'B': 'C'}, rewiring)
    assert not prior_reachable('C', 'B', {'A', 'B', 'C'}, {'B': 'C'}, rewiring)
    checks.append('Virtual query restores the old parent after rewiring')

    node_change = net_difference([('DL', 'X'), ('CR', 'Y', 0)])
    assert prior_reachable('X', 'X', {'Y'}, {}, node_change)
    assert not prior_reachable('Y', 'Y', {'Y'}, {}, node_change)
    checks.append('Historical node existence handles deletion and creation')

    assert reachable('A', 'C', initial[1])
    assert not reachable('C', 'A', initial[1])
    assert reachable('B', 'B', initial[1])
    checks.append('Dependency is directional and includes self-dependency')

    mapping = ['A', 'B', 'C']
    old_b_position = 1
    mapping.insert(1, 'X')
    assert mapping[old_b_position] != 'B'
    assert mapping[old_b_position + 1] == 'B'
    checks.append('LI/GI lesson: insertion shifts positional identifiers')

    for index, description in enumerate(checks, 1):
        print(f'PASS {index:02}: {description}')
    print(f'PASS: {len(checks)} learning checks')
    print('Scope: no complete COT/LOT, network, original GCE, or Maya integration.')


if __name__ == '__main__':
    demo()
