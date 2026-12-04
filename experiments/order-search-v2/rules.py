"""Conservative final-cycle, sole-binding order, and invariant-entry evidence."""
from fractions import Fraction
from os2_support import bs2,normalize


def references(expr):
    if expr is None:return []
    if expr['kind']=='affine':return [s for s,w in expr['terms']]
    return [expr[k] for k in ['control','low','high']]


def evidence(q,plan):
    events=plan['events'];definitions={};written=set()
    for i,event in enumerate(events):
        for target,patch in event['writes'].items():
            if 'expr' not in patch:continue
            written.add(target)
            if not any(i in plan['sequences'][j] and 'expr' in later['writes'].get(target,{}) for j,later in enumerate(events)):
                definitions.setdefault(target,[]).append(normalize(patch['expr']))
    fixed={}
    for target,row in q['initial'].items():
        if target not in written:fixed[target]=normalize(row['expr'])
        elif target in definitions and all(d==definitions[target][0] for d in definitions[target]):fixed[target]=definitions[target][0]
    visited=set();stack=[]
    def visit(target):
        if target in stack:return stack[stack.index(target):]+[target]
        if target in visited or target not in fixed:return None
        stack.append(target)
        for source in references(fixed[target]):
            found=visit(source)
            if found:return found
        stack.pop();visited.add(target)
        return None
    for target in sorted(fixed):
        cycle=visit(target)
        if cycle:return dict(kind='forced_definition_cycle',cycle=cycle,definitions={k:fixed[k] for k in cycle[:-1]}),[]
    necessary=[];invariant_values=None
    for target,row in sorted(q['initial'].items()):
        if row['expr'] is not None:continue
        touching=[(i,e,e['writes'][target]) for i,e in enumerate(events) if target in e['writes']]
        if len(touching)!=2:continue
        assignments=[r for r in touching if set(r[2])=={'x'}]
        bindings=[r for r in touching if set(r[2])=={'expr'} and r[2]['expr'] is not None]
        if len(assignments)!=1 or len(bindings)!=1:continue
        ai,a,ap=assignments[0];bi,b,bp=bindings[0]
        if ai in plan['sequences'][bi] or bi in plan['sequences'][ai]:continue
        necessary.append(dict(kind='sole_assignment_before_binding',target=target,before=a['id'],after=b['id']))
        expr=normalize(bp['expr']);inputs=set();pending=references(expr).copy()
        while pending:
            source=pending.pop()
            if source in inputs:continue
            inputs.add(source);pending.extend(references(q['initial'][source]['expr']))
        if target in inputs or any(set(e['writes'])&inputs for e in events):continue
        if invariant_values is None:invariant_values=bs2.model.hc.kernel.evaluate(q['initial'],{},bs2.model.new_work())
        if expr['kind']=='affine':value=expr['bias']+sum(w*invariant_values[s]['x'] for s,w in expr['terms'])
        else:value=invariant_values[expr['low'] if invariant_values[expr['control']]['x']<expr['threshold'] else expr['high']]['x']
        if value!=ap['x']:
            return dict(kind='invariant_binding_entry_mismatch',target=target,assign_id=a['id'],bind_id=b['id'],sources=sorted(inputs),
                        assignment=Fraction(ap['x']),entry=value,definition=expr),necessary
    return None,necessary
