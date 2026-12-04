"""Conservative binding-entry domains, ignoring time and cross-source correlation."""
from fractions import Fraction
from itertools import product
from os3_support import references,normalize

VALUE_CAP=64
PRODUCT_CAP=4096


class Decline(Exception):pass


def domains(q,necessary,mode):
    assert mode in {'interval','values'}
    events=q['history']+q['proposals'];names={e['id']:e for e in events}
    work=dict(nodes=0,expressions=0,products=0);analyses=[]
    for n in necessary:
        target=n['target'];assignment=Fraction(names[n['before']]['writes'][target]['x'])
        expr=normalize(names[n['after']]['writes'][target]['expr']);memo={};active=set()
        def union(parts):
            if mode=='interval':return (min(p[0] for p in parts),max(p[1] for p in parts))
            values=set().union(*parts)
            if len(values)>VALUE_CAP:raise Decline('value_cap')
            return values
        def expression(e):
            work['expressions']+=1
            inputs={source:node(source) for source in references(e)}
            if e['kind']=='select':
                c=inputs[e['control']];lo,hi=(c[0],c[1]) if mode=='interval' else (min(c),max(c))
                branches=[]
                if lo<e['threshold']:branches.append(inputs[e['low']])
                if hi>=e['threshold']:branches.append(inputs[e['high']])
                return union(branches)
            if mode=='interval':
                low=high=e['bias']
                for source,weight in e['terms']:
                    a,b=inputs[source];low+=min(weight*a,weight*b);high+=max(weight*a,weight*b)
                return low,high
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
            active.add(source);work['nodes']+=1;row=q['initial'][source]
            constants=[Fraction(row['x'])] if row['expr'] is None else []
            definitions=[normalize(row['expr'])] if row['expr'] is not None else []
            for event in events:
                patch=event['writes'].get(source,{})
                if 'x' in patch:constants.append(Fraction(patch['x']))
                if patch.get('expr') is not None:definitions.append(normalize(patch['expr']))
            parts=[(x,x) if mode=='interval' else {x} for x in constants]
            parts.extend(expression(e) for e in definitions)
            if not parts:raise Decline('no_domain')
            result=union(parts);active.remove(source);memo[source]=result;return result
        try:
            result=expression(expr)
            contains=result[0]<=assignment<=result[1] if mode=='interval' else assignment in result
            row=dict(necessary=n,mode=mode,assignment=assignment,definition=expr,domain=list(result) if mode=='interval' else sorted(result),
                     nodes={s:list(v) if mode=='interval' else sorted(v) for s,v in sorted(memo.items())},excluded=not contains)
            analyses.append(row)
            if not contains:
                return dict(kind='variable_binding_entry_exclusion',**row),analyses,work
        except Decline as exc:analyses.append(dict(necessary=n,mode=mode,decline=str(exc)))
    return None,analyses,work
