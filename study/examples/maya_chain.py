"""Run in Maya Script Editor's Python tab. Not verified in a live Maya session.

Creates six uniquely named network nodes; never clears the current scene.
This demonstrates Figure 2's DG semantics, not concurrent network collaboration.
"""

import maya.cmds as cmds


def make_chain(prefix):
    nodes = [cmds.createNode('network', name=prefix + '_' + letter + '#')
             for letter in ('A', 'B', 'C')]
    for node in nodes:
        cmds.addAttr(node, longName='v', attributeType='double', defaultValue=1.0,
                     disconnectBehaviour=2)
    cmds.connectAttr(nodes[0] + '.v', nodes[1] + '.v')
    cmds.connectAttr(nodes[1] + '.v', nodes[2] + '.v')
    return nodes


def values(nodes):
    return [cmds.getAttr(node + '.v') for node in nodes]


def disconnect_keep(source, target):
    # Explicitly preserve the paper's DC semantics across Maya evaluation behavior.
    previous = cmds.getAttr(target + '.v')
    cmds.disconnectAttr(source + '.v', target + '.v')
    cmds.setAttr(target + '.v', previous)


first, second = make_chain('paperSite1'), make_chain('paperSite2')
assert values(first) == values(second) == [1.0, 1.0, 1.0]
cmds.setAttr(first[0] + '.v', 2.0)
assert values(first) == [2.0, 2.0, 2.0]
for nodes in (first, second):
    disconnect_keep(nodes[1], nodes[2])
    disconnect_keep(nodes[0], nodes[1])
cmds.setAttr(second[0] + '.v', 2.0)
print('Figure 2 site 1:', values(first), first)
print('Figure 2 site 2:', values(second), second)
assert values(first) == [2.0, 2.0, 2.0]
assert values(second) == [2.0, 1.0, 1.0]
print('PASS: two operation orders reproduce the Figure 2 divergence')
