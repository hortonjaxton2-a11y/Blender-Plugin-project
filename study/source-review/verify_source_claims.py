"""Focused source probes, run only in a fresh Blender --background --factory-startup.

No add-on registration, preferences changes, network services, or .blend writes.
Function bodies are compiled directly from the pinned upstream source AST.
These probes are not end-to-end multi-client plug-in tests.
"""
import __future__
import ast
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import bpy

sys.dont_write_bytecode = True
args = sys.argv[sys.argv.index("--") + 1:]
ROOT, OUTPUT = map(Path, args)
PLUGINS = ROOT / "references/plugins"
EXTRACTED = ROOT / "references/dependencies/replication-0.10.3"
WHEELS = PLUGINS / "multi-user/multi_user/wheels"
sys.path[:0] = [str(EXTRACTED), str(PLUGINS / "mixer")]
sys.path.extend(str(p) for p in WHEELS.glob("*.whl") if not p.name.startswith("replication-"))
results, sources = [], {}


def load_function(relative, qualified_name, namespace):
    path = ROOT / relative
    raw = path.read_bytes()
    tree = ast.parse(raw.decode("utf-8-sig"), filename=str(path))
    body = tree.body
    for name in qualified_name.split("."):
        node = next(n for n in body if getattr(n, "name", None) == name)
        body = node.body
    node = copy.deepcopy(node)
    node.decorator_list = []  # expose static methods; leave the function body intact
    module = ast.Module(body=[node], type_ignores=[])
    exec(compile(module, str(path), "exec", flags=__future__.annotations.compiler_flag), namespace)
    sources[relative + "::" + qualified_name] = {
        "sha256": hashlib.sha256(raw).hexdigest(), "lines": [node.lineno, node.end_lineno]
    }
    return namespace[node.name]


def check(name, predicate, observation):
    results.append({"name": name, "passed": bool(predicate), "observation": observation})
    print(("PASS " if predicate else "FAIL ") + name)


def empty(name):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def refresh(*objects):
    for obj in objects:
        obj.update_tag()
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    graph.update()
    return graph


# Meerkat: original receive handler and comparison function on real Blender IDs.
env = {"bpy": bpy}
base = "references/plugins/meerkat/blender_plugin/"
build = load_function(base + "utils.py", "build_transform", env)
apply_transform = load_function(base + "event_handlers.py", "_apply_transform", env)
receive = load_function(base + "event_handlers.py", "handle_transform_updated", env)
changed = load_function(base + "event_handlers.py", "_transforms_changed", env)


