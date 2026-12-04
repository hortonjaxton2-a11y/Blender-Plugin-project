"""WSL Servois2 verification with integer/unit-denominator Fraction normalization; preserves servois2-verified attempt."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from fractions import Fraction
from pathlib import Path
import re
import sys
from time import perf_counter
import traceback
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/c10-baseline-v1/2026-12-03'
sys.path.insert(0, str(ROOT / 'experiments/servois2-history-v1'))
sys.path.insert(0, str(ROOT / 'experiments/servois2-multievent-v1'))

import run as author
from sh_support import read, save, sha, key, prefix_reference
from sh_bridge import Compiler, both, literal, serialize


def canon(value):
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, Fraction)):
        q = Fraction(value)
        return q.numerator if q.denominator == 1 else {'$q': [q.numerator, q.denominator]}
    if isinstance(value, dict):
        return {str(k): canon(v) for k, v in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [canon(v) for v in value]
    return value


def expected_condition(c, prefix, ref):
    result = [f'(= {c.seen(k)} {str(k in prefix).lower()})' for k in c.ids]
    result.append('(not bad)' if ref['status'] == 'SAFE' else 'bad')
    if ref['status'] == 'SAFE':
        for target, state in ref['state'].items():
            result += [f'(= d_{target} {c.code(target, state)})', f'(= x_{target} {literal(state["x"])})']
    return both(result)


def freeze_wsl(stage, data, modules, runtime):
    prep = OUT / 'servois2-prepared'
    lock = read(prep / 'plan.lock.json')
    assert sha(prep / 'inputs.json') == lock['inputs_sha256']
    for p, h in lock['sources'].items():
        assert sha(ROOT / p) == sha(prep / 'snapshot' / p) == h, p
    paths = {ROOT / p for p in lock['sources']}
    paths.update(p for p in HERE.iterdir() if p.suffix in {'.py', '.md'})
    pending = [m for m in list(sys.modules.values()) if isinstance(m, ModuleType)] + list(modules)
    visited = set()
    while pending:
        m = pending.pop()
        if id(m) in visited: continue
        visited.add(id(m))
        loc = getattr(m, '__file__', None)
        if not loc: continue
        p = Path(loc).resolve()
        if ROOT / 'experiments' not in p.parents or p.suffix != '.py': continue
        paths.add(p)
        pending.extend(v for v in vars(m).values() if isinstance(v, ModuleType))
    folder = OUT / stage
    folder.mkdir(parents=True, exist_ok=False)
    save(folder / 'inputs.json', data)
    sources = {}
    for p in sorted(paths):
        rel = p.relative_to(ROOT)
        dest = folder / 'snapshot' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(p.read_bytes())
        sources[rel.as_posix()] = sha(p)
    save(folder / 'plan.lock.json', dict(
        created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        stage=stage,
        sources=sources,
        inputs_sha256=sha(folder / 'inputs.json'),
        prepared_lock_sha256=sha(prep / 'plan.lock.json'),
        prior_attempt_failure_sha256=sha(OUT / 'servois2-verified/failure.json'),
        runtime=runtime,
        python=sys.version,
        executable=sys.executable,
    ))
    return folder


def execute_one(row, folder, candidate, oracle, expected=None):
    folder.mkdir()
    start_query = perf_counter()
    policy = row.get('policy', 'observed')
    t0 = perf_counter()
    c = Compiler(row['query'], policy)
    specs = [(p, enabled, c.spec(p)) for p, enabled in c.prefixes()]
    encoding = perf_counter() - t0

    t0 = perf_counter()
    q = row['query']
    actual, reference = candidate.assess(**q), oracle.assess(**q)
    assert actual['status'] == reference['status'] and reference['status'] in {'SAFE', 'CONFLICT'}
    if reference['status'] == 'SAFE':
        assert actual['state'] == reference['state']
    reference_seconds = perf_counter() - t0

    prefixes, checks = [], []
    io = post = diagnostics = 0.0
    for idx, (prefix, enabled, spec) in enumerate(specs):
        stem = f'prefix-{idx:02d}'
        t0 = perf_counter()
        yml = folder / (stem + '.yml')
        yml.write_text(serialize(spec), encoding='utf-8')
        io += perf_counter() - t0
        if policy == 'observed':
            t0 = perf_counter()
            ref = prefix_reference(c, prefix, oracle)
            assert expected['prefixes'][idx]['prefix'] == list(prefix)
            assert canon(expected['prefixes'][idx]['reference']) == canon(ref), (row['name'], prefix)
            decls = '\n'.join(f'(declare-const {n} {t})' for n, t in c.variables)
            formula = ('(set-logic ALL)\n' + spec['preamble'] + '\n' + decls + '\n'
                       + f'(assert {spec["precondition"]})\n(check-sat)\n'
                       + f'(assert (not {expected_condition(c, prefix, ref)}))\n(check-sat)\n')
            smt_path = folder / (stem + '-reference.smt2')
            smt_path.write_text(formula, encoding='utf-8')
            proc, stdout, stderr = author.invoke(folder, stem + '-reference', [author.Z3, smt_path])
            assert not stderr and stdout.split() == ['sat', 'unsat'], (row['name'], prefix, stdout, stderr)
            diagnostics += perf_counter() - t0
            prefixes.append(dict(prefix=list(prefix), enabled=list(enabled), symbolic=['sat', 'unsat'], process=proc))
        else:
            prefixes.append(dict(prefix=list(prefix), enabled=list(enabled), scope='faulty bridge policy'))

        for a, b, kind in c.checks(enabled):
            a_sym = c.symbols[a]
            b_sym = 'probe' if b == 'probe' else c.symbols[b]
            name = f'{stem}-{a_sym}-{b_sym}'
            proc, stdout, stderr = author.invoke(folder, name,
                [author.EXE, 'verify', '--very-verbose', '--prover', 'z3', yml, a_sym, b_sym, 'true'])
            t0 = perf_counter()
            matches = re.findall(r'^Valid: (true|false)\s*$', stdout, re.M)
            assert len(matches) == 1, (row['name'], prefix, stdout[-800:], stderr)
            checks.append(dict(prefix=list(prefix), a=a, b=b, kind=kind, passed=matches[0] == 'true', process=proc))
            post += perf_counter() - t0

            t0 = perf_counter()
            left = stdout.index('(set-logic ALL)')
            right = stdout.index('(check-sat)', left)
            smt = stdout[left:right]
            assert smt.count('(assert ') == 1
            smt = smt[:smt.rindex('(assert ')] + f'(assert (and oper (not err) {spec["precondition"]}))\n(check-sat)\n'
            nv_path = folder / (name + '-nonvacuity.smt2')
            nv_path.write_text(smt, encoding='utf-8')
            nv_proc, nv_out, nv_err = author.invoke(folder, name + '-nonvacuity', [author.Z3, nv_path])
            assert not nv_err and nv_out.strip() == 'sat', (row['name'], prefix, nv_out, nv_err)
            checks[-1]['nonvacuity'] = dict(result='sat', process=nv_proc)
            diagnostics += perf_counter() - t0
        save(folder / 'prefixes.json', prefixes)
        save(folder / 'checks.json', checks)

    full = 'SAFE' if all(ch['passed'] for ch in checks) else 'CONFLICT'
    author_sec = sum(ch['process']['seconds'] for ch in checks)
    rec_sec = sum(ch['process']['output_recording_seconds'] for ch in checks)
    wall = perf_counter() - start_query
    result = dict(
        name=row['name'],
        origin=row['origin'],
        policy=policy,
        full=full,
        hc2_status=actual['status'],
        reference_status=reference['status'],
        prefixes=len(prefixes),
        author_calls=len(checks),
        checks_by_kind=dict(Counter(ch['kind'] for ch in checks)),
        cost=dict(
            encoding_seconds=encoding,
            spec_io_seconds=io,
            author_seconds=author_sec,
            author_output_recording_seconds=rec_sec,
            result_processing_seconds=post,
            offline_reference_seconds=reference_seconds,
            offline_diagnostic_seconds=diagnostics,
            query_wall_seconds=wall,
        ),
    )
    save(folder / 'result.json', result)
    if policy == 'observed':
        assert full == reference['status'] == expected['reference']['status'], result
    else:
        assert full == row['expected_ablation'] and full != row['expected'] == reference['status'], result
    return result, reference


def main():
    t_setup = perf_counter()
    source = OUT / 'servois2-prepared'
    assert read(source / 'summary.json')['status'] == 'pass'
    runtime = author.runtime_check()
    candidate = author.load('cb1_sv_candidate_final', 'experiments/binding-semantics-v2/model.py')
    oracle = author.load('cb1_sv_oracle_final', 'experiments/binding-semantics-v2/oracle.py')
    queries, expected, catalogs, ablations, rejections = [
        read(source / f'{n}.json') for n in ['queries', 'records', 'catalogs', 'ablations', 'domain_rejections']
    ]
    folder = freeze_wsl('servois2-verified-final', dict(
        source_hashes={n: sha(source / f'{n}.json') for n in ['queries', 'records', 'catalogs', 'ablations', 'domain_rejections']},
        unique_queries=len(queries),
        ablations=len(ablations),
        prior_attempt='servois2-verified/failure.json (unit-denominator Fraction vs int JSON key format; 0 author calls executed)',
    ), [candidate, oracle], runtime)
    setup_seconds = perf_counter() - t_setup

    records = []
    refs = []
    try:
        for row in queries:
            idx = row['index']
            res, ref = execute_one(row, folder / f'{idx:03d}', candidate, oracle, expected[idx])
            records.append(dict(index=idx, **res))
            refs.append(ref)
            if (idx + 1) % 25 == 0 or idx + 1 == len(queries):
                save(folder / 'records.json', records)
                print(f'Servois2 {idx + 1}/{len(queries)} {row["name"]} -> {res["full"]}', flush=True)
        save(folder / 'records.json', records)

        planned = []
        for cat in catalogs:
            accepted = [r for r in cat['representatives'] if records[r['input_index']]['full'] == 'SAFE']
            status = 'PLANNED' if accepted else 'UNRESOLVED'
            min_edges = min(r['min_edges'] for r in accepted) if accepted else None
            assert status == cat['reference']['status'] and min_edges == cat['reference']['min_edges'], (cat['root']['name'], status, min_edges, cat['reference'])
            if accepted:
                for r in accepted:
                    assert canon(refs[r['input_index']]['state']) == canon(cat['reference']['state'])
            planned.append(dict(
                name=cat['root']['name'],
                status=status,
                min_edges=min_edges,
                representatives=len(cat['representatives']),
                accepted_representatives=[r['input_index'] for r in accepted],
            ))
        save(folder / 'planning.json', planned)

        wrong = []
        for idx, row in enumerate(ablations):
            res, _ = execute_one(row, folder / f'ablation-{idx:02d}', candidate, oracle)
            wrong.append(dict(index=idx, **res))
            print(f'Servois2 ablation {row["policy"]} {row["name"]} -> {res["full"]} (HC2={row["expected"]})', flush=True)
        save(folder / 'ablations.json', wrong)

        summary = dict(
            status='pass',
            inputs=len(records),
            planning_roots=len(planned),
            out_of_domain_controls=len(rejections),
            statuses=dict(Counter(r['full'] for r in records)),
            planned_statuses=dict(Counter(r['status'] for r in planned)),
            author_calls=sum(r['author_calls'] for r in records),
            prefixes=sum(r['prefixes'] for r in records),
            author_nonvacuity_sat=sum(r['author_calls'] for r in records + wrong),
            ablations=len(wrong),
            ablation_author_calls=sum(r['author_calls'] for r in wrong),
            offline_setup_seconds=setup_seconds,
            costs={
                scope: {k: sum(r['cost'][k] for r in grp) for k in records[0]['cost']}
                for scope, grp in [('main', records), ('ablations', wrong)]
            },
            scope='Fixed finite history mapping via Servois2 author verify on CB1 C10 obligation cases; not synthesis or timing ranking',
        )
        assert summary['author_calls'] == read(source / 'summary.json')['expected_author_calls']
        save(folder / 'summary.json', summary)
        print('CB1_SERVOIS2_OK', key({k: v for k, v in summary.items() if k != 'costs'}), flush=True)
    except Exception as exc:
        save(folder / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc(), completed=len(records)))
        raise


if __name__ == '__main__':
    main()
