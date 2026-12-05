"""Real Blender background host command harness for CoDesign 0.2 integration_v2.py."""
from fractions import Fraction as F
import json
import os
from pathlib import Path
import sys
import time
import traceback

import bpy

folder = Path(sys.argv[sys.argv.index('--') + 1])
root = Path(__file__).resolve().parents[2]
archive = root / 'dist/CoDesign-0.2.0.zip'
bpy.ops.preferences.addon_install(filepath=str(archive))
bpy.ops.preferences.addon_enable(module='co_design_v2')
import co_design_v2 as addon
from co_design_v2.codec import decode, encode, to_fraction
from co_design_v2.session import ID, SESSION, evaluated_x_floats, inspect_object_driver, managed_objects
from co_design_v2.guard import verify_host_x_values

settings = bpy.context.scene.codesign_v2
config = json.loads((folder / 'config.json').read_text(encoding='utf-8'))
settings.user = config['user']
settings.port = config['port']
settings.token = config['token']
settings.auto_sync = True
settings.batch_mode = False
assert bpy.ops.codesign_v2.action(action='connect') == {'FINISHED'}
(folder / 'ready.json').write_text(
    json.dumps({'user': config['user'], 'version': bpy.app.version_string, 'pid': os.getpid()}, indent=2),
    encoding='utf-8',
)

paused = False
seq = 0


def get_obj(name):
    for obj in bpy.context.scene.objects:
        if obj.get(ID) and obj.name == name:
            return obj
    raise ValueError('Missing shared object: ' + name)


