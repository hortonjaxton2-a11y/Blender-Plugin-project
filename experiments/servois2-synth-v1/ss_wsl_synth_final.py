"""WSL runner for SS1 (final): verifies phi via verify --complete and phi_tilde via verify --complete '(not phi_tilde)'."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import os
import re
import signal
import subprocess
import sys
from time import perf_counter
import traceback
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/servois2-synth-v1/2026-12-03'
PRIOR = ROOT / 'results/c10-baseline-v1/2026-12-03'

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'experiments/servois2-multievent-v1'))
import run as author
from ss_specs import all_specs, HEURISTICS, LATTICE_TASKS, serialize

SYNTH_TIMEOUT = 8.0
HARD_WALL_TIMEOUT = 25.0


def invoke_bounded(folder, name, argv, limit=HARD_WALL_TIMEOUT):
    start = perf_counter()
    proc = subprocess.Popen([str(x) for x in argv], cwd=folder, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, start_new_session=True)
    timed_out = False
    try:
        stdout, stderr = proc.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(proc.pid, signal.SIGKILL)
        stdout, stderr = proc.communicate()
    seconds = perf_counter() - start
    (folder / (name + '.stdout.txt')).write_text(stdout, encoding='utf-8')
    (folder / (name + '.stderr.txt')).write_text(stderr, encoding='utf-8')
    row = dict(argv=[str(x) for x in argv], exit_code=proc.returncode, hard_timeout=timed_out,
               seconds=seconds, stdout_file=name + '.stdout.txt', stderr_file=name + '.stderr.txt')
    author.save(folder / (name + '.process.json'), row)
    return row, stdout, stderr


def parse_benches(stderr_text):
    metrics = {}
    for line in stderr_text.splitlines():
        if ',' not in line:
            continue
        k, v = [part.strip() for part in line.split(',', 1)]
        if k in {'predicates', 'predicates_filtered', 'predicates_in_lattice', 'smtqueries', 'mcqueries', 'n_atoms'}:
            metrics[k] = int(v)
        elif k in {'time_lattice_construct', 'time_mc_run (part of time_synth)', 'time_synth', 'time'}:
            metrics[k] = float(v)
        elif k == 'answer_incomplete':
            metrics[k] = (v == 'true')
    return metrics


def parse_synth_stdout(stdout_text):
    m_phi = re.search(r'^phi = (.+)$', stdout_text, re.M)
    m_tilde = re.search(r'^phi-tilde = (.+)$', stdout_text, re.M)
    if not (m_phi and m_tilde):
        return None, None
    return m_phi.group(1).strip(), m_tilde.group(1).strip()


def freeze_wsl(stage, data, runtime):
    paths = set(p for p in HERE.iterdir() if p.is_file() and p.suffix in {'.py', '.md'})
    pending = [m for m in list(sys.modules.values()) if isinstance(m, ModuleType)]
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
    author.save(folder / 'inputs.json', data)
    sources = {}
    for p in sorted(paths):
        rel = p.relative_to(ROOT)
        dest = folder / 'snapshot' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(p.read_bytes())
        sources[rel.as_posix()] = author.sha(p)
    author.save(folder / 'plan.lock.json', dict(
        created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        stage=stage,
        sources=sources,
        inputs_sha256=author.sha(folder / 'inputs.json'),
        prior_receipt_sha256=author.sha(PRIOR / 'delivery-verification.json'),
        prior_attempt_failure_sha256=author.sha(OUT / 'synthesized/failure.json'),
        runtime=runtime,
        python=sys.version,
        executable=sys.executable,
    ))
    return folder


def main():
    runtime = author.runtime_check()
    specs = all_specs()
    folder = freeze_wsl('synthesized-final', dict(
        specs_count=len(specs),
        heuristics=[h for h, _ in HEURISTICS] + ['poke2_lattice (T5/T6 G_domain)'],
        synth_timeout_seconds=SYNTH_TIMEOUT,
        hard_wall_timeout_seconds=HARD_WALL_TIMEOUT,
        upstream_cli_note='run.ml lines 183-209 ignore --ncom; verify --complete on (not phi_tilde) invokes Verify.verify with ncom=true',
    ), runtime)
    raw_dir = folder / 'runs'
    raw_dir.mkdir()
    records = []
    nonvacuity_records = []
    try:
        for s_idx, item in enumerate(specs):
            task = item['task']
            grammar = item['grammar']
            m1, m2 = item['m1'], item['m2']
            stem = f'{s_idx:02d}-{item["spec"]["name"]}'
            yml_path = raw_dir / f'{stem}.yml'
            yml_path.write_text(serialize(item['spec']), encoding='utf-8')

            # 1. Author parse check
            p_proc, p_out, p_err = author.invoke(raw_dir, f'{stem}-parse', [author.EXE, 'parse', yml_path])
            assert p_proc['exit_code'] == 0 and '{name=' in p_out, (stem, p_out, p_err)

            # 2. Extract author-generated SMT preamble + oper via verify --very-verbose and check non-vacuity SAT
            vv_proc, vv_out, vv_err = author.invoke(raw_dir, f'{stem}-vv',
                [author.EXE, 'verify', '--very-verbose', '--prover', 'z3', yml_path, m1, m2, 'true'])
            left = vv_out.index('(set-logic ALL)')
            right = vv_out.index('(check-sat)', left)
            smt_prefix = vv_out[left:right]
            assert smt_prefix.count('(assert ') == 1
            nv_smt = (smt_prefix[:smt_prefix.rindex('(assert ')]
                      + f'(assert (and oper (not err) {item["spec"]["precondition"]}))\n(check-sat)\n')
            nv_path = raw_dir / f'{stem}-nonvacuity.smt2'
            nv_path.write_text(nv_smt, encoding='utf-8')
            nv_proc, nv_out, nv_err = author.invoke(raw_dir, f'{stem}-nonvacuity', [author.Z3, nv_path])
            assert not nv_err and nv_out.strip() == 'sat', (stem, nv_out, nv_err)
            nonvacuity_records.append(dict(spec=item['spec']['name'], task=task, grammar=grammar, result='sat', process=nv_proc))

            # 3. Run heuristics
            run_configs = list(HEURISTICS)
            if grammar == 'G_domain' and task in LATTICE_TASKS:
                run_configs.append(('poke2_lattice', ['--poke2', '--lattice', '--lattice-timeout', str(SYNTH_TIMEOUT)]))

            for h_name, flags in run_configs:
                run_name = f'{stem}-synth-{h_name}'
                t0 = perf_counter()
                s_proc, s_out, s_err = invoke_bounded(
                    raw_dir, run_name,
                    [author.EXE, 'synth', '--prover', 'z3', '--timeout', str(SYNTH_TIMEOUT), *flags, yml_path, m1, m2],
                )
                wall_s = perf_counter() - t0
                if s_proc['hard_timeout'] or s_proc['exit_code'] != 0:
                    phi, phi_tilde = 'false', 'false'
                    benches = dict(predicates=None, predicates_filtered=None, predicates_in_lattice=None,
                                   smtqueries=None, mcqueries=0, time_lattice_construct=0.0,
                                   time_synth=wall_s, time=wall_s, answer_incomplete=True, n_atoms=0,
                                   hard_wall_timeout=s_proc['hard_timeout'])
                else:
                    phi, phi_tilde = parse_synth_stdout(s_out)
                    assert phi is not None and phi_tilde is not None, (run_name, s_out, s_err)
                    benches = parse_benches(s_err)
                    benches['hard_wall_timeout'] = False

                # Verify soundness (Valid) & completeness (Complete) of phi
                vc_proc, vc_out, vc_err = invoke_bounded(
                    raw_dir, f'{run_name}-verify-phi',
                    [author.EXE, 'verify', '--complete', '--prover', 'z3', yml_path, m1, m2, phi],
                    limit=30.0,
                )
                assert not vc_proc['hard_timeout'] and vc_proc['exit_code'] == 0, (run_name, vc_proc, vc_err)
                m_valid = re.search(r'^Valid: (true|false|unknown)\s*$', vc_out, re.M)
                m_comp = re.search(r'^Complete: (true|false|unknown)\s*$', vc_out, re.M)
                assert m_valid and m_comp, (run_name, vc_out, vc_err)
                assert m_valid.group(1) == 'true', (run_name, 'unsound phi!', phi, vc_out)

                # Verify soundness of phi_tilde via verify --complete on (not phi_tilde):
                # run.ml line 220 passes EUop(Not, (not phi_tilde)) == phi_tilde with ncom=true!
                neg_tilde = f'(not {phi_tilde})'
                vn_proc, vn_out, vn_err = invoke_bounded(
                    raw_dir, f'{run_name}-verify-phitilde',
                    [author.EXE, 'verify', '--complete', '--prover', 'z3', yml_path, m1, m2, neg_tilde],
                    limit=30.0,
                )
                assert not vn_proc['hard_timeout'] and vn_proc['exit_code'] == 0, (run_name, vn_proc, vn_err)
                mt_comp_valid = re.search(r'^Valid: (true|false|unknown)\s*$', vn_out, re.M)
                mt_ncom_sound = re.search(r'^Complete: (true|false|unknown)\s*$', vn_out, re.M)
                assert mt_comp_valid and mt_ncom_sound, (run_name, vn_out, vn_err)
                assert mt_ncom_sound.group(1) == 'true', (run_name, 'unsound phi_tilde!', phi_tilde, vn_out)

                row = dict(
                    index=len(records),
                    task=task,
                    grammar=grammar,
                    heuristic=h_name,
                    m1=m1,
                    m2=m2,
                    phi=phi,
                    phi_tilde=phi_tilde,
                    valid_phi=True,
                    complete_phi=(m_comp.group(1) == 'true'),
                    complete_phi_raw=m_comp.group(1),
                    valid_phi_tilde=True,
                    complete_phi_tilde=(mt_comp_valid.group(1) == 'true'),
                    benches=benches,
                    wall_seconds=wall_s,
                    synth_process=s_proc,
                    verify_phi_process=vc_proc,
                    verify_phitilde_process=vn_proc,
                )
                records.append(row)
                author.save(folder / 'records.json', records)
                print(f'SS1 [{len(records)}/38] {task} {grammar} {h_name}: complete={row["complete_phi"]} '
                      f'preds={benches.get("predicates")}->{benches.get("predicates_filtered")} '
                      f'smt={benches.get("smtqueries")} wall={wall_s:.3f}s phi={phi[:65]}', flush=True)

        author.save(folder / 'nonvacuity.json', nonvacuity_records)
        summary = dict(
            status='pass',
            specs=len(specs),
            nonvacuity_sat=len(nonvacuity_records),
            synth_runs=len(records),
            verify_calls=len(records) * 2 + len(specs),
            parse_calls=len(specs),
            all_phi_sound=all(r['valid_phi'] for r in records),
            all_phi_tilde_sound=all(r['valid_phi_tilde'] for r in records),
            hard_timeouts=sum(r['benches'].get('hard_wall_timeout', False) for r in records),
            complete_by_grammar={
                g: dict(
                    runs=sum(r['grammar'] == g for r in records),
                    complete=sum(r['grammar'] == g and r['complete_phi'] for r in records),
                    incomplete=sum(r['grammar'] == g and not r['complete_phi'] for r in records),
                )
                for g in ['G_atomic', 'G_domain']
            },
            total_recorded_smt_queries=sum(r['benches']['smtqueries'] or 0 for r in records),
            total_wall_seconds=sum(r['wall_seconds'] for r in records),
        )
        author.save(folder / 'summary.json', summary)
        print('SS1_SYNTH_OK', summary, flush=True)
    except Exception as exc:
        author.save(folder / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc(), completed=len(records)))
        raise


if __name__ == '__main__':
    main()
