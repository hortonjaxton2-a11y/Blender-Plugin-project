"""Rebuild delivery counts and file evidence; do not rerun the main experiment."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from math import factorial
import re
import sys
from urllib.parse import unquote

from nb_run import ROOT, HERE, OUT, read, save, decode, key, query_key, sha


def main(seal=False):
    folder = OUT / 'validated'; lock = read(folder / 'plan.lock.json'); data = read(folder / 'inputs.json')
    assert sha(folder / 'inputs.json') == lock['inputs_sha256']
    for p, h in lock['sources'].items(): assert sha(ROOT / p) == sha(folder / 'snapshot' / p) == h, p
    for p, h in {**lock['preserved'], **lock['evidence'], **data['source_hashes']}.items(): assert sha(ROOT / p) == h, p
    for p, h in lock['dependency']['files'].items(): assert sha(ROOT / lock['dependency_path'] / p) == h, p
    rows = [decode(s) for s in (folder / 'records.jsonl').read_text(encoding='utf-8').splitlines()]
    summary = read(folder / 'summary.json'); counts = Counter(); statuses = Counter()
    assert summary['status'] == 'pass' and not (folder / 'failure.json').exists()
    assert len(rows) == len(data['unique']) == len({query_key(r['query']) for r in data['unique']}) == 1781
    for index, (item, row) in enumerate(zip(data['unique'], rows)):
        assert row['index'] == index and row['source'] == item
        ref = row['reference']; statuses[ref['status']] += 1
        assert ref['base_label'] == ref['attempts'][0]['result']['status']
        counts['reference_edge_attempts'] += len(ref['attempts'])
        for mode, result in row['results'].items():
            assert all(result[k] == ref[k] for k in ['status', 'base_label', 'min_edges'])
            counts[mode + '_detector_calls'] += result['counts']['checks']
            if result['status'] == 'PLANNED':
                assert result['min_edges'] == len(result['extra_edges'])
                counts['accepted_plans_rechecked'] += 1
        generic = row['generic_requirements']; n2 = row['n2_requirements']; checked = row['projection']
        edges = {(r['fact'], r['before'], r['after']) for r in generic}
        assert all((r['target'], r['before'], r['after']) in edges for r in n2)
        for order in checked['orders']:
            assert not order['locally_legal'] or order['failure'] is None and order['reversed'] == 0
            positions = {e: i for i, e in enumerate(order['order'])}
            assert order['reversed'] == sum(positions[r['before']] >= positions[r['after']] for r in generic)
        assert checked['legal_orders'] == sum(r['locally_legal'] for r in checked['orders'])
        if ref['base_label'] in {'SAFE', 'CONFLICT'}:
            counts['valid_inputs'] += 1; counts['no_locally_legal_order_inputs'] += checked['legal_orders'] == 0
        else: assert not generic and not checked['orders']
        counts['n2_direct_inputs'] += bool(n2); counts['n2_direct_requirements'] += len(n2)
        counts['generic_direct_inputs'] += bool(generic); counts['generic_direct_requirements'] += len(generic)
        counts['n2_used_inputs'] += any(r['kind'] == 'raw_assignment_before_sole_binding' for r in row['results']['n2']['necessary'])
        counts['generic_used_inputs'] += any(r['kind'] == 'initial_support_threat' for r in row['results']['prerequisite']['necessary'])
        counts['full_orders'] += len(checked['orders']); counts['locally_legal_orders'] += checked['legal_orders']
        counts['successful_prefixes'] += checked['successful_prefixes']
    assert dict(counts) == summary['counts'] and dict(statuses) == summary['statuses']
    assert summary['comparisons'] == len(rows)*3 == 5343
    assert len(data['entries']) == len(data['mapping']) == summary['source_entries']
    assert dict(Counter(r['origin'] for r in data['entries'])) == summary['source_counts']
    old = {query_key(r['query']) for r in data['entries'] if r['origin'] != 'NB1_manual'}
    assert summary['new_distinct'] == sum(query_key(r['query']) not in old for r in data['unique']) == 12
    for entry, index in zip(data['entries'], data['mapping']):
        assert query_key(entry['query']) == query_key(rows[index]['source']['query'])
        for k, v in entry.get('expected', {}).items(): assert rows[index]['reference'][k] == v
    boolean = read(folder / 'boolean.json'); assert boolean == summary['boolean']
    for item in boolean:
        assert item['worlds'] == 2**item['facts'] * 6**(item['facts']*item['actions'])
        assert item['orders'] == item['worlds']*factorial(item['actions'])
        assert 0 <= item['legal_orders'] <= item['orders']
    ablation = read(folder / 'ablation.json'); original = rows[ablation['query_index']]
    assert original['source']['name'] == 'restore_breaks_naive_order' and not ablation['correct_requirements']
    for witness in ablation['witnesses']:
        assert witness in original['projection']['orders'] and witness['locally_legal']
        positions = {e: i for i, e in enumerate(witness['order'])}
        assert any(positions[r['before']] >= positions[r['after']] for r in ablation['wrong_requirements'])
    assert len(ablation['witnesses']) == summary['ablation_false_rejection_orders'] == 1
    papers = ROOT / 'study/n2-overlap-2026-12-03'
    for item in read(papers / 'local-sources.json').values(): assert sha(ROOT / item['path']) == item['sha256']
    for item in read(papers / 'retrieval.json'):
        if 'path' in item: assert sha(ROOT / item['path']) == item['sha256']
    assert [b['name'] for b in read(papers / 'retrieval/p12-bundles.json')['_embedded']['bundles']] == ['LICENSE']
    assert [b['name'] for b in read(papers / 'retrieval/thesis-bundles.json')['_embedded']['bundles']] == ['THUMBNAIL']
    prior_receipt = read(ROOT / 'results/servois2-history-v1/2026-12-03/delivery-verification.json')
    backups = [ROOT / '.research/verification/STATE-before-2026-12-03-nb1-rev52.md',
               ROOT / '.research/verification/plan-before-2026-12-03-nb1-rev52.md']
    for backup, original in zip(backups, ['.research/STATE.md', 'study/research-progress-2026-11-24.md']):
        assert sha(backup) == prior_receipt['artifacts'][original]
    docs = [ROOT / 'study/research-progress-2026-12-03-necessity-baseline.md', papers / 'CLAIM_AUDIT.md', HERE / 'README.md', HERE / 'PROTOCOL.md']
    links = 0
    for doc in docs:
        for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if re.match(r'^[a-zA-Z]+:', target) or target.startswith('#'): continue
            dest = (doc.parent / unquote(target.split('#')[0])).resolve()
            if dest == OUT / 'delivery-verification.json' and not dest.exists(): continue
            assert dest.exists(), (doc, target); links += 1
    artifacts = dict(lock['preserved'])
    paths = [p for p in folder.rglob('*') if p.is_file()]
    paths += [p for p in HERE.iterdir() if p.suffix in {'.py', '.md'}]
    paths += [p for p in papers.rglob('*') if p.is_file()]
    paths += [ROOT / p for p in lock['sources']] + docs + backups
    paths += [ROOT / 'papers/related-work-2026-12-03/snlp-1991.pdf', ROOT / '.research/STATE.md', ROOT / 'study/research-progress-2026-11-24.md']
    for p in paths: artifacts[p.relative_to(ROOT).as_posix()] = sha(p)
    result = dict(status='pass', audited_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        unique_inputs=len(rows), comparisons=summary['comparisons'], new_distinct=summary['new_distinct'],
        counts=dict(counts), source_files=len(lock['sources']), source_snapshots=len(lock['sources']),
        prior_preserved=len(lock['preserved']), local_links=links, literature_visual_pages=10,
        scope='Record reconstruction and hash verification; no new experiment or author/host run',
        audit_source='Added after execution and sealed here, not in the pre-run snapshot', artifacts=artifacts)
    dest = OUT / 'delivery-verification.json'
    if seal:
        assert not dest.exists(); save(dest, result)
    elif dest.exists():
        previous = read(dest)
        for p, h in previous['artifacts'].items():
            if p not in {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}: assert sha(ROOT / p) == h, p
    print(encode_summary(result), flush=True)


def encode_summary(result):
    return {k: len(v) if k == 'artifacts' else v for k, v in result.items()}


if __name__ == '__main__': main('--seal' in sys.argv)
