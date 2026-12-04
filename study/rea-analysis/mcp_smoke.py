"""Verify the local REA MCP server through an ephemeral stdio connection.

This does not register a persistent Codex MCP server or modify agent settings.
"""
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[2]
NODE = ROOT / "tools/rea/runtime/node_modules/node-win-x64/bin/node.exe"
CLI = ROOT / "tools/rea/runtime/node_modules/rea-agents/scripts/rea.mjs"
PYC = ROOT / "results/rea/2026-11-09/generated-pyc/replication-messages.pyc"
OUTPUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results/rea/2026-11-09/mcp-inspect-python-pyc.json"
if not OUTPUT.is_absolute():
    OUTPUT = ROOT / OUTPUT
if OUTPUT.exists():
    raise SystemExit("Refusing to overwrite " + str(OUTPUT))
env = os.environ.copy()
env["REA_MCP_OUTPUT_SCHEMA_PROFILE"] = "off"
process = subprocess.Popen([str(NODE), str(CLI), "mcp"], cwd=ROOT, env=env,
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           encoding="utf-8", bufsize=1)
lines, errors = queue.Queue(), []
threading.Thread(target=lambda: [lines.put(line) for line in process.stdout], daemon=True).start()
threading.Thread(target=lambda: [errors.append(line) for line in process.stderr], daemon=True).start()


def send(message):
    process.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
    process.stdin.flush()


def response(identifier):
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
    init = response(1)
    send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    send({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
          "params": {"name": "inspect_python_pyc", "arguments": {"path": str(PYC), "detail": "complete"}}})
    evidence = response(2)
    if evidence.get("result", {}).get("isError"):
        raise RuntimeError(json.dumps(evidence["result"], ensure_ascii=False)[:2000])
    OUTPUT.write_text(json.dumps({"initialize": init, "tool_response": evidence}, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print("MCP_OK inspect_python_pyc", OUTPUT)
finally:
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=10)