def transform(x, y=0):
    return {"position": [x, y, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}


def replicas(label):
    return {uid: SimpleNamespace(user_id=uid, object_map={"O": empty(label + uid)},
                                transform_cache={}, is_applying_remote_update=False)
            for uid in ["A", "B"]}


def local(states, uid, value):
    state = states[uid]
    apply_transform(state.object_map["O"], value)
    state.transform_cache["O"] = build(state.object_map["O"])
    return {"object_id": "O", "updated_by": uid, "transform": value}


def deliver(states, event):
    for state in states.values():
        env["PluginState"] = lambda state=state: state
        receive(event)


for order in [("A", "B"), ("B", "A")]:
    states = replicas("concurrent_" + "".join(order))
    events = {"A": local(states, "A", transform(1)), "B": local(states, "B", transform(2))}
    for uid in order:
        deliver(states, events[uid])
    final = {uid: state.object_map["O"].location.x for uid, state in states.items()}
    quiescent = all(not changed(build(s.object_map["O"]), s.transform_cache["O"])
                    for s in states.values())
    check("meerkat_concurrent_" + "".join(order), final == {"A": 2.0, "B": 1.0} and quiescent,
          {"delivery_order": order, "final_x": final, "server_x_assuming_this_commit_order":
           events[order[-1]]["transform"]["position"][0], "no_cache_difference_to_resend": quiescent})

states = replicas("serialized")
deliver(states, local(states, "A", transform(1)))
deliver(states, local(states, "B", transform(2)))
final = {uid: state.object_map["O"].location.x for uid, state in states.items()}
check("meerkat_serialized_control", final == {"A": 2.0, "B": 2.0}, final)

original = empty("identity_original")
original["meerkat_id"] = "same-id"
duplicate = original.copy()
bpy.context.scene.collection.objects.link(duplicate)
check("blender_duplicate_copies_meerkat_id", duplicate.get("meerkat_id") == "same-id",
      {"original": original.get("meerkat_id"), "duplicate": duplicate.get("meerkat_id"),
       "scope": "Blender copy behavior only; Meerkat create detector not executed"})

# Multiuser: exact declared dependency resolver versus Blender evaluated state.
env_mu = {"bpy": bpy}
base_mu = "references/plugins/multi-user/multi_user/bl_types/"
load_function(base_mu + "bl_action.py", "has_action", env_mu)
load_function(base_mu + "bl_action.py", "resolve_animation_dependencies", env_mu)
resolve = load_function(base_mu + "bl_object.py", "BlObject.resolve_deps", env_mu)
target, constrained, driven = empty("mu_target"), empty("mu_constraint"), empty("mu_driver")
constraint = constrained.constraints.new("COPY_LOCATION")
constraint.target = target
target["value"] = 3.0
fc = driven.driver_add("location", 0)
fc.driver.type = "SCRIPTED"
variable = fc.driver.variables.new()
variable.name, variable.type = "v", "SINGLE_PROP"
variable.targets[0].id = target
variable.targets[0].data_path = '["value"]'
fc.driver.expression = "v"
target.location.x = 2.0
graph = refresh(target, constrained, driven)
before = [constrained.evaluated_get(graph).matrix_world.translation.x,
          driven.evaluated_get(graph).matrix_world.translation.x]
target.location.x, target["value"] = 7.0, 11.0
graph = refresh(target, constrained, driven)
after = [constrained.evaluated_get(graph).matrix_world.translation.x,
         driven.evaluated_get(graph).matrix_world.translation.x]
for index, obj in enumerate([constrained, driven]):
    deps = resolve(obj)
    check("multiuser_missing_" + ("constraint" if index == 0 else "driver") + "_target",
          target not in deps and before[index] != after[index],
          {"declared_dependencies": [d.name for d in deps], "evaluated_x_before": before[index],
           "evaluated_x_after": after[index], "target_missing": target not in deps})
constrained.parent = target
check("multiuser_parent_control", target in resolve(constrained), [d.name for d in resolve(constrained)])
mesh = bpy.data.meshes.new("shared_mesh")
shared = [bpy.data.objects.new("mesh_" + s, mesh) for s in ["A", "B"]]
check("multiuser_shared_mesh_control", all(mesh in resolve(o) for o in shared),
      [[d.name for d in resolve(o)] for o in shared])

# Import the bundled replication implementation and its shipped pure-Python wheels.
import replication
from replication import net
from replication.repository import GraphObjectStore
from replication.objects import Node, Right
from deepdiff import DeepDiff, Delta

graph_store = GraphObjectStore()
for node_id, deps in [("root", ["B", "C"]), ("B", []), ("C", ["B"])]:
    graph_store[node_id] = Node(uuid=node_id, owner="COMMON", dependencies=deps, data={})
order = list(graph_store.rbfs_from("root"))
violations = [[n.uuid, dep] for n in graph_store.values() for dep in n.dependencies
              if order.index(dep) > order.index(n.uuid)]
check("replication_reversed_bfs_not_topological", order == ["C", "B", "root"] and bool(violations),
      {"order": order, "dependent_before_dependency": violations})
for uid in ["A", "B"]:
    Right(owner=uid, data={"uuid": ["B"], "owner": uid}).execute(graph_store)
check("replication_right_assigns_without_compare", graph_store["B"].owner == "B",
      {"final_owner": graph_store["B"].owner, "scope": "Right.execute only, not network arbitration"})
check("replication_transport_package_selected", Path(net.__file__).parent.name == "net",
      {"module": str(Path(net.__file__).relative_to(ROOT)), "internal_version": replication.__version__,
       "wheel_version": "0.10.3"})

env_mu.update({"DeepDiff": DeepDiff, "Delta": Delta, "_UNSET": object()})
delta_fn = load_function(base_mu + "bl_object.py", "BlObject.compute_delta", env_mu)
initial = {"x": 0, "y": 0}
dx = delta_fn(initial, {"x": 1, "y": 0})
dy = delta_fn(initial, {"x": 0, "y": 2})
check("multiuser_independent_deltas_control", (initial + dx) + dy == (initial + dy) + dx == {"x": 1, "y": 2},
      {"xy": (initial + dx) + dy, "yx": (initial + dy) + dx})
dx2 = delta_fn(initial, {"x": 2, "y": 0})
check("multiuser_same_property_deltas_order_sensitive", (initial + dx) + dx2 != (initial + dx2) + dx,
      {"one_then_two": (initial + dx) + dx2, "two_then_one": (initial + dx2) + dx})

# Mixer: invoke the original relay Room.add_command, with in-memory destinations.
from mixer.broadcaster.apps.server import Room
from mixer.broadcaster import common

server = SimpleNamespace(broadcast_room_update=lambda *args: None)
clients = [SimpleNamespace(received=[], _server=server) for _ in range(2)]
for client in clients:
    client.add_command = lambda command, client=client: client.received.append(command)
    client.send_command = lambda command: None
room = Room(server, "probe", "4.5", "source-only", True, True, clients[0])
room._connections = clients
commands = [common.Command(common.MessageType.BLENDER_DATA_UPDATE, b"A"),
            common.Command(common.MessageType.BLENDER_DATA_UPDATE, b"B")]
for client, command in zip(clients, commands):
    room.add_command(command, client)
check("mixer_relay_excludes_origin", [c.data.decode() for c in clients[0].received] == ["B"] and
      [c.data.decode() for c in clients[1].received] == ["A"],
      {"history": [c.data.decode() for c in room._commands],
       "delivered": [[c.data.decode() for c in client.received] for client in clients],
       "scope": "actual relay method; Blender proxy decoder not executed"})

for relative in ["references/dependencies/replication-0.10.3/replication/repository.py",
                 "references/dependencies/replication-0.10.3/replication/objects.py",
                 "references/dependencies/replication-0.10.3/replication/net/__init__.py",
                 "references/plugins/mixer/mixer/broadcaster/apps/server.py"]:
    sources[relative] = {"sha256": hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()}
report = {"utc": datetime.now(timezone.utc).isoformat(), "blender": bpy.app.version_string,
          "python": sys.version, "scope": "source-function probes in one isolated Blender process; no network E2E",
          "passed": sum(r["passed"] for r in results), "total": len(results),
          "sources": sources, "results": results}
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"SOURCE_PROBES: {report['passed']}/{report['total']}; {OUTPUT}")
if report["passed"] != report["total"]:
    raise SystemExit(1)
