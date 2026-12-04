"""Generic O1-O4 obligation baseline without N1/C4/C9/N2/C10 shape rules."""
from fractions import Fraction
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'experiments/necessity-baseline-v1'))
sys.path.insert(0, str(ROOT / 'experiments/active-entry-v1'))
from ae_support import bs2, je1, closure
from os4_support import references, normalize
from nb_rules import necessary_orders, project

ORDER_KIND = 'initial_support_threat'
GUARD_KIND = 'transition_entry_guard'
ABLATIONS = [
    'none',
    'ignore_restorer_in_O3',
    'ignore_restorer_in_O4',
    'ignore_intra_raw_retirement_in_O2',
    'ignore_binder_observation_in_O4',
    'exclude_if_any_binder_fails_in_O4',
]


def forced_definition_cycle(q, plan):
    """Structural C3 cycle check only; omits OS2's N1 and C4 special cases."""
    events = plan['events']; definitions = {}; written = set()
    for i, event in enumerate(events):
        for target, patch in event['writes'].items():
            if 'expr' not in patch: continue
            written.add(target)
            if not any(i in plan['sequences'][j] and 'expr' in later['writes'].get(target, {})
                       for j, later in enumerate(events)):
                definitions.setdefault(target, []).append(normalize(patch['expr']))
    fixed = {}
    for target, row in q['initial'].items():
        if target not in written: fixed[target] = normalize(row['expr'])
        elif target in definitions and all(d == definitions[target][0] for d in definitions[target]):
            fixed[target] = definitions[target][0]
    visited = set(); stack = []
    def visit(target):
        if target in stack: return stack[stack.index(target):] + [target]
        if target in visited or target not in fixed: return None
        stack.append(target)
        for source in references(fixed[target]):
            found = visit(source)
            if found: return found
        stack.pop(); visited.add(target)
        return None
    for target in sorted(fixed):
        cycle = visit(target)
        if cycle:
            return dict(kind='forced_definition_cycle', cycle=cycle,
                        definitions={k: fixed[k] for k in cycle[:-1]})
    return None


def target_obligations(q, plan, rel, ablation='none'):
    """Extract O2/O3 free-stage frontiers and O4 candidate-first-binder guards."""
    assert ablation in ABLATIONS
    initial_free, actions = project(q)
    initial_set = set(initial_free)
    added_free = {f for a in actions for f in a['add']}
    events = plan['events']
    positions = {e['id']: i for i, e in enumerate(events)}
    rows = []
    for target in sorted(q['initial']):
        if target not in initial_set: continue
        has_restorer = target in added_free
        touched = [(i, e, e['writes'][target]) for i, e in enumerate(events) if target in e['writes']]
        raw = [(i, e, Fraction(p['x'])) for i, e, p in touched if set(p) == {'x'}]
        binders = [(i, e, p) for i, e, p in touched if set(p) == {'expr'} and p['expr'] is not None]
        if not raw: continue
        if ablation == 'ignore_intra_raw_retirement_in_O2':
            frontier = list(raw)
        else:
            frontier = [(i, e, v) for i, e, v in raw if not any(i in plan['sequences'][j] for j, _, _ in raw)]
        frontier_values = sorted({v for _, _, v in frontier})
        check_o3 = (not has_restorer) or (ablation == 'ignore_restorer_in_O3')
        check_o4 = (not has_restorer) or (ablation == 'ignore_restorer_in_O4')
        min_binders = []
        if binders and rel is not None:
            for bi, b, bp in binders:
                if any(oi != bi and (rel[bi] & (1 << oi)) for oi, _, _ in binders):
                    continue
                if ablation == 'ignore_binder_observation_in_O4':
                    live = [e['id'] for _, e, _ in frontier]
                else:
                    live = [e['id'] for i, e, _ in frontier if i not in plan['sequences'][bi]]
                min_binders.append(dict(binder=b['id'], live=live))
        rows.append(dict(
            target=target,
            has_restorer=has_restorer,
            check_o3=check_o3,
            check_o4=check_o4,
            raw_ids=[e['id'] for _, e, _ in raw],
            frontier_ids=[e['id'] for _, e, _ in frontier],
            frontier_values=frontier_values,
            binder_ids=[e['id'] for _, e, _ in binders],
            min_binders=min_binders,
        ))
    return rows


