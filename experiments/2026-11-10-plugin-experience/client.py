"""Start one isolated Blender client; the actual add-ons handle all networking."""
from pathlib import Path
from datetime import datetime, timezone
import json
import sys
import traceback

import addon_utils
import bpy

ROOT = Path(__file__).resolve().parent
PLUGIN, USER = sys.argv[sys.argv.index('--') + 1:][:2]
CLIENT = f'{PLUGIN}-{USER}'
LOG = ROOT / 'logs' / f'{CLIENT}.jsonl'
sys.path.insert(0, str(ROOT / 'vendor'))
sys.path.insert(0, str(ROOT / 'scripts' / 'addons'))

def log(kind, **data):
    with LOG.open('a', encoding='utf-8') as f:
        f.write(json.dumps({'time': datetime.now(timezone.utc).isoformat(),
                            'event': kind, **data}, ensure_ascii=False) + '\n')

def view_context():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                region = next(r for r in area.regions if r.type == 'WINDOW')
                return window, area, region
    raise RuntimeError('No 3D view is available')

try:
    # Factory-startup is a separate process; never touch a pre-existing user scene.
    for obj in list(bpy.data.objects):
        if PLUGIN == 'meerkat' or obj.name != 'Cube':
            bpy.data.objects.remove(obj, do_unlink=True)
    if PLUGIN == 'multi_user':
        bpy.data.objects['Cube'].name = 'SharedCube'
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / 'clients' / f'{CLIENT}.blend'))
    module = addon_utils.enable(PLUGIN, default_set=True, persistent=False)
    if module is None:
        raise RuntimeError('Add-on failed to register')
    prefs = bpy.context.preferences.addons[PLUGIN].preferences
    window, area, region = view_context()
    area.spaces.active.show_region_ui = True
    area.spaces.active.region_3d.view_distance = 10

    if PLUGIN == 'multi_user':
        prefs.username = USER
        prefs.is_first_launch = False
        prefs.host_port = 15555
        prefs.host_use_server_password = True
        prefs.host_server_password = 'local-demo-only'
        prefs.host_use_admin_password = True
        prefs.host_admin_password = 'local-admin-demo'
        prefs.init_method = 'BLEND'
        prefs.cache_directory = str(ROOT / 'clients' / f'{CLIENT}-cache')
        prefs.server_preset.clear()
        preset = prefs.server_preset.add()
        preset.name = 'local-demo'
        preset.server_name = 'Local demo'
        preset.ip = '127.0.0.1'
        preset.port = 15555
        preset.use_server_password = True
        preset.server_password = 'local-demo-only'
    else:
        prefs.server_url = 'ws://127.0.0.1:18000/ws'
        bpy.context.scene.meerkat_room_name = 'local-demo-20261110'
        bpy.context.scene.meerkat_display_name = USER
        bpy.context.scene.meerkat_session_password = 'local-demo-only'
        bpy.context.scene.meerkat_panel_mode = 'CREATE' if USER == 'Alice' else 'JOIN'
    log('startup', blender=bpy.app.version_string, executable=sys.executable)
except Exception:
    log('startup_error', error=traceback.format_exc())
    raise

stage = 'start'
last = None
seen_actions = set()

def tick():
    global stage, last
    try:
        window, area, region = view_context()
        if PLUGIN == 'multi_user':
            from replication.interface import session
            state = session.state if session else 0
            users = sorted(session.online_users) if session and session.repository else []
            if stage == 'start' and (USER == 'Alice' or (ROOT / 'logs' / 'multi_user-host-ready').exists()):
                with bpy.context.temp_override(window=window, area=area, region=region):
                    result = bpy.ops.wm.session_host() if USER == 'Alice' else bpy.ops.wm.session_join()
                log('connect_operator', result=sorted(result))
                stage = 'connected_requested'
            elif USER == 'Alice' and stage == 'connected_requested' and state == 10:
                with bpy.context.temp_override(window=window, area=area, region=region):
                    result = bpy.ops.wm.session_init(init_method='BLEND')
                log('initialize_operator', result=sorted(result))
                stage = 'initialized'
            if USER == 'Alice' and state == 2:
                (ROOT / 'logs' / 'multi_user-host-ready').touch()
        else:
            from meerkat.state import PluginState
            session = PluginState()
            state = 'connected' if session.connected else ('connecting' if session.connecting else 'disconnected')
            users = sorted(info['display_name'] for info in session.users.values())
            if stage == 'start' and (USER == 'Alice' or (ROOT / 'logs' / 'meerkat-host-ready').exists()):
                with bpy.context.temp_override(window=window, area=area, region=region):
                    result = bpy.ops.meerkat.create_session() if USER == 'Alice' else bpy.ops.meerkat.connect()
                log('connect_operator', result=sorted(result))
                stage = 'connected_requested'
            if USER == 'Alice' and session.connected:
                (ROOT / 'logs' / 'meerkat-host-ready').touch()

        obj = bpy.data.objects.get('SharedCube')
        snapshot = {'state': state, 'users': users, 'cube': None if obj is None else {
            'location': [round(float(x), 3) for x in obj.location],
            'id': str(obj.get('meerkat_id', getattr(obj, 'uuid', '')))}}
        if snapshot != last:
            log('observation', **snapshot)
            last = snapshot

        # Commands trigger normal Blender operations; no data is injected into the peer.
        action_dir = ROOT / 'logs'
        if USER == 'Alice' and PLUGIN == 'meerkat' and (action_dir / 'meerkat-create').exists() and 'create' not in seen_actions:
            with bpy.context.temp_override(window=window, area=area, region=region):
                bpy.ops.mesh.primitive_cube_add()
            bpy.context.object.name = 'SharedCube'
            log('action', name='create_cube')
            seen_actions.add('create')
        if USER == 'Alice' and (action_dir / f'{PLUGIN}-move').exists() and 'move' not in seen_actions and obj:
            obj.location.x = 3.0
            obj.update_tag()
            bpy.context.view_layer.update()
            log('action', name='move_cube', x=3.0)
            seen_actions.add('move')
        area.tag_redraw()
    except Exception:
        log('timer_error', error=traceback.format_exc())
        return None
    return 0.5

bpy.app.timers.register(tick, first_interval=2.0)
