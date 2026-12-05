"""TS2 read-only full-chain reconstruction (SR1..FP2). --write creates new evidence and rev63 backups."""
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/thesis-evidence-v2/2026-12-05'
DOC = ROOT / 'study/thesis-evidence-2026-12-05'
PRIOR = ROOT / 'results/float-protocol-v1/2026-12-05/delivery-verification.json'
PACKAGE_BASELINE = ROOT / '.research/verification/2026-11-24-preparation-audit.json'
MUTABLE = ['.research/STATE.md', 'study/research-progress-2026-11-24.md']
BACKUPS = [
    '.research/verification/STATE-before-2026-12-05-ts2-rev63.md',
    '.research/verification/plan-before-2026-12-05-ts2-rev63.md',
]
HEX = re.compile(r'[0-9a-f]{64}\Z')

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from ts2_catalog import STAGES, EXTRA_RECEIPTS


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def save(p, v):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n', encoding='utf-8')


def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def receipts():
    rows = []
    for name, directory, contract, reference, fields in STAGES:
        base = ROOT / 'results' / directory
        paths = sorted(p for p in base.glob('*/*verification.json') if 'attempt' not in p.parent.name)
        primary = [p for p in paths if p.name == 'delivery-verification.json']
        if not primary:
            primary = [p for p in paths if p.name == 'verification.json']
        assert len(primary) == 1, (name, primary)
        p = primary[0]
        data = read(p)
        metrics = {k: data[k] for k in fields}
        if name in ['OS3', 'OS4']:
            assert data['mode_comparisons'] % 4 == 0
            metrics['inputs_from_four_modes'] = data['mode_comparisons'] // 4
        if name == 'TA1':
            ta1_sum_rel = 'results/me1-theory-audit-v1/2026-12-04/primary/summary.json'
            assert sha(ROOT / ta1_sum_rel) == data['artifacts'][ta1_sum_rel]
            ta1_sum = read(ROOT / ta1_sum_rel)
            metrics = dict(
                detection_inputs=ta1_sum['detection']['inputs'],
                planning_inputs=len(ta1_sum['planning']),
                subset_sum_reductions=ta1_sum['reductions']['reductions'],
                unknown_injected_positions=ta1_sum['unknown']['injected_positions'],
                inherited_planning_inputs=ta1_sum['regression']['inherited_inputs'],
            )
        if name == 'FP2':
            metrics['reopened_files'] = data['native_totals']['reopened_files']
            metrics['resolved_chains_per_mode'] = data['prepared']['resolved_resubmission_chains_per_mode']
        rows.append(dict(
            stage=name,
            directory=directory,
            contract=contract,
            reference=reference,
            path=p.relative_to(ROOT).as_posix(),
            sha256=sha(p),
            metrics=metrics,
            supplementary=[x.relative_to(ROOT).as_posix() for x in paths if x != p],
        ))
    return rows


