"""Disposable GUI demo. Install the delivered ZIP and use real app timers."""
import json
from pathlib import Path
import sys
import time
import traceback

import bpy
from mathutils import Euler

folder = Path(sys.argv[sys.argv.index('--')+1])
root = Path(__file__).resolve().parents[2]
config = json.loads((folder/'config.json').read_text(encoding='utf8'))
bpy.ops.preferences.addon_install(filepath=str(root/'dist/CoDesign-0.1.0.zip'))
bpy.ops.preferences.addon_enable(module='co_design')
import co_design as addon

# Factory-startup demo only; never open an existing user project here.
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
settings = bpy.context.scene.codesign
settings.user, settings.port, settings.token = config['name'], config['port'], config['token']
if config['host']:
    assert bpy.ops.codesign.action(action='host') == {'FINISHED'}
settings.export_path = str(folder/'manual-export.json')
bpy.context.preferences.view.language = 'zh_HANS'
bpy.context.preferences.view.use_translate_interface = True
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.show_region_ui = True
            space.shading.color_type = 'OBJECT'
            space.region_3d.view_location = (0, 0, 0)
            space.region_3d.view_distance = 12
            space.region_3d.view_rotation = Euler((1.1, 0, 0.45)).to_quaternion()

started, stage, snapshot_at = time.monotonic(), 0, None


def demo():
    global stage, snapshot_at
    try:
        s = addon.runtime
        if not s:
            if time.monotonic()-started < 1:
                return 0.2
            result = bpy.ops.codesign.action(action='connect')
            if result != {'FINISHED'}:
                if time.monotonic()-started > 15:
                    raise RuntimeError('Demo could not connect')
                return 0.5
        elif s.cid:
            if config['host'] and stage == 0:
                selected = []
                for name, loc, color in [('Source', (-2, 0, 0), (0.08, 0.4, 0.85, 1)),
                                          ('Follower', (1, 2, 0), (1, 0.42, 0.09, 1)),
                                          ('FreeCube', (1, -2, 0), (0.1, 0.7, 0.4, 1))]:
                    bpy.ops.mesh.primitive_cube_add(size=1.4, location=loc)
                    obj = bpy.context.object
                    obj.name, obj.color = name, color
                    selected.append(obj)
                s.publish(selected)
                stage = 1
            elif config['host'] and stage == 1 and not s.pending and len(s.state) == 3:
                s.set_binding(bpy.data.objects['Follower'], bpy.data.objects['Source'], 1, 3)
                settings.source = bpy.data.objects['Source']
                stage = 2
            if s.revision >= 2 and len(s.users) == 2 and not s.pending:
                if snapshot_at is None:
                    snapshot_at = time.monotonic()+3
                if time.monotonic() >= snapshot_at:
                    bpy.ops.object.select_all(action='DESELECT')
                    obj = bpy.data.objects.get('Source')
                    if obj:
                        obj.select_set(True)
                        bpy.context.view_layer.objects.active = obj
                    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'CoDesign-demo.blend'))
                    s.export(folder/'ready-state.json')
                    (folder/'ready.json').write_text(json.dumps({'version': bpy.app.version_string,
                                                               'revision': s.revision, 'users': s.users}), encoding='utf8')
                    bpy.ops.screen.screenshot(filepath=str(folder/'screenshot.png'))
                    return None
        return 0.2
    except Exception:
        (folder/'failure.txt').write_text(traceback.format_exc(), encoding='utf8')
        return None


bpy.app.timers.register(demo, first_interval=0.5)
