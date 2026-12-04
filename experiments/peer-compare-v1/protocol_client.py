"""Headless protocol driver for the unmodified archived C1 LocalReplica.

The file mailbox belongs to this experiment; it does not replace C1 TCP traffic.
No GUI operator capture or mouse events are tested here.
"""
from pathlib import Path
import json
import socket
import sys
import time
import traceback

import bmesh
import bpy

folder = Path(sys.argv[sys.argv.index('--') + 1])
cfg = json.loads((folder / 'config.json').read_text())
sys.dont_write_bytecode = True
sys.path.insert(0, cfg['package'])
import c1_capture as CAP
import c1_net as N
import c1_replica as RP

S = CAP.S
sock = None
rep = None
version = -1
reader = None
seq = 0
messages = []


def send(value):
    sock.sendall(N.encode(value))


def connect():
    global sock, reader, rep, version
    if sock is not None:
        sock.close()
    if rep is not None:
        rep.bm.free()
    rep, version = None, -1
    sock = socket.create_connection(('127.0.0.1', cfg['port']), timeout=5)
    sock.settimeout(.01)
    reader = N.LineReader()
    send({'t': 'hello', 'name': cfg['name']})


def pump():
    global rep, version
    try:
        data = sock.recv(1 << 20)
    except socket.timeout:
        return
    if not data:
        raise ConnectionError('server closed')
    for msg, _ in reader.feed(data):
        messages.append(msg)
        if msg['t'] == 'welcome':
            bm = bmesh.new()
            bm.verts.layers.int.new(S.VL)
            bm.faces.layers.int.new(S.FL)
            rep = RP.LocalReplica(bm, N.SeededRegistry((msg['client'] + 1) * N.RANGE), msg['name'])
            rep.welcome(msg['mesh'])
            version = msg['version']
        elif msg['t'] == 'round':
            rep.install(msg)
            version = msg['version']


def ready():
    end = time.monotonic() + 10
    while rep is None and time.monotonic() < end:
        pump()
    assert rep is not None


def snapshot():
    L, F = S.layers(rep.bm)
    return {'vertices': {str(v[L]): list(v.co) for v in rep.bm.verts},
            'faces': {str(f[F]): list(S._cycle([v[L] for v in f.verts])) for f in rep.bm.faces},
            'edges': sorted([sorted([e.verts[0][L], e.verts[1][L]]) for e in rep.bm.edges])}


def status():
    return {'name': rep.name, 'version': version, 'pending': len(rep.pending),
            'state': snapshot(), 'messages': messages, 'stats': rep.stats,
            'blender': bpy.app.version_string}


def uid():
    global seq
    seq += 1
    return f'{rep.name}:{seq}'


connect()
ready()
(folder / 'ready.json').write_text(json.dumps(status()), encoding='utf-8')
deadline = time.monotonic() + 150
command_id = 1
running = True
while running and time.monotonic() < deadline:
    pump()
    path = folder / f'command-{command_id}.json'
    if not path.exists():
        continue
    command = json.loads(path.read_text(encoding='utf-8'))
    try:
        action = command['action']
        detail = {}
        if action == 'edit':
            op = {'uid': uid(), 'type': command['type'], 'sel': command['sel'], 'p': command['p']}
            rep.apply_local(op)
            detail['op'] = op
        elif action == 'submit':
            send({'t': 'batch', 'base': version, 'ops': rep.pending})
        elif action == 'undo':
            detail['undo_status'] = rep.undo(uid())[0]
        elif action == 'redo':
            detail['redo_status'] = rep.redo(uid())[0]
        elif action == 'reconnect':
            connect()
            ready()
        elif action == 'save':
            mesh = bpy.data.meshes.new('PCOMP_mesh')
            rep.bm.to_mesh(mesh)
            obj = bpy.data.objects.new('PCOMP_shared', mesh)
            bpy.context.scene.collection.objects.link(obj)
            bpy.ops.wm.save_as_mainfile(filepath=str(folder / 'final.blend'))
        elif action == 'quit':
            running = False
        elif action != 'status':
            raise ValueError(action)
        reply = {'ok': True, 'result': {**status(), **detail}}
    except Exception:
        reply = {'ok': False, 'error': traceback.format_exc()}
    response = folder / f'response-{command_id}.json'
    tmp = response.with_suffix('.tmp')
    tmp.write_text(json.dumps(reply), encoding='utf-8')
    tmp.replace(response)
    command_id += 1

(folder / 'final.json').write_text(json.dumps(status(), indent=2), encoding='utf-8')
sock.close()
rep.bm.free()
print('PCOMP_CLIENT_DONE', cfg['name'], flush=True)
