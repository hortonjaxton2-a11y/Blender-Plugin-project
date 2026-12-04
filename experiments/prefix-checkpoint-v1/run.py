"""Pre-registered IS1 validation and paired complete-cost measurements."""
from collections import Counter
from copy import deepcopy
import gc
import random
from statistics import median
import sys
from time import perf_counter_ns
import traceback
import tracemalloc

from common import baseline, oracle, encode, read, save, semantic, digest, freeze, OUT
from checkpoint import Checkpoint
import cases

MODES = ['baseline', 'cold', 'growth']
VALIDATED = 'validated-final'


def compare_inherited(q, results):
    semantic_results = [semantic(r) for r in results]
    if len({encode(r) for r in semantic_results}) == 1:
        return dict(byte_equal=True)
    normalized = deepcopy(semantic_results)
    for r in normalized:
        assert r['status'] == 'CONFLICT'
        del r['witness']['ideal_mask']
    assert len({encode(r) for r in normalized}) == 1
    prep = oracle._prepare_independent(q)
    checks = []
    for result in results:
        w = result['witness']
        mask, b = w['ideal_mask'], w['next_idx']
        assert not mask & (1 << b)
        ids = {e['id'] for i, e in enumerate(prep['events']) if mask & (1 << i)}
        assert all(prep['predecessors'][eid] <= ids for eid in ids)
        assert prep['predecessors'][prep['events'][b]['id']] <= ids
        events = [e for i, e in enumerate(prep['events']) if mask & (1 << i) or i == b]
        preds = {e['id']: prep['predecessors'][e['id']] & ids for e in events}
        preds[prep['events'][b]['id']] = ids
        work = dict(nodes_evaluated=0, state_evaluations=0, orders=0)
        check = oracle._replay_toposorts(q['initial'], events, prep['views'], preds, prep['effects'], work, 128)
        assert check['status'] == 'CONFLICT', check
        checks.append(dict(mask=mask, independent=check))
    return dict(byte_equal=False, independently_valid_witnesses=checks)


def emit(file, row):
    file.write(encode(row) + '\n')
    file.flush()


def validate(folder, inputs):
    counts = Counter()
    cache = Checkpoint()
    with (folder / 'records.jsonl').open('w', encoding='utf-8') as f:
        for idx, item in enumerate(inputs['inherited_unique']):
            q = item['query']
            ref = baseline.exact_summary(q)
            cold = Checkpoint().assess(q)
            reused = cache.assess(q)
            row = dict(kind='inherited', name=item['name'], query_sha256=digest(q),
                       baseline=ref, cold=cold, growth=reused)
            emit(f, row)
            comparison = compare_inherited(q, [ref, cold, reused])
            emit(f, dict(kind='inherited_comparison', name=item['name'], **comparison))
            counts['inherited_byte_equal' if comparison['byte_equal'] else 'inherited_witness_variation'] += 1
            counts['inherited'] += 1
            if idx % 100 == 0:
                print('inherited', idx, flush=True)
        for stream in inputs['streams']:
            cache = Checkpoint()
            for item in stream['queries']:
                q = item['query']
                ref = baseline.exact_summary(q)
                cold = Checkpoint().assess(q)
                reused = cache.assess(q, stream['name'])
                independent = oracle.topo_replay_oracle(q, max_orders=128)
                row = dict(kind='new', name=item['name'], query_sha256=digest(q),
                           baseline=ref, cold=cold, growth=reused,
                           cache=cache.last, oracle=independent)
                emit(f, row)
                assert encode(semantic(ref)) == encode(semantic(cold)) == encode(semantic(reused)), item['name']
                if independent['status'] == 'BUDGET_EXCEEDED':
                    counts['oracle_budget'] += 1
                else:
                    assert ref['status'] == independent['status'], item['name']
                    if ref['status'] == 'SAFE':
                        assert ref['state'] == independent['state'], item['name']
                        assert encode(ref['state']) == encode(independent['state']), item['name']
                    counts['oracle_pass'] += 1
                counts['new'] += 1
                counts['new_' + ref['status']] += 1
                print('new', item['name'], ref['status'], independent['status'], flush=True)
        cache = Checkpoint()
        for name, q, scope in cases.boundaries():
            ref = baseline.exact_summary(q)
            actual = cache.assess(q, scope)
            # repr preserves deliberate invalid Python types; do not JSON-roundtrip them.
            emit(f, dict(kind='boundary', name=name, query_repr=repr(q), scope=scope,
                         baseline=ref, growth=actual, cache=cache.last))
            assert encode(semantic(ref)) == encode(semantic(actual)), name
            counts['boundary'] += 1
        name, q, scope = cases.boundaries()[0]
        actual = cache.assess(q, scope)
        assert actual['status'] == 'SAFE'
        actual['state']['a']['x'] = 999
        ref = baseline.exact_summary(q)
        actual = cache.assess(q, scope)
        emit(f, dict(kind='boundary', name='caller_mutation', baseline=ref, growth=actual))
        assert encode(semantic(ref)) == encode(semantic(actual))
        counts['boundary'] += 1
    result = dict(status='pass', counts=dict(counts),
                  inherited_sources=len(inputs['inherited_sources']),
                  inherited_unique=len(inputs['inherited_unique']))
    save(folder / 'summary.json', result)
    print(encode(result), flush=True)


def invoke(mode, cache, q, scope):
    if mode == 'baseline':
        return baseline.exact_summary(q), None
    if mode == 'cold' or cache is None:
        cache = Checkpoint()
    return cache.assess(q, scope), cache


