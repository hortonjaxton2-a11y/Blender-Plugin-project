"""Exploratory policy comparison, not a change to frozen SR2 or its scores."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'experiments/semantic-v2'))
from codec import encode
from corpus import affine, case, node, op, select
import reference


def reactive(item):
    """Same execution semantics; protect explicit values/definitions and freezes.

    All derived non-frozen values are allowed to react to merged inputs.
    This intentionally reuses only the full interpreter for a policy sensitivity
    experiment; it is not advertised as another independent implementation.
    """
    work=dict(nodes_evaluated=0,state_evaluations=0)
    base=reference.settle(item['initial'],work)
    operations=item['operations']
    standalone=[reference.apply(base,o,work) for o in operations]
    requirements=[]
    for operation,alone in zip(operations,standalone):
        fields=[]
        for key,patch in operation['writes'].items():
            fields.extend((key,f,alone[key][f]) for f in patch)
            if 'expr' in patch and patch['expr'] is None:
                fields.append((key,'x',alone[key]['x']))
        requirements.extend(fields)
    first=None
    for order in permutations(operations):
        current=base
        try:
            for operation in order:
                current=reference.apply(current,operation,work)
        except ValueError:
            return dict(status='CONFLICT',reason='illegal_order')
        if any(current[k][f]!=v for k,f,v in requirements):
            return dict(status='CONFLICT',reason='explicit_or_freeze_effect_lost')
        if first is not None and current!=first:
            return dict(status='CONFLICT',reason='order_dependent_state')
        first=current
    return dict(status='SAFE',state=first)


def main():
    out=ROOT/'results/semantic-smt/2026-11-25/effect-sensitivity'
    out.mkdir(parents=True,exist_ok=False)
    summed={'a':node(0),'b':node(0),'t':node(expr=affine(('a',1),('b',1)))}
    linked={'a':node(1),'t':node(expr=affine(('a',1)))}
    free={k:node() for k in 'abc'}
    rows=[
        (case('two_reactive_inputs',summed,[op('a',x=1),op('b',x=1)]),'CONFLICT','SAFE'),
        (case('reactive_control_activation',{'a':node(),'t':node(expr=affine(('a',0)))},[op('a',x=3),op('t',expr=affine(('a',1)))]),'CONFLICT','SAFE'),
        (case('bare_unbind',linked,[op('t',expr=None),op('a',x=2)]),'CONFLICT','CONFLICT'),
        (case('captured_freeze',linked,[op('t',expr=None,x=1),op('a',x=2)]),'CONFLICT','SAFE'),
        (case('different_explicit_values',free,[op('a',x=1),op('a',x=2)]),'CONFLICT','CONFLICT'),
        (case('three_way_cycle',free,[op(k,expr=affine((s,0))) for k,s in zip('abc','bca')]),'CONFLICT','CONFLICT'),
        (case('different_definitions_same_number',free,[op('a',expr=affine(('b',0))),op('a',expr=affine(('c',0)))]),'CONFLICT','CONFLICT'),
        (case('inactive_independent',{'a':node(1),'b':node(2),'c':node(-1),'t':node(expr=select())},[op('a',x=3),op('b',x=4)]),'SAFE','SAFE'),
    ]
    (out/'inputs.json').write_text(encode([dict(case=item,expected_snapshot=s,expected_reactive=r) for item,s,r in rows])+'\n',encoding='utf-8')
    results=[]
    for item,s,r in rows:
        snapshot=reference.assess(item['initial'],[],item['operations'])
        alternate=reactive(item)
        record=dict(name=item['name'],snapshot=snapshot,reactive=alternate)
        results.append(record)
        assert snapshot['status']==s and alternate['status']==r, record
        print(item['name'],s,'->',r,flush=True)
    (out/'results.json').write_text(encode(dict(scope='Exploratory effect-policy sensitivity; no production or frozen-contract change',cases=results))+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
