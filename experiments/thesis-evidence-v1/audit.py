"""Audit TS1; --seal creates the receipt, no arguments deeply reconstruct all checks."""
from pathlib import Path
import re
import sys
from urllib.parse import unquote
from synthesize import ROOT, HERE, OUT, DOC, PRIOR, MUTABLE, BACKUPS, read, save, sha, main as reconstruct
from reconcile import inspect as reconcile


def inspect(deep=False):
    if deep:
        reconstruct(False)
    previous = read(PRIOR)
    preserved = {p: h for p, h in previous['artifacts'].items() if p not in MUTABLE}
    preserved[PRIOR.relative_to(ROOT).as_posix()] = sha(PRIOR)
    for p, h in preserved.items():
        assert sha(ROOT / p) == h, p
    for p, b in zip(MUTABLE, BACKUPS):
        assert sha(ROOT / b) == previous['artifacts'][p]
    lock = read(OUT / 'plan.lock.json')
    assert lock['prior_receipt_sha256'] == sha(PRIOR)
    for p, h in lock['sources'].items():
        assert sha(ROOT / p) == sha(OUT / 'snapshot' / p) == h, p
    for p, h in lock['receipts'].items():
        assert sha(ROOT / p) == h, p
    resolution = reconcile()
    assert resolution == read(OUT / 'reconciliation.json')
    assert set(resolution['counts']) == {
        'matched_file_or_historical_copy', 'runtime_match', 'known_helper_version_gap',
        'historical_ledger_copy_not_located'}
    state = (ROOT / MUTABLE[0]).read_text(encoding='utf-8')
    old_state = (ROOT / BACKUPS[0]).read_text(encoding='utf-8')
    branch = lambda t: [x for x in t.splitlines() if x.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
    assert branch(state) == branch(old_state)
    assert '- revision：60' in state
    plan = (ROOT / MUTABLE[1]).read_text(encoding='utf-8')
    for code in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9']:
        assert f'- [ ] **{code}：' in plan
    documents = list(DOC.glob('*.md')) + [
        ROOT / 'study/research-progress-2026-12-04-prefix-checkpoint.md',
        ROOT / 'study/research-progress-2026-12-04-float-boundary.md']
    checked = 0
    for p in documents:
        for target in re.findall(r'\]\(([^)]+)\)', p.read_text(encoding='utf-8')):
            if target.startswith(('http:', 'https:', '#')):
                continue
            target = unquote(target.split('#')[0])
            assert (p.parent / target).exists(), (p, target)
            checked += 1
    stats = read(OUT / 'summary.json')
    assert stats['stages'] == 33 and stats['receipts'] == 35
    assert stats['counts'] == dict(current_match=193178, references=193236, sealed_content_match=16, unresolved=42)
    result = dict(status='pass_with_disclosed_historical_gaps', stages=33, receipts=35,
                  hash_references=193236, matched_references=193228, historical_version_gap_references=8,
                  runtime_files=10, prior_preserved=len(preserved), local_links=checked,
                  state_revision=60, source_inventory_sha256=sha(OUT / 'inventory.json'),
                  reconciliation_sha256=sha(OUT / 'reconciliation.json'))
    return preserved, resolution, result


def main(seal=False):
    preserved, resolution, result = inspect(deep=not seal)
    receipt = OUT / 'delivery-verification.json'
    if seal:
        assert not receipt.exists()
        paths = [p for p in OUT.rglob('*') if p.is_file()]
        paths += list(HERE.glob('*.py')) + list(HERE.glob('*.md')) + list(DOC.glob('*.md'))
        paths += [ROOT / p for p in MUTABLE + BACKUPS]
        artifacts = dict(preserved)
        artifacts.update(resolution['evidence_files'])
        artifacts.update({p.relative_to(ROOT).as_posix(): sha(p) for p in paths})
        save(receipt, dict(result, artifacts=artifacts))
    else:
        saved = read(receipt)
        assert {k: saved[k] for k in result} == result
        for p, h in saved['artifacts'].items():
            assert sha(ROOT / p) == h, p
    print(__import__('json').dumps(dict(result, artifacts=len(read(receipt)['artifacts'])), ensure_ascii=False))


if __name__ == '__main__':
    main('--seal' in sys.argv)
