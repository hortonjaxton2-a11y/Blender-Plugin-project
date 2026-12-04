"""Independent finite HC2 state constraints. No candidate or oracle imports."""
from copy import deepcopy
from fractions import Fraction
from itertools import permutations
from time import perf_counter_ns
from solver_env import z3

CONTRACT='HC2-S1-same-value-binding-v1'
LIMIT=5


class Decision(Exception):
    def __init__(self,status,reason):self.status,self.reason=status,reason


class Outside(ValueError):pass


def number(value):
    if type(value) not in (int,Fraction):raise Outside('only exact rational input')
    return Fraction(value)


def constant(value):
    f=number(value);return z3.RealVal(f'{f.numerator}/{f.denominator}')


def context(history,proposals,edges):
    """Independent envelope validation and explicit generation-view reconstruction."""
    events=history+proposals;lookup={};positions={}
    for i,event in enumerate(events):
        status='INVALID_HISTORY' if i<len(history) else 'INVALID'
        if not isinstance(event,dict) or set(event)!={'id','client','base','parent','writes'}:raise Decision(status,'envelope fields')
        if any(not isinstance(event[k],str) or not event[k] for k in ('id','client')):raise Decision(status,'identity')
        if event['id'] in lookup or type(event['base']) is not int or event['base']<0 or not isinstance(event['writes'],dict):raise Decision(status,'id/base/writes')
        if event['parent'] is not None and not isinstance(event['parent'],str):raise Decision(status,'parent type')
        if i<len(history) and (event['base']>i or (event['parent'] is not None and event['parent'] not in lookup)):raise Decision(status,'non-prefix history')
        lookup[event['id']]=event;positions[event['id']]=i
    views={}
    for event in events:
        status='INVALID_HISTORY' if positions[event['id']]<len(history) else 'INVALID'
        if event['base']>len(history):raise Decision('WAIT','missing server prefix')
        prefix=[e['id'] for e in history[:event['base']]];ancestors=[];visited={event['id']};parent=event['parent']
        while parent is not None:
            if parent not in lookup:raise Decision('WAIT','missing local predecessor')
            if parent in visited:raise Decision(status,'parent cycle')
            prior=lookup[parent];visited.add(parent)
            if prior['client']!=event['client'] or prior['base']>event['base']:raise Decision(status,'parent identity/base')
            if parent in prefix:break
            ancestors.append(parent);parent=prior['parent']
        views[event['id']]=prefix+ancestors[::-1]
    predecessors={key:set(value) for key,value in views.items()};historical={e['id'] for e in history}
    for edge in edges:
        if not isinstance(edge,(list,tuple)) or len(edge)!=2 or any(not isinstance(k,str) or k not in lookup for k in edge):raise Decision('INVALID_SCHEDULE','schedule endpoint')
        a,b=edge
        if a not in historical and b in historical:raise Decision('INVALID_SCHEDULE','proposal before committed history')
        predecessors[b].add(a)
    remaining=set(lookup);done=set()
    while remaining:
        ready={name for name in remaining if predecessors[name]<=done}
        if not ready:raise Decision('UNSCHEDULABLE','cyclic execution constraints')
        remaining-=ready;done|=ready
    return events,lookup,views,predecessors


def normalized_definition(expr):
    if expr is None:return None,[]
    if not isinstance(expr,dict):raise Outside('definition type')
    if expr.get('kind')=='affine' and set(expr)=={'kind','terms','bias'}:
        terms=expr['terms']
        if not isinstance(terms,(list,tuple)) or len(terms) not in (1,2) or any(not isinstance(t,(list,tuple)) or len(t)!=2 for t in terms):raise Outside('affine arity')
        if any(not isinstance(t[0],str) for t in terms):raise Outside('reference type')
        refs=[t[0] for t in terms]
        if len(set(refs))!=len(refs):raise ValueError('duplicate affine source')
        return dict(kind='affine',terms=[[s,number(w)] for s,w in terms],bias=number(expr['bias'])),refs
    if expr.get('kind')=='select' and set(expr)=={'kind','control','threshold','low','high'}:
        refs=[expr[k] for k in ['control','low','high']]
        if any(not isinstance(k,str) for k in refs):raise Outside('reference type')
        return dict(kind='select',control=refs[0],low=refs[1],high=refs[2],threshold=number(expr['threshold'])),refs
    raise Outside('definition fields')


