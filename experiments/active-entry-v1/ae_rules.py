"""N2 ordering and C10 live value requirements at a sole binding entry."""
from ae_support import bs2,je1,oc1,closure

MODES=['oc1','orders','active']


def groups(q,plan):
    events=plan['events'];out=[]
    for target,row in sorted(q['initial'].items()):
        if row['expr'] is not None:continue
        touched=[(i,e,e['writes'][target]) for i,e in enumerate(events) if target in e['writes']]
        raw=[t for t in touched if set(t[2])=={'x'}]
        bindings=[t for t in touched if set(t[2])=={'expr'} and t[2]['expr'] is not None]
        if not raw or len(bindings)!=1 or len(touched)!=len(raw)+1:continue
        bi,b,bp=bindings[0]
        live=[e['id'] for i,e,p in raw if i not in plan['sequences'][bi] and not any(i in plan['sequences'][j] for j,other,patch in raw)]
        out.append(dict(target=target,binder=b['id'],assignments=[e['id'] for i,e,p in raw],live=live,
            values={e['id']:p['x'] for i,e,p in raw}))
    return out


def evidence(q,plan,use_active):
    cert,necessary=oc1.evidence(q,plan,True,True)
    if cert:return cert,necessary
    existing={(n['target'],n['before'],n['after']) for n in necessary}
    rows=groups(q,plan)
    for g in rows:
        for name in g['assignments']:
            k=(g['target'],name,g['binder'])
            if k not in existing:
                necessary.append(dict(kind='raw_assignment_before_sole_binding',target=g['target'],before=name,after=g['binder'],
                    entry_required=use_active and name in g['live'],active_group=g))
    if necessary and closure(plan,[[n['before'],n['after']] for n in necessary]) is None:
        return dict(kind='generalized_binding_order_cycle',requirements=necessary,groups=rows),necessary
    if use_active:
        for g in rows:
            if len({g['values'][name] for name in g['live']})>1:
                return dict(kind='live_binding_values_disagree',group=g),necessary
    return None,necessary


def domains(q,necessary,plan,use_head,use_atomic):
    # All raw writes require an order, but only nonretired writes require an entry value.
    selected=[];seen=set()
    for n in necessary:
        if not n.get('entry_required',True):continue
        k=(n['target'],n['after'])
        if k not in seen:seen.add(k);selected.append(n)
    cert,rows,work=je1.joint_domains(q,selected,plan,use_head,use_atomic)
    if cert and cert.get('necessary',{}).get('kind')=='raw_assignment_before_sole_binding':
        cert=dict(cert,domain_kind=cert['kind'],kind='live_binding_entry_exclusion')
    return cert,rows,work


def make(mode):
    m=bs2.load('experiments/order-search-v4/os4_search.py','ae1_private_'+mode)
    m.evidence=lambda q,p:evidence(q,p,mode=='active');m.domains=domains
    return m


ENGINES={m:make(m) for m in MODES[1:]}


def search(q,mode,capture=False):
    assert mode in MODES
    return oc1.search(q,'combined',capture) if mode=='oc1' else ENGINES[mode].search(q,'entry_values',capture)
