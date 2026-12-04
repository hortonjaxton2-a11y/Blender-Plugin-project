"""Run the external executable; keep all raw output and process-inclusive costs."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import importlib.util
import json
import os
import platform
import signal
import subprocess
import sys

from bridge import serialize_spec, OutsideDomain
from sv_cases import corpus, rejected, SEED

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / 'tools/servois2-runtime-v1'
EXE = RUNTIME / 'build/servois2/src/_build/default/run.exe'
RESULTS = ROOT / 'results/servois2-bridge-v1/2026-12-02'


def encode(value):
    if isinstance(value, Fraction): return {'$q': [value.numerator, value.denominator]}
    if isinstance(value, dict): return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [encode(v) for v in value]
    return value


def save(path, data):
    path.write_text(json.dumps(encode(data), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def load_module(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def invoke(folder, name, args, timeout=45):
    start = perf_counter()
    proc = subprocess.Popen([str(EXE), *args], cwd=folder, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, start_new_session=True)
    timed_out = False
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(proc.pid, signal.SIGKILL)
        stdout, stderr = proc.communicate()
    seconds = perf_counter() - start
    (folder / (name + '.stdout.txt')).write_text(stdout)
    (folder / (name + '.stderr.txt')).write_text(stderr)
    return dict(args=args, exit_code=proc.returncode, timeout=timed_out, seconds=seconds,
                stdout=stdout.strip(), stderr_file=name + '.stderr.txt')


def begin(name):
    folder = RESULTS / name
    folder.mkdir(parents=True, exist_ok=False)
    assert EXE.is_file()
    env = json.loads((RUNTIME / 'build-env.json').read_text())
    versions = {}
    for tool, arg in [('ocamlc', '-version'), ('dune', '--version'), ('menhir', '--version'), ('z3', '--version')]:
        versions[tool] = subprocess.check_output([str(RUNTIME / 'sysroot/usr/bin' / tool), arg],
                                                 env=dict(os.environ, **env), text=True).strip()
    save(folder / 'plan.lock.json', dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
         scope='SV1 restricted two-event bridge, not full HC2 or paper reproduction',
         versions=versions, python=sys.version, platform=platform.platform(),
         executable_sha256=sha256(EXE.read_bytes()).hexdigest(), seed=SEED,
         dependency_lock_sha256=sha256((RUNTIME / 'dependencies.lock.json').read_bytes()).hexdigest(),
         compatibility=json.loads((RUNTIME / 'compatibility-patch.json').read_text()),
         timing='process-inclusive wall time; excludes offline references; no cross-environment speed ratio'))
    return folder


def smoke(name):
    folder = begin(name)
    counter = str(ROOT / 'references/algorithm-baselines/servois2-atva2023-v1/source/servois2/yamls/counter.yml')
    commands = [
        ('parse', ['parse', counter], None),
        ('synth_increment', ['synth', '--prover', 'z3', '--timeout', '20', counter, 'increment', 'increment'], None),
        ('verify_increment', ['verify', '--quiet', '--prover', 'z3', counter, 'increment', 'increment', 'true'], 'true'),
        ('verify_reset', ['verify', '--quiet', '--prover', 'z3', counter, 'increment', 'reset', 'true'], 'false')]
    rows = []
    for title, args, expected in commands:
        result = dict(name=title, **invoke(folder, title, args)); rows.append(result)
        save(folder / 'records.json', rows)
        assert result['exit_code'] == 0 and not result['timeout'], result
        if expected is not None: assert result['stdout'] == expected, result
        print(title, result['stdout'][:100], flush=True)
    assert 'phi =' in rows[1]['stdout'], rows[1]
    save(folder / 'summary.json', dict(status='pass', author_calls=len(rows), checks='parse, synthesis, positive and negative verification'))


def mapped(name):
    candidate = load_module('sv1_hc2', 'experiments/binding-semantics-v2/model.py')
    oracle = load_module('sv1_oracle', 'experiments/binding-semantics-v2/oracle.py')
    folder = begin(name)
    cases = corpus()
    save(folder / 'inputs.json', cases)
    source_paths = {Path(__file__).resolve(), Path(__file__).with_name('bridge.py'),
                    Path(__file__).with_name('sv_cases.py'), Path(__file__).with_name('PROTOCOL.md')}
    source_paths.update(Path(m.__file__).resolve() for m in list(sys.modules.values())
                        if getattr(m, '__file__', None) and str(ROOT / 'experiments') in str(m.__file__) and Path(m.__file__).suffix == '.py')
    hashes = {}
    for source in sorted(source_paths):
        relative = source.relative_to(ROOT)
        dest = folder / 'snapshot' / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(source.read_bytes())
        hashes[relative.as_posix()] = sha256(source.read_bytes()).hexdigest()
    save(folder / 'source-manifest.json', hashes)
    guards = []
    for reason, q in rejected():
        try: serialize_spec(q)
        except OutsideDomain as exc: guards.append(dict(name=reason, result='declined', reason=str(exc)))
        else: raise AssertionError(('unguarded boundary', reason))
    save(folder / 'domain-guards.json', guards)
    records = []
    raw = folder / 'cases'; raw.mkdir()
    for i, case in enumerate(cases):
        q = case['query']
        truth = oracle.assess(**q)['status']
        actual = candidate.assess(**q)['status']
        assert truth == actual and ('expected' not in case or truth == case['expected']), case['name']
        row = dict(index=i, name=case['name'], origin=case['origin'], hc2=actual, oracle=truth)
        for mode, strict, validity in [('strict', True, False), ('equal_bad_allowed', False, False),
                                       ('validity_returns', False, True)]:
            start = perf_counter(); content = serialize_spec(q, strict, validity); mapping_seconds = perf_counter() - start
            spec = raw / f'{i:03d}-{mode}.yml'; spec.write_text(content)
            result = invoke(raw, spec.stem, ['verify', '--quiet', '--prover', 'z3', str(spec), 'p', 'q', 'true'])
            parsed = result['stdout'] if result['exit_code'] == 0 and result['stdout'] in ('true', 'false') else 'UNKNOWN'
            pipeline_seconds = perf_counter() - start
            row[mode] = dict(result, mapping_seconds=mapping_seconds, parsed=parsed,
                             pipeline_seconds=pipeline_seconds)
        records.append(row)
        save(folder / 'records.json', records)
        for mode in ('strict', 'equal_bad_allowed', 'validity_returns'):
            assert row[mode]['exit_code'] == 0 and not row[mode]['timeout'] and row[mode]['stdout'] in ('true', 'false'), row
        assert row['strict']['stdout'] == str(truth == 'SAFE').lower(), row
        assert row['validity_returns']['stdout'] == row['strict']['stdout'], row
        if i % 10 == 0: print('verified', i + 1, '/', len(cases), flush=True)
    focus = next(c for c in cases if c['name'] == 'same_value_assignment_binding')
    coordinated = dict(focus['query'], edges=[['p', 'q']])
    assert candidate.assess(**coordinated)['status'] == oracle.assess(**coordinated)['status'] == 'SAFE'
    unique = len({json.dumps(encode(c['query']), sort_keys=True) for c in cases})
    differences = [r['name'] for r in records if r['strict']['stdout'] != r['equal_bad_allowed']['stdout']]
    save(folder / 'summary.json', dict(status='pass', cases=len(cases), unique_inputs=unique,
        origins=dict(Counter(r['origin'] for r in records)), statuses=dict(Counter(r['hc2'] for r in records)),
        external_calls=len(records)*3, guarded=len(guards), false_safe_under_equal_bad=differences,
        coordinated_example=dict(name=focus['name'], unordered='CONFLICT', p_before_q='SAFE'),
        limits='two objects; initial free; two unobserved operations; no general novelty/performance claim'))
    print('MAPPING_OK', json.dumps(dict(cases=len(cases), different=len(differences))), flush=True)


if __name__ == '__main__':
    {'smoke': smoke, 'mapped': mapped}[sys.argv[1]](sys.argv[2])
