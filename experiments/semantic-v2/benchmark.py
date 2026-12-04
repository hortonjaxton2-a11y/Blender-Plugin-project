"""Fixed local workload. Includes whole-base validation and cache guard cost."""
from collections import defaultdict
import argparse
import hashlib
import json
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter_ns

from codec import encode
from corpus import affine, node, op
from evidence_cache import EvidenceCache
import detector
import reference


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    out = root / 'results/semantic-v2/2026-11-24' / args.run_id
    out.mkdir(parents=True, exist_ok=False)
    samples, rows = [], []
    operations = [op('t', expr=None), {'base': 0, 'writes': {'a': {'x': 2}, 'b': {'x': 4}}}]
    for size in [16, 64, 256]:
        state = {'a': node(1), 'b': node(2), 't': node(expr=affine(('a', -2), ('b', 1))),
                 'd': node(expr=affine(('t', 2)))}
        state.update({f'z{i:03d}': node(i) for i in range(size - 4)})
        for mode in ['reference', 'full', 'slice', 'rules', 'cache']:
            cache = EvidenceCache()
            samples_by_mode = []
            for rep in range(-3, 15):
                context = {**state, 'z000': node(rep + 50)}
                start = perf_counter_ns()
                if mode == 'cache':
                    answer = cache.assess(context, operations, 0)
                elif mode == 'reference':
                    answer = reference.assess(context, [], operations)
                else:
                    answer = detector.assess(context, [], operations, mode)
                elapsed = perf_counter_ns() - start
                assert answer['status'] == 'SAFE' and answer['state']['z000']['x'] == rep + 50
                if rep >= 0:
                    sample = dict(nodes=size, mode=mode, repetition=rep, elapsed_ns=elapsed, work=answer['work'], hit=answer.get('cache_hit', False))
                    samples.append(sample)
                    samples_by_mode.append(elapsed)
            rows.append(dict(nodes=size, mode=mode, median_ms=median(samples_by_mode)/1e6,
                             min_ms=min(samples_by_mode)/1e6, max_ms=max(samples_by_mode)/1e6,
                             nodes_evaluated=answer['work']['nodes_evaluated']))
    (out / 'samples.json').write_text(json.dumps(samples, indent=2) + '\n', encoding='utf-8')
    result = dict(python=sys.executable, python_version=platform.python_version(), platform=platform.platform(),
                  warmups=3, repetitions=15, rows=rows,
                  fixed_workload='two free assignments cancel at a two-input target, concurrent unbind; unrelated outer node changes each query',
                  limits='one synthetic locality workload and fixed mode order; no real-user or network performance claim',
                  files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob('*.py')})
    (out / 'summary.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(encode(rows))


if __name__ == '__main__':
    main()
