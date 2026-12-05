"""Audit CD2 (`CoDesign 0.2`); --seal creates receipt, default read-only verifies preserved chain, package, results, and links."""
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote
import zipfile

ROOT = Path(__file__).resolve().parents[2]
PLUGIN_V2 = ROOT / 'plugin-v0.2'
OUT = ROOT / 'results/codesign-v0.2/2026-12-05'
PRIOR = ROOT / 'results/thesis-evidence-v2/2026-12-05/delivery-verification.json'
PACKAGE_BASELINE = ROOT / '.research/verification/2026-11-24-preparation-audit.json'
REPORT = ROOT / 'study/research-progress-2026-12-05-codesign-v0.2.md'
MUTABLE = ['.research/STATE.md', 'study/research-progress-2026-11-24.md']
BACKUPS = [
    '.research/verification/STATE-before-2026-12-05-cd2-rev64.md',
    '.research/verification/plan-before-2026-12-05-cd2-rev64.md',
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
    # 1. Verify prior TS2 receipt (rev 64) and byte-exact preservation of all 26,966 immutable artifacts + backups
    previous = read(PRIOR)
    assert previous['state_revision'] == 64 and previous['status'] == 'pass_with_inherited_disclosed_gaps'
    preserved = {p: h for p, h in previous['artifacts'].items() if p not in MUTABLE}
    preserved[PRIOR.relative_to(ROOT).as_posix()] = sha(PRIOR)
    for p, h in preserved.items():
        assert sha(ROOT / p) == h, f'Modified preserved artifact: {p}'
    for p, b in zip(MUTABLE, BACKUPS):
        assert sha(ROOT / b) == previous['artifacts'][p], f'Backup mismatch: {b}'

    # 2. Verify CoDesign 0.1 untouched
    pkg01 = read(PACKAGE_BASELINE)['package']
    assert sha(ROOT / 'dist/CoDesign-0.1.0.zip') == pkg01['archive_sha256']
    for fname, item in pkg01['files'].items():
        assert sha(ROOT / 'plugin/co_design' / fname) == item['sha256'], fname

    # 3. Verify CoDesign 0.2 deterministic ZIP & manifest
    manifest02 = read(ROOT / 'dist/CoDesign-0.2.0.manifest.json')
    zip02 = ROOT / 'dist/CoDesign-0.2.0.zip'
    assert sha(zip02) == manifest02['sha256']
    expected_members = sorted(manifest02['files'].keys())
    assert len(expected_members) == 8
    with zipfile.ZipFile(zip02, 'r') as zf:
        names = sorted(zf.namelist())
        assert names == ['co_design_v2/' + m for m in expected_members]
        for m in expected_members:
            raw = zf.read('co_design_v2/' + m)
            h = hashlib.sha256(raw).hexdigest()
            assert h == manifest02['files'][m] == sha(PLUGIN_V2 / 'co_design_v2' / m), m

    # 4. Verify plan.lock.json & snapshots
    lock = read(OUT / 'plan.lock.json')
    assert lock['prior_receipt_sha256'] == sha(PRIOR)
    assert lock['codesign_v02_zip_sha256'] == sha(zip02)
    for rel, h in lock['sources'].items():
        assert sha(ROOT / rel) == sha(OUT / 'snapshot' / rel) == h, rel

    # 5. Verify core oracle runs & 3-client heterogeneous Blender integration outputs
    core_res = read(OUT / 'core-tests.json')
    assert core_res['all_passed'] is True and len(core_res['runs']) == 3
    assert [r['optional_z3_detected'] for r in core_res['runs']] == [False, False, True]

    int_res = read(OUT / 'integration/summary.json')
    assert int_res['ok'] is True
    stdlib_s = int_res['stdlib_suite']
    z3_s = int_res['z3_suite']
    assert stdlib_s['ok'] is True and len(stdlib_s['checks']) == 15
    assert stdlib_s['reopen_count'] == 6
    assert z3_s['ok'] is True and z3_s['solver_backend'] == 'exact_summary_z3'

    for owner in ('Alice', 'Bob', 'Charlie'):
        blend_f = OUT / 'integration/stdlib-3client' / owner / 'result.blend'
        assert blend_f.is_file() and blend_f.stat().st_size > 0
        for tag in ('reopen_45', 'reopen_52'):
            rep = read(OUT / 'integration/stdlib-3client' / owner / f'{tag}.json')
            assert rep['ok'] is True and rep['f32_equal'] and rep['bounds_cover'] and rep['within_eps'] and rep['all_drivers_clean']

    # 6. Verify STATE.md & research-progress-2026-11-24.md revision 64 -> 65 & open P4b-P9 checkboxes
    state = (ROOT / MUTABLE[0]).read_text(encoding='utf-8')
    old_state = (ROOT / BACKUPS[0]).read_text(encoding='utf-8')
    assert [x for x in state.splitlines() if x.startswith(BRANCHES)] == [
        x for x in old_state.splitlines() if x.startswith(BRANCHES)
    ]
    assert '- revision：64' in old_state and '- revision：65' in state and '2026-12-05（CD2）' in state

    plan = (ROOT / MUTABLE[1]).read_text(encoding='utf-8')
    for code in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9']:
        assert f'- [ ] **{code}：' in plan, code

    # 7. Verify markdown links in CD2 docs & report
    receipt_dest = OUT / 'delivery-verification.json'
    docs = [
        PLUGIN_V2 / 'ALGORITHM.md',
        PLUGIN_V2 / 'README.md',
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
        stage='CD2',
        contract='CoDesign-0.2-HC2-M1-FP2-Undo-v1',
        state_revision=65,
        prior_receipt=PRIOR.relative_to(ROOT).as_posix(),
        prior_preserved=len(preserved),
        inherited_historical_version_gap_references=8,
        codesign_v01_zip_sha256=pkg01['archive_sha256'],
        codesign_v02_zip_sha256=manifest02['sha256'],
        core_oracle_runtimes=len(core_res['runs']),
        stdlib_integration_checks=len(stdlib_s['checks']),
        cross_version_reopens=stdlib_s['reopen_count'],
        z3_server_verified=True,
        local_links=checked_links,
    )
    return preserved, result


def main(seal=False):
    preserved, result = inspect(seal=seal)
    receipt = OUT / 'delivery-verification.json'
    if seal:
        assert not receipt.exists(), 'CD2 receipt already sealed'
        new_paths = (
            [p for p in OUT.rglob('*') if p.is_file()]
            + [p for p in PLUGIN_V2.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
            + [ROOT / 'dist/CoDesign-0.2.0.zip', ROOT / 'dist/CoDesign-0.2.0.manifest.json', REPORT]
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
