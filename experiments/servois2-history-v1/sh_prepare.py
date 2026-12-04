"""Windows preflight and independent finite order catalog; no author result claims."""
from collections import Counter
from copy import deepcopy
from itertools import combinations
import sys
import traceback

from sh_support import ROOT, OUT, PRIOR, read, save, sha, key, freeze, prefix_reference
from sh_bridge import Compiler, OutsideDomain, both, literal
from sh_cases import manual, generated, rejected, SEED

sys.path.insert(0, str(ROOT / 'experiments/n2-host-v1'))
from nh_common import bs2, search, exact
from ae_support import oc1
from oc_support import z3


def root_rows():
    rows = []; positions = {}
    for fixture in read(PRIOR / 'prepared/fixtures.json'):
        for mode, model in fixture['models'].items():
            for index, plan in enumerate(model['plans']):
                q = plan['query']; fingerprint = key(q)
                source = dict(task=fixture['case']['name'], mode=mode, round=index + 1)
                if fingerprint in positions: rows[positions[fingerprint]]['uses'].append(source)
                else:
                    positions[fingerprint] = len(rows)
                    rows.append(dict(name=f'nh1-root-{len(rows):02d}', origin='nh1', query=q, uses=[source]))
    assert len(rows) == 9
    return rows


def relation(c): return tuple((k, tuple(sorted(c.relation[k]))) for k in c.ids)


def order_catalog(q):
    ids = [e['id'] for e in q['proposals']]
    options = [(a, b) for a in ids for b in ids if a != b and [a, b] not in q['edges']]
    representatives = []; positions = {}; attempts = []
    for size in range(len(options) + 1):
        for chosen in combinations(options, size):
            extra = [list(e) for e in chosen]; trial = dict(q, edges=q['edges'] + extra)
            try: c = Compiler(trial)
            except OutsideDomain as exc:
                assert str(exc) == 'execution cycle', str(exc)
                attempts.append(dict(extra_edges=extra, status='UNSCHEDULABLE')); continue
            closed = relation(c)
            if closed not in positions:
                positions[closed] = len(representatives)
                representatives.append(dict(query=trial, extra_edges=extra, min_edges=size))
            attempts.append(dict(extra_edges=extra, status='REPRESENTED', representative=positions[closed]))
    return dict(representatives=representatives, attempts=attempts)


def prefix_condition(c, prefix, reference):
    conditions = [f'(= {c.seen(k)} {str(k in prefix).lower()})' for k in c.ids]
    conditions.append('(not bad)' if reference['status'] == 'SAFE' else 'bad')
    if reference['status'] == 'SAFE':
        for target, state in reference['state'].items():
            conditions += [f'(= d_{target} {c.code(target, state)})', f'(= x_{target} {literal(state["x"])})']
    return both(conditions)


def verify_compiler(q):
    c = Compiler(q); actual = bs2.model.assess(**q); truth = bs2.independent(q)
    assert actual['status'] == truth['status'] and truth['status'] in {'SAFE', 'CONFLICT'}
    if truth['status'] == 'SAFE': assert actual['state'] == truth['state']
    names, views = bs2.oracle.hc.context_views(q['history'], q['proposals'])
    assert c.views == views
    generation = []
    for name in c.ids:
        work = dict(nodes_evaluated=0, state_evaluations=0)
        a = c.initial_state; b = bs2.oracle.hc.kernel.settle(q['initial'], work)
        for e in c.views[name] + [name]:
            a = c.raw_step(a, e); b = bs2.oracle.hc.step(b, names[e], work)
        assert a == b
        generation.append(dict(event=name, view=c.views[name], state=a))
    records = []
    for prefix, enabled in c.prefixes():
        spec = c.spec(prefix); ref = prefix_reference(c, prefix, bs2.oracle)
        declarations = '\n'.join(f'(declare-const {n} {t})' for n, t in c.variables)
        formula = spec['preamble'] + '\n' + declarations + '\n(assert ' + spec['precondition'] + ')\n'
        solver = z3.Solver(); solver.set(timeout=30000); solver.from_string(formula)
        assert solver.check() == z3.sat, (prefix, 'empty precondition')
        solver.from_string('(assert (not ' + prefix_condition(c, prefix, ref) + '))')
        assert solver.check() == z3.unsat, (prefix, ref)
        records.append(dict(prefix=prefix, enabled=enabled, reference=ref, symbolic=['sat', 'unsat']))
    return dict(hc2=actual, reference=truth, generation=generation, prefixes=records)


