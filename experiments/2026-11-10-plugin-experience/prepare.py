"""Prepare isolated add-on copies and their bundled wheels for the demo."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[2]
DEMO = Path(__file__).resolve().parent
ADDONS = DEMO / "scripts/addons"
VENDOR = DEMO / "vendor"
ADDONS.mkdir(parents=True, exist_ok=True)
VENDOR.mkdir(parents=True, exist_ok=True)
sources = {
    "multi_user": ROOT / "references/plugins/multi-user/multi_user",
    "meerkat": ROOT / "references/plugins/meerkat/blender_plugin",
}
for name, source in sources.items():
    destination = ADDONS / name
    if destination.exists():
        raise RuntimeError(f"Refusing to replace {destination}")
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"))
    for original in source.rglob("*.py"):
        rel = original.relative_to(source)
        if "tests" in rel.parts or "__pycache__" in rel.parts:
            continue
        assert original.read_bytes() == (destination / rel).read_bytes(), rel

wheels = sorted((sources["multi_user"] / "wheels").glob("*.whl"))
for wheel in wheels:
    with zipfile.ZipFile(wheel) as archive:
        for entry in archive.infolist():
            name = PurePosixPath(entry.filename)
            if name.is_absolute() or ".." in name.parts or "\\" in entry.filename or ":" in entry.filename:
                raise ValueError(f"Unsafe wheel path: {entry.filename}")
        archive.extractall(VENDOR)
manifest = {"sources": {name: str(path.relative_to(ROOT)) for name, path in sources.items()},
            "multiuser_wheels": [{"name": p.name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in wheels],
            "meerkat_websockets": "16.0 (installed separately into vendor)",
            "note": "isolated copies; original plugin code is not changed"}
(DEMO / "prepared.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("PREPARED", ADDONS, VENDOR)