class Encoding:
    def __init__(self):self.constraints=[];self.states=0;self.nodes=0;self.orders=0

    def state(self,rows):
        definitions={};refs={}
        for key,row in rows.items():
            if not isinstance(key,str) or not key or not isinstance(row,dict) or set(row)!={'x','expr'}:raise Outside('state fields')
            definitions[key],refs[key]=normalized_definition(row['expr'])
            if any(name not in rows for name in refs[key]):raise ValueError('missing dependency')
        active=set();finished=set()
        def visit(key):
            if key in active:raise ValueError('definition cycle')
            if key in finished:return
            active.add(key)
            for parent in refs[key]:visit(parent)
            active.remove(key);finished.add(key)
        for key in rows:visit(key)
        values={key:z3.Real(f's{self.states}_n{i}') for i,key in enumerate(sorted(rows))}
        self.states+=1;self.nodes+=len(rows)
        for key,row in rows.items():
            expr=definitions[key]
            if expr is None:rhs=row['x']
            elif expr['kind']=='affine':rhs=constant(expr['bias'])+z3.Sum([constant(w)*values[s] for s,w in expr['terms']])
            else:rhs=z3.If(values[expr['control']]<constant(expr['threshold']),values[expr['low']],values[expr['high']])
            self.constraints.append(values[key]==rhs)
        return {key:dict(x=values[key],expr=definitions[key]) for key in rows}

    def initial(self,raw):
        if not isinstance(raw,dict):raise Outside('state type')
        rows={}
        for key,row in raw.items():
            if not isinstance(row,dict) or set(row)!={'x','expr'}:raise Outside('state fields')
            rows[key]=dict(x=constant(row['x']),expr=row['expr'])
        return self.state(rows)

    def step(self,before,event):
        if not event['writes']:raise ValueError('empty writes')
        rows={key:dict(x=row['x'],expr=row['expr']) for key,row in before.items()}
        for key,patch in event['writes'].items():
            if key not in rows or not patch:raise ValueError('missing target/empty patch')
            if not isinstance(patch,dict):raise Outside('patch type')
            definition=patch.get('expr',before[key]['expr'])
            if 'x' in patch and definition is not None:raise ValueError('assignment to bound target')
            if 'expr' in patch and definition is None and before[key]['expr'] is not None and 'x' not in patch:raise ValueError('uncaptured unbind')
            if set(patch)-{'x','expr'}:raise Outside('patch fields')
            if 'x' in patch:rows[key]['x']=constant(patch['x'])
            if 'expr' in patch:rows[key]['expr']=patch['expr']
        return self.state(rows)

    def generate(self,initial,events,lookup,views,history_size):
        effects={}
        for i,event in enumerate(events):
            try:
                state=self.initial(initial)
                for name in views[event['id']]:state=self.step(state,lookup[name])
                after=self.step(state,event)
                effects[event['id']]={key:{field:after[key][field] for field in patch} for key,patch in event['writes'].items()}
            except Outside:raise
            except ValueError as exc:raise Decision('INVALID_HISTORY' if i<history_size else 'INVALID',dict(event=event['id'],reason=str(exc))) from exc
        return effects

    def expand(self,initial,events,views,pred,effects):
        bad=[];labels=[];seen={};final=None;ids={e['id'] for e in events}
        for order in permutations(events):
            positions={e['id']:i for i,e in enumerate(order)}
            if any(positions[p]>=positions[e['id']] for e in order for p in pred[e['id']] if p in ids):continue
            self.orders+=1;state=self.initial(initial);done=[]
            def violation(clause,kind,**details):
                bad.append(clause if isinstance(clause,z3.BoolRef) else z3.BoolVal(clause))
                labels.append(dict(kind=kind,order=[e['id'] for e in order],prefix=[e['id'] for e in done],**details))
            for event in order:
                before=state;old_ids={e['id'] for e in done}
                try:state=self.step(state,event)
                except Outside:raise
                except ValueError as exc:
                    violation(True,'illegal_prefix',next_id=event['id'],reason=str(exc));break
                done.append(event)
                for owner in done:
                    for target,fields in effects[owner['id']].items():
                        for field,value in fields.items():
                            overridden=False
                            for later in done:
                                patch=later['writes'].get(target,{})
                                if owner['id'] in views[later['id']] and (field in patch or (field=='x' and patch.get('expr') is not None)):
                                    overridden=True;break
                            if overridden:continue
                            ordinary=field=='x' and 'expr' not in owner['writes'][target]
                            if ordinary and state[target]['expr'] is not None:
                                if before[target]['expr'] is None and owner['id'] in old_ids:
                                    violation(state[target]['x']!=value,'binding_entry',owner=owner['id'],target=target)
                            else:violation(state[target][field]!=value,'active_effect',owner=owner['id'],target=target,field=field)
                subset=frozenset(e['id'] for e in done)
                if subset in seen:
                    for key in state:
                        violation(state[key]['x']!=seen[subset][key]['x'],'subset_value',target=key)
                        violation(state[key]['expr']!=seen[subset][key]['expr'],'subset_definition',target=key)
                else:seen[subset]=state
            else:final=state
        return z3.Or(bad),bad,labels,final


