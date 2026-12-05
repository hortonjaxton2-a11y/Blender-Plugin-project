"""Disposable GUI demo for CoDesign 0.2. Installs dist/CoDesign-0.2.0.zip in an isolated profile."""
import json
from pathlib import Path
import sys
import time
import traceback

import bpy
from mathutils import Euler

folder = Path(sys.argv[sys.argv.index('--') + 1])
root = Path(__file__).resolve().parents[2]
config = json.loads((folder / 'config.json').read_text(encoding='utf-8'))
bpy.ops.preferences.addon_install(filepath=str(root / 'dist/CoDesign-0.2.0.zip'))
bpy.ops.preferences.addon_enable(module='co_design_v2')
import co_design_v2 as addon

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

settings = bpy.context.scene.codesign_v2
settings.user = config['name']
settings.port = config['port']
settings.token = config['token']
settings.policy = config.get('policy', 'hc2_v02')
settings.z3_path = config.get('z3_path', '')
if config['host']:
    assert bpy.ops.codesign_v2.action(action='host') == {'FINISHED'}
settings.export_path = str(folder / 'manual-export-v2.json')
bpy.context.preferences.view.language = 'zh_HANS'
bpy.context.preferences.view.use_translate_interface = True
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.show_region_ui = True
            space.shading.color_type = 'OBJECT'
            space.region_3d.view_location = (0, 0, 0)
            space.region_3d.view_distance = 14
            space.region_3d.view_rotation = Euler((1.1, 0, 0.45)).to_quaternion()

started, stage, snapshot_at = time.monotonic(), 0, None


def demo():
    global stage, snapshot_at
    try:
        s = addon.runtime
        if not s:
            if time.monotonic() - started < 1.0:
                return 0.2
            result = bpy.ops.codesign_v2.action(action='connect')
            if result != {'FINISHED'}:
                if time.monotonic() - started > 15:
                    raise RuntimeError('CoDesign 0.2 demo could not connect')
                return 0.5
        elif s.cid:
            if config['host'] and stage == 0:
                selected = []
                specs = [
                    ('SourceA', (-3.0, 2.0, 0.0), (0.08, 0.42, 0.88, 1.0)),
                    ('SourceB', (-3.0, -2.0, 0.0), (0.18, 0.65, 0.92, 1.0)),
                    ('AffineMix', (0.5, 2.0, 0.0), (1.0, 0.45, 0.10, 1.0)),
                    ('SelectGate', (0.5, -2.0, 0.0), (0.78, 0.25, 0.85, 1.0)),
                    ('FreeCube', (3.2, 0.0, 0.0), (0.12, 0.72, 0.42, 1.0)),
                ]
                for name, loc, color in specs:
                    bpy.ops.mesh.primitive_cube_add(size=1.2, location=loc)
                    obj = bpy.context.object
                    obj.name, obj.color = name, color
                    selected.append(obj)
                s.publish(selected)
                stage = 1
            elif config['host'] and stage == 1 and not s.pending_chain and len(s.state) == 5:
                s.bind_affine(
                    bpy.data.objects['AffineMix'],
                    bpy.data.objects['SourceA'], '1/3', bias='1',
                    source2=bpy.data.objects['SourceB'], weight2='2/7',
                )
                stage = 2
            elif config['host'] and stage == 2 and not s.pending_chain and s.revision >= 2:
                s.bind_select(
                    bpy.data.objects['SelectGate'],
                    bpy.data.objects['SourceA'], '1/3',
                    bpy.data.objects['SourceB'], bpy.data.objects['AffineMix'],
                )
                settings.source1 = bpy.data.objects['SourceA']
                settings.source2 = bpy.data.objects['SourceB']
                stage = 3
            if s.revision >= 3 and len(s.users) >= 2 and not s.pending_chain:
                if snapshot_at is None:
                    snapshot_at = time.monotonic() + 2.5
                if time.monotonic() >= snapshot_at:
                    bpy.ops.object.select_all(action='DESELECT')
                    obj = bpy.data.objects.get('SourceA')
                    if obj:
                        obj.select_set(True)
                        bpy.context.view_layer.objects.active = obj
                    bpy.ops.wm.save_as_mainfile(filepath=str(folder / 'CoDesign-v0.2-demo.blend'))
                    s.export(folder / 'ready-state.json')
                    (folder / 'ready.json').write_text(
                        json.dumps({
                            'version': bpy.app.version_string,
                            'policy': s.policy,
                            'solver_backend': s.solver_backend,
                            'revision': s.revision,
                            'users': s.users,
                        }, ensure_ascii=False, indent=2),
                        encoding='utf-8',
                    )
                    return None
        return 0.2
    except Exception:
        (folder / 'failure.txt').write_text(traceback.format_exc(), encoding='utf-8')
        return None


bpy.app.timers.register(demo, first_interval=0.5)
