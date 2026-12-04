"""Run focused upstream function probes in an isolated factory-startup Blender.

This is not a running add-on, network session, or REA's own analysis. Functions
are extracted from pinned source ASTs; external callbacks/data are controlled.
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

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = Path(sys.argv[sys.argv.index("--") + 1])
results = []
sources = {}


def upstream(relative, name, scope):
    path = ROOT / relative
    raw = path.read_bytes()
    nodes = ast.parse(raw.decode("utf-8-sig"), filename=str(path)).body
    for part in name.split("."):
        function = next(n for n in nodes if getattr(n, "name", None) == part)
        nodes = function.body
    function = copy.deepcopy(function)
    function.decorator_list = []
    code = compile(ast.Module(body=[function], type_ignores=[]), str(path), "exec",
                   flags=__future__.annotations.compiler_flag)
    exec(code, scope)
    sources[relative + "::" + name] = {
        "sha256": hashlib.sha256(raw).hexdigest(),
        "lines": [function.lineno, function.end_lineno],
    }
    return scope[function.name]


def record(name, ok, details):
    results.append({"name": name, "passed": bool(ok), "details": details})
    print(("PASS " if ok else "FAIL ") + name)


# Mixer: exercise its original name-conflict branch with real Blender IDs,
# with a small collection adapter standing in for the full Mixer proxy graph.
bpy.types.Object.mixer_uuid = bpy.props.StringProperty()
name_scope = {"logger": logging.getLogger("mixer-probe")}
rename = upstream("references/plugins/mixer/mixer/blender_data/bpy_data_proxy.py",
                  "BpyDataProxy.rename_datablocks", name_scope)


def rename_case(prefix, existing_name, incoming_old, incoming_new):
    obj = bpy.data.objects.new(existing_name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.mixer_uuid = prefix
    proxy = NS(collection_name="objects")
    stages = []

    def change(proxy_arg, new_name, datablock):
        datablock.name = new_name
        stages.append(datablock.name)

    collection_proxy = NS(rename_datablock=change)
    owner = NS(state=NS(proxies={prefix: proxy}, datablock=lambda uid: obj),
               _data={"objects": collection_proxy})
    broadcast = rename(owner, [(prefix, incoming_old, incoming_new)])
    return obj.name, stages, broadcast


actual, steps, emitted = rename_case("probe-conflict", "local_name", "base_name", "remote_name")
record("mixer_conflicting_rename", actual == "_mixer_rename_conflict_probe-conflict" and
       len(emitted) == 1 and steps[0] == "_mixer_tmp_probe-conflict",
       {"final_name": actual, "rename_stages": steps, "outbound": emitted})
actual, steps, emitted = rename_case("probe-control", "base_control", "base_control", "remote_control")
record("mixer_sequential_rename_control", actual == "remote_control" and not emitted,
       {"final_name": actual, "rename_stages": steps, "outbound": emitted})

# Multiuser: model the handler input batch. This establishes what one handler
# call does, not whether Blender will issue another later notification.
class Scene:
    pass


class Collection:
    pass


calls = []
remote = NS(uuid="remote", name="remote")
local = NS(uuid="local", name="local")
remote.original, local.original = remote, local
graph = {"local": NS(uuid="local", owner="tester", state=2)}
repo = NS(graph=graph, username="tester",
          rdp=NS(get_implementation=lambda obj: NS(bl_check_common=False)))
session = NS(state=1, repository=repo)
applied = NS(session=NS(applied_updates=[]))
depsgraph = NS(updates=[])
fake_bpy = NS(context=NS(view_layer=NS(depsgraph=depsgraph)),
              types=NS(Scene=Scene, Collection=Collection))
porcelain = NS(commit=lambda repo, uid: calls.append(["commit", uid]),
               push=lambda repo, remote_name, uid: calls.append(["push", uid]))
handler_scope = {"bpy": fake_bpy, "session": session, "STATE_ACTIVE": 1, "UP": 2,
                 "shared_data": applied, "porcelain": porcelain, "logging": logging,
                 "ContextError": Exception, "update_external_dependencies": lambda: None}
handler = upstream("references/plugins/multi-user/multi_user/handlers.py",
                   "on_scene_update", handler_scope)
depsgraph.updates = [NS(id=remote), NS(id=local)]
applied.session.applied_updates = ["remote"]
handler(None)
mixed_calls = list(calls)
mixed_remaining = list(applied.session.applied_updates)
calls.clear()
depsgraph.updates = [NS(id=local)]
handler(None)
local_calls = list(calls)
record("multiuser_mixed_batch_returns_before_local_commit",
       mixed_calls == [] and mixed_remaining == [] and local_calls == [["commit", "local"], ["push", "local"]],
       {"mixed_batch_calls": mixed_calls, "remaining_remote_markers": mixed_remaining,
        "local_only_calls": local_calls,
        "limit": "synthetic batch; does not establish that Blender never sends another notification"})

# Meerkat: an empty snapshot applied to a fresh isolated Blender process.
unmanaged = bpy.data.objects.new("unmanaged_user_object", None)
bpy.context.scene.collection.objects.link(unmanaged)
managed = bpy.data.objects.new("managed_object", None)
bpy.context.scene.collection.objects.link(managed)
state = NS(connecting=True, connected=False, is_applying_remote_update=False,
           object_map={"managed": managed}, transform_cache={}, property_cache={},
           name_cache={}, last_selected=None, users={})
full_scope = {"bpy": bpy, "PluginState": lambda: state, "_redraw_panels": lambda: None}
full_sync = upstream("references/plugins/meerkat/blender_plugin/event_handlers.py",
                     "handle_full_state_sync", full_scope)
before = len(bpy.data.objects)
full_sync({"your_user_id": "probe", "session": {"objects": {}, "users": {}}})
record("meerkat_empty_snapshot_removes_unmanaged_objects",
       before > 0 and bpy.data.objects.get("unmanaged_user_object") is None and len(bpy.data.objects) == 0,
       {"objects_before": before, "objects_after": len(bpy.data.objects),
        "unmanaged_object_removed": bpy.data.objects.get("unmanaged_user_object") is None,
        "limit": "isolated fresh Blender; full add-on/network connection not run"})

report = {"utc": datetime.now(timezone.utc).isoformat(), "blender": bpy.app.version_string,
          "scope": "source-function probes; not REA output or network E2E",
          "passed": sum(row["passed"] for row in results), "total": len(results),
          "sources": sources, "results": results}
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"BEHAVIOR_PROBES: {report['passed']}/{report['total']} -> {OUTPUT}")
if report["passed"] != report["total"]:
    raise SystemExit(1)
