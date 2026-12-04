"""Replace N2's shape test with a generic necessary-order extractor."""
from ae_support import bs2, oc1, je1, closure
from nb_rules import necessary_orders, project

KIND = 'initial_support_threat'


def evidence(query, plan):
    certificate, required = oc1.evidence(query, plan, True, True)
    if certificate: return certificate, required
    prior = {(r['target'], r['before'], r['after']) for r in required}
    start = len(required)
    for r in necessary_orders(*project(query)):
        if (r['fact'], r['before'], r['after']) not in prior:
            required.append(dict(kind=KIND, target=r['fact'], before=r['before'], after=r['after']))
    if len(required) > start and closure(plan, [[r['before'], r['after']] for r in required]) is None:
        return dict(kind='initial_support_order_cycle', requirements=required), required
    return None, required


def domains(query, required, plan, use_head, use_atomic):
    # Legality necessities carry no numeric/intent requirement.
    return je1.joint_domains(query, [r for r in required if r['kind'] != KIND], plan, use_head, use_atomic)


engine = bs2.load('experiments/order-search-v4/os4_search.py', 'nb1_private_search')
engine.evidence, engine.domains = evidence, domains


def search(query, capture=False): return engine.search(query, 'entry_values', capture)