def inventory(catalog):
    prior = read(PRIOR)
    preserved = {p: h for p, h in prior['artifacts'].items() if p not in MUTABLE}
    preserved[PRIOR.relative_to(ROOT).as_posix()] = sha(PRIOR)

    cache = {}

    def current(path):
        path = path.resolve()
        relative = path.relative_to(ROOT).as_posix()
        if relative not in cache:
            if relative in MUTABLE and (ROOT / BACKUPS[MUTABLE.index(relative)]).is_file():
                target = ROOT / BACKUPS[MUTABLE.index(relative)]
            else:
                target = path
            cache[relative] = sha(target)
        return cache[relative]

    for p, h in preserved.items():
        assert current(ROOT / p) == h, p

    pkg = read(PACKAGE_BASELINE)['package']
    assert sha(ROOT / 'dist/CoDesign-0.1.0.zip') == pkg['archive_sha256']
    for fname, item in pkg['files'].items():
        assert sha(ROOT / 'plugin/co_design' / fname) == item['sha256'], fname

    content = defaultdict(list)
    for p, h in cache.items():
        content[h].append(p)
    for p in BACKUPS:
        if (ROOT / p).is_file():
            content[current(ROOT / p)].append(p)

    reconciliation_a1 = read(ROOT / 'results/project-audit-v1/2026-12-01/integrity-reconciled.json')
    old_checks = {r['expected']: r for r in reconciliation_a1['checks'] if 'path' in r}

    sources = sorted(
        {r['path'] for r in catalog}
        | {p for r in catalog for p in r['supplementary']}
        | set(EXTRA_RECEIPTS)
    )
    docs, exceptions = [], []
    counters = Counter()

    def check(digest, declared, source, pointer, local):
        counters['references'] += 1
        candidates = []
        if declared:
            p = Path(declared)
            candidates = (
                [p] if p.is_absolute() else [
                    ROOT / p,
                    source.parent / p,
                    ROOT / 'experiments' / source.parent.parent.name / p,
                ]
            )
        if not candidates and digest in old_checks:
            candidates = [ROOT / old_checks[digest]['path']]
        for candidate in candidates:
            if candidate.is_file() and ROOT in candidate.resolve().parents:
                actual = current(candidate)
                if actual == digest:
                    counters['current_match'] += 1
                    local['current_match'] += 1
                    return
        if digest in content:
            counters['sealed_content_match'] += 1
            local['sealed_content_match'] += 1
            if declared:
                exceptions.append(dict(
                    source=source.relative_to(ROOT).as_posix(),
                    pointer=pointer,
                    declared=declared,
                    expected=digest,
                    status='sealed_content_match',
                    copy=content[digest][0],
                ))
            return
        counters['unresolved'] += 1
        local['unresolved'] += 1
        exceptions.append(dict(
            source=source.relative_to(ROOT).as_posix(),
            pointer=pointer,
            declared=declared,
            expected=digest,
            status='unresolved',
        ))

    def visit(value, source, pointer, local, hint=None):
        if isinstance(value, dict):
            handled = set()
            if isinstance(value.get('sha256'), str) and HEX.fullmatch(value['sha256']):
                path = next(
                    (value[k] for k in ['path', 'file', 'relative_path', 'local_path'] if isinstance(value.get(k), str)),
                    hint,
                )
                check(value['sha256'], path, source, pointer + '/sha256', local)
                handled.add('sha256')
            for k, v in value.items():
                if isinstance(v, str) and HEX.fullmatch(v) and k not in handled:
                    path = value.get(k[:-7]) if k.endswith('_sha256') else None
                    if not isinstance(path, str):
                        path = k if '/' in k or '\\' in k or '.' in k else None
                    check(v, path, source, pointer + '/' + k, local)
                elif k not in handled:
                    visit(v, source, pointer + '/' + k, local, k)
        elif isinstance(value, list):
            for i, v in enumerate(value):
                visit(v, source, pointer + '/' + str(i), local)

    for p in sources:
        local = Counter()
        visit(read(ROOT / p), ROOT / p, '', local)
        docs.append(dict(path=p, sha256=sha(ROOT / p), counts=dict(local)))

    return dict(
        status='inventory_complete',
        documents=docs,
        counts=dict(counters),
        exceptions=exceptions,
        prior_preserved=len(preserved),
    )


