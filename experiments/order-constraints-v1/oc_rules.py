"""C8/C9: necessary-order inconsistency and conflicting free-stage writes."""
from oc_support import ROOT,bs2,je1,closure
from os4_support import previous_evidence

MODES=['c7','order','free','combined']


def evidence(q,plan,check_order,check_free):
    cert,necessary=previous_evidence(q,plan)
    if cert:return cert,necessary
    if check_order and necessary and closure(plan,[[n['before'],n['after']] for n in necessary]) is None:
        return dict(kind='necessary_order_cycle',requirements=necessary),necessary
    if check_free:
        events=plan['events']
        for target,row in sorted(q['initial'].items()):
            if row['expr'] is not None:continue
            touching=[(i,e,e['writes'][target]) for i,e in enumerate(events) if target in e['writes']]
            if len(touching)!=3:continue
            assignments=[t for t in touching if set(t[2])=={'x'}]
            binders=[t for t in touching if set(t[2])=={'expr'} and t[2]['expr'] is not None]
            if len(assignments)!=2 or len(binders)!=1:continue
            i,a,ap=assignments[0];j,b,bp=assignments[1]
            if i in plan['sequences'][j] or j in plan['sequences'][i] or ap['x']==bp['x']:continue
            return dict(kind='different_free_assignments_before_binding',target=target,
                        assignments=[a['id'],b['id']],values=[ap['x'],bp['x']],binder=binders[0][1]['id']),necessary
    return None,necessary


def make(mode):
    module=bs2.load('experiments/order-search-v4/os4_search.py','oc1_private_'+mode)
    module.domains=je1.joint_domains
    module.evidence=lambda q,p:evidence(q,p,mode in {'order','combined'},mode in {'free','combined'})
    return module


ENGINES={m:make(m) for m in MODES[1:]}


def search(q,mode,capture=False):
    assert mode in MODES
    return je1.search(q,'c7',capture) if mode=='c7' else ENGINES[mode].search(q,'entry_values',capture)