def evidence(q, plan, ablation='none'):
    cycle = forced_definition_cycle(q, plan)
    if cycle: return cycle, []
    required = [dict(kind=ORDER_KIND, target=r['fact'], before=r['before'], after=r['after'])
                for r in necessary_orders(*project(q))]
    rel = closure(plan, [[r['before'], r['after']] for r in required]) if required else closure(plan, [])
    if rel is None:
        return dict(kind='initial_support_order_cycle', requirements=required), required
    obligations = target_obligations(q, plan, rel, ablation)
    for ob in obligations:
        if ob['check_o3'] and len(ob['frontier_values']) > 1:
            return dict(kind='free_frontier_values_disagree', target=ob['target'],
                        frontier=ob['frontier_ids'], values=ob['frontier_values'],
                        binders=ob['binder_ids']), required
    for ob in obligations:
        if ob['check_o4'] and len(ob['frontier_values']) == 1 and ob['min_binders']:
            required.append(dict(kind=GUARD_KIND, target=ob['target'],
                                 before=ob['frontier_ids'][0], after=ob['min_binders'][0]['binder'],
                                 obligation=ob, ablation=ablation))
    return None, required


def domains(q, necessary, plan, use_head, use_atomic):
    work = dict(nodes=0, expressions=0, products=0, history_steps=0, history_nodes=0)
    analyses = []
    guards = [n for n in necessary if n['kind'] == GUARD_KIND]
    for guard in guards:
        ob = guard['obligation']; ablation = guard['ablation']
        binder_certs = []; all_excluded = True
        for item in ob['min_binders']:
            if not item['live']:
                all_excluded = False
                continue
            probe = dict(kind=GUARD_KIND, target=ob['target'], before=item['live'][0], after=item['binder'])
            cert, rows, subwork = je1.joint_domains(q, [probe], plan, use_head, use_atomic)
            analyses.extend(rows)
            for k, v in subwork.items(): work[k] += v
            if cert:
                binder_certs.append(cert)
                if ablation == 'exclude_if_any_binder_fails_in_O4':
                    return dict(cert, domain_kind=cert['kind'], kind='transition_entry_exclusion',
                                target=ob['target'], min_binders=ob['min_binders']), analyses, work
            else:
                all_excluded = False
        if all_excluded and binder_certs:
            first = binder_certs[0]
            return dict(first, domain_kind=first['kind'], kind='transition_entry_exclusion',
                        target=ob['target'], min_binders=ob['min_binders'],
                        binder_certificates=len(binder_certs)), analyses, work
    return None, analyses, work


def clean_necessary(necessary):
    return [r for r in necessary if r['kind'] != GUARD_KIND]


def make(ablation='none'):
    m = bs2.load('experiments/order-search-v4/os4_search.py', 'cb1_private_' + ablation)
    def wrapped_search(q, mode='entry_values', capture=False):
        # Guard entries are obligations for domains(), not extra ordering edges beyond O1.
        return m._orig_search(q, mode, capture)
    m._orig_search = m.search
    def ev(q, p):
        cert, req = evidence(q, p, ablation)
        return cert, req
    def dom(q, req, p, uh, ua):
        cert, rows, work = domains(q, req, p, uh, ua)
        req[:] = clean_necessary(req)
        return cert, rows, work
    m.evidence = ev
    m.domains = dom
    return m


ENGINES = {name: make(name) for name in ABLATIONS}


def search(q, capture=False, ablation='none'):
    return ENGINES[ablation].search(q, 'entry_values', capture)
