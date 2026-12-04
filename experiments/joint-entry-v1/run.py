"""Freeze, independently validate, and separately measure the limited C7 rule."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from itertools import permutations
from pathlib import Path
import random
from statistics import median
import sys
from time import perf_counter_ns
import traceback

START = perf_counter_ns()
from joint import ROOT, search
from je_cases import corpus
from os4_support import bs2, read, save, encode, decode, key, sha, exact, total_orders, solve, equal, OUT as OLD

HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/joint-entry-v1/2026-12-01'
MODES = ['c6', 'c7']
IMPORT_NS = perf_counter_ns() - START


def freeze(name, data):
    prior = read(OLD / 'observed/plan.lock.json')
    for p, h in {**prior['sources'], **prior['preserved']}.items(): assert sha(ROOT/p) == h, p
    out = OUT/name; out.mkdir(parents=True, exist_ok=False); save(out/'inputs.json', data)
    paths = {ROOT/p for p in prior['sources']} | set(HERE.glob('*.py')) | {HERE/'PROTOCOL.md',
        ROOT/'experiments/fallback-gap-v1/BASELINE_CONTRACT.md', ROOT/'references/algorithm-baselines/servois2-atva2023-v1/source.lock.json'}
    sources = {}
    for p in sorted(paths):
        rel = p.relative_to(ROOT); target = out/'source-snapshot'/rel
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(p.read_bytes()); sources[rel.as_posix()] = sha(p)
    preserved = dict(prior['preserved'])
    for p in ['results/order-search-v4/2026-12-01/delivery-verification.json', 'results/fallback-gap-v1/2026-12-01/verification.json']:
        preserved[p] = sha(ROOT/p)
    save(out/'plan.lock.json', dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(), sources=sources,
        preserved=preserved, inputs_sha256=sha(out/'inputs.json'), dependency=prior['dependency'],
        python_executable=sys.executable, python_version=sys.version, import_ns=IMPORT_NS))
    return out


def coverage(q, rows):
    joint = [r for r in rows if r.get('kind') == 'joint_atomic_source_domain']
    if not joint: return dict(entries=0, vectors=0, orders=0)
    hc = bs2.oracle.hc; names, views = hc.context_views(q['history'], q['proposals'])
    work = dict(nodes_evaluated=0, state_evaluations=0, orders=0); entries = []; orders = 0
    for order in permutations(q['history'] + q['proposals']):
        pos = {e['id']: i for i, e in enumerate(order)}
        if any(pos[p] >= pos[e['id']] for e in order for p in views[e['id']]): continue
        if any(pos[a] >= pos[b] for a,b in q['edges']): continue
        orders += 1; state = hc.kernel.settle(q['initial'], work)
        for e in order:
            try: state = hc.step(state, e, work)
            except ValueError: break
            for row in joint:
                if e['id'] != row['necessary']['after']: continue
                vector = {s: state[s]['x'] for s in row['vectors'][0]}
                value = state[row['necessary']['target']]['x']
                assert vector in row['vectors'] and value in row['domain'], (vector, value, row)
                entries.append(dict(order=[e['id'] for e in order], binder=e['id'], vector=vector, value=value))
    return dict(entries=len(entries), vectors=len(entries), orders=orders, records=entries)


def validate():
    data = corpus()
    assert len(data['entries']) == 1213 and len(data['unique']) == 1212
    assert Counter(r['kind'] for r in data['entries']) == dict(manual_new=12, generated_new=144, inherited=1057)
    out = freeze('validated-final', data); records = []; smt_cache = {}; uses = []
    smt_file = (out/'smt.jsonl').open('w', encoding='utf-8')
    def check_smt(q, ref, case):
        k = key(q)
        if k not in smt_cache:
            result = solve(q); index = len(smt_cache); smt_cache[k] = (index, result)
            smt_file.write(encode(dict(index=index, query=q, result=result))+'\n'); smt_file.flush()
        index, result = smt_cache[k]; assert equal(result, ref), (case, 'smt')
        uses.append(dict(case=case, smt=index))
    with (out/'records.jsonl').open('w', encoding='utf-8') as log:
        for i, row in enumerate(data['unique']):
            try:
                q = row['query']; ref = exact(q); results = {m: search(q, m, True) for m in MODES}
                for m, r in results.items():
                    assert (r['status'], r['min_edges'], r['base_label']) == (ref['status'], ref['min_edges'], ref['base_label']), (i, m)
                    if r['status'] == 'PLANNED':
                        chosen = dict(q, edges=q['edges']+r['extra_edges']); oracle = bs2.independent(chosen)
                        assert oracle['status'] == 'SAFE' and oracle['state'] == r['state']
                cert = results['c7']['certificate']; rejected = bool(cert and cert['kind'] == 'joint_atomic_entry_exclusion')
                covered = coverage(q, results['c7']['domains'])
                if row['kind'] != 'inherited' or rejected:
                    check_smt(q, ref['attempts'][0]['result'], i)
                    if ref['base_label'] == 'CONFLICT':
                        totals = total_orders(q)
                        if rejected: assert totals and all(t['result']['status'] == 'CONFLICT' for t in totals)
                        for t in totals: check_smt(dict(q, edges=q['edges']+t['extra_edges']), t['result'], i)
                record = dict(index=i, **row, reference=ref, results=results, coverage=covered)
                records.append(record); log.write(encode(record)+'\n'); log.flush()
                if i%100 == 0: print(f'validated {i+1}/{len(data["unique"])}', flush=True)
            except Exception as exc:
                save(out/'failure.json', dict(index=i, row=row, error=repr(exc), trace=traceback.format_exc())); raise
    smt_file.close()
    for row, index in zip(data['entries'], data['mapping']):
        r = records[index]
        if 'expected' in row:
            assert r['reference']['status'] == row['expected'], row['name']
            assert bool((r['results']['c7']['certificate'] or {}).get('kind') == 'joint_atomic_entry_exclusion') == row['expected_c7'], row['name']
    save(out/'smt-uses.json', uses)
    summary = dict(status='pass', source_entries=len(data['entries']), unique=len(records),
        source_kinds=dict(Counter(r['kind'] for r in data['entries'])), unique_kinds=dict(Counter(r['kind'] for r in records)),
        mode_comparisons=2*len(records), statuses=dict(Counter(r['reference']['status'] for r in records)),
        smt_unique=len(smt_cache), smt_uses=len(uses),
        joint_domain_inputs=sum(bool(r['coverage']['orders']) for r in records), joint_entry_checks=sum(r['coverage']['entries'] for r in records),
        certificates={m:dict(Counter((r['results'][m]['certificate'] or {}).get('kind', 'none') for r in records)) for m in MODES},
        checks={m:sum(r['results'][m]['counts']['checks'] for r in records) for m in MODES})
    save(out/'summary.json', summary); print(encode(summary), flush=True)


def observed():
    old = read(OLD/'observed/records.json'); uses = read(OLD/'observed/uses.json')
    out = freeze('observed', dict(records=old, uses=uses)); records = []
    for row in old:
        q = row['query']; a = search(q, 'c6', True); b = search(q, 'c7', True)
        assert all(a[k] == b[k] for k in ['status','min_edges','extra_edges','certificate'])
        assert (a['status'], a['min_edges']) == (row['reference']['status'],row['reference']['min_edges'])
        records.append(dict(index=row['index'], domains=[d for d in b['domains'] if d.get('kind') == 'joint_atomic_source_domain'], result=b))
    save(out/'records.json', records)
    summary = dict(status='pass', calls=len(uses), unique=len(records), mode_comparisons=2*len(records),
        joint_domain_calls=sum(bool(records[u['index']]['domains']) for u in uses), new_host_runs=0)
    save(out/'summary.json',summary); print(encode(summary))


def measure():
    source = OUT/'validated-final'; assert read(source/'summary.json')['status'] == 'pass'
    rows = [decode(s) for s in (source/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    for p,h in read(source/'plan.lock.json')['sources'].items(): assert sha(ROOT/p) == h, p
    out = freeze('measured', dict(validation=sha(source/'summary.json'), queries=[r['query'] for r in rows], repeats=3, seed=2026120112))
    rng = random.Random(2026120112); samples = []
    for m in MODES: search(rows[0]['query'], m)
    with (out/'samples.jsonl').open('w', encoding='utf-8') as log:
        for repeat in range(3):
            for r in rows:
                modes = MODES.copy(); rng.shuffle(modes)
                for m in modes:
                    start = perf_counter_ns(); result = search(r['query'], m); elapsed = perf_counter_ns()-start
                    expected = r['results'][m]
                    assert all(result[k] == expected[k] for k in ['status','min_edges','extra_edges','counts','certificate'])
                    sample = dict(index=r['index'], repeat=repeat, mode=m, elapsed_ns=elapsed)
                    samples.append(sample); log.write(encode(sample)+'\n'); log.flush()
                if r['index']%250 == 0: print(f'measure {repeat+1}: {r["index"]+1}/{len(rows)}', flush=True)
    values = {}
    for s in samples: values.setdefault((s['index'], s['mode']), []).append(s['elapsed_ns'])
    paired = []
    for r in rows:
        times = {m:median(values[r['index'],m]) for m in MODES}
        joint = bool((r['results']['c7']['certificate'] or {}).get('kind') == 'joint_atomic_entry_exclusion')
        paired.append(dict(index=r['index'], kind=r['kind'], status=r['reference']['status'], base_label=r['reference']['base_label'],
                           joint=joint, median_ns=times, ratio=times['c7']/times['c6']))
    groups = {}
    for scope in ['all', 'new', 'inherited', 'joint_excluded']:
        for status in ['all', 'PLANNED', 'UNRESOLVED', 'REJECTED']:
            chosen = [p for p in paired if (scope == 'all' or scope == 'new' and p['kind'] != 'inherited' or scope == 'inherited' and p['kind'] == 'inherited' or scope == 'joint_excluded' and p['joint']) and (status == 'all' or p['status'] == status)]
            if chosen: groups[scope+'/'+status] = dict(inputs=len(chosen), paired_ratio=median(p['ratio'] for p in chosen),
                slower=sum(p['ratio']>1 for p in chosen), median_ms={m:median(p['median_ns'][m] for p in chosen)/1e6 for m in MODES})
    save(out/'paired.json', paired); save(out/'summary.json', dict(status='pass', samples=len(samples), inputs=len(rows), groups=groups))
    print(encode(groups), flush=True)


if __name__ == '__main__':
    {'validate':validate, 'observed':observed, 'measure':measure}[sys.argv[1]]()
