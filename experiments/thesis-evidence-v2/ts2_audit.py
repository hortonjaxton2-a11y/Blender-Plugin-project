"""Audit TS2; --seal creates the receipt, default read-only reconstructs catalog/recomputations/WSL checks (--deep re-walks all 299,710 references)."""
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from ts2_synthesize import (
    ROOT, OUT, DOC, PRIOR, PACKAGE_BASELINE, MUTABLE, BACKUPS,
    read, save, sha, receipts, cross_stage_recomputations, main as reconstruct_full,
)
from ts2_reconcile import inspect as reconcile

BRANCHES = ('- 比较支线状态：', '- 本对话的比较学习支线：')


def inspect(deep=False, seal=False):
    if deep:
        reconstruct_full(False)

    previous = read(PRIOR)
    assert previous['revision'] == 63 and previous['status'] == 'pass_with_inherited_disclosed_gaps'
    preserved = {p: h for p, h in previous['artifacts'].items() if p not in MUTABLE}
    preserved[PRIOR.relative_to(ROOT).as_posix()] = sha(PRIOR)
    for p, h in preserved.items():
        assert sha(ROOT / p) == h, p
    for p, b in zip(MUTABLE, BACKUPS):
        assert sha(ROOT / b) == previous['artifacts'][p], b

    pkg = read(PACKAGE_BASELINE)['package']
    assert sha(ROOT / 'dist/CoDesign-0.1.0.zip') == pkg['archive_sha256']
    for fname, item in pkg['files'].items():
        assert sha(ROOT / 'plugin/co_design' / fname) == item['sha256'], fname

    lock = read(OUT / 'plan.lock.json')
    assert lock['prior_receipt_sha256'] == sha(PRIOR)
    for p, h in lock['sources'].items():
        assert sha(ROOT / p) == sha(OUT / 'snapshot' / p) == h, p
    for p, h in lock['receipts'].items():
        assert sha(ROOT / p) == h, p

    assert receipts() == read(OUT / 'catalog.json')
    assert cross_stage_recomputations() == read(OUT / 'recomputations.json')
    resolution = reconcile()
    assert resolution == read(OUT / 'reconciliation.json')
    assert resolution['counts'] == dict(
        runtime_match=10,
        historical_ledger_copy_not_located=5,
        known_helper_version_gap=3,
    )

    state = (ROOT / MUTABLE[0]).read_text(encoding='utf-8')
    old_state = (ROOT / BACKUPS[0]).read_text(encoding='utf-8')
    assert [x for x in state.splitlines() if x.startswith(BRANCHES)] == [
        x for x in old_state.splitlines() if x.startswith(BRANCHES)
    ]
    assert '- revision：63' in old_state and '- revision：64' in state and '2026-12-05（TS2）' in state

    plan = (ROOT / MUTABLE[1]).read_text(encoding='utf-8')
    for code in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9']:
        assert f'- [ ] **{code}：' in plan

    receipt_dest = OUT / 'delivery-verification.json'
    documents = sorted(list(DOC.glob('*.md')) + list(HERE.glob('*.md')) + [
        ROOT / 'study/research-progress-2026-12-05-float-protocol.md',
        ROOT / 'study/research-progress-2026-11-24.md',
    ])
    checked = 0
    for p in documents:
        for target in re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)', p.read_text(encoding='utf-8')):
            if re.match(r'^[a-zA-Z]+:', target) or target.startswith('#'):
                continue
            dest = (p.parent / unquote(target.split('#')[0])).resolve()
            if dest == receipt_dest and seal:
                checked += 1
                continue
            assert dest.exists(), (p, target)
            checked += 1

    stats = read(OUT / 'summary.json')
    assert stats['stages'] == 36 and stats['receipts'] == 39
    assert stats['counts'] == dict(
        current_match=299642,
        references=299710,
        sealed_content_match=50,
        unresolved=18,
    )
    matched_refs = (
        stats['counts']['current_match']
        + stats['counts']['sealed_content_match']
        + resolution['counts']['runtime_match']
    )
    gap_refs = (
        resolution['counts']['historical_ledger_copy_not_located']
        + resolution['counts']['known_helper_version_gap']
    )
    assert matched_refs == 299702 and gap_refs == 8 and matched_refs + gap_refs == stats['counts']['references']

    result = dict(
        status='pass_with_inherited_disclosed_gaps',
        state_revision=64,
        stages=36,
        receipts=39,
        hash_references=299710,
        matched_references=299702,
        historical_version_gap_references=8,
        runtime_files=10,
        prior_receipt=PRIOR.relative_to(ROOT).as_posix(),
        prior_preserved=len(preserved),
        local_links=checked,
        source_inventory_sha256=sha(OUT / 'inventory.json'),
        recomputations_sha256=sha(OUT / 'recomputations.json'),
        reconciliation_sha256=sha(OUT / 'reconciliation.json'),
        audit_source='Added after synthesis/reconciliation and sealed in delivery-verification.json',
    )
    return preserved, resolution, result


def main(seal=False, deep=False):
    preserved, resolution, result = inspect(deep=deep, seal=seal)
    receipt = OUT / 'delivery-verification.json'
    if seal:
        assert not receipt.exists(), 'receipt already sealed'
        paths = [p for p in OUT.rglob('*') if p.is_file()]
        paths += list(HERE.glob('*.py')) + list(HERE.glob('*.md')) + list(DOC.glob('*.md'))
        paths += [ROOT / p for p in MUTABLE + BACKUPS]
        artifacts = dict(preserved)
        artifacts.update(resolution['evidence_files'])
        artifacts.update({p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(paths)})
        save(receipt, dict(result, artifacts=artifacts))
    else:
        saved = read(receipt)
        assert {k: saved[k] for k in result} == result
        for p, h in saved['artifacts'].items():
            if p not in MUTABLE:
                assert sha(ROOT / p) == h, p
    print(json.dumps(dict(result, artifacts=len(read(receipt)['artifacts'])), ensure_ascii=False))


if __name__ == '__main__':
    main(seal=('--seal' in sys.argv), deep=('--deep' in sys.argv))
