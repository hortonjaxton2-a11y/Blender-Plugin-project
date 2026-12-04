"""Run the workspace-local REA CLI on pinned, publicly available source targets.

pyc files are freshly compiled from the readable source, without importing it.
REA reports bytecode metadata; it does not decompile source or infer algorithms.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import py_compile
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results/rea/2026-11-09"
if not OUTPUT.is_absolute():
    OUTPUT = ROOT / OUTPUT
NODE = ROOT / "tools/rea/runtime/node_modules/node-win-x64/bin/node.exe"
CLI = ROOT / "tools/rea/runtime/node_modules/rea-agents/scripts/rea.mjs"
SOURCES = {
    "mixer-handlers": "references/plugins/mixer/mixer/handlers_generic.py",
    "mixer-struct-proxy": "references/plugins/mixer/mixer/blender_data/struct_proxy.py",
    "mixer-data-proxy": "references/plugins/mixer/mixer/blender_data/bpy_data_proxy.py",
    "mixer-relay": "references/plugins/mixer/mixer/broadcaster/apps/server.py",
    "meerkat-events": "references/plugins/meerkat/blender_plugin/event_handlers.py",
    "meerkat-websocket": "references/plugins/meerkat/blender_plugin/websocket_client.py",
    "multiuser-handlers": "references/plugins/multi-user/multi_user/handlers.py",
    "multiuser-timers": "references/plugins/multi-user/multi_user/timers.py",
    "multiuser-object": "references/plugins/multi-user/multi_user/bl_types/bl_object.py",
    "replication-porcelain": "references/dependencies/replication-0.10.3/replication/porcelain.py",
    "replication-graph": "references/dependencies/replication-0.10.3/replication/repository.py",
    "replication-messages": "references/dependencies/replication-0.10.3/replication/objects.py",
}
DIRECTORIES = {
    "mixer": "references/plugins/mixer/mixer",
    "meerkat": "references/plugins/meerkat/blender_plugin",
    "multiuser": "references/plugins/multi-user/multi_user",
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(name, *args):
    destination = OUTPUT / "rea" / (name + ".json")
    if destination.exists():
        raise RuntimeError("Refusing to overwrite existing REA evidence: " + str(destination))
    result = subprocess.run([str(NODE), str(CLI), *map(str, args), "--json"], cwd=ROOT,
                            capture_output=True, timeout=120)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(result.stdout)
    if result.stderr:
        destination.with_suffix(".stderr.txt").write_bytes(result.stderr)
    if result.returncode:
        raise RuntimeError(f"REA {name} exited {result.returncode}: " + result.stderr.decode("utf-8", "replace")[-2000:])
    try:
        json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"REA {name} did not return JSON: {error}") from error
    print("REA_OK", name, flush=True)
    return {"name": name, "command": list(map(str, args)), "exit_code": result.returncode,
            "output": str(destination.relative_to(ROOT)).replace("\\", "/"), "output_sha256": sha256(destination)}


if not NODE.is_file() or not CLI.is_file():
    raise SystemExit("Workspace-local REA or Node runtime is not installed")

OUTPUT.mkdir(parents=True, exist_ok=True)
bytecode_dir = OUTPUT / "generated-pyc"
bytecode_dir.mkdir(exist_ok=True)
observations = []
inputs = []
for name, relative in SOURCES.items():
    source = ROOT / relative
    bytecode = bytecode_dir / (name + ".pyc")
    if bytecode.exists():
        raise RuntimeError("Refusing to overwrite existing bytecode: " + str(bytecode))
    py_compile.compile(str(source), cfile=str(bytecode), dfile=relative, doraise=True,
                       invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH)
    inputs.append({"name": name, "source": relative, "source_sha256": sha256(source),
                   "generated_pyc": str(bytecode.relative_to(ROOT)).replace("\\", "/"),
                   "generated_pyc_sha256": sha256(bytecode)})
    observations.append(run(name, "inspect-python-pyc", bytecode))

for name, relative in DIRECTORIES.items():
    observations.append(run(name + "-directory", "inspect-desktop-application", ROOT / relative))

wheel = ROOT / "references/plugins/multi-user/multi_user/wheels/replication-0.10.3-py3-none-any.whl"
observations.append(run("replication-wheel", "inspect-artifact", wheel))
manifest = {"utc": datetime.now(timezone.utc).isoformat(), "python": sys.version,
            "node_version": subprocess.check_output([str(NODE), "--version"], text=True).strip(),
            "node_sha256": sha256(NODE), "rea_cli_sha256": sha256(CLI),
            "limitations": ["pyc created from existing source; no source recovery or decompilation",
                            "directory inspection is bounded, not a full code audit",
                            "Rust source requires independent source analysis"],
            "inputs": inputs, "commands": observations}
(OUTPUT / "rea-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"REA_COMPLETE: {len(observations)} CLI calls; manifest {OUTPUT / 'rea-manifest.json'}")
