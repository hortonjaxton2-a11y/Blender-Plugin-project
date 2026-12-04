from copy import deepcopy

from corpus import node,event,affine,coordination_cases

MEMBERS=['alice','bob','charlie']


def scenarios():
    summed={'a':node(),'b':node(),'t':node(expr=dict(kind='affine',terms=[['a',1],['b',1]],bias=0)),'z':node()}
    sum_ops=[event('p0','a',x=1),event('p1','b',client='bob',x=1)]
    binding=coordination_cases()[0]
    cycle=coordination_cases()[1]
    conflicting=coordination_cases()[2]
    linked={'a':node(1),'t':node(expr=affine('a')),'z':node()}
    rows=[
        dict(name='reactive_sum',initial=summed,incoming=sum_ops,fault='fragment',expected='COMMITTED',mode='DIRECT'),
        dict(binding,name='binding_order_replayed',fault='reorder',expected='COMMITTED',mode='ORDERED'),
        dict(cycle,name='cycle_avoided_each_step',fault='normal',expected='COMMITTED',mode='ORDERED'),
        dict(conflicting,name='contradictory_values_retained',fault='normal',expected='ABORTED',mode=None),
        dict(name='frozen_value_reconnect',initial=linked,incoming=[event('p0','a',x=2),event('p1','t',client='bob',expr=None,x=1)],
             fault='reconnect',expected='COMMITTED',mode='DIRECT'),
        dict(binding,name='prepare_timeout',fault='timeout',expected='ABORTED',mode='ORDERED'),
        dict(binding,name='stale_ready_digest',fault='stale_ack',expected='COMMITTED',mode='ORDERED'),
        dict(name='late_proposal_retained',initial=summed,incoming=sum_ops,fault='late',expected='COMMITTED',mode='DIRECT',late=event('late','z',x=9)),
    ]
    return deepcopy(rows)