def materialize(model,state):
    return {key:dict(x=model.eval(row['x'],model_completion=True).as_fraction(),expr=deepcopy(row['expr'])) for key,row in state.items()}


def assess(initial,history,proposals,edges=(),capture=False):
    start=perf_counter_ns();encoding=Encoding();checks=[];formulas={};solver_time=0;build_end=None
    def answer(status,**extra):
        end=perf_counter_ns()
        return dict(status=status,checks=checks,states=encoding.states,nodes=encoding.nodes,orders=encoding.orders,
                    constraints=len(encoding.constraints),solver_ns=solver_time,
                    build_ns=(build_end if build_end is not None else end)-start,total_ns=end-start,
                    **({'formulas':formulas} if capture else {}),**extra)
    if len(history)+len(proposals)>LIMIT:return answer('UNKNOWN',reason='five-event bound',solver_status='not_called')
    try:
        events,lookup,views,pred=context(history,proposals,edges)
        encoding.initial(initial)
        effects=encoding.generate(initial,events,lookup,views,len(history))
        old=encoding.expand(initial,history,views,pred,effects)
        full=encoding.expand(initial,events,views,pred,effects)
        solver=z3.Solver();solver.set(timeout=5000,random_seed=0);solver.add(encoding.constraints)
        build_end=perf_counter_ns()
        def check(stage,condition=None):
            nonlocal solver_time
            solver.push()
            if condition is not None:solver.add(condition)
            if capture:formulas[stage]=solver.to_smt2()
            then=perf_counter_ns();result=solver.check();elapsed=perf_counter_ns()-then;solver_time+=elapsed
            info=dict(stage=stage,result=str(result),ns=elapsed)
            if result==z3.unknown:info['reason_unknown']=solver.reason_unknown()
            checks.append(info)
            m=solver.model() if result==z3.sat else None;solver.pop()
            return result,m
        feasible,witness=check('states_feasible')
        if feasible!=z3.sat:return answer('UNKNOWN',reason='state constraints not established SAT')
        for stage,expanded,status in [('history_counterexample',old,'INVALID_HISTORY'),('full_counterexample',full,'CONFLICT')]:
            result,m=check(stage,expanded[0])
            if result==z3.unknown:return answer('UNKNOWN',reason='solver unknown')
            if result==z3.sat:
                i=next(i for i,clause in enumerate(expanded[1]) if z3.is_true(m.eval(clause,model_completion=True)))
                return answer(status,witness=expanded[2][i],solver_status='sat')
        if full[3] is None:return answer('UNSCHEDULABLE',solver_status='unsat')
        return answer('SAFE',state=materialize(witness,full[3]),contexts=views,solver_status='unsat')
    except Decision as exc:return answer(exc.status,reason=exc.reason,solver_status='not_called')
    except Outside as exc:return answer('UNKNOWN',reason=str(exc),solver_status='not_called')
    except ValueError as exc:return answer('INVALID_HISTORY',reason=str(exc),solver_status='not_called')
