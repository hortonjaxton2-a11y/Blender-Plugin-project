"""N2 baseline without computing unused live sets or value maps."""
from ae_support import bs2,je1,oc1,closure


def evidence(q,plan):
    cert,necessary=oc1.evidence(q,plan,True,True)
    if cert:return cert,necessary
    prior={(n['target'],n['before'],n['after']) for n in necessary};start=len(necessary)
    for target,row in sorted(q['initial'].items()):
        if row['expr'] is not None:continue
        touched=[e for e in plan['events'] if target in e['writes']]
        raw=[e['id'] for e in touched if set(e['writes'][target])=={'x'}]
        bind=[e['id'] for e in touched if set(e['writes'][target])=={'expr'} and e['writes'][target]['expr'] is not None]
        if not raw or len(bind)!=1 or len(touched)!=len(raw)+1:continue
        for name in raw:
            if (target,name,bind[0]) not in prior:
                necessary.append(dict(kind='raw_assignment_before_sole_binding',target=target,before=name,after=bind[0]))
    if len(necessary)>start and closure(plan,[[n['before'],n['after']] for n in necessary]) is None:
        return dict(kind='generalized_binding_order_cycle',requirements=necessary),necessary
    return None,necessary


def domains(q,necessary,plan,use_head,use_atomic):
    prior=[n for n in necessary if n['kind']!='raw_assignment_before_sole_binding']
    return je1.joint_domains(q,prior,plan,use_head,use_atomic)


engine=bs2.load('experiments/order-search-v4/os4_search.py','ae1_n2_lean_engine')
engine.evidence=evidence;engine.domains=domains


def search(q,capture=False):return engine.search(q,'entry_values',capture)