def measure(folder, inputs):
    validation = [read_line for read_line in
                  (OUT / VALIDATED / 'records.jsonl').read_text(encoding='utf-8').splitlines()]
    from common import decode
    expected = {r['name']: digest(semantic(r['baseline']))
                for r in map(decode, validation) if r['kind'] == 'new'}
    rows = []
    rng = random.Random(cases.SEED)
    with (folder / 'timings.jsonl').open('w', encoding='utf-8') as f:
        for repeat in range(3):
            for stream in inputs['streams']:
                modes = rng.sample(MODES, len(MODES))
                for mode in modes:
                    cache = None
                    for item in stream['queries']:
                        start = perf_counter_ns()
                        result, cache = invoke(mode, cache, item['query'], stream['name'])
                        elapsed = perf_counter_ns() - start
                        checksum = digest(semantic(result))
                        row = dict(repeat=repeat, stream=stream['name'], family=stream['family'],
                                   name=item['name'], k=item['k'], mode=mode, elapsed_ns=elapsed,
                                   semantic_sha256=checksum, work=result['work'],
                                   cache=deepcopy(cache.last) if cache else {})
                        emit(f, row)
                        rows.append(row)
                        assert checksum == expected[item['name']], item['name']
                print('timing', repeat, stream['name'], flush=True)
    # Allocation tracing is a separate execution; these times never enter speed ratios.
    memory = []
    for stream in inputs['streams']:
        for mode in MODES:
            gc.collect()
            tracemalloc.start()
            cache = None
            for item in stream['queries']:
                result, cache = invoke(mode, cache, item['query'], stream['name'])
            current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            assert digest(semantic(result)) == expected[item['name']]
            memory.append(dict(stream=stream['name'], family=stream['family'], mode=mode,
                               retained_bytes=current, peak_bytes=peak,
                               snapshots=cache.nodes if cache else 0))
            save(folder / 'memory.json', memory)
            print('memory', stream['name'], mode, peak, flush=True)
    # Standalone prepare stage attribution, including checkpoint construction.
    preparation = []
    for repeat in range(3):
        for stream in inputs['streams']:
            for item in stream['queries']:
                q = item['query']
                plan = baseline.build_plan_unbounded(q['history'], q['proposals'], q['edges'])
                args = (q['initial'], plan['events'], plan['sequences'], plan['causal'], plan['history_size'])
                effects = {}
                for mode in rng.sample(['baseline', 'cold'], 2):
                    work = baseline.hc.kernel.new_work()
                    start = perf_counter_ns()
                    if mode == 'baseline':
                        effect = baseline.hc.prepare_effects(*args, work)
                        stats = {}
                    else:
                        cache = Checkpoint()
                        effect = cache.prepare(*args, work)
                        stats = cache.last
                    elapsed = perf_counter_ns() - start
                    effects[mode] = encode(effect)
                    preparation.append(dict(repeat=repeat, name=item['name'], family=stream['family'],
                                            k=item['k'], mode=mode, elapsed_ns=elapsed, work=work, cache=stats))
                assert effects['baseline'] == effects['cold'], item['name']
            print('preparation', repeat, stream['name'], flush=True)
    save(folder / 'preparation.json', preparation)
    summary = []
    for family in cases.FAMILIES:
        for k in cases.TIERS:
            selected = [r for r in rows if r['family'] == family and r['k'] == k]
            paired = {}
            times = {}
            for mode in MODES:
                times[mode] = median(r['elapsed_ns'] for r in selected if r['mode'] == mode) / 1e6
                if mode != 'baseline':
                    ratios = []
                    for name in sorted({r['name'] for r in selected}):
                        b = median(r['elapsed_ns'] for r in selected if r['name'] == name and r['mode'] == 'baseline')
                        c = median(r['elapsed_ns'] for r in selected if r['name'] == name and r['mode'] == mode)
                        ratios.append(c / b)
                    paired[mode] = dict(median_ratio=median(ratios), slower=sum(x > 1 for x in ratios), n=len(ratios))
            summary.append(dict(family=family, k=k, median_ms=times, paired=paired))
    flows = []
    for stream in inputs['streams']:
        times = {mode: median(sum(r['elapsed_ns'] for r in rows
                                 if r['stream'] == stream['name'] and r['repeat'] == rep and r['mode'] == mode)
                              for rep in range(3)) for mode in MODES}
        flows.append(dict(stream=stream['name'], family=stream['family'], median_flow_ns=times,
                          cold_ratio=times['cold'] / times['baseline'], growth_ratio=times['growth'] / times['baseline']))
    save(folder / 'summary.json', dict(status='pass', calls=len(rows), preparation_calls=len(preparation),
                                      memory_flows=len(memory), per_family_k=summary, flows=flows))
    print('measured pass', len(rows), flush=True)


def main(stage):
    if stage == VALIDATED:
        sources = cases.inherited()
        unique = {}
        for item in sources:
            unique.setdefault(encode(item['query']), item)
        inputs = dict(inherited_sources=sources, inherited_unique=list(unique.values()), streams=cases.streams(),
                      boundary_construction='cases.boundaries(), in-memory types')
    elif stage == 'measured':
        assert read(OUT / VALIDATED / 'summary.json')['status'] == 'pass'
        from common import sha
        inputs = dict(streams=read(OUT / VALIDATED / 'inputs.json')['streams'],
                      validated_summary_sha256=sha(OUT / VALIDATED / 'summary.json'),
                      validated_records_sha256=sha(OUT / VALIDATED / 'records.jsonl'))
    else:
        raise ValueError(stage)
    folder = freeze(stage, inputs)
    try:
        (validate if stage == VALIDATED else measure)(folder, inputs)
    except Exception:
        save(folder / 'failure.json', dict(traceback=traceback.format_exc()))
        raise


if __name__ == '__main__':
    main(sys.argv[1])