def cross_stage_recomputations():
    # 1. ME1 exact denominators
    me1_base = ROOT / 'results/multievent-scale-v1/2026-12-03'
    detect = read(me1_base / 'measured/detect_paired.json')
    narrow = [r for r in detect if r['tier_k'] == 16 and r['regime'] == 'R_concurrent' and r['statuses']['exact_summary'] == 'SAFE']
    assert len(narrow) == 1
    plans = read(me1_base / 'validated/planning_records.json')
    hard = [r for r in plans if r['staged_counts']['checks'] > 1]
    assert len(plans) == 90 and len(hard) == 7

    # 2. TA1 exact metrics
    ta1_sum = read(ROOT / 'results/me1-theory-audit-v1/2026-12-04/primary/summary.json')
    ta1_plans = ta1_sum['planning']
    assert len(ta1_plans) == 12
    feasible_clauses = sum(p['global_clauses'] for p in ta1_plans if p['independent_min_edges'] is not None)
    infeasible_clauses = sum(p['global_clauses'] for p in ta1_plans if p['independent_min_edges'] is None)
    assert feasible_clauses == 43 and infeasible_clauses == 27

    # 3. FP2 exact metrics
    fp2_rec = read(PRIOR)
    assert fp2_rec['revision'] == 63
    assert fp2_rec['unique_root_queries'] == 23 and fp2_rec['unique_non_injected_detector_queries'] == 29
    assert fp2_rec['category_counts'] == {
        'ACCEPTED': 68, 'BUDGET_UNKNOWN': 4, 'NUMERIC_GUARD': 16, 'SEMANTIC_CONFLICT': 12, 'UNSUPPORTED_FCURVE': 8,
    }

    return dict(
        me1=dict(
            k16_concurrent_total=20,
            k16_concurrent_safe=len(narrow),
            narrow_ratio=narrow[0]['ratios']['exact_vs_bfs'],
            general_group_median_ratio=read(me1_base / 'measured/summary.json')['detect_by_tier_regime']['k16_R_concurrent']['median_ratios']['exact_vs_bfs'],
            all_plans=dict(n=len(plans), staged=sum(r['staged_counts']['checks'] for r in plans),
                           cegar=sum(r['cegar_counts']['checks'] for r in plans)),
            multi_check_plans=dict(n=len(hard), staged=sum(r['staged_counts']['checks'] for r in hard),
                                   cegar=sum(r['cegar_counts']['checks'] for r in hard)),
        ),
        ta1=dict(
            detection_inputs=ta1_sum['detection']['inputs'],
            successful_prefixes=ta1_sum['detection']['totals']['successful_prefixes'],
            unique_ideals=ta1_sum['detection']['totals']['unique_ideals'],
            planning_inputs=len(ta1_plans),
            explicit_edge_subsets=sum(p['edge_subsets'] for p in ta1_plans),
            acyclic_edge_subsets=sum(p['edge_subsets'] - p['cyclic_subsets'] for p in ta1_plans),
            execution_closures=sum(p['unique_orders'] for p in ta1_plans),
            feasible_clauses=feasible_clauses,
            infeasible_clauses=infeasible_clauses,
            clause_safe_set_pairs=sum(p['clause_safe_set_pairs'] for p in ta1_plans),
            unknown_injected_positions=ta1_sum['unknown']['injected_positions'],
            unknown_solver_sites=ta1_sum['unknown']['solver_sites'],
        ),
        fp2=dict(
            unique_root_queries=fp2_rec['unique_root_queries'],
            unique_non_injected_detector_queries=fp2_rec['unique_non_injected_detector_queries'],
            native_sessions=fp2_rec['native_totals']['sessions'],
            native_rounds=fp2_rec['native_totals']['rounds'],
            category_counts=fp2_rec['category_counts'],
            resolved_chains_per_mode=fp2_rec['prepared']['resolved_resubmission_chains_per_mode'],
            resolved_chains_total=fp2_rec['native_totals']['resolved_chains'],
            reopened_files=fp2_rec['native_totals']['reopened_files'],
            fcurve_empirical=fp2_rec['fcurve_empirical'],
        ),
    )


def main(write=False):
    if write:
        assert not OUT.exists(), 'OUT already exists'
        prior = read(PRIOR)
        for p, b in zip(MUTABLE, BACKUPS):
            assert sha(ROOT / p) == prior['artifacts'][p], p
            if not (ROOT / b).exists():
                (ROOT / b).write_bytes((ROOT / p).read_bytes())
            assert sha(ROOT / b) == prior['artifacts'][p], b
        OUT.mkdir(parents=True)

    catalog = receipts()
    inv = inventory(catalog)
    recomp = cross_stage_recomputations()
    summary = dict(
        status='inventory_complete',
        stages=len(catalog),
        receipts=len(inv['documents']),
        counts=inv['counts'],
        prior_preserved=inv['prior_preserved'],
        recomputations=recomp,
    )

    if write:
        for name, val in [('catalog', catalog), ('inventory', inv), ('recomputations', recomp), ('summary', summary)]:
            save(OUT / f'{name}.json', val)
        paths = sorted(list(HERE.glob('*.py')) + list(HERE.glob('*.md')))
        hashes = {}
        for p in paths:
            rel = p.relative_to(ROOT)
            dest = OUT / 'snapshot' / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(p.read_bytes())
            hashes[rel.as_posix()] = sha(p)
        save(OUT / 'plan.lock.json', dict(
            created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
            sources=hashes,
            prior_receipt=PRIOR.relative_to(ROOT).as_posix(),
            prior_receipt_sha256=sha(PRIOR),
            receipts={r['path']: r['sha256'] for r in inv['documents']},
        ))
    else:
        assert summary == read(OUT / 'summary.json')
        assert catalog == read(OUT / 'catalog.json')
        assert inv == read(OUT / 'inventory.json')
        assert recomp == read(OUT / 'recomputations.json')

    print(json.dumps({k: v for k, v in summary.items() if k != 'recomputations'}, ensure_ascii=False))


if __name__ == '__main__':
    main('--write' in sys.argv)
