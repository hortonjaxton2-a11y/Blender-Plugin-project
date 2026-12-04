"""Scoped HC2 examples; not inputs to the peer's single-mesh model."""
from copy import deepcopy
from itertools import combinations
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/peer-compare-v1/2026-11-30/binding'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'experiments/binding-semantics-v2'))
import runtime
from bs_cases import event, query, scenario

cases = []
for name, family, expected in [('takeover_follow', 0, 'SAFE'),
                                ('freeze_binding', 1, 'CONFLICT'),
                                ('freeze_after_binding', 5, 'SAFE')]:
    q, label = scenario(family)
    assert label == expected
    cases.append(dict(name=name, query=q, expected=expected))

# Equal initial values remove value disagreements: the only obstruction in
# the triple is the structural reference cycle, regardless of execution order.
state = {key: dict(x=0, expr=None) for key in ['a', 'b', 'c']}
ops = [event('bind_' + target, target,
             expr=dict(kind='affine', terms=[[source, 1]], bias=0))
       for target, source in [('a', 'b'), ('b', 'c'), ('c', 'a')]]
for subset in combinations(ops, 2):
    cases.append(dict(name='+'.join(e['id'] for e in subset),
                      query=query(state, [], list(subset), []), expected='SAFE'))
cases.append(dict(name='three_binding_cycle', query=query(state, [], ops, []), expected='CONFLICT'))

OUT.mkdir(exist_ok=False)
runtime.save(OUT / 'inputs.json', cases)
sources = {}
for module in list(sys.modules.values()):
    path = getattr(module, '__file__', None)
    if not path:
        continue
    path = Path(path).resolve()
    if path.is_relative_to(ROOT) and path.suffix == '.py':
        sources[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
sources[Path(__file__).resolve().relative_to(ROOT).as_posix()] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
runtime.save(OUT / 'source-manifest.json', {'files': sources})

rows = []
for case in cases:
    q = case['query']
    independent = runtime.independent(deepcopy(q))
    candidate = runtime.invoke('full', None, deepcopy(q))
    assert runtime.equal(candidate, independent), case['name']
    assert candidate['status'] == case['expected'], (case['name'], candidate)
    rows.append(dict(name=case['name'], expected=case['expected'],
                     candidate=candidate, independent=independent,
                     peer_applicability='not_applicable'))
runtime.save(OUT / 'results.json', rows)
runtime.save(OUT / 'summary.json', dict(status='pass', cases=len(rows),
                                      scope='Diagnostic examples, inherited HC2 cases explicitly identified; no new accuracy sample.'))
print(json.dumps([dict(name=r['name'], status=r['candidate']['status']) for r in rows]))
