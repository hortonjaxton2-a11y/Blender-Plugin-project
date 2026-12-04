"""M0: reproduce the paper's Figure 2 / Figure 3 dependency scenarios in Blender.

Run headless:
    blender --background --factory-startup --python code/m0/blender_m0.py

The script builds two "sites" in one Blender session. Each site owns its own
objects, so the two operation orders are executed independently, mirroring the
two replicas in the paper (P13, Figure 2).

Two binding types are exercised:
  P  custom-property driver   (attribute value propagation, closest to the model)
  C  Copy Location constraint (dependency edge; bake-on-disconnect like DC)

Results are written to results/m0/result-<blender version>.json.
Exit code 0 means every check passed.
"""

import json
import os
import platform
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

from consistency import net_difference, prior_reachable  # noqa: E402

RESULT_DIR = os.path.join(ROOT, "results", "m0")
CHECKS = []
NOTES = {}


def check(name, ok, detail):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + " :: " + str(detail), flush=True)
    return bool(ok)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def new_empty(name):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def evaluate():
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    return dg


def read_prop(obj, dg):
    ev = obj.evaluated_get(dg)
    try:
        return float(ev["v"])
    except Exception:
        return float(obj["v"])


def read_loc(obj, dg):
    return float(obj.evaluated_get(dg).matrix_world.translation.x)


def set_prop(obj, value):
    """Write a custom property and tag the depsgraph.

    Verified on Blender 4.5.15 / 5.2.3: writing an IDProperty from a script does
    not tag the dependency graph, so drivers reading it stay stale until
    update_tag() is called. This is an adapter requirement.
    """
    obj["v"] = float(value)
    obj.update_tag()
    return float(value)


# ---------------------------------------------------------------------------
# binding type P: custom-property driver
# ---------------------------------------------------------------------------

def make_chain_prop(prefix):
    a = new_empty(prefix + "_A")
    b = new_empty(prefix + "_B")
    c = new_empty(prefix + "_C")
    for obj in (a, b, c):
        obj["v"] = 1.0
    add_prop_driver(b, a)
    add_prop_driver(c, b)
    return a, b, c


def add_prop_driver(dst, src):
    fc = dst.driver_add('["v"]')
    drv = fc.driver
    drv.type = "SCRIPTED"
    var = drv.variables.new()
    var.name = "var"
    var.type = "SINGLE_PROP"
    var.targets[0].id = src
    var.targets[0].data_path = '["v"]'
    drv.expression = "var"
    return fc


def remove_prop_driver(obj):
    if obj.animation_data:
        for fc in list(obj.animation_data.drivers):
            if fc.data_path == '["v"]':
                obj.driver_remove('["v"]')
                return True
    return False


def bake_and_remove_prop_driver(obj, dg):
    value = read_prop(obj, dg)
    removed = remove_prop_driver(obj)
    obj["v"] = value
    obj.update_tag()
    return removed, value


# ---------------------------------------------------------------------------
# binding type C: Copy Location constraint
# ---------------------------------------------------------------------------

def make_chain_constraint(prefix):
    a = new_empty(prefix + "_A")
    b = new_empty(prefix + "_B")
    c = new_empty(prefix + "_C")
    a.location.x = 1.0
    b.location.x = 1.0
    c.location.x = 1.0
    add_copy_loc(b, a)
    add_copy_loc(c, b)
    return a, b, c


def add_copy_loc(dst, src):
    con = dst.constraints.new("COPY_LOCATION")
    con.name = "dep_" + src.name
    con.target = src
    con.use_x = True
    con.use_y = False
    con.use_z = False
    return con


def remove_binding(dst, src_name):
    for con in list(dst.constraints):
        if con.type == "COPY_LOCATION" and con.target and con.target.name == src_name:
            dst.constraints.remove(con)
            return True
    return False


def bake_and_remove_constraint(dst, src_name, dg):
    value = read_loc(dst, dg)
    removed = remove_binding(dst, src_name)
    if removed:
        dst.location.x = value
    return removed, value


# ---------------------------------------------------------------------------
# Figure 2
# ---------------------------------------------------------------------------

