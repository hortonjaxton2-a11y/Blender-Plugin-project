"""Audit AB1 (`plugin-ab-v1`); --seal creates receipt, default read-only verifies preserved chain, snapshots, results, and links."""
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/plugin-ab-v1/2026-12-05'
PRIOR = ROOT / 'results/codesign-v0.2/2026-12-05/delivery-verification.json'
PACKAGE_BASELINE = ROOT / '.research/verification/2026-11-24-preparation-audit.json'
MANIFEST_V02 = ROOT / 'dist/CoDesign-0.2.0.manifest.json'
REPORT = ROOT / 'study/research-progress-2026-12-05-plugin-ab.md'
MUTABLE = ['.research/STATE.md', 'study/research-progress-2026-11-24.md']
BACKUPS = [
    '.research/verification/STATE-before-2026-12-05-ab1-rev65.md',
    '.research/verification/plan-before-2026-12-05-ab1-rev65.md',
]
BRANCHES = ('- 比较支线状态：', '- 本对话的比较学习支线：')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def save(p, v):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n', encoding='utf-8')


def inspect(seal=False):
    # 1. Verify prior CD2 receipt (rev 65) and byte-exact preservation of all immutable artifacts + rev65 backups
    previous = read(PRIOR)
    assert previous['state_revision'] == 65 and previous['status'] == 'pass_with_inherited_disclosed_gaps'
    preserved = {p: h for p, h in previous['artifacts'].items() if p not in MUTABLE}
    preserved[PRIOR.relative_to(ROOT).as_posix()] = sha(PRIOR)
    for p, h in preserved.items():
        assert sha(ROOT / p) == h, f'Modified preserved artifact: {p}'
    for p, b in zip(MUTABLE, BACKUPS):
        assert sha(ROOT / b) == previous['artifacts'][p], f'Backup mismatch: {b}'

    # 2. Verify BOTH CoDesign 0.1 and CoDesign 0.2 packages untouched
    pkg01 = read(PACKAGE_BASELINE)['package']
    assert sha(ROOT / 'dist/CoDesign-0.1.0.zip') == pkg01['archive_sha256']
    pkg02 = read(MANIFEST_V02)
    assert sha(ROOT / 'dist/CoDesign-0.2.0.zip') == pkg02['sha256']

    # 3. Verify plan.lock.json & snapshots
    lock = read(OUT / 'plan.lock.json')
    assert lock['prior_receipt_sha256'] == sha(PRIOR)
    assert lock['codesign_v02_zip_sha256'] == pkg02['sha256']
    for rel, h in lock['sources'].items():
        assert sha(ROOT / rel) == sha(OUT / 'snapshot' / rel) == h, rel

    # 4. Verify Layer A paired oracle & benchmark outputs
    la = read(OUT / 'layer_a_summary.json')
    assert la['paired_batch_probes'] == 240 and la['paired_undo_probes'] == 96
    assert la['total_functional_batch_evals'] == 960 and la['total_functional_undo_evals'] == 384
    assert la['total_timed_calls'] == 4800
    for m_name, mm in la['mode_metrics'].items():
        assert mm['false_semantic_accepts'] == 0, m_name
    assert la['mode_metrics']['hc2_v02_stdlib']['unsafe_numeric_accepts'] == 0
    assert la['mode_metrics']['hc2_v02_z3']['unsafe_numeric_accepts'] == 0
    assert la['mode_metrics']['rw_v01']['unsafe_numeric_accepts'] > 0
    for m_name, um in la['undo_metrics'].items():
        assert um['safe_undo_committed_exact'] + um['unsafe_undo_blocked_exact'] == 96, m_name

    # 5. Verify Layer B 4-mode heterogeneous 3-client Blender host & 24/24 read-only .blend reopens
    lb = read(OUT / 'blender-ab/summary.json')
    assert lb['ok'] is True and lb['modes_tested'] == 4
    assert lb['total_blend_files'] == 12 and lb['total_readonly_reopens'] == 24
    for sess in lb['sessions']:
        mode_name = sess['mode']
        assert len(sess['rounds']) == 6 and len(sess['reopens']) == 6
        for owner in ('Alice', 'Bob', 'Charlie'):
            bf = OUT / 'blender-ab' / mode_name / owner / 'result.blend'
            assert bf.is_file() and bf.stat().st_size > 0
            for tag in ('reopen_45', 'reopen_52'):
                rf = read(OUT / 'blender-ab' / mode_name / owner / f'{tag}.json')
                assert rf['ok'] is True

    # 6. Verify STATE.md & research-progress-2026-11-24.md revision 65 -> 66 & open P4b-P9 checkboxes
    state = (ROOT / MUTABLE[0]).read_text(encoding='utf-8')
    old_state = (ROOT / BACKUPS[0]).read_text(encoding='utf-8')
    assert [x for x in state.splitlines() if x.startswith(BRANCHES)] == [
        x for x in old_state.splitlines() if x.startswith(BRANCHES)
    ]
    assert '- revision：65' in old_state and '- revision：66' in state and '2026-12-05（AB1）' in state

    plan = (ROOT / MUTABLE[1]).read_text(encoding='utf-8')
    for code in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9']:
        assert f'- [ ] **{code}：' in plan, code

    # 7. Verify markdown links
    receipt_dest = OUT / 'delivery-verification.json'
    docs = [
        HERE / 'PROTOCOL.md',
        HERE / 'README.md',
        REPORT,
        ROOT / 'study/research-progress-2026-11-24.md',
    ]
    checked_links = 0
    for doc in docs:
        assert doc.is_file(), doc
        for target in re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if re.match(r'^[a-zA-Z]+:', target) or target.startswith('#'):
                continue
            dest = (doc.parent / unquote(target.split('#')[0])).resolve()
            if dest == receipt_dest and seal:
                checked_links += 1
                continue
            assert dest.exists(), (doc, target)
            checked_links += 1

    result = dict(
        status='pass_with_inherited_disclosed_gaps',
        stage='AB1',
        state_revision=66,
        prior_receipt=PRIOR.relative_to(ROOT).as_posix(),
        prior_preserved=len(preserved),
        inherited_historical_version_gap_references=8,
        codesign_v01_zip_sha256=pkg01['archive_sha256'],
        codesign_v02_zip_sha256=pkg02['sha256'],
        paired_batch_probes=240,
        paired_undo_probes=96,
        timed_calls=4800,
        blender_ab_modes=4,
        blender_readonly_reopens=24,
        local_links=checked_links,
    )
    return preserved, result


def main(seal=False):
    preserved, result = inspect(seal=seal)
    receipt = OUT / 'delivery-verification.json'
    if seal:
        assert not receipt.exists(), 'AB1 receipt already sealed'
        new_paths = (
            [p for p in OUT.rglob('*') if p.is_file()]
            + [p for p in HERE.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
            + [REPORT]
            + [ROOT / p for p in MUTABLE + BACKUPS]
        )
        artifacts = dict(preserved)
        artifacts.update({p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(set(new_paths))})
        save(receipt, dict(result, artifacts=artifacts))
    else:
        saved = read(receipt)
        assert {k: saved[k] for k in result} == result
        for p, h in saved['artifacts'].items():
            if p not in MUTABLE:
                assert sha(ROOT / p) == h, f'Artifact hash drift: {p}'
    print(json.dumps(dict(result, artifacts=len(read(receipt)['artifacts'])), ensure_ascii=False))


if __name__ == '__main__':
    main(seal=('--seal' in sys.argv))
