"""Real Blender process command harness; only used by integration.py."""
import json
import os
from pathlib import Path
import sys
import time
import traceback

import bpy

folder = Path(sys.argv[sys.argv.index('--') + 1])
archive = Path(__file__).resolve().parents[2]/'dist/CoDesign-0.1.0.zip'
bpy.ops.preferences.addon_install(filepath=str(archive))
bpy.ops.preferences.addon_enable(module='co_design')
import co_design as addon
from co_design.session import ID

settings = bpy.context.scene.codesign
config = json.loads((folder/'config.json').read_text())
settings.user = config['user']
settings.port = config['port']
settings.token = config['token']
settings.auto_sync = True
assert bpy.ops.codesign.action(action='connect') == {'FINISHED'}
(folder/'ready.json').write_text(json.dumps({'version': bpy.app.version_string, 'pid': os.getpid()}))
paused = False
seq = 0


def get_obj(name):
    for obj in bpy.context.scene.objects:
        if obj.get(ID) and obj.name == name:
            return obj
    raise ValueError('Missing shared object: '+name)


def run(cmd):
    global paused
    s = addon.runtime
    action = cmd['action']
    if action == 'pause':
        paused = cmd['value']
    elif action == 'create':
        bpy.ops.mesh.primitive_cube_add(size=1, location=cmd.get('location', (0, 0, 0)))
        obj = bpy.context.object
        obj.name = cmd['name']
        obj.color = cmd.get('color', (0.2, 0.6, 0.9, 1))
        s.publish([obj])
    elif action == 'set':
        obj = get_obj(cmd['name'])
        getattr(obj, cmd.get('property', 'location'))[cmd['axis']] = cmd['value']
        bpy.context.view_layer.update()
    elif action == 'mesh':
        get_obj(cmd['name']).data.vertices[0].co.z += 0.5
    elif action == 'delete':
        bpy.data.objects.remove(get_obj(cmd['name']), do_unlink=True)
    elif action == 'flush':
        s.tick(auto=True, force=True)
    elif action == 'bind':
        s.set_binding(get_obj(cmd['target']), get_obj(cmd['source']) if cmd.get('source') else None,
                      cmd.get('weight', 1), cmd.get('bias', 0))
    elif action == 'resolve':
        s.resolve(cmd.get('retry', False))
    elif action == 'disconnect':
        bpy.ops.codesign.action(action='disconnect')
    elif action == 'connect':
        assert bpy.ops.codesign.action(action='connect') == {'FINISHED'}
    elif action == 'save':
        bpy.ops.wm.save_as_mainfile(filepath=str(folder/'result.blend'))
        s.export(folder/'state.json')
    elif action == 'quit':
        return 'quit'
    elif action != 'get':
        raise ValueError(action)
    s = addon.runtime
    return {'revision': s.revision if s else -1, 'state': s.state if s else {},
            'local': s.scan() if s and s.sid else {}, 'users': s.users if s else [],
            'pending': s.pending if s else None, 'conflict': s.conflict if s else None,
            'status': s.status if s else 'disconnected', 'connected': bool(s and s.connected),
            'unshared_cube_exists': 'Cube' in bpy.data.objects}


try:
    while True:
        command = folder/f'command-{seq+1}.json'
        if command.exists():
            seq += 1
            try:
                result = run(json.loads(command.read_text(encoding='utf8')))
                response = {'ok': True, 'result': result}
            except Exception:
                response = {'ok': False, 'error': traceback.format_exc()}
                result = None
            target = folder/f'response-{seq}.json'
            temp = target.with_suffix('.tmp')
            temp.write_text(json.dumps(response, ensure_ascii=False), encoding='utf8')
            temp.replace(target)
            if result == 'quit':
                break
        if not paused:
            addon.timer()
        time.sleep(0.03)
finally:
    bpy.ops.preferences.addon_disable(module='co_design')
