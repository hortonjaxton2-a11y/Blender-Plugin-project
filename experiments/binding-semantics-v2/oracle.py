"""HC2 independent permutation replay; no candidate, component, or cache imports."""
from copy import deepcopy
import importlib.util
from itertools import permutations
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('bs2_full_reference',ROOT/'experiments/reuse-coordination-v1/reference.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
hc=base.hc


def replay(initial,events,views,effects,edges,work):
    seen={};final=None
    for order in permutations(events):
        positions={event['id']:i for i,event in enumerate(order)}
        if any(positions[p]>=positions[event['id']] for event in order for p in views[event['id']]):continue
        if any(positions[a]>=positions[b] for a,b in edges):continue
        work['orders']+=1;state=hc.kernel.settle(initial,work);done=[]
        for event in order:
            previous=state
            try:state=hc.step(state,event,work)
            except ValueError as exc:
                return dict(status='CONFLICT',witness=dict(kind='illegal_prefix',event=event['id'],reason=str(exc)))
            prior_ids={item['id'] for item in done};done.append(event)
            for owner in done:
                for target,field,value in effects[owner['id']]:
                    replaced=any(owner['id'] in views[later['id']] and
                                 (field in later['writes'].get(target,{}) or
                                  (field=='x' and later['writes'].get(target,{}).get('expr') is not None)) for later in done)
                    if replaced:continue
                    value_only=field=='x' and set(owner['writes'][target])=={'x'}
                    if value_only and state[target]['expr'] is not None:
                        entering=previous[target]['expr'] is None and owner['id'] in prior_ids
                        if entering and value!=state[target]['x']:
                            return dict(status='CONFLICT',witness=dict(kind='incompatible_binding_entry',owner=owner['id'],object=target))
                    elif state[target][field]!=value:
                        return dict(status='CONFLICT',witness=dict(kind='active_effect_lost',owner=owner['id'],object=target,field=field))
            subset=frozenset(item['id'] for item in done)
            if subset in seen and seen[subset]!=state:return dict(status='CONFLICT',witness='inconsistent subset')
            seen[subset]=deepcopy(state)
        final=state
    return dict(status='SAFE',state=final) if final is not None else dict(status='UNSCHEDULABLE')


base.replay=replay
assess=base.assess
