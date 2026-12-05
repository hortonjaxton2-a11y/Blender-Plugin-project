"""Freeze CD2 sources, run 3-runtime core oracle tests + 3-client cross-version Blender ZIP integration, and save official results."""
from datetime import datetime, timezone, timedelta
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
PLUGIN_V2 = ROOT / 'plugin-v0.2'
OUT = ROOT / 'results/codesign-v0.2/2026-12-05'
PRIOR = ROOT / 'results/thesis-evidence-v2/2026-12-05/delivery-verification.json'
PACKAGE_BASELINE = ROOT / '.research/verification/2026-11-24-preparation-audit.json'

BLENDER_45 = Path(r'D:\Blender\blender-4.5.15-windows-x64\blender.exe')
BLENDER_52 = Path(r'D:\Blender\blender-5.2.3-windows-x64\blender.exe')
PY_45 = Path(r'D:\Blender\blender-4.5.15-windows-x64\4.5\python\bin\python.exe')
PY_52 = Path(r'D:\Blender\blender-5.2.3-windows-x64\5.2\python\bin\python.exe')
Z3_PATH = ROOT / 'tools/research-smt/oc1-python-20261202'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def save(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def main():
    assert not OUT.exists(), f'Official output folder already exists: {OUT}'
    pkg01 = read(PACKAGE_BASELINE)['package']
    assert sha(ROOT / 'dist/CoDesign-0.1.0.zip') == pkg01['archive_sha256'], 'CoDesign 0.1 ZIP modified!'
    for fname, item in pkg01['files'].items():
        assert sha(ROOT / 'plugin/co_design' / fname) == item['sha256'], fname

    prior = read(PRIOR)
    assert prior['state_revision'] == 64

    # 1. Build deterministic CoDesign-0.2.0.zip
    pkg_proc = subprocess.run(
        [sys.executable, '-B', '-X', 'utf8', str(PLUGIN_V2 / 'scripts/package.py')],
        capture_output=True, text=True, encoding='utf-8', check=True,
    )
    manifest = json.loads(pkg_proc.stdout.strip().splitlines()[-1])

    # 2. Freeze source snapshot & plan.lock.json BEFORE running official tests
    src_files = sorted(
        p for p in PLUGIN_V2.rglob('*')
        if p.is_file() and '__pycache__' not in p.parts
    )
    snap_hashes = {}
    for p in src_files:
        rel = p.relative_to(ROOT).as_posix()
        dest = OUT / 'snapshot' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(p.read_bytes())
        snap_hashes[rel] = sha(p)

    tz = timezone(timedelta(hours=8))
    lock = {
        'stage': 'CD2',
        'contract': 'CoDesign-0.2-HC2-M1-FP2-Undo-v1',
        'locked_at': datetime.now(tz).isoformat(timespec='seconds'),
        'prior_receipt': PRIOR.relative_to(ROOT).as_posix(),
        'prior_receipt_sha256': sha(PRIOR),
        'codesign_v01_zip_sha256': sha(ROOT / 'dist/CoDesign-0.1.0.zip'),
        'codesign_v02_zip_sha256': sha(ROOT / 'dist/CoDesign-0.2.0.zip'),
        'codesign_v02_manifest_sha256': sha(ROOT / 'dist/CoDesign-0.2.0.manifest.json'),
        'blender_45_sha256': sha(BLENDER_45),
        'blender_52_sha256': sha(BLENDER_52),
        'sources': snap_hashes,
    }
    save(OUT / 'plan.lock.json', lock)

    # 3. Run core oracle tests across all 3 Python runtimes
    core_runs = []
    for label, py_exe, use_z3 in (
        ('python311_blender45_stdlib', PY_45, False),
        ('python313_blender52_stdlib', PY_52, False),
        ('python312_project_with_z3', Path(sys.executable), True),
    ):
        env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
        if use_z3:
            env['CODESIGN_Z3_PATH'] = str(Z3_PATH)
        else:
            env.pop('CODESIGN_Z3_PATH', None)
        proc = subprocess.run(
            [str(py_exe), '-B', '-X', 'utf8', str(PLUGIN_V2 / 'tests/test_core_v2.py')],
            env=env, capture_output=True, text=True, encoding='utf-8', check=True,
        )
        parsed = json.loads(proc.stdout.strip().splitlines()[-1])
        assert parsed['successful'] is True
        assert parsed['optional_z3_detected'] is use_z3
        core_runs.append({'runtime': label, 'python': str(py_exe), **parsed})
    save(OUT / 'core-tests.json', {'all_passed': True, 'runs': core_runs})

    # 4. Run 3-client cross-version Blender ZIP integration + 6/6 read-only .blend reopens
    int_proc = subprocess.run(
        [sys.executable, '-B', '-X', 'utf8', str(PLUGIN_V2 / 'tests/integration_v2.py'),
         '--blender-45', str(BLENDER_45),
         '--blender-52', str(BLENDER_52),
         '--z3-path', str(Z3_PATH),
         '--out', str(OUT / 'integration')],
        capture_output=True, text=True, encoding='utf-8', check=True,
    )
    int_summary = read(OUT / 'integration/summary.json')
    assert int_summary['ok'] is True

    summary = {
        'stage': 'CD2',
        'contract': 'CoDesign-0.2-HC2-M1-FP2-Undo-v1',
        'completed_at': datetime.now(tz).isoformat(timespec='seconds'),
        'package': manifest,
        'core_oracle_runs': core_runs,
        'integration': int_summary,
    }
    save(OUT / 'summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
