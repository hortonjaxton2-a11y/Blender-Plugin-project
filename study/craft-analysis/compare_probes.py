"""Compare three pinned plugin mechanisms in fresh Blender processes.

This invokes original source functions with controlled test inputs. It is not
Craft Anything output, a complete add-on run, or a real network test.
"""
import __future__
import ast
import copy
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import bpy

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[sys.argv.index("--") + 1])
if not OUT.is_absolute():
    OUT = ROOT / OUT
if OUT.exists():
    raise SystemExit("Refusing to overwrite " + str(OUT))
results, sources = [], {}


def load(relative, name, namespace):
    path = ROOT / relative
    raw = path.read_bytes()
    nodes = ast.parse(raw.decode("utf-8-sig"), filename=str(path)).body
    for part in name.split("."):
        node = next(n for n in nodes if getattr(n, "name", None) == part)
        nodes = node.body
    node = copy.deepcopy(node)
    node.decorator_list = []
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec",
                 flags=__future__.annotations.compiler_flag), namespace)
    sources[relative + "::" + name] = {"sha256": hashlib.sha256(raw).hexdigest(),
                                      "lines": [node.lineno, node.end_lineno]}
    return namespace[node.name]


def record(name, passed, details):
    results.append({"name": name, "passed": bool(passed), "details": details})
    print(("PASS " if passed else "FAIL ") + name)


# Mixer: what a single callback does when its whole-batch skip flag is set.
calls = []
local_id = NS(original="local-edit")
depsgraph = NS(updates=[NS(id=local_id)], scene="test-scene", view_layer="test-layer")
proxy = NS(update=lambda *args: NS(creations=[], removals=[], renames=[], updates=["local-edit"]))
share = NS(client=NS(skip_next_depsgraph_update=True), pending_test_update=False, bpy_data_proxy=proxy)
api = NS(**{name: (lambda values, name=name: calls.append([name, values])) for name in
            ["send_data_creations", "send_data_removals", "send_data_renames", "send_data_updates"]})
namespace = {"logger": logging.getLogger("mixer-comparison"),
             "bpy": NS(context=NS(evaluated_depsgraph_get=lambda: depsgraph)),
             "share_data": share, "updates_to_check": lambda dg: ([local_id], []),
             "BpyBlendDiff": lambda: NS(diff=lambda *args: None), "safe_properties": None, "data_api": api}
send = load("references/plugins/mixer/mixer/handlers_generic.py", "send_scene_data_to_server", namespace)
send(None, None)
skipped = list(calls)
flag_after = share.client.skip_next_depsgraph_update
send(None, None)
control = list(calls)
record("mixer_whole_callback_skip", skipped == [] and not flag_after and
       any(item[0] == "send_data_updates" for item in control),
       {"calls_when_skip_flag_set": skipped, "flag_after": flag_after, "next_control_calls": control,
        "limit": "synthetic callback batch; later Blender notifications were not tested"})

# Meerkat: two users change different axes but both send full TRS snapshots.
namespace = {"bpy": bpy}
base = "references/plugins/meerkat/blender_plugin/"
build = load(base + "utils.py", "build_transform", namespace)
apply_transform = load(base + "event_handlers.py", "_apply_transform", namespace)
receive = load(base + "event_handlers.py", "handle_transform_updated", namespace)
changed = load(base + "event_handlers.py", "_transforms_changed", namespace)


def new_replica(uid):
    obj = bpy.data.objects.new("craft-probe-" + uid, None)
    bpy.context.scene.collection.objects.link(obj)
    return NS(user_id=uid, object_map={"O": obj}, transform_cache={}, is_applying_remote_update=False)


states = {uid: new_replica(uid) for uid in ["A", "B"]}
values = {"A": {"position": [1, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]},
          "B": {"position": [0, 2, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}}
for uid, state in states.items():
    apply_transform(state.object_map["O"], values[uid])
    state.transform_cache["O"] = build(state.object_map["O"])
for uid in ["A", "B"]:
    payload = {"object_id": "O", "updated_by": uid, "transform": values[uid]}
    for state in states.values():
        namespace["PluginState"] = lambda state=state: state
        receive(payload)
final = {uid: list(state.object_map["O"].location) for uid, state in states.items()}
quiet = all(not changed(build(state.object_map["O"]), state.transform_cache["O"]) for state in states.values())
record("meerkat_independent_axes_full_snapshot", final == {"A": [0.0, 2.0, 0.0], "B": [1.0, 0.0, 0.0]} and quiet,
       {"local_A": [1, 0, 0], "local_B": [0, 2, 0], "delivered_order": ["A", "B"],
        "final": final, "no_cache_difference_to_resend": quiet,
        "limit": "one process, simulated delivery; no Rust server or actual network"})

# Multiuser: invoke real lock() and Repository's rights check, intercepting only
# the outgoing command. An unavailable dependency is skipped, not transactional.
extracted = ROOT / "references/dependencies/replication-0.10.3"
wheels = ROOT / "references/plugins/multi-user/multi_user/wheels"
sys.path.insert(0, str(extracted))
sys.path.extend(str(p) for p in wheels.glob("*.whl") if not p.name.startswith("replication-"))
from replication.constants import RP_COMMON
from replication.objects import Node
from replication.porcelain import lock
from replication.repository import Repository


def lock_request(mesh_owner):
    repo = Repository(username="alice")
    repo.graph["object"] = Node(uuid="object", owner=RP_COMMON, dependencies=["mesh"], data={})
    repo.graph["mesh"] = Node(uuid="mesh", owner=mesh_owner, dependencies=[], data={})
    repo.remote = NS(command=object())
    sent = []
    repo.push = lambda socket, command: sent.append(copy.deepcopy(command.data))
    lock(repo, ["object"], affect_dependencies=True)
    return sent[0]


owned = lock_request("bob")
free = lock_request(RP_COMMON)
record("multiuser_lock_skips_unavailable_dependency", owned["uuid"] == ["object"] and
       set(free["uuid"]) == {"object", "mesh"},
       {"mesh_owned_by_bob": owned, "mesh_common_control": free,
        "limit": "outgoing Right command only; no remote arbitration or actual selection"})
for relative in ["references/dependencies/replication-0.10.3/replication/porcelain.py",
                 "references/dependencies/replication-0.10.3/replication/repository.py",
                 "references/dependencies/replication-0.10.3/replication/objects.py"]:
    sources[relative] = {"sha256": hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()}

report = {"utc": datetime.now(timezone.utc).isoformat(), "blender": bpy.app.version_string,
          "scope": "original-function probes with simulated inputs; not Craft output or end-to-end",
          "passed": sum(row["passed"] for row in results), "total": len(results),
          "sources": sources, "results": results}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"COMPARE_PROBES: {report['passed']}/{report['total']} -> {OUT}")
if report["passed"] != report["total"]:
    raise SystemExit(1)
