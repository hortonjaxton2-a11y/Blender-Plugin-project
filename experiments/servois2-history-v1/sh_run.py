"""WSL author verification for fixed history inputs and explicit faulty adapters."""
from collections import Counter
from pathlib import Path
import re
import sys
from time import perf_counter
import traceback

from sh_support import ROOT, OUT, author, read, save, sha, key, freeze, verify_snapshot, prefix_reference
from sh_bridge import Compiler, both, literal, serialize


def expected_condition(c, prefix, ref):
    result = [f'(= {c.seen(k)} {str(k in prefix).lower()})' for k in c.ids]
    result.append('(not bad)' if ref['status'] == 'SAFE' else 'bad')
    if ref['status'] == 'SAFE':
        for target, state in ref['state'].items():
            result += [f'(= d_{target} {c.code(target, state)})', f'(= x_{target} {literal(state["x"])})']
    return both(result)


def execute(row, folder, candidate, oracle, expected=None):
    folder.mkdir(); start_query = perf_counter(); policy = row.get('policy', 'observed')
    start = perf_counter(); c = Compiler(row['query'], policy)
    specs = [(p, enabled, c.spec(p)) for p, enabled in c.prefixes()]
    encoding = perf_counter() - start
    start = perf_counter(); q = row['query']; actual, reference = candidate.assess(**q), oracle.assess(**q)
    assert actual['status'] == reference['status'] and reference['status'] in {'SAFE', 'CONFLICT'}
    if reference['status'] == 'SAFE': assert actual['state'] == reference['state']
    reference_seconds = perf_counter() - start
    prefixes, checks = [], []; io = post = diagnostics = 0.0
    for index, (prefix, enabled, spec) in enumerate(specs):
        stem = f'prefix-{index:02d}'; start = perf_counter()
        path = folder / (stem + '.yml'); path.write_text(serialize(spec), encoding='utf-8')
        io += perf_counter() - start
        if policy == 'observed':
            start = perf_counter(); ref = prefix_reference(c, prefix, oracle)
            assert expected['prefixes'][index]['prefix'] == list(prefix)
            assert key(expected['prefixes'][index]['reference']) == key(ref)
            declarations = '\n'.join(f'(declare-const {n} {t})' for n, t in c.variables)
            formula = ('(set-logic ALL)\n' + spec['preamble'] + '\n' + declarations + '\n'
                + f'(assert {spec["precondition"]})\n(check-sat)\n(assert (not {expected_condition(c, prefix, ref)}))\n(check-sat)\n')
            smt = folder / (stem + '-reference.smt2'); smt.write_text(formula, encoding='utf-8')
            process, stdout, stderr = author.invoke(folder, stem + '-reference', [author.Z3, smt])
            assert not stderr and stdout.split() == ['sat', 'unsat'], (row['name'], prefix, stdout, ref)
            diagnostics += perf_counter() - start
            prefixes.append(dict(prefix=prefix, enabled=enabled, reference=ref, symbolic=['sat', 'unsat'], process=process))
        else:
            prefixes.append(dict(prefix=prefix, enabled=enabled, scope='faulty policy, not compared to HC2 prefix semantics'))
        for a, b, kind in c.checks(enabled):
            a_symbol = c.symbols[a]; b_symbol = 'probe' if b == 'probe' else c.symbols[b]
            name = stem + '-' + a_symbol + '-' + b_symbol
            process, stdout, stderr = author.invoke(folder, name,
                [author.EXE, 'verify', '--very-verbose', '--prover', 'z3', path, a_symbol, b_symbol, 'true'])
            start = perf_counter(); matches = re.findall(r'^Valid: (true|false)\s*$', stdout, re.M)
            assert len(matches) == 1, (row['name'], prefix, stdout[-1000:], stderr)
            checks.append(dict(prefix=prefix, a=a, b=b, kind=kind, passed=matches[0] == 'true', process=process))
            post += perf_counter() - start
            start = perf_counter(); left = stdout.index('(set-logic ALL)'); right = stdout.index('(check-sat)', left)
            smt = stdout[left:right]; assert smt.count('(assert ') == 1
            smt = smt[:smt.rindex('(assert ')] + f'(assert (and oper (not err) {spec["precondition"]}))\n(check-sat)\n'
            path_nonvac = folder / (name + '-nonvacuity.smt2'); path_nonvac.write_text(smt, encoding='utf-8')
            proc, output, error = author.invoke(folder, name + '-nonvacuity', [author.Z3, path_nonvac])
            assert not error and output.strip() == 'sat', (row['name'], prefix, output, error)
            checks[-1]['nonvacuity'] = dict(result='sat', process=proc)
            diagnostics += perf_counter() - start
        save(folder / 'prefixes.json', prefixes); save(folder / 'checks.json', checks)
    full = 'SAFE' if all(c['passed'] for c in checks) else 'CONFLICT'
    author_seconds = sum(c['process']['seconds'] for c in checks)
    recording = sum(c['process']['output_recording_seconds'] for c in checks)
    subtotal = encoding + io + author_seconds + recording + post; wall = perf_counter() - start_query
    result = dict(name=row['name'], origin=row['origin'], policy=policy, full=full, hc2=actual, reference=reference,
        prefixes=len(prefixes), author_calls=len(checks), checks_by_kind=dict(Counter(c['kind'] for c in checks)),
        cost=dict(encoding_seconds=encoding, spec_io_seconds=io, author_seconds=author_seconds,
            author_output_recording_seconds=recording, result_processing_seconds=post, complete_query_seconds=subtotal,
            offline_reference_seconds=reference_seconds, offline_diagnostic_seconds=diagnostics,
            query_wall_seconds=wall, harness_seconds=wall - subtotal - reference_seconds - diagnostics))
    save(folder / 'result.json', result)
    if policy == 'observed': assert full == reference['status'] == expected['reference']['status'], result
    else: assert full == row['expected_ablation'] and full != row['expected'] == reference['status'], result
    return result


