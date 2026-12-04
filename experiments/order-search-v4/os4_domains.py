"""Binding-point domains with committed-head and atomic-field restrictions."""
from fractions import Fraction
from itertools import product
from os4_support import bs2,references,normalize,closure

VALUE_CAP=64
PRODUCT_CAP=4096


class Decline(Exception):pass


def domains(q,necessary,plan,use_head,use_atomic):
    mode='values'
    events=q['history']+q['proposals'];names={e['id']:e for e in events}
    work=dict(nodes=0,expressions=0,products=0,history_steps=0,history_nodes=0);analyses=[];head=None
    if not necessary:return None,analyses,work
    relation=closure(plan,[]);h=len(q['history']);positions={e['id']:i for i,e in enumerate(events)}
    committed=all(relation[i]&((1<<i)-1)==(1<<i)-1 for i in range(h)) and all(relation[i]&((1<<h)-1)==(1<<h)-1 for i in range(h,len(events)))
    for n in necessary:
        target=n['target'];assignment=Fraction(names[n['before']]['writes'][target]['x'])
        binder=names[n['after']];expr=normalize(binder['writes'][target]['expr']);memo={};active=set()
        head_used=bool(use_head and h and committed and positions[binder['id']]>=h)
        if head_used and head is None:
            evaluation=bs2.model.new_work();head=bs2.model.hc.kernel.evaluate(q['initial'],{},evaluation)
            for event in q['history']:head=bs2.model.hc.step(head,event,evaluation);work['history_steps']+=1
            work['history_nodes']+=evaluation['nodes_evaluated']
        initial=head if head_used else q['initial'];possible=q['proposals'] if head_used else events
        condition=dict(head_used=head_used,head_eligible=committed and positions[binder['id']]>=h,atomic_used=use_atomic,head=head if head_used else None)
        def union(parts):
            values=set().union(*parts)
            if len(values)>VALUE_CAP:raise Decline('value_cap')
            return values
        def expression(e):
            work['expressions']+=1
            inputs={source:node(source) for source in references(e)}
            if e['kind']=='select':
                c=inputs[e['control']];lo,hi=min(c),max(c)
                branches=[]
                if lo<e['threshold']:branches.append(inputs[e['low']])
                if hi>=e['threshold']:branches.append(inputs[e['high']])
                return union(branches)
            choices=[inputs[source] for source,weight in e['terms']];size=1
            for c in choices:size*=len(c)
            if size>PRODUCT_CAP:raise Decline('product_cap')
            work['products']+=size
            values={e['bias']+sum(weight*x for (_,weight),x in zip(e['terms'],xs)) for xs in product(*choices)}
            if len(values)>VALUE_CAP:raise Decline('value_cap')
            return values
        def node(source):
            if source==target:raise Decline('target_in_union_dependencies')
            if source in active:raise Decline('union_definition_cycle')
            if source in memo:return memo[source]
            active.add(source);work['nodes']+=1;row=initial[source]
            constants=[Fraction(row['x'])] if row['expr'] is None else []
            definitions=[normalize(row['expr'])] if row['expr'] is not None else []
            for event in possible:
                patch=event['writes'].get(source,{})
                if 'x' in patch:constants.append(Fraction(patch['x']))
                if patch.get('expr') is not None:definitions.append(normalize(patch['expr']))
            forced=binder['writes'].get(source,{}) if use_atomic else {}
            if 'x' in forced:
                constants=[Fraction(forced['x'])];definitions=[]
            elif 'expr' in forced:
                if forced['expr'] is None:definitions=[]
                else:constants=[];definitions=[normalize(forced['expr'])]
            parts=[{x} for x in constants]
            parts.extend(expression(e) for e in definitions)
            if not parts:raise Decline('no_domain')
            result=union(parts);active.remove(source);memo[source]=result;return result
        try:
            result=expression(expr)
            contains=assignment in result
            row=dict(necessary=n,mode=mode,assignment=assignment,definition=expr,domain=sorted(result),
                     nodes={s:sorted(v) for s,v in sorted(memo.items())},excluded=not contains,condition=condition)
            analyses.append(row)
            if not contains:
                return dict(kind='conditioned_binding_entry_exclusion',**row),analyses,work
        except Decline as exc:analyses.append(dict(necessary=n,mode=mode,decline=str(exc),condition=condition))
    return None,analyses,work
