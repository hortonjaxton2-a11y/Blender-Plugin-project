"""Directed cache safety checks, including hidden structural dependencies."""
from copy import deepcopy
from fractions import Fraction

from ib_support import engine,reference,equal
from trace_eval import TraceDetector


def validate_guards(stream):
    from run import MODES,factory,invoke
    records=[];initial=deepcopy(stream['initial']);q=deepcopy(stream['queries'][0])
    for mode in MODES[1:]:
        for kind in ['initial_marker','proposal_marker','returned_mutation','wrong_contract']:
            instance=factory(mode);state=deepcopy(initial);query=deepcopy(q)
            state['g0_a']['x']=Fraction(1,2);query['proposals'][0]['writes']['g0_a']['x']=Fraction(2,3)
            warm=invoke(mode,instance,state,query);assert warm['status']=='SAFE'
            if kind=='returned_mutation':warm['state']['g0_a']['x']=99
            if kind=='initial_marker':state['g0_a']['x']={'$q':[1,2]}
            if kind=='proposal_marker':query['proposals'][0]['writes']['g0_a']['x']={'$q':[2,3]}
            if kind=='wrong_contract':
                result=instance.query(state,query['history'],query['proposals'],query['edges'],query['epoch'],contract='bad')
                assert result['status']=='UNKNOWN';ref=None
            else:
                ref=reference.assess(state,query['history'],query['proposals'],query['edges'])
                result=invoke(mode,instance,state,query);assert equal(ref,result)
            records.append(dict(kind=kind,mode=mode,reference=ref,result=result,input_repr=repr((state,query))))
    detector=TraceDetector();ev=detector.evaluator;kernel=engine.hc.kernel
    cases=[]
    def add(name,mutate):
        state=deepcopy(initial);mutate(state);cases.append((name,state))
    add('base',lambda s:None)
    add('unselected_value',lambda s:s['g0_b'].update(x=97))
    add('activate_branch',lambda s:s['g0_gate'].update(x=5))
    add('missing_inactive',lambda s:s['g0_t']['expr'].update(high='absent'))
    add('zero_cycle',lambda s:s['g0_u'].update(expr=dict(kind='affine',terms=[['g0_z',0]],bias=1)))
    add('expr_equal_value',lambda s:s['g0_u']['expr'].update(terms=[['g0_t',0]],bias=Fraction(1,2)))
    add('raw_marker',lambda s:s['g0_a'].update(x={'$q':[1,2]}))
    def outcome(evaluate,state):
        try:return dict(status='value',state=evaluate(state,{},engine.new_work()))
        except (ValueError,TypeError) as exc:return dict(status=type(exc).__name__,message=str(exc))
    for name,state in cases:
        ref=outcome(kernel.evaluate,state);got=outcome(ev.evaluate,state)
        assert got==ref,(name,ref,got)
        records.append(dict(kind='kernel:'+name,reference=ref,result=got,input_repr=repr(state)))
    for i in range(70):
        state=deepcopy(initial);state['g0_u']['expr']['bias']=i
        assert outcome(ev.evaluate,state)==outcome(kernel.evaluate,state)
        assert len(ev.layouts)<=64
    records.append(dict(kind='layout_capacity',checks=70,layouts=len(ev.layouts),status='pass'))
    return records
