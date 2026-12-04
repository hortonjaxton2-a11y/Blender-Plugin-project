"""Compare Meerkat's tracked pycs with fresh pycs from its pinned sources.

The Craft Anything tool reads metadata only; no target module is imported.
"""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import py_compile
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "references/plugins/meerkat"
CLI = ROOT / "tools/craft-anything/runtime/craft-anything-0.5.0-windows-x64-portable/craft-anything-cli.exe"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results/craft-anything/2026-11-09/meerkat-pyc-comparison"
if not OUT.is_absolute():
    OUT = ROOT / OUT
if OUT.exists():
    raise SystemExit("Refusing to overwrite " + str(OUT))
OUT.mkdir(parents=True)
env = os.environ.copy()
env["CRAFT_ANYTHING_CONFIG_DIR"] = str(ROOT / "tools/craft-anything/config")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(name, path):
    command = [str(CLI), "--deep", "formats-bytecode-show", "--path", str(path), "--limit", "512", "--output-format", "json"]
    proc = subprocess.run(command, env=env, cwd=ROOT, capture_output=True, timeout=120)
    destination = OUT / (name + ".json")
    destination.write_bytes(proc.stdout)
    if proc.returncode:
        raise RuntimeError(f"{name}: {proc.returncode} {proc.stderr.decode('utf-8','replace')}")
    data = json.loads(proc.stdout)
    if data.get("coverage", {}).get("status") != "complete" or not data["result"].get("code_available"):
        raise RuntimeError(name + ": incomplete code-object evidence")
    return data


tracked = subprocess.check_output(["git", "-C", str(REPO), "ls-files", "-z", "*__pycache__*"], text=True).split("\0")
tracked = [p for p in tracked if p.endswith(".cpython-311.pyc")]
rows = []
for index, relative in enumerate(tracked):
    original = REPO / relative
    source = original.parent.parent / (original.name.removesuffix(".cpython-311.pyc") + ".py")
    if not source.is_file():
        raise RuntimeError("No source for " + str(original))
    generated = OUT / (f"{index:02d}-current.pyc")
    old = inspect(f"{index:02d}-tracked", original)
    raw = source.read_bytes()
    lf = raw.replace(b"\r\n", b"\n")
    lengths = {"git_bytes": len(raw), "lf": len(lf), "crlf": len(lf.replace(b"\n", b"\r\n"))}
    try:
        py_compile.compile(str(source), cfile=str(generated), dfile=str(source.relative_to(ROOT)).replace("\\", "/"),
                           doraise=True, invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH)
    except py_compile.PyCompileError as error:
        rows.append({"tracked_pyc": str(original.relative_to(ROOT)).replace("\\", "/"), "tracked_sha256": sha(original),
                     "source": str(source.relative_to(ROOT)).replace("\\", "/"), "source_sha256": sha(source),
                     "tracked_header": old["result"]["header"], "source_lengths": lengths,
                     "tracked_code_objects": old["result"]["total_code_objects"],
                     "current_compile_error": str(error), "tracked_evidence": f"{index:02d}-tracked.json"})
        print("PYC_SOURCE_ERROR", relative, flush=True)
        continue
    new = inspect(f"{index:02d}-current", generated)
    previous = Counter(o.get("qualname") or o["name"] for o in old["result"]["code_objects"])
    current = Counter(o.get("qualname") or o["name"] for o in new["result"]["code_objects"])
    header = old["result"]["header"]
    rows.append({"tracked_pyc": str(original.relative_to(ROOT)).replace("\\", "/"), "tracked_sha256": sha(original),
                 "source": str(source.relative_to(ROOT)).replace("\\", "/"), "source_sha256": sha(source),
                 "generated_pyc": str(generated.relative_to(ROOT)).replace("\\", "/"), "generated_sha256": sha(generated),
                 "tracked_header": header, "source_lengths": lengths,
                 "tracked_code_objects": old["result"]["total_code_objects"],
                 "current_code_objects": new["result"]["total_code_objects"],
                 "only_tracked_names": list((previous - current).elements()),
                 "only_current_names": list((current - previous).elements()),
                 "tracked_evidence": f"{index:02d}-tracked.json", "current_evidence": f"{index:02d}-current.json"})
    print("PYC_OK", relative, "old/new", rows[-1]["tracked_code_objects"], rows[-1]["current_code_objects"], flush=True)

manifest = {"utc": datetime.now(timezone.utc).isoformat(), "python": sys.version,
            "craft_cli_sha256": sha(CLI), "count": len(rows),
            "paired_count": sum("generated_pyc" in r for r in rows),
            "source_compile_errors": sum("current_compile_error" in r for r in rows), "rows": rows,
            "limitations": ["The checked-in pycs and current sources are public repository inputs, not observed runtime imports.",
                            "Timestamp header length is not a content hash and source line ending conversion can change size.",
                            "Fresh comparison pycs were generated by Python 3.11.15; Craft does not decode instructions."]}
(OUT / "comparison.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"PYC_COMPLETE: {len(rows)} tracked, {manifest['paired_count']} pairs, "
      f"{manifest['source_compile_errors']} source compile error(s); {OUT / 'comparison.json'}")
