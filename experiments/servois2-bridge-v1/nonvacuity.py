"""Check that author-generated transition premises are satisfiable for all 86 inputs."""
from pathlib import Path
import json
import subprocess
from execute import begin, invoke, save, RESULTS, RUNTIME

folder = begin('antecedent-check')
(folder / 'nonvacuity.py').write_bytes(Path(__file__).read_bytes())
source = RESULTS / 'mapped-returns/cases'
records = []
for index in range(86):
    spec_file = source / f'{index:03d}-validity_returns.yml'
    spec = json.loads(spec_file.read_text())
    result = invoke(folder, f'{index:03d}-author', ['verify', '--very-verbose', '--prover', 'z3',
                                                  str(spec_file), 'p', 'q', 'true'])
    assert result['exit_code'] == 0 and not result['timeout'], result
    output = result['stdout']
    start = output.index('(set-logic ALL)')
    end = output.index('(check-sat)', start)
    smt = output[start:end]
    assert smt.count('(assert ') == 1
    position = smt.rindex('(assert ')
    # Retain the author's declarations and transition formula; replace only the query.
    smt = smt[:position] + f'(assert (and oper (not err) {spec["precondition"]}))\n(check-sat)\n'
    target = folder / f'{index:03d}-antecedent.smt2'; target.write_text(smt)
    checked = subprocess.run([str(RUNTIME / 'sysroot/usr/bin/z3'), str(target)],
                             capture_output=True, text=True, timeout=30)
    (folder / f'{index:03d}-antecedent.stdout.txt').write_text(checked.stdout)
    (folder / f'{index:03d}-antecedent.stderr.txt').write_text(checked.stderr)
    records.append(dict(index=index, author=result, antecedent_stdout=checked.stdout.strip(),
                        antecedent_stderr=checked.stderr, exit_code=checked.returncode))
    save(folder / 'records.json', records)
    assert checked.returncode == 0 and checked.stdout.strip() == 'sat' and not checked.stderr, records[-1]
    if index % 20 == 0: print('nonvacuous', index + 1, flush=True)
save(folder / 'summary.json', dict(status='pass', inputs=86, author_diagnostic_calls=86,
                                  direct_z3_checks=86, sat=86, unsat=0, unknown=0))
print('NONVACUITY_OK')
