"""Build conventional Blender add-on archive dist/CoDesign-0.2.0.zip without touching v0.1."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / 'plugin-v0.2/co_design_v2'
OUTPUT = ROOT / 'dist'


def build():
    OUTPUT.mkdir(exist_ok=True)
    archive = OUTPUT / 'CoDesign-0.2.0.zip'
    files = sorted(PACKAGE.glob('*.py'))
    expected = ['__init__.py', 'codec.py', 'core.py', 'guard.py', 'hc2_engine.py', 'lineage.py', 'session.py', 'transport.py']
    assert [p.name for p in files] == expected, [p.name for p in files]
    for path in files:
        compile(path.read_text(encoding='utf-8'), str(path), 'exec')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            info = zipfile.ZipInfo('co_design_v2/' + path.name, date_time=(2026, 12, 5, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, path.read_bytes())
    manifest = {
        'archive': archive.name,
        'version': '0.2.0',
        'contract': 'CoDesign-0.2-HC2-M1-FP2-Undo-v1',
        'sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
        'files': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
    }
    (OUTPUT / 'CoDesign-0.2.0.manifest.json').write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + '\n',
        encoding='utf-8',
    )
    print(json.dumps(manifest, ensure_ascii=False))
    return manifest


if __name__ == '__main__':
    build()
