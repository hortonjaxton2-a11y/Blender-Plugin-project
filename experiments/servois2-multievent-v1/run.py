"""WSL-only author runs, independent references, and explicit cost accounting."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import perf_counter
import argparse
import importlib.util
import json
import os
import platform
import re
import signal
import subprocess
import sys

from bridge import Compiler, OutsideDomain, both, literal, serialize
from cases import corpus, rejected, SEED

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/servois2-multievent-v1/2026-12-03'
RUNTIME = ROOT / 'tools/servois2-runtime-v1'
EXE = RUNTIME / 'build/servois2/src/_build/default/run.exe'
Z3 = RUNTIME / 'sysroot/usr/bin/z3'


def encode(value):
    if isinstance(value, Fraction): return {'$q': [value.numerator, value.denominator]}
    if isinstance(value, dict): return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [encode(v) for v in value]
    return value


def save(path, value):
    path.write_text(json.dumps(encode(value), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def invoke(folder, name, argv):
    start = perf_counter()
    proc = subprocess.Popen([str(x) for x in argv], cwd=folder, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, start_new_session=True)
    timed_out = False
    try:
        stdout, stderr = proc.communicate(timeout=45)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(proc.pid, signal.SIGKILL)
        stdout, stderr = proc.communicate()
    seconds = perf_counter() - start
    (folder / (name + '.stdout.txt')).write_text(stdout)
    (folder / (name + '.stderr.txt')).write_text(stderr)
    row = dict(argv=[str(x) for x in argv], exit_code=proc.returncode, timeout=timed_out, seconds=seconds,
        stdout_file=name + '.stdout.txt', stderr_file=name + '.stderr.txt',
        output_recording_seconds=perf_counter() - start - seconds)
    save(folder / (name + '.process.json'), row)
    assert proc.returncode == 0 and not timed_out, row
    return row, stdout, stderr


def runtime_check():
    receipt = json.loads((ROOT / 'results/servois2-bridge-v1/2026-12-02/delivery-verification.json').read_text())
    record = ROOT / 'results/servois2-bridge-v1/2026-12-02/runtime-verification.json'
    assert sha(record) == receipt['artifacts'][record.relative_to(ROOT).as_posix()]
    runtime = json.loads(record.read_text())
    inherited = ROOT / 'experiments/servois2-bridge-v1/sv_cases.py'
    assert sha(inherited) == receipt['artifacts'][inherited.relative_to(ROOT).as_posix()]
    for relative, digest in runtime['executable_and_linked_hashes'].items():
        path = Path(relative) if relative.startswith('/') else RUNTIME / relative
        assert sha(path) == digest, relative
    source = ROOT / 'references/algorithm-baselines/servois2-atva2023-v1'
    lock = json.loads((source / 'source.lock.json').read_text())
    for relative, digest in lock['files'].items():
        assert sha(source / 'source' / relative) == digest, relative
    return dict(executable_and_linked_hashes=runtime['executable_and_linked_hashes'],
        author_files=len(lock['files']), archive_sha256=lock['sha256'], commit=lock['embedded_git_commit'],
        dependency_lock_sha256=sha(RUNTIME / 'dependencies.lock.json'),
        z3_version=subprocess.check_output([str(Z3), '--version'], text=True).strip())


def prefix_reference(compiler, prefix, oracle):
    q = compiler.query
    edges = list(zip(prefix, prefix[1:]))
    result = oracle.assess(initial=q['initial'], history=[], proposals=[compiler.events[k] for k in prefix], edges=edges)
    assert result['status'] in ('SAFE', 'CONFLICT'), result
    conditions = [f'(= seen_{key} {str(key in prefix).lower()})' for key in compiler.ids]
    conditions.append('(not bad)' if result['status'] == 'SAFE' else 'bad')
    if result['status'] == 'SAFE':
        for target, state in result['state'].items():
            code = compiler.code(target, state)
            conditions += [f'(= d_{target} {code})', f'(= x_{target} {literal(state["x"])})']
    return result, both(conditions)


def main(stage, limit):
    setup_start = perf_counter()
    folder = OUT / stage
    folder.mkdir(parents=True, exist_ok=False)
    runtime = runtime_check()
    rows, aliases = [], {}
    for row in corpus():
        key = json.dumps(encode(row['query']), sort_keys=True)
        if key in aliases:
            rows[aliases[key]].setdefault('aliases', []).append(row['name'])
        else:
            aliases[key] = len(rows)
            rows.append(row)
    if limit:
        rows = rows[:limit]
    save(folder / 'inputs.json', rows)
    guards = []
    for name, q in rejected():
        try: Compiler(q)
        except OutsideDomain as exc: guards.append(dict(name=name, status='OUTSIDE_DOMAIN', reason=str(exc)))
        else: raise AssertionError(('unguarded input', name))
    save(folder / 'domain-guards.json', guards)
    candidate = load('sv2_hc2', 'experiments/binding-semantics-v2/model.py')
    oracle = load('sv2_oracle', 'experiments/binding-semantics-v2/oracle.py')
    sources = set(HERE.glob('*.py')) | set(HERE.glob('*.md'))
    sources.add(ROOT / 'experiments/servois2-bridge-v1/sv_cases.py')
    sources.update(Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, '__file__', None)
                   and str(ROOT / 'experiments') in str(m.__file__) and Path(m.__file__).suffix == '.py')
    manifest = {}
    for source in sorted(sources):
        relative = source.relative_to(ROOT)
        dest = folder / 'snapshot' / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(source.read_bytes())
        manifest[relative.as_posix()] = sha(source)
    save(folder / 'source-manifest.json', manifest)
    save(folder / 'plan.lock.json', dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        stage=stage, limit=limit, seed=SEED, input_sha256=sha(folder / 'inputs.json'), runtime=runtime,
        python=sys.version, platform=platform.platform(), sources=manifest,
        cost='one fixed-order diagnostic run; complete all-prefix scan; references/nonvacuity excluded and separately recorded'))
    setup_seconds = perf_counter() - setup_start
    records = []
    for index, row in enumerate(rows):
        query_start = perf_counter()
        raw = folder / f'{index:03d}'
        raw.mkdir()
        q = row['query']
        start = perf_counter()
        compiler = Compiler(q)
        prefixes = [(prefix, enabled, compiler.spec(prefix)) for prefix, enabled in compiler.prefixes()]
        encoding_seconds = perf_counter() - start
        start = perf_counter()
        actual, truth = candidate.assess(**q), oracle.assess(**q)
        reference_seconds = perf_counter() - start
        assert actual['status'] == truth['status'] and truth['status'] in ('SAFE', 'CONFLICT'), row
        if truth['status'] == 'SAFE': assert actual['state'] == truth['state'], row
        if 'expected' in row: assert row['expected'] == truth['status'], row
        checks, prefix_rows = [], []
        io_seconds, post_seconds, diagnostic_seconds = 0.0, 0.0, 0.0
        for prefix_index, (prefix, enabled, spec) in enumerate(prefixes):
            stem = f'prefix-{prefix_index:02d}'
            start = perf_counter()
            spec_file = raw / (stem + '.yml')
            spec_file.write_text(serialize(spec))
            io_seconds += perf_counter() - start
            start = perf_counter()
            ref, expected = prefix_reference(compiler, prefix, oracle)
            declarations = '\n'.join(f'(declare-const {name} {kind})' for name, kind in compiler.variables)
            formula = ('(set-logic ALL)\n' + spec['preamble'] + '\n' + declarations + '\n'
                       + f'(assert {spec["precondition"]})\n(check-sat)\n(assert (not {expected}))\n(check-sat)\n')
            path = raw / (stem + '-reference.smt2')
            path.write_text(formula)
            process, stdout, stderr = invoke(raw, stem + '-reference', [Z3, path])
            assert not stderr and stdout.split() == ['sat', 'unsat'], (row['name'], prefix, stdout, ref)
            diagnostic_seconds += perf_counter() - start
            prefix_rows.append(dict(prefix=prefix, enabled=enabled, reference=ref,
                symbolic_check=['sat', 'unsat'], process=process))
            for a, b, kind in compiler.checks(enabled):
                name = stem + '-' + a + '-' + b
                process, stdout, stderr = invoke(raw, name,
                    [EXE, 'verify', '--very-verbose', '--prover', 'z3', spec_file, a, b, 'true'])
                start = perf_counter()
                matches = re.findall(r'^Valid: (true|false)\s*$', stdout, re.M)
                assert len(matches) == 1, (row['name'], name, stdout[-1000:], stderr)
                passed = matches[0] == 'true'
                checks.append(dict(prefix=prefix, a=a, b=b, kind=kind, passed=passed, process=process))
                post_seconds += perf_counter() - start
                start = perf_counter()
                smt_start = stdout.index('(set-logic ALL)')
                smt_end = stdout.index('(check-sat)', smt_start)
                smt = stdout[smt_start:smt_end]
                assert smt.count('(assert ') == 1
                smt = smt[:smt.rindex('(assert ')] + f'(assert (and oper (not err) {spec["precondition"]}))\n(check-sat)\n'
                antecedent = raw / (name + '-nonvacuity.smt2')
                antecedent.write_text(smt)
                nonvac, out, err = invoke(raw, name + '-nonvacuity', [Z3, antecedent])
                assert not err and out.strip() == 'sat', (row['name'], name, out, err)
                checks[-1]['nonvacuity'] = dict(result='sat', process=nonvac)
                diagnostic_seconds += perf_counter() - start
            save(raw / 'prefixes.json', prefix_rows)
            save(raw / 'checks.json', checks)
        full = all(check['passed'] for check in checks)
        initial = all(check['passed'] for check in checks if not check['prefix'])
        pair_only = all(check['passed'] for check in checks if check['kind'] == 'swap')
        author_seconds = sum(check['process']['seconds'] for check in checks)
        recording_seconds = sum(check['process']['output_recording_seconds'] for check in checks)
        subtotal = encoding_seconds + io_seconds + author_seconds + post_seconds + recording_seconds
        wall_seconds = perf_counter() - query_start
        result = dict(index=index, name=row['name'], origin=row['origin'], hc2=actual, reference=truth,
            full='SAFE' if full else 'CONFLICT', initial_only='SAFE' if initial else 'CONFLICT',
            pair_only='SAFE' if pair_only else 'CONFLICT', prefixes=len(prefix_rows), author_calls=len(checks),
            checks_by_kind=dict(Counter(check['kind'] for check in checks)),
            cost=dict(encoding_seconds=encoding_seconds, spec_io_seconds=io_seconds, author_seconds=author_seconds,
                author_output_recording_seconds=recording_seconds, result_processing_seconds=post_seconds,
                complete_query_seconds=subtotal, offline_reference_seconds=reference_seconds,
                offline_diagnostic_seconds=diagnostic_seconds, query_wall_seconds=wall_seconds,
                harness_seconds=wall_seconds - subtotal - reference_seconds - diagnostic_seconds))
        records.append(result)
        save(folder / 'records.json', records)
        assert result['full'] == truth['status'], result
        if index % 5 == 0:
            print('verified', index + 1, '/', len(rows), row['name'], result['full'], flush=True)
    by_name = {row['name']: row for row in records}
    if not limit:
        assert by_name['three_binding_cycle']['initial_only'] == 'SAFE'
        assert by_name['ordered_bad_entry_no_swappable_pair']['pair_only'] == 'SAFE'
    summary = dict(status='pass', stage=stage, offline_setup_seconds=setup_seconds,
        unique_inputs=len(records), origins=dict(Counter(r['origin'] for r in records)),
        statuses=dict(Counter(r['full'] for r in records)), new_inputs=sum(r['origin'] != 'sv1_inherited' for r in records),
        prefixes=sum(r['prefixes'] for r in records), author_calls=sum(r['author_calls'] for r in records),
        author_nonvacuity_sat=sum(r['author_calls'] for r in records), prefix_smt_checks=2 * sum(r['prefixes'] for r in records),
        guarded=len(guards), initial_only_false_safe=[r['name'] for r in records if r['initial_only'] == 'SAFE' and r['full'] != 'SAFE'],
        pair_only_false_safe=[r['name'] for r in records if r['pair_only'] == 'SAFE' and r['full'] != 'SAFE'],
        costs={key: dict(total=sum(r['cost'][key] for r in records), median=median(r['cost'][key] for r in records))
               for key in records[0]['cost']},
        limits=['bounded finite domain', 'no author synthesis', 'single diagnostic timing pass', 'no new host or protocol run', 'no novelty claim'])
    save(folder / 'summary.json', summary)
    print('SV2_OK', json.dumps({key: value for key, value in summary.items() if key != 'costs'}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--stage', required=True)
    parser.add_argument('--limit', type=int, default=0)
    args = parser.parse_args()
    main(args.stage, args.limit)