def run(cmd):
    global paused
    s = addon.runtime
    action = cmd['action']
    if action == 'pause':
        paused = bool(cmd['value'])
    elif action == 'set_batch_mode':
        settings.batch_mode = bool(cmd['value'])
        if s:
            s.batch_mode = settings.batch_mode
    elif action == 'create':
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=cmd.get('location', (0.0, 0.0, 0.0)))
        obj = bpy.context.object
        obj.name = cmd['name']
        obj.color = cmd.get('color', (0.2, 0.6, 0.9, 1.0))
        s.publish([obj], hold_in_batch=cmd.get('hold_in_batch'))
    elif action == 'create_multi':
        objs = []
        for spec in cmd['objects']:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=spec.get('location', (0.0, 0.0, 0.0)))
            obj = bpy.context.object
            obj.name = spec['name']
            obj.color = spec.get('color', (0.2, 0.6, 0.9, 1.0))
            objs.append(obj)
        s.publish(objs, hold_in_batch=cmd.get('hold_in_batch'))
    elif action == 'set_axis':
        obj = get_obj(cmd['name'])
        getattr(obj, cmd.get('property', 'location'))[cmd['axis']] = float(cmd['value'])
        bpy.context.view_layer.update()
    elif action == 'set_exact_x':
        s.set_exact_x(get_obj(cmd['name']), to_fraction(cmd['value']), hold_in_batch=cmd.get('hold_in_batch'))
    elif action == 'send_changes_by_name':
        changes = {}
        for oname, patch in cmd['changes'].items():
            oid = get_obj(oname)[ID]
            changes[oid] = patch
        s.send_edit({'changes': changes}, sidecar=cmd.get('sidecar'),
                    hold_in_batch=cmd.get('hold_in_batch'),
                    mapping_mode=cmd.get('mapping_mode', 'identity'))
    elif action == 'mesh_bump':
        get_obj(cmd['name']).data.vertices[0].co.z += float(cmd.get('delta', 0.5))
    elif action == 'delete':
        bpy.data.objects.remove(get_obj(cmd['name']), do_unlink=True)
    elif action == 'flush_local':
        s.tick(auto=True, force=True)
    elif action == 'flush_batch':
        s.flush_batch()
    elif action == 'bind_affine':
        s.bind_affine(
            get_obj(cmd['target']),
            get_obj(cmd['source1']),
            cmd['weight1'],
            bias=cmd.get('bias', 0),
            source2=(get_obj(cmd['source2']) if cmd.get('source2') else None),
            weight2=cmd.get('weight2', 0),
            hold_in_batch=cmd.get('hold_in_batch'),
            mapping_mode=cmd.get('mapping_mode', 'identity'),
        )
    elif action == 'bind_select':
        s.bind_select(
            get_obj(cmd['target']),
            get_obj(cmd['control']),
            cmd['threshold'],
            get_obj(cmd['low']),
            get_obj(cmd['high']),
            hold_in_batch=cmd.get('hold_in_batch'),
            mapping_mode=cmd.get('mapping_mode', 'identity'),
        )
    elif action == 'unbind_freeze':
        s.unbind_freeze(get_obj(cmd['target']), hold_in_batch=cmd.get('hold_in_batch'))
    elif action == 'undo':
        s.request_undo(cmd.get('target_revision'))
    elif action == 'request_lineage':
        s.request_lineage()
    elif action == 'resolve':
        adj = None
        if cmd.get('adjusted_by_name'):
            adj = {get_obj(oname)[ID]: patch for oname, patch in cmd['adjusted_by_name'].items()}
        s.resolve(
            retry=bool(cmd.get('retry', False)),
            adjusted_changes=adj,
            remediation=cmd.get('remediation', 'retry_at_current_context'),
        )
    elif action == 'disconnect':
        bpy.ops.codesign_v2.action(action='disconnect')
    elif action == 'connect':
        assert bpy.ops.codesign_v2.action(action='connect') == {'FINISHED'}
    elif action == 'save':
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / 'result.blend'))
        s.export(folder / 'state.json')
    elif action == 'quit':
        return 'quit'
    elif action != 'get':
        raise ValueError(f'Unknown command action: {action}')

    s = addon.runtime
    host_eval = None
    driver_details = {}
    local_scan = {}
    if s and s.sid:
        managed = managed_objects(s.sid)
        for oid, obj in managed.items():
            driver_details[obj.name] = inspect_object_driver(obj)
        if not s.conflict and set(managed.keys()) == set(s.state.keys()):
            actual_x = evaluated_x_floats(managed)
            obs = verify_host_x_values(actual_x, s.state)
            host_eval = {
                'f32_equal': obs['f32_equal'],
                'bounds_cover': obs['bounds_cover'],
                'within_eps': obs['within_eps'],
                'branches_match': obs['branches_match'],
                'max_error': obs['max_error'],
                'actual_x': {managed[k].name: actual_x[k] for k in actual_x},
            }
        local_scan = s.scan()
    return {
        'revision': s.revision if s else -1,
        'policy': s.policy if s else None,
        'solver_backend': s.solver_backend if s else None,
        'state': s.state if s else {},
        'local': local_scan,
        'users': s.users if s else [],
        'my_commits': s.my_commits if s else [],
        'undone_revisions': s.undone_revisions if s else {},
        'pending_count': len(s.pending_chain) if s else 0,
        'staged_server_count': s.staged_server_count if s else 0,
        'conflict': s.conflict if s else None,
        'lineage': s.last_lineage if s else None,
        'host_eval': host_eval,
        'drivers': driver_details,
        'status': s.status if s else 'disconnected',
        'connected': bool(s and s.connected),
        'unshared_cube_exists': ('Cube' in bpy.data.objects and not bpy.data.objects['Cube'].get(SESSION)),
    }


try:
    while True:
        command = folder / f'command-{seq + 1}.json'
        if command.exists():
            seq += 1
            try:
                result = run(decode(command.read_text(encoding='utf-8')))
                response = {'ok': True, 'result': result}
            except Exception:
                response = {'ok': False, 'error': traceback.format_exc()}
                result = None
            target = folder / f'response-{seq}.json'
            temp = target.with_suffix('.tmp')
            temp.write_text(encode(response), encoding='utf-8')
            temp.replace(target)
            if result == 'quit':
                break
        if not paused:
            addon.timer()
        time.sleep(0.03)
finally:
    bpy.ops.preferences.addon_disable(module='co_design_v2')
