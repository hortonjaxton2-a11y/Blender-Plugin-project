"""Independent read-only .blend reopen verifier (runs in fresh Blender process WITHOUT co_design_v2 enabled)."""
from fractions import Fraction as F
import json
from pathlib import Path
import struct
import sys

import bpy

argv = sys.argv[sys.argv.index('--') + 1:]
blend_path = Path(argv[0])
expected_path = Path(argv[1])
out_path = Path(argv[2])

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'plugin-v0.2/co_design_v2'))
from codec import decode, encode
from guard import verify_host_x_values

# Open saved .blend in read-only factory mode (never save back!)
bpy.ops.wm.open_mainfile(filepath=str(blend_path), load_ui=False)
bpy.context.view_layer.update()
graph = bpy.context.evaluated_depsgraph_get()

expected = decode(expected_path.read_text(encoding='utf-8'))
expected_state = expected['accepted']

found = {}
driver_checks = {}
for obj in bpy.context.scene.objects:
    oid = obj.get('_codesign_v2_id')
    if oid:
        found[oid] = obj
        ad = obj.animation_data
        if ad and ad.drivers:
            fc = [f for f in ad.drivers if f.data_path == 'location' and f.array_index == 0][0]
            d = fc.driver
            driver_checks[obj.name] = {
                'has_driver': True,
                'is_valid': bool(d.is_valid),
                'is_simple_expression': bool(d.is_simple_expression),
                'keyframe_points': len(fc.keyframe_points),
                'modifiers': len(fc.modifiers),
                'expression': d.expression,
            }
        else:
            driver_checks[obj.name] = {'has_driver': False}

actual_x = {oid: float(obj.evaluated_get(graph).location.x) for oid, obj in found.items()}
obs = verify_host_x_values(actual_x, expected_state)

all_drivers_clean = True
for oid, data in expected_state.items():
    obj_name = found[oid].name
    dc = driver_checks[obj_name]
    if data['expr'] is None:
        if dc['has_driver']:
            all_drivers_clean = False
    else:
        if (not dc['has_driver'] or not dc['is_valid'] or not dc['is_simple_expression']
                or dc['keyframe_points'] != 0 or dc['modifiers'] != 0):
            all_drivers_clean = False

ok = (
    set(found.keys()) == set(expected_state.keys())
    and obs['f32_equal']
    and obs['bounds_cover']
    and obs['within_eps']
    and obs['branches_match']
    and all_drivers_clean
)

report = {
    'ok': ok,
    'reopened_with_blender': bpy.app.version_string,
    'blend_file': str(blend_path),
    'object_count': len(found),
    'f32_equal': obs['f32_equal'],
    'bounds_cover': obs['bounds_cover'],
    'within_eps': obs['within_eps'],
    'branches_match': obs['branches_match'],
    'all_drivers_clean': all_drivers_clean,
    'max_error': obs['max_error'],
    'drivers': driver_checks,
}
out_path.write_text(encode(report) + '\n', encoding='utf-8')
if not ok:
    raise SystemExit(1)
