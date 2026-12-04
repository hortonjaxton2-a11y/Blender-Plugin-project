"""RR1 complete permutation oracle; reuses only the frozen full interpreter."""
from copy import deepcopy
import importlib.util
from itertools import permutations
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('rr_full_kernel',ROOT/'experiments/semantic-v2/reference.py')
kernel=importlib.util.module_from_spec(spec)
spec.loader.exec_module(kernel)


def capture(base, operation):
    result=deepcopy(operation)
    for key,patch in result.get('writes',{}).items():
        if key in base and patch.get('expr',True) is None and base[key]['expr'] is not None and 'x' not in patch:
            patch['x']=base[key]['x']
    return result


def step(state, operation, work):
    for key,patch in operation.get('writes',{}).items():
        if key not in state:
            continue
        if patch.get('expr',True) is None and state[key]['expr'] is not None and 'x' not in patch:
            raise ValueError('uncaptured unbind')
        final_definition=patch.get('expr',state[key]['expr'])
        if 'x' in patch and final_definition is not None:
            raise ValueError('explicit x requires a free target')
    return kernel.apply(state,operation,work)


def prepare(initial,history,operations):
    work=dict(nodes_evaluated=0,state_evaluations=0)
    state=kernel.settle(initial,work)
    prepared=[]
    for i,operation in enumerate(history):
        if type(operation.get('base')) is not int or operation['base']!=i:
            raise kernel.Unsupported('prefix context')
        normalized=capture(state,operation)
        state=step(state,normalized,work)
        prepared.append(normalized)
    return prepared,[capture(state,o) for o in operations]


def assess(initial,history,operations,precedence=()):
    work=dict(nodes_evaluated=0,state_evaluations=0,permutations=0)
    if not 2<=len(operations)<=3 or any(type(o.get('base')) is not int or o['base']!=len(history) for o in operations):
        return dict(status='UNKNOWN',work=work)
    try:
        base=kernel.settle(initial,work)
        for i,o in enumerate(history):
            if type(o.get('base')) is not int or o['base']!=i:
                raise kernel.Unsupported('prefix context')
            base=step(base,o,work)
        alone=[step(base,o,work) for o in operations]
    except kernel.Unsupported as exc:
        return dict(status='UNKNOWN',witness=str(exc),work=work)
    except ValueError as exc:
        return dict(status='INVALID',witness=str(exc),work=work)
    required=[]
    for op,after in zip(operations,alone):
        for key,patch in op['writes'].items():
            required.extend((key,field,deepcopy(after[key][field])) for field in patch)
    first=None
    for order in permutations(range(len(operations))):
        if any(order.index(a)>order.index(b) for a,b in precedence):
            continue
        work['permutations']+=1
        current=base
        try:
            for i in order:
                current=step(current,operations[i],work)
        except ValueError as exc:
            return dict(status='CONFLICT',witness=dict(kind='illegal_prefix',order=order,detail=str(exc)),work=work)
        for key,field,value in required:
            if current[key][field]!=value:
                return dict(status='CONFLICT',witness=dict(kind='explicit_effect_lost',order=order,object=key,field=field),work=work)
        if first is not None and current!=first:
            return dict(status='CONFLICT',witness=dict(kind='order_difference',order=order),work=work)
        first=current
    if first is None:
        return dict(status='UNKNOWN',witness='no permitted order',work=work)
    return dict(status='SAFE',state=first,work=work)