def main(stage, prepared):
    start = perf_counter(); source = OUT / prepared; verify_snapshot(source)
    assert read(source / 'summary.json')['status'] == 'pass'
    runtime = author.runtime_check()
    candidate = author.load('sv3_candidate', 'experiments/binding-semantics-v2/model.py')
    oracle = author.load('sv3_reference', 'experiments/binding-semantics-v2/oracle.py')
    rows, expected, catalogs, ablations = [read(source / f'{n}.json') for n in ['queries', 'records', 'catalogs', 'ablations']]
    folder = freeze(stage, dict(prepared=prepared, source_hashes={n: sha(source / f'{n}.json') for n in ['queries', 'records', 'catalogs', 'ablations']},
        queries=rows, ablations=ablations), [candidate, oracle], runtime)
    setup = perf_counter() - start; records = []
    for row in rows:
        index = row['index']; result = execute(row, folder / f'{index:03d}', candidate, oracle, expected[index])
        records.append(dict(index=index, **result)); save(folder / 'records.json', records)
        print('author', index + 1, '/', len(rows), row['name'], result['full'], flush=True)
    planned = []
    for catalog in catalogs:
        accepted = [r for r in catalog['representatives'] if records[r['input_index']]['full'] == 'SAFE']
        result = dict(name=catalog['root']['name'], status='PLANNED' if accepted else 'UNRESOLVED',
            min_edges=min(r['min_edges'] for r in accepted) if accepted else None,
            author_safe_representatives=[r['input_index'] for r in accepted])
        assert all(result[k] == catalog['reference'][k] for k in ['status', 'min_edges'])
        if accepted:
            assert all(records[r['input_index']]['reference']['state'] == catalog['reference']['state'] for r in accepted)
        planned.append(result)
    save(folder / 'planning.json', planned)
    wrong = []
    for index, row in enumerate(ablations):
        result = execute(row, folder / f'ablation-{index:02d}', candidate, oracle)
        wrong.append(dict(index=index, **result)); save(folder / 'ablations.json', wrong)
        print('ablation', row['policy'], row['name'], result['full'], flush=True)
    summary = dict(status='pass', inputs=len(records), planning_roots=len(planned),
        statuses=dict(Counter(r['full'] for r in records)), planned_statuses=dict(Counter(r['status'] for r in planned)),
        author_calls=sum(r['author_calls'] for r in records), prefixes=sum(r['prefixes'] for r in records),
        author_nonvacuity_sat=sum(r['author_calls'] for r in records + wrong), ablations=len(wrong),
        ablation_author_calls=sum(r['author_calls'] for r in wrong), offline_setup_seconds=setup,
        costs={scope: {k: sum(r['cost'][k] for r in selected) for k in records[0]['cost']} for scope, selected in [('main', records), ('ablations', wrong)]},
        scope='Fixed finite history mapping using author verify; not synthesis, timing ranking, or general correctness')
    assert summary['author_calls'] == read(source / 'summary.json')['expected_author_calls']
    save(folder / 'summary.json', summary); print('SV3_OK', key({k: v for k, v in summary.items() if k != 'costs'}), flush=True)


if __name__ == '__main__':
    stage, prepared = sys.argv[1:3]; assert not (OUT / stage).exists()
    try: main(stage, prepared)
    except Exception as exc:
        if (OUT / stage).exists(): save(OUT / stage / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc()))
        raise
