"""A two-vector binding-entry domain; private OS4 adapter, no old source edits."""
import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'experiments/order-search-v4'))
from os4_support import references, normalize
from os4_domains import domains as c6_domains
from os4_search import search as baseline


def joint_domains(q, necessary, plan, use_head, use_atomic):
    certificate, rows, work = c6_domains(q, necessary, plan, use_head, use_atomic)
    if certificate:
        return certificate, rows, work
    names = {e['id']: e for e in q['history'] + q['proposals']}
    for row in list(rows):
        n = row['necessary']; condition = row['condition']; binder = names[n['after']]
        if q['history'] and not condition['head_used']:
            continue
        initial = condition['head'] if condition['head_used'] else q['initial']
        expr = normalize(binder['writes'][n['target']]['expr']); refs = sorted(set(references(expr)))
        if n['target'] in refs or any(initial[s]['expr'] is not None for s in refs):
            continue
        writers = [e for e in q['proposals'] if set(e['writes']) & set(refs)]
        if len(writers) != 1:
            continue
        writer = writers[0]; touched = set(writer['writes']) & set(refs)
        if writer['id'] in {n['before'], n['after']} or len(touched) < 2:
            continue
        if any(set(writer['writes'][s]) != {'x'} for s in touched):
            continue
        first = {s: initial[s]['x'] for s in refs}
        second = {s: writer['writes'][s]['x'] if s in touched else first[s] for s in refs}
        def value(vector):
            if expr['kind'] == 'affine':
                return expr['bias'] + sum(w * vector[s] for s, w in expr['terms'])
            return vector[expr['low'] if vector[expr['control']] < expr['threshold'] else expr['high']]
        values = sorted({value(first), value(second)})
        assignment = names[n['before']]['writes'][n['target']]['x']
        evidence = dict(kind='joint_atomic_source_domain', necessary=n, writer=writer['id'], vectors=[first, second],
                        domain=values, assignment=assignment, excluded=assignment not in values)
        rows.append(evidence)
        work['nodes'] += 2 * len(refs); work['expressions'] += 2; work['products'] += 2
        if evidence['excluded']:
            return dict(evidence, kind='joint_atomic_entry_exclusion'), rows, work
    return None, rows, work


spec = importlib.util.spec_from_file_location('je1_private_search', ROOT / 'experiments/order-search-v4/os4_search.py')
candidate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(candidate)
candidate.domains = joint_domains


def search(q, mode, capture=False):
    assert mode in {'c6', 'c7'}
    return (baseline if mode == 'c6' else candidate.search)(q, 'entry_values', capture)
