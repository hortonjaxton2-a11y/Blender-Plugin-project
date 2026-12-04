"""RR1 no-cache subset exploration and bounded precedence search."""
from copy import deepcopy
import importlib.util
from itertools import combinations
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('rr_kahn_kernel',ROOT/'experiments/semantic-v2/detector.py')
kernel=importlib.util.module_from_spec(spec)
spec.loader.exec_module(kernel)


def capture(base,operation):
    copied=deepcopy(operation)
    for key,fields in copied.get('writes',{}).items():
        if key in base and 'expr' in fields and fields['expr'] is None and 'x' not in fields:
            if base[key]['expr'] is not None:
                fields.update(x=base[key]['x'])
    return copied


def step(state,operation,work):
    for key,fields in operation.get('writes',{}).items():
        if key in state:
            new_expr=fields.get('expr',state[key]['expr'])
            if new_expr is None and state[key]['expr'] is not None and 'expr' in fields and 'x' not in fields:
                raise ValueError('unbind must carry generation value')
            if 'x' in fields and new_expr is not None:
                raise ValueError('value and non-free definition')
    return kernel.execute(state,operation,{},work)


def prepare(initial,history,operations):
    work=kernel.new_work()
    state=kernel.evaluate(initial,{},work)
    prefix=[]
    for i,operation in enumerate(history):
        if type(operation.get('base')) is not int or operation['base']!=i:
            raise kernel.OutsideModel('prefix context')
        op=capture(state,operation)
        state=step(state,op,work)
        prefix.append(op)
    return prefix,[capture(state,o) for o in operations]


def assess(initial,history,operations,precedence=()):
    work=kernel.new_work()
    work.update(subsets=0,transitions=0)
    n=len(operations)
    if n not in (2,3) or any(type(o.get('base')) is not int or o['base']!=len(history) for o in operations):
        return dict(status='UNKNOWN',work=work)
    try:
        base=kernel.evaluate(initial,{},work)
        for i,op in enumerate(history):
            if type(op.get('base')) is not int or op['base']!=i:
                raise kernel.OutsideModel('prefix context')
            base=step(base,op,work)
        alone=[step(base,o,work) for o in operations]
    except kernel.OutsideModel as exc:
        return dict(status='UNKNOWN',witness=str(exc),work=work)
    except ValueError as exc:
        return dict(status='INVALID',witness=str(exc),work=work)
    required={}
    for operation,after in zip(operations,alone):
        for target,patch in operation['writes'].items():
            for field in patch:
                key=(target,field)
                expected=after[target][field]
                if key in required and required[key]!=expected:
                    return dict(status='CONFLICT',witness=dict(kind='competing_explicit_writes',object=target,field=field),work=work)
                required[key]=expected
    predecessors=[set(a for a,b in precedence if b==i) for i in range(n)]
    states={0:base}
    for mask in range(1<<n):
        if mask not in states:
            continue
        work['subsets']+=1
        for i,operation in enumerate(operations):
            if mask&(1<<i) or any(not mask&(1<<j) for j in predecessors[i]):
                continue
            work['transitions']+=1
            try:
                current=step(states[mask],operation,work)
            except ValueError as exc:
                return dict(status='CONFLICT',witness=dict(kind='illegal_prefix',executed_mask=mask,next_operation=i,detail=str(exc)),work=work)
            next_mask=mask|(1<<i)
            if next_mask in states and states[next_mask]!=current:
                return dict(status='CONFLICT',witness=dict(kind='nonunique_subset_state',mask=next_mask),work=work)
            states[next_mask]=current
    if (1<<n)-1 not in states:
        return dict(status='UNKNOWN',witness='cyclic precedence',work=work)
    final=states[(1<<n)-1]
    if any(final[k][f]!=value for (k,f),value in required.items()):
        return dict(status='CONFLICT',witness='final explicit effect lost',work=work)
    return dict(status='SAFE',state=final,work=work)


def coordinate(initial,history,operations):
    plain=assess(initial,history,operations)
    if plain['status']!='CONFLICT':
        return plain
    n=len(operations)
    edges=[(a,b) for a in range(n) for b in range(n) if a!=b]
    checked=0
    for count in range(1,len(edges)+1):
        for candidate in combinations(edges,count):
            checked+=1
            decision=assess(initial,history,operations,candidate)
            if decision['status']=='SAFE':
                return dict(status='COORDINATE',precedence=list(candidate),edge_count=count,
                            plans_checked=checked,state=decision['state'])
    return dict(status='UNRESOLVED',plans_checked=checked,witness=plain.get('witness'))
