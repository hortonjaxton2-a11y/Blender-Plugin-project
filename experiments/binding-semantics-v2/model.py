"""HC2 subset detector; narrow effect-policy extension of the frozen HC1 engine."""
import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('bs2_subset_core',ROOT/'experiments/reuse-coordination-v1/engine.py')
core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
hc=core.hc
CONTRACT='HC2-S1-same-value-binding-v1'
core.CONTRACT=CONTRACT


def explore(initial,events,masks,effects,count,work):
    states={0:hc.kernel.evaluate(initial,{},work)}
    for done in range(1<<count):
        if done not in states:continue
        work['subsets']+=1
        for i in range(count):
            if done&(1<<i) or masks[i]&done!=masks[i]:continue
            work['transitions']+=1
            advanced=done|(1<<i);before=states[done]
            try:after=hc.step(before,events[i],work)
            except ValueError as exc:
                return dict(status='CONFLICT',witness=dict(kind='illegal_prefix',next_id=events[i]['id'],reason=str(exc)))
            for owner,key,field,value,removed_by in effects:
                if not advanced&owner or advanced&removed_by:continue
                owner_event=events[owner.bit_length()-1]
                ordinary=field=='x' and 'expr' not in owner_event['writes'][key]
                if ordinary and after[key]['expr'] is not None:
                    if done&owner and before[key]['expr'] is None and after[key]['x']!=value:
                        return dict(status='CONFLICT',witness=dict(kind='binding_takeover_value_mismatch',owner=owner_event['id'],object=key))
                    continue
                if after[key][field]!=value:
                    return dict(status='CONFLICT',witness=dict(kind='active_effect_lost',owner=owner_event['id'],object=key,field=field))
            if advanced in states and states[advanced]!=after:
                return dict(status='CONFLICT',witness=dict(kind='subset_order_difference',subset_mask=advanced))
            states[advanced]=after
    if (1<<count)-1 not in states:return dict(status='INVALID',witness='no causally closed complete order')
    return dict(status='SAFE',state=states[(1<<count)-1])


hc.explore=explore
assess=core.assess
plan_context=core.plan_context
projected_check=core.projected_check
readable=core.readable
new_work=core.new_work
