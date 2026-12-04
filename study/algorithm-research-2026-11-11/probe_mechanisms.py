"""Bounded probes of unchanged Cross-DCC source; no Maya host or GUI is simulated."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import queue
import subprocess
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "references/maya-related/cross-dcc-live-coop"
sys.path.insert(0, str(REPO))
from crosscoop.model import RoomState  # noqa: E402


def entity(x, y, revision=None):
    value = {
        "entity_id": "cube", "name": "Cube",
        "transform": {"translation": [x, y, 0]},
    }
    if revision is not None:
        value["revision"] = revision
    return value


room = RoomState("probe", "local-only")
room.upsert(entity(0, 0), "seed")
# Two snapshots authored from the same initial state, editing different fields.
a = copy.deepcopy(room.upsert(entity(1, 0), "A").to_dict())
b = copy.deepcopy(room.upsert(entity(0, 2), "B").to_dict())
assert b["transform"]["translation"] == [0.0, 2.0, 0.0]
assert (a["revision"], b["revision"]) == (2, 3)
checks = [{
    "name": "full_snapshot_overwrites_independent_change",
    "pass": True,
    "input": {"A": [1, 0, 0], "B": [0, 2, 0], "revision_field": "omitted"},
    "observed": b["transform"]["translation"],
    "independent_field_merge_would_be": [1, 2, 0],
    "boundary": "Direct original RoomState.upsert; not a Maya/network experiment.",
}]

stale = room.upsert(entity(9, 9, revision=1), "late")
assert stale.to_dict() == b
checks.append({
    "name": "explicit_positive_stale_revision_is_ignored",
    "pass": True,
    "input_revision": 1, "current_revision": 3,
    "boundary": "This guard exists; omitted revision=0 follows a different branch.",
})

# Compile the original inbound-handler function unchanged. Only Maya side effects
# and the queue/client are stubbed. running=False skips the outbound scene scan.
adapter = REPO / "adapters/maya/crosscoop_maya.py"
source = adapter.read_text(encoding="utf-8")
tick = next(node for node in ast.parse(source).body
            if isinstance(node, ast.FunctionDef) and node.name == "_tick")
module = ast.Module(body=[tick], type_ignores=[])
compiled = compile(module, str(adapter), "exec")


def inbound_result(peer_id, optimistic):
    inbox = queue.Queue()
    for seq, value in enumerate((a, b), 1):
        inbox.put({"kind": "entity_upsert", "sequence": seq,
                   "data": {"entity": copy.deepcopy(value)}})
    state = {"translation": optimistic}

    def apply(value):
        state["translation"] = value["transform"]["translation"]

    scope = {
        "_client": SimpleNamespace(peer_id=peer_id, incoming=inbox, running=False),
        "_apply_entity": apply,
    }
    exec(compiled, scope)
    scope["_tick"]()
    return state["translation"]


final_a = inbound_result("A", [1, 0, 0])
final_b = inbound_result("B", [0, 2, 0])
assert final_a == [0, 2, 0] and final_b == [1, 0, 0]
checks.append({
    "name": "own_echo_skip_under_same_order_inbound_schedule",
    "pass": True,
    "server_order": ["A", "B"], "final_A": final_a, "final_B": final_b,
    "boundary": "Original _tick AST, queue and apply stub; no Maya, transport, "
                "outbound scan, reconnect or later reconciliation exercised.",
})

result = {
    "python": sys.version,
    "commit": subprocess.check_output(
        ["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True).strip(),
    "sources": {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (REPO / "crosscoop/model.py", adapter)
    },
    "checks": checks,
    "summary": {"passed": len(checks), "total": len(checks)},
    "interpretation": "PASS means the described mechanism was reproduced; "
                      "it is not a plugin correctness certification.",
}
output = Path(__file__).with_name("mechanism-probes.json")
output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(result["summary"]))
