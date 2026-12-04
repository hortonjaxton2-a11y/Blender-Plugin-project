"""Binding-graph structural layer used by the M0 experiments.

Ported from the teaching example study/examples/study_demo.py, with the same
scope: single attribute per node, at most one input edge per node, values are
not modelled here (this file is only about structure).

Operation tuples: ("CR", node) ("DL", node) ("CN", src, dst) ("DC", src, dst)
("UP", node) is accepted and ignored for structure.
"""

from __future__ import annotations


def net_difference(operations):
    """Algorithm 1: accumulate a valid, context-aligned structural sequence."""
    removed_nodes, removed_edges, added_nodes, added_edges = set(), set(), set(), set()
    for op in operations:
        kind = op[0]
        if kind == "CR":
            added_nodes.add(op[1])
        elif kind == "DL":
            node = op[1]
            if node in added_nodes:
                added_nodes.remove(node)
            else:
                removed_nodes.add(node)
        elif kind == "CN":
            edge = (op[1], op[2])
            if edge in removed_edges:
                removed_edges.remove(edge)
            else:
                added_edges.add(edge)
        elif kind == "DC":
            edge = (op[1], op[2])
            if edge in added_edges:
                added_edges.remove(edge)
            else:
                removed_edges.add(edge)
        elif kind == "UP":
            continue
        else:
            raise ValueError("unknown operation: %r" % (op,))
    return removed_nodes, removed_edges, added_nodes, added_edges


def historical_exists(node, current_nodes, difference):
    removed_nodes, _removed_edges, added_nodes, _added_edges = difference
    return node in removed_nodes or (node in current_nodes and node not in added_nodes)


def historical_parent(target, current_parents, difference):
    """Return the historical input node of target, or None."""
    _removed_nodes, removed_edges, _added_nodes, added_edges = difference
    current = current_parents.get(target)
    if current is not None and (current, target) not in added_edges:
        return current
    for source, dst in removed_edges:
        if dst == target:
            return source
    return None


def prior_reachable(source, target, current_nodes, current_parents, difference):
    """Algorithms 8/9 idea: query history without materialising the old graph."""
    if not historical_exists(source, current_nodes, difference):
        return False
    if not historical_exists(target, current_nodes, difference):
        return False
    visited = set()
    node = target
    while node is not None and node not in visited:
        if node == source:
            return True
        visited.add(node)
        node = historical_parent(node, current_parents, difference)
    return False
