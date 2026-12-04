"""Fixed-topology symbolic conditions and controls with missing assumptions."""
import hashlib
import json
from pathlib import Path
import sys

from runtime import ROOT, z3


def queries():
    a,b,c,a1,b1,c1,w1,w2,bias,q = z3.Reals('a b c a1 b1 c1 w1 w2 bias q')
    values = dict(zip(['a','b','c','a1','b1','c1','w1','w2','bias','q'], [a,b,c,a1,b1,c1,w1,w2,bias,q]))
    old = w1*a+w2*b+bias
    new = w1*a1+w2*b1+bias
    delta = w1*(a1-a)+w2*(b1-b)
    pick = lambda control, low, high: z3.If(control<q,low,high)
    t0 = pick(c,a,b)
    branch_new = pick(c,a,b1)
    switched = pick(c1,a,b)
    ta, tb = w1*a1+w2*b+bias, w1*a+w2*b1+bias
    effects = z3.And(z3.Implies(ta!=old,new==ta), z3.Implies(tb!=old,new==tb))
    condition = z3.Or(w1*(a1-a)==0, w2*(b1-b)==0)
    pick_a, pick_b, pick_ab = pick(c,a1,b), pick(c,a,b1), pick(c,a1,b1)
    fixed_effects = z3.And(z3.Implies(pick_a!=t0,pick_ab==pick_a), z3.Implies(pick_b!=t0,pick_ab==pick_b))
    control_final = pick(c1,a1,b)
    control_effects = z3.And(z3.Implies(pick_a!=t0,control_final==pick_a), z3.Implies(switched!=t0,control_final==switched))
    rows = [
        ('r2_affine_guard', z3.And(delta==0,old!=new), 'unsat', None),
        ('r2_affine_without_guard', old!=new, 'sat', 'affine_unbind'),
        ('r2_inactive_branch_guard', z3.And(c<q,t0!=branch_new), 'unsat', None),
        ('r2_inactive_without_guard', t0!=branch_new, 'sat', 'inactive_unbind'),
        ('r2_equal_branches_guard', z3.And(a==b,t0!=switched), 'unsat', None),
        ('r2_equal_without_guard', t0!=switched, 'sat', 'control_unbind'),
        ('r3_affine_condition_equivalence', z3.Xor(effects,condition), 'unsat', None),
        ('r3_affine_without_effect_guard', z3.Not(effects), 'sat', 'affine_two_ops'),
        ('r3_fixed_select_effects', z3.Not(fixed_effects), 'unsat', None),
        ('r3_changed_control_counterexample', z3.Not(control_effects), 'sat', 'select_control'),
    ]
    return values, rows


def witness_case(kind, model, variables):
    # Only the outer verification layer imports SR2 helpers/reference.
    sys.path.insert(0, str(ROOT/'experiments/semantic-v2'))
    from corpus import affine,node,op,select
    data = {k:model.eval(v,model_completion=True).as_fraction() for k,v in variables.items()}
    if kind.startswith('affine'):
        state = {'a':node(data['a']),'b':node(data['b']),
                 't':node(expr=affine(('a',data['w1']),('b',data['w2']),bias=data['bias']))}
        operations = [op('a',x=data['a1']),op('b',x=data['b1'])] if kind=='affine_two_ops' else [op('t',expr=None),{'base':0,'writes':{'a':{'x':data['a1']},'b':{'x':data['b1']}}}]
    else:
        state = {'a':node(data['a']),'b':node(data['b']),'c':node(data['c']),
                 't':node(expr=select(threshold=data['q']))}
        if kind=='inactive_unbind':
            operations=[op('t',expr=None),op('b',x=data['b1'])]
        elif kind=='control_unbind':
            operations=[op('t',expr=None),op('c',x=data['c1'])]
        else:
            operations=[op('a',x=data['a1']),op('c',x=data['c1'])]
    return dict(initial=state,history=[],operations=operations), data


def main():
    out = ROOT/'results/semantic-smt/2026-11-25/symbolic'
    out.mkdir(parents=True,exist_ok=False)
    variables, rows = queries()
    # Serialize all assertions before any check, including expected outcomes.
    for name, formula, expected, kind in rows:
        solver=z3.Solver(); solver.set(timeout=5000,random_seed=0); solver.add(formula)
        (out/(name+'.smt2')).write_text(solver.to_smt2(),encoding='utf-8')
    (out/'queries.lock.json').write_text(json.dumps({name:dict(expected=expected,sha256=hashlib.sha256((out/(name+'.smt2')).read_bytes()).hexdigest()) for name,_,expected,_ in rows},indent=2)+'\n',encoding='utf-8')
    records=[]
    for name, formula, expected, kind in rows:
        solver=z3.Solver(); solver.set(timeout=5000,random_seed=0); solver.add(formula)
        result=solver.check()
        record=dict(name=name,expected=expected,result=str(result))
        if result==z3.unknown:
            record['reason_unknown']=solver.reason_unknown()
        if result==z3.sat:
            case, model_values=witness_case(kind,solver.model(),variables)
            from codec import encode
            import reference
            replay=reference.assess(case['initial'],case['history'],case['operations'])
            record.update(model=model_values,case=case,reference_status=replay['status'],reference_witness=replay.get('witness'))
            assert replay['status']=='CONFLICT', record
        records.append(record)
        print(name,str(result),flush=True)
        assert str(result)==expected, record
    sys.path.insert(0,str(ROOT/'experiments/semantic-v2'))
    from codec import encode
    (out/'results.json').write_text(encode(dict(z3=z3.get_full_version(),queries=records,
        scope='Fixed-topology parameterized real arithmetic queries; not arbitrary graph proof or novelty'))+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