def figure2_prop():
    reset_scene()
    a, b, c = make_chain_prop("P1")
    dg = evaluate()
    initial = {"A": read_prop(a, dg), "B": read_prop(b, dg), "C": read_prop(c, dg)}
    original_b_before = float(b["v"])

    set_prop(a, 2.0)
    dg = evaluate()
    after_up = {"A": read_prop(a, dg), "B": read_prop(b, dg), "C": read_prop(c, dg)}
    original_b_after = float(b["v"])

    bake_and_remove_prop_driver(c, dg)
    dg = evaluate()
    bake_and_remove_prop_driver(b, dg)
    dg = evaluate()
    final1 = {"A": read_prop(a, dg), "B": read_prop(b, dg), "C": read_prop(c, dg)}

    dg = evaluate()
    # site 2: same initial chain, but disconnects first, then receives the update
    reset_scene()
    a, b, c = make_chain_prop("P2")
    dg = evaluate()
    initial2 = {"A": read_prop(a, dg), "B": read_prop(b, dg), "C": read_prop(c, dg)}
    bake_and_remove_prop_driver(c, dg)
    dg = evaluate()
    bake_and_remove_prop_driver(b, dg)
    dg = evaluate()
    set_prop(a, 2.0)
    dg = evaluate()
    final2 = {"A": read_prop(a, dg), "B": read_prop(b, dg), "C": read_prop(c, dg)}

    NOTES["prop_driver"] = {
        "original_B_before_up": original_b_before,
        "original_B_after_up": original_b_after,
        "evaluated_B_after_up": after_up["B"],
        "note": "If original_B_after_up stayed 1.0 while evaluated_B_after_up became 2.0, the "
                "driver result lives on the evaluated copy; the adapter must bake before unbinding.",
    }
    return {
        "initial": initial,
        "after_up": after_up,
        "site1_final": final1,
        "initial2": initial2,
        "site2_final": final2,
    }


def figure2_constraint():
    reset_scene()
    a, b, c = make_chain_constraint("C1")
    dg = evaluate()
    initial = {"A": read_loc(a, dg), "B": read_loc(b, dg), "C": read_loc(c, dg)}

    a.location.x = 2.0
    dg = evaluate()
    after_up = {"A": read_loc(a, dg), "B": read_loc(b, dg), "C": read_loc(c, dg)}

    bake_and_remove_constraint(c, b.name, dg)
    dg = evaluate()
    bake_and_remove_constraint(b, a.name, dg)
    dg = evaluate()
    final1 = {"A": read_loc(a, dg), "B": read_loc(b, dg), "C": read_loc(c, dg)}

    reset_scene()
    a, b, c = make_chain_constraint("C2")
    dg = evaluate()
    bake_and_remove_constraint(c, b.name, dg)
    dg = evaluate()
    bake_and_remove_constraint(b, a.name, dg)
    dg = evaluate()
    a.location.x = 2.0
    dg = evaluate()
    final2 = {"A": read_loc(a, dg), "B": read_loc(b, dg), "C": read_loc(c, dg)}

    return {"initial": initial, "after_up": after_up, "site1_final": final1, "site2_final": final2}


# ---------------------------------------------------------------------------
# Figure 3
# ---------------------------------------------------------------------------

def figure3_structure():
    # Initial structural state: B -> C only.
    # O2 = CN(A,B); O3 = DC(B,C); O4 = DC(A,B); O5 = CN(A,B) from another site,
    # lower priority, so its transformed result is an empty operation list.
    current_nodes = {"A", "B", "C"}
    current_parents = {}  # after O2..O4 the current graph has no edges
    naive_ops = [("DC", "B", "C"), ("DC", "A", "B"), ("CN", "A", "B")]
    corrected_ops = [("DC", "B", "C"), ("DC", "A", "B")]  # O5 transformed to []

    naive = net_difference(naive_ops)
    corrected = net_difference(corrected_ops)

    naive_reach = prior_reachable("A", "C", current_nodes, current_parents, naive)
    corrected_reach = prior_reachable("A", "C", current_nodes, current_parents, corrected)

    naive_gd = {"removed_edges": sorted(naive[1])}
    corrected_gd = {"removed_edges": sorted(corrected[1])}
    return {
        "naive_gd": naive_gd,
        "corrected_gd": corrected_gd,
        "naive_reachable_A_to_C": naive_reach,
        "corrected_reachable_A_to_C": corrected_reach,
    }


def figure3_blender():
    # Native staging: C follows B; then connect A->B; then disconnect B->C and A->B.
    reset_scene()
    a = new_empty("F3_A")
    b = new_empty("F3_B")
    c = new_empty("F3_C")
    for obj in (a, b, c):
        obj.location.x = 1.0
    add_copy_loc(c, b)          # initial edge B -> C
    dg = evaluate()
    add_copy_loc(b, a)          # O2: CN(A, B)
    dg = evaluate()
    bake_and_remove_constraint(c, b.name, dg)   # O3: DC(B, C), keep value
    dg = evaluate()
    bake_and_remove_constraint(b, a.name, dg)   # O4: DC(A, B), keep value
    dg = evaluate()
    edges_left = sum(1 for obj in (a, b, c) for con in obj.constraints
                     if con.type == "COPY_LOCATION")
    return {
        "edges_left": edges_left,
        "values": {"A": read_loc(a, dg), "B": read_loc(b, dg), "C": read_loc(c, dg)},
    }


