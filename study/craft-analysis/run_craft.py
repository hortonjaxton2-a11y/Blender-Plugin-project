"""Collect Craft Anything v0.5.0 evidence for the pinned plugin snapshots.

Python bytecode inputs were generated from readable source in the REA study.
The tool reports metadata, not a semantic Python/Rust call graph.
"""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results/craft-anything/2026-11-09"
if not OUT.is_absolute():
    OUT = ROOT / OUT
CLI = ROOT / "tools/craft-anything/runtime/craft-anything-0.5.0-windows-x64-portable/craft-anything-cli.exe"
REA_MANIFEST = ROOT / "results/rea/2026-11-09/rea-manifest.json"
SOURCE_ROOTS = {
    "mixer": "references/plugins/mixer",
    "meerkat": "references/plugins/meerkat",
    "multiuser": "references/plugins/multi-user",
    "replication": "references/dependencies/replication-0.10.3",
}
env = os.environ.copy()
env["CRAFT_ANYTHING_CONFIG_DIR"] = str(ROOT / "tools/craft-anything/config")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def invoke(name, args):
    path = OUT / "evidence" / (name + ".json")
    if path.exists():
        raise RuntimeError("Refusing to overwrite " + str(path))
    command = [str(CLI), "--deep", *map(str, args), "--output-format", "json"]
    proc = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, timeout=120)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(proc.stdout)
    if proc.stderr:
        path.with_suffix(".stderr.txt").write_bytes(proc.stderr)
    if proc.returncode:
        raise RuntimeError(f"{name}: exit {proc.returncode}; {proc.stdout.decode('utf-8', 'replace')[-1200:]}")
    value = json.loads(proc.stdout)
    if "error" in value or "result" not in value:
        raise RuntimeError(f"{name}: no structured evidence result")
    print("CRAFT_OK", name, value.get("summary", ""), flush=True)
    return {"name": name, "arguments": list(map(str, args)), "exit_code": proc.returncode,
            "output": str(path.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256(path),
            "evidence_id": value.get("id"), "coverage": value.get("coverage"), "summary": value.get("summary")}


if not CLI.is_file():
    raise SystemExit("Craft Anything CLI not found")
source_manifest = json.loads(REA_MANIFEST.read_text(encoding="utf-8"))
for entry in source_manifest["inputs"]:
    for file_key, hash_key in [("source", "source_sha256"), ("generated_pyc", "generated_pyc_sha256")]:
        if sha256(ROOT / entry[file_key]) != entry[hash_key]:
            raise RuntimeError("Input hash has changed: " + entry[file_key])

observations = []
for name, relative in SOURCE_ROOTS.items():
    observations.append(invoke("source-" + name,
                               ["app-source-import", "--path", ROOT / relative,
                                "--max-file-bytes", "33554432"]))
for entry in source_manifest["inputs"]:
    observations.append(invoke("pyc-" + entry["name"],
                               ["formats-bytecode-show", "--path", ROOT / entry["generated_pyc"], "--limit", "512"]))
wheel = ROOT / "references/plugins/multi-user/multi_user/wheels/replication-0.10.3-py3-none-any.whl"
observations.append(invoke("replication-wheel", ["core-archive-show", "--path", wheel, "--limit", "300"]))

manifest = {"utc": datetime.now(timezone.utc).isoformat(), "craft_cli_sha256": sha256(CLI),
            "version": subprocess.check_output([str(CLI), "--version"], text=True, env=env).strip(),
            "input_manifest": str(REA_MANIFEST.relative_to(ROOT)).replace("\\", "/"),
            "input_manifest_sha256": sha256(REA_MANIFEST), "wheel_sha256": sha256(wheel),
            "limitations": ["Python and Rust files are read for hashes, not semantically parsed by app_source_import",
                            "pyc inputs were compiled from readable .py; no bytecode disassembly or original-build claim",
                            "no AI builder, full plugin, or two-client network session was run"],
            "commands": observations}
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"CRAFT_COMPLETE: {len(observations)} calls; {OUT / 'manifest.json'}")
