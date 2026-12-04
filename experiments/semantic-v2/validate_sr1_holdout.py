"""New frozen-input validation for the unchanged SR1 rule and CoDesign baseline."""
from copy import deepcopy
import hashlib
import importlib.util
from itertools import combinations
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'experiments/semantic-reference'))
from reference import assess, settle
from rules import zero_unbind_rule
from run import encode, candidate_orders


def corpus():
    rng = Random(862137)
    for family in ['chain3', 'chain4', 'fork4', 'branch4']:
        for i in range(120):
            state = {k: {'x': rng.choice([-3, 2, 5]), 'y': 0, 'name': k, 'binding': None}
                     for k in ('abc' if family == 'chain3' else 'abcd')}
            edges = [('a', 'b'), ('b', 'c')]
            if family == 'chain4':
                edges.append(('c', 'd'))
            elif family == 'fork4':
                edges = [('a', 'b'), ('a', 'c'), ('a', 'd')]
            elif family == 'branch4':
                edges.append(('a', 'd'))
            for source, target in edges:
                state[target]['binding'] = dict(source=source, weight=rng.choice([-2, -1, 0, 2]), bias=rng.choice([-2, 3]))
            state = settle(state)
            history = [] if i % 2 == 0 else [dict(base=0, changes={'a': {'x': -5}}), dict(base=1, changes={'a': {'x': 4}})]
            target = rng.choice([t for _, t in edges])
            operations = [dict(base=len(history), changes={target: {'binding': None}}),
                          dict(base=len(history), changes={'a': {'x': rng.choice([-4, 1, 6])}})]
            yield dict(name=f'{family}_{i:03}', initial=state, history=history, operations=operations)
    state = {k: {'x': 0, 'y': 0, 'name': k, 'binding': None} for k in 'abc'}
    operations = [dict(base=0, changes={k: {'binding': dict(source=s, weight=0, bias=0)}}) for k, s in zip('abc', 'bca')]
    for pair in combinations(operations, 2):
        yield dict(name='cycle_pair_' + str(len(pair)) + '_' + next(iter(pair[0]['changes'])) + next(iter(pair[1]['changes'])), initial=state, history=[], operations=list(pair))
    yield dict(name='cycle_triple', initial=state, history=[], operations=operations)


def main():
    output = ROOT / 'results/semantic-v2/2026-11-24/sr1-holdout'
    output.mkdir(parents=True, exist_ok=True)
    inputs = list(corpus())
    input_text = ''.join(encode(item) + '\n' for item in inputs)
    frozen_path = output / 'inputs.jsonl'
    if frozen_path.exists():
        assert frozen_path.read_text(encoding='utf-8') == input_text, 'Changed holdout inputs'
    else:
        frozen_path.write_text(input_text, encoding='utf-8', newline='\n')
    spec = importlib.util.spec_from_file_location('baseline_core', ROOT / 'plugin/co_design/core.py')
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    from reference import replay
    counts = dict(cases=0, safe=0, conflict=0, r1_hits=0, r1_mismatches=0, unsafe_baseline=0, baseline_over_coordination=0)
    lines = []
    for item in inputs:
        result = assess(item['initial'], item['history'], item['operations'])
        current = replay(item['initial'], item['history'])[-1]
        rule = zero_unbind_rule(current, len(item['history']), item['operations'])
        baseline = candidate_orders(core, item, result)
        counts['cases'] += 1
        counts['safe' if result['status'] == 'SAFE' else 'conflict'] += 1
        counts['r1_hits'] += rule is not None
        counts['r1_mismatches'] += rule is not None and result['status'] != 'SAFE'
        counts['unsafe_baseline'] += sum(o['classification'] in {'unsafe_accept', 'state_mismatch'} for o in baseline)
        counts['baseline_over_coordination'] += sum(o['classification'] == 'over_coordination' for o in baseline)
        lines.append(encode(dict(**item, reference=result, r1=rule, baseline=baseline)))
    (output / 'records.jsonl').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    counts['inputs_sha256'] = hashlib.sha256(input_text.encode()).hexdigest()
    (output / 'summary.json').write_text(encode(counts) + '\n', encoding='utf-8')
    print(encode(counts))
    assert counts['r1_mismatches'] == counts['unsafe_baseline'] == 0


if __name__ == '__main__':
    main()