def adapter_update_tag_probe():
    """Record the update_tag requirement as reproducible evidence."""
    reset_scene()
    a, b, c = make_chain_prop("T1")
    dg = evaluate()
    a["v"] = 2.0          # deliberately no update_tag()
    dg = evaluate()
    without_tag = {"A": read_prop(a, dg), "B": read_prop(b, dg), "C": read_prop(c, dg)}
    a.update_tag()
    dg = evaluate()
    with_tag = {"A": read_prop(a, dg), "B": read_prop(b, dg), "C": read_prop(c, dg)}
    return {"without_update_tag": without_tag, "with_update_tag": with_tag}


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    started = time.time()
    os.makedirs(RESULT_DIR, exist_ok=True)

    env = {
        "blender": bpy.app.version_string,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "cwd": os.getcwd(),
        "script": os.path.abspath(__file__),
    }
    print("ENV " + json.dumps(env, ensure_ascii=False), flush=True)

    prop2 = figure2_prop()
    check("figure2/prop site1 ends at 2/2/2",
          prop2["site1_final"] == {"A": 2.0, "B": 2.0, "C": 2.0}, prop2["site1_final"])
    check("figure2/prop site2 ends at 2/1/1",
          prop2["site2_final"] == {"A": 2.0, "B": 1.0, "C": 1.0}, prop2["site2_final"])
    check("figure2/prop same final edges, different values",
          prop2["site1_final"] != prop2["site2_final"],
          {"site1": prop2["site1_final"], "site2": prop2["site2_final"]})

    con2 = figure2_constraint()
    check("figure2/constraint site1 ends at 2/2/2",
          con2["site1_final"] == {"A": 2.0, "B": 2.0, "C": 2.0}, con2["site1_final"])
    check("figure2/constraint site2 ends at 2/1/1",
          con2["site2_final"] == {"A": 2.0, "B": 1.0, "C": 1.0}, con2["site2_final"])

    f3 = figure3_structure()
    check("figure3 naive GD loses A->B edge",
          f3["naive_gd"]["removed_edges"] == [("B", "C")], f3["naive_gd"])
    check("figure3 corrected GD keeps both removed edges",
          f3["corrected_gd"]["removed_edges"] == [("A", "B"), ("B", "C")], f3["corrected_gd"])
    check("figure3 naive query says unreachable",
          f3["naive_reachable_A_to_C"] is False, f3["naive_reachable_A_to_C"])
    check("figure3 corrected query says reachable",
          f3["corrected_reachable_A_to_C"] is True, f3["corrected_reachable_A_to_C"])

    f3b = figure3_blender()
    check("figure3/blender no bindings left after O2..O4", f3b["edges_left"] == 0, f3b["edges_left"])
    check("figure3/blender values kept at 1.0 on both sites",
          f3b["values"] == {"A": 1.0, "B": 1.0, "C": 1.0}, f3b["values"])

    adapter = adapter_update_tag_probe()
    check("adapter: custom property write without update_tag stays stale",
          adapter["without_update_tag"] == {"A": 1.0, "B": 1.0, "C": 1.0},
          adapter["without_update_tag"])
    check("adapter: update_tag makes the driver chain refresh",
          adapter["with_update_tag"] == {"A": 2.0, "B": 2.0, "C": 2.0},
          adapter["with_update_tag"])

    elapsed = round(time.time() - started, 3)
    result = {
        "env": env,
        "figure2_prop": prop2,
        "figure2_constraint": con2,
        "figure3": f3,
        "figure3_blender": f3b,
        "adapter_probe": adapter,
        "notes": NOTES,
        "checks": CHECKS,
        "passed": sum(1 for c in CHECKS if c["ok"]),
        "failed": sum(1 for c in CHECKS if not c["ok"]),
        "elapsed_sec": elapsed,
    }
    name = "result-%s.json" % bpy.app.version_string.replace(" ", "_")
    path = os.path.join(RESULT_DIR, name)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, default=str)
    print("RESULT_WRITTEN " + path, flush=True)
    print("SUMMARY %d passed, %d failed, %.2fs" % (result["passed"], result["failed"], elapsed), flush=True)

    if result["failed"]:
        sys.exit(1)
    sys.exit(0)


main()