def main(stage):
    roots = root_rows(); inputs = dict(roots=roots, manual=manual(), generated=generated(), guards=rejected(), seed=SEED)
    out = freeze(stage, inputs, [bs2, bs2.model, bs2.oracle, oc1])
    rows = []; positions = {}; catalogs = []; guards = []; expected = {}
    def add(row):
        fingerprint = key(row['query'])
        if fingerprint in positions:
            index = positions[fingerprint]; rows[index]['aliases'].append({k: v for k, v in row.items() if k != 'query'})
        else:
            index = len(rows); positions[fingerprint] = index
            rows.append(dict(index=index, **row, aliases=[]))
        if 'expected' in row:
            assert index not in expected or expected[index] == row['expected']; expected[index] = row['expected']
        return index
    for root in roots:
        q = root['query']
        try: Compiler(q)
        except OutsideDomain as exc:
            assert len(q['history']) + len(q['proposals']) == 6
            guards.append(dict(name=root['name'], query=q, status='OUTSIDE_DOMAIN', reason=str(exc), hc2=bs2.model.assess(**q)))
            continue
        catalog = order_catalog(q); references = exact(q)
        baseline = {mode: search(q, mode, True) for mode in ['oc1', 'n2_lean']}
        for result in baseline.values():
            assert all(result[k] == references[k] for k in ['status', 'min_edges', 'base_label'])
        for rep in catalog['representatives']:
            rep['input_index'] = add(dict(name=root['name'] + f'-edges-{rep["min_edges"]}', origin='nh1_order', query=rep['query']))
        catalogs.append(dict(root=root, **catalog, reference=references, baseline=baseline))
    for row in inputs['manual'] + inputs['generated']: add(row)
    for row in inputs['guards']:
        try: Compiler(row['query'])
        except OutsideDomain as exc:
            guards.append(dict(**row, status='OUTSIDE_DOMAIN', reason=str(exc), hc2=bs2.model.assess(**row['query'])))
        else: raise AssertionError(('missing guard', row['name']))
    save(out / 'queries.json', rows); save(out / 'catalogs.json', catalogs); save(out / 'guards.json', guards)
    records = []
    for row in rows:
        record = dict(index=row['index'], **verify_compiler(row['query']))
        if row['index'] in expected: assert record['reference']['status'] == expected[row['index']], row['name']
        records.append(record); save(out / 'records.json', records)
        if row['index'] % 10 == 0: print('preflight', row['index'] + 1, '/', len(rows), flush=True)
    for c in catalogs:
        accepted = [r for r in c['representatives'] if records[r['input_index']]['reference']['status'] == 'SAFE']
        assert ('PLANNED' if accepted else 'UNRESOLVED') == c['reference']['status']
        assert (min(r['min_edges'] for r in accepted) if accepted else None) == c['reference']['min_edges']
    ablations = []
    for policy, names in [('no_retirement', ['parent_retires_assignment', 'base_retires_before_binding']),
                          ('order_as_observation', ['order_does_not_retire_assignment', 'stale_binding_checks_entry'])]:
        for name in names:
            original = next(r for r in inputs['manual'] if r['name'] == name)
            ablations.append(dict(**original, policy=policy, expected_ablation='CONFLICT' if policy == 'no_retirement' else 'SAFE'))
    save(out / 'ablations.json', ablations)
    summary = dict(status='pass', unique_inputs=len(rows), origins=dict(Counter(r['origin'] for r in rows)),
        statuses=dict(Counter(r['reference']['status'] for r in records)), guarded=len(guards),
        root_queries=len(roots), supported_root_queries=len(catalogs), catalog_attempts=sum(len(c['attempts']) for c in catalogs),
        catalog_representatives=sum(len(c['representatives']) for c in catalogs),
        prefixes=sum(len(r['prefixes']) for r in records), generations=sum(len(r['generation']) for r in records),
        expected_author_calls=sum(len(c.checks(enabled)) for row in rows for c in [Compiler(row['query'])] for _, enabled in c.prefixes()),
        ablation_cases=len(ablations), scope='Independent local symbolic preflight; zero author calls')
    save(out / 'summary.json', summary); print(key(summary), flush=True)


if __name__ == '__main__':
    stage = sys.argv[1]; assert not (OUT / stage).exists()
    try: main(stage)
    except Exception as exc:
        if (OUT / stage).exists(): save(OUT / stage / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc()))
        raise
