from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'experiments/semantic-v2'))
from corpus import affine,case,node,op


def manual():
    pair={'a':node(0),'b':node(1)}
    linked={'a':node(1),'t':node(expr=affine(('a',1)))}
    free={k:node() for k in 'abc'}
    cycle=[op(k,expr=affine((s,0))) for k,s in zip('abc','bca')]
    prefix_graph={'a':node(),'b':node(expr=affine(('a',0))),'c':node()}
    prefix_ops=[op('c',expr=affine(('b',0))),op('a',expr=affine(('c',0))),op('b',expr=None)]
    rows=[
        ('sum_inputs',{'a':node(),'b':node(),'t':node(expr=affine(('a',1),('b',1)))},[op('a',x=1),op('b',x=1)],'SAFE'),
        ('control_activation',{'a':node(),'t':node(expr=affine(('a',0)))},[op('a',x=3),op('t',expr=affine(('a',1)))],'SAFE'),
        ('captured_unbind',linked,[op('t',expr=None),op('a',x=2)],'SAFE'),
        ('uncaptured_unbind',linked,[op('t',expr=None),op('a',x=2)],'INVALID'),
        ('value_with_binding',pair,[op('a',x=1,expr=affine(('b',1))),op('b',x=2)],'INVALID'),
        ('final_cycle',free,cycle,'CONFLICT'),
        ('valid_final_invalid_prefix',prefix_graph,prefix_ops,'CONFLICT'),
        ('value_before_matching_binding',pair,[op('a',x=1),op('a',expr=affine(('b',1)))],'CONFLICT'),
        ('value_before_different_binding',pair,[op('a',x=2),op('a',expr=affine(('b',1)))],'CONFLICT'),
        ('different_definitions',free,[op('a',expr=affine(('b',0))),op('a',expr=affine(('c',0)))],'CONFLICT'),
        ('competing_values',pair,[op('a',x=1),op('a',x=2)],'CONFLICT'),
        ('same_value',pair,[op('a',x=1),op('a',x=1)],'SAFE'),
        ('free_unbind_no_freeze',pair,[op('a',expr=None),op('a',x=5)],'SAFE'),
        ('three_independent',free,[op('a',x=1),op('b',x=2),op('c',x=3)],'SAFE'),
        ('missing_source',pair,[op('a',expr=affine(('missing',0))),op('b',x=3)],'INVALID'),
        ('float_unknown',pair,[op('a',x=0.5),op('b',x=3)],'UNKNOWN'),
    ]
    out=[]
    for name,state,operations,label in rows:
        item=case('rr_'+name,state,operations)
        item['expected_rr']=label
        item['normalize']=name!='uncaptured_unbind'
        if label=='CONFLICT':
            item['expected_edges']=1 if name in {'valid_final_invalid_prefix','value_before_matching_binding'} else None
        out.append(item)
    return out
