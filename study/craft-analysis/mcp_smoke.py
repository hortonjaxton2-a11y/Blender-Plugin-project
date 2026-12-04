"""Run a read-only Craft Anything MCP source import in a temporary session."""
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "tools/craft-anything/runtime/craft-anything-0.5.0-windows-x64-portable/craft-anything-cli.exe"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results/craft-anything/2026-11-09/mcp-meerkat.json"
if not OUT.is_absolute():
    OUT = ROOT / OUT
if OUT.exists():
    raise SystemExit("Refusing to overwrite " + str(OUT))
env = os.environ.copy()
env["CRAFT_ANYTHING_CONFIG_DIR"] = str(ROOT / "tools/craft-anything/config")
proc = subprocess.Popen([str(CLI), "--deep", "mcp"], cwd=ROOT, env=env,
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        encoding="utf-8", bufsize=1)
lines, errors = queue.Queue(), []
threading.Thread(target=lambda: [lines.put(line) for line in proc.stdout], daemon=True).start()
threading.Thread(target=lambda: [errors.append(line) for line in proc.stderr], daemon=True).start()


def send(message):
    proc.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
    proc.stdin.flush()


def receive(identifier):
    while True:
        try:
            message = json.loads(lines.get(timeout=40))
        except queue.Empty as error:
            raise RuntimeError("MCP response timeout; stderr: " + "".join(errors)[-1000:]) from error
        if message.get("id") == identifier:
            if "error" in message:
                raise RuntimeError(json.dumps(message["error"], ensure_ascii=False))
            return message


try:
    send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
          "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                     "clientInfo": {"name": "blender-research-smoke", "version": "1"}}})
    init = receive(1)
    send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    send({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
          "params": {"name": "app_source_import", "arguments": {
              "path": str(ROOT / "references/plugins/meerkat"), "max_file_bytes": 33554432}}})
    response = receive(2)
    if response.get("result", {}).get("isError"):
        raise RuntimeError(json.dumps(response["result"], ensure_ascii=False)[:2000])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"initialize": init, "tool_response": response}, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print("MCP_OK app_source_import", OUT)
finally:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
