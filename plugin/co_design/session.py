"""Blender adapter. All socket polling and bpy work run on the main thread."""
import copy
import json
from pathlib import Path
import time
import uuid

import bpy

from .core import AXES, validate
from .transport import Client

ID = '_codesign_id'
SESSION = '_codesign_session'


def log_directory():
    return Path(bpy.utils.user_resource('CONFIG', path='co_design', create=True))


def rounded(values):
    return [round(float(v), 6) for v in values]


def record(obj, binding=None):
    if (obj.type != 'MESH' or obj.parent or obj.modifiers or obj.constraints
            or obj.animation_data or obj.data.shape_keys or obj.data.animation_data
            or obj.rotation_mode != 'XYZ' or obj.library or obj.data.library
            or obj.data.users != 1 or obj.parent_type != 'OBJECT'):
        raise ValueError(f'{obj.name}: 仅支持独立、无父级/修改器/约束/动画的 XYZ 网格')
    if (any(abs(v) > 1e-6 for v in obj.delta_location)
            or any(abs(v) > 1e-6 for v in obj.delta_rotation_euler)
            or any(abs(v - 1) > 1e-6 for v in obj.delta_scale)):
        raise ValueError(f'{obj.name}: 暂不支持增量变换')
    data = {'name': obj.name, 'color': rounded(obj.color), 'binding': binding,
            'mesh': {'vertices': [rounded(v.co) for v in obj.data.vertices],
                     'edges': [list(e.vertices) for e in obj.data.edges],
                     'faces': [list(p.vertices) for p in obj.data.polygons]}}
    for name, values in [('location', obj.location), ('rotation', obj.rotation_euler), ('scale', obj.scale)]:
        data.update({f'{name}.{a}': v for a, v in zip('xyz', rounded(values))})
    return data


def objects(session):
    found = {}
    for obj in bpy.context.scene.objects:
        if obj.get(SESSION) == session and obj.get(ID):
            if obj[ID] in found:
                raise ValueError('复制产生重复共享 ID；选择副本后点击“发布所选”')
            found[obj[ID]] = obj
    return found


def difference(before, after):
    return {'creates': {i: o for i, o in after.items() if i not in before},
            'changes': {i: {k: v for k, v in o.items() if v != before[i][k]}
                        for i, o in after.items() if i in before and o != before[i]},
            'deletes': [i for i in before if i not in after]}


def nonempty(edit):
    return any(edit.get(k) for k in ('creates', 'changes', 'deletes'))


class Session:
    def __init__(self, host, port, token, name):
        self.client = Client(host, port, token, name)
        self.name = name
        self.cid = None
        self.sid = None
        self.revision = 0
        self.state = {}
        self.display = {}
        self.pending = None
        self.conflict = None
        self.users = []
        self.inbox = []
        self.history = []
        self.status = '正在连接…'
        self.connected = True
        self.last_candidate = None
        self.stable_since = 0
        self.logfile = log_directory() / f'client-{time.time_ns()}.jsonl'
        self.started = time.monotonic()

    def log(self, event):
        event = {'time': time.time(), **event}
        with self.logfile.open('a', encoding='utf8') as f:
            f.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + '\n')
        self.history.append(event)
        self.history = self.history[-8:]

    def scan(self):
        return {i: record(o, self.display.get(i, {}).get('binding')) for i, o in objects(self.sid).items()}

    def apply(self):
        """Apply accepted state only inside this session's collection/objects."""
        managed = objects(self.sid)
        collection_name = 'CoDesign ' + self.sid[:8]
        collection = bpy.data.collections.get(collection_name)
        if collection is None:
            collection = bpy.data.collections.new(collection_name)
            bpy.context.scene.collection.children.link(collection)
        for oid, obj in managed.items():
            if oid not in self.state:
                mesh = obj.data
                bpy.data.objects.remove(obj, do_unlink=True)
                if mesh.users == 0:
                    bpy.data.meshes.remove(mesh)
        for oid, data in self.state.items():
            obj = managed.get(oid)
            old = self.display.get(oid)
            if obj is None:
                obj = bpy.data.objects.new(data['name'], bpy.data.meshes.new(data['name'] + ' Mesh'))
                collection.objects.link(obj)
                obj[ID], obj[SESSION] = oid, self.sid
            if old is None or old['mesh'] != data['mesh']:
                previous = obj.data
                mesh = bpy.data.meshes.new(data['name'] + ' Mesh')
                mesh.from_pydata(data['mesh']['vertices'], data['mesh']['edges'], data['mesh']['faces'])
                mesh.update()
                obj.data = mesh
                if previous.users == 0:
                    bpy.data.meshes.remove(previous)
            obj.name = data['name']
            obj.rotation_mode = 'XYZ'
            obj.location = [data['location.'+a] for a in 'xyz']
            obj.rotation_euler = [data['rotation.'+a] for a in 'xyz']
            obj.scale = [data['scale.'+a] for a in 'xyz']
            obj.color = data['color']
        bpy.context.view_layer.update()
        # Real Blender names may be suffixed by unrelated local objects. Keep the
        # normalized observed baseline to avoid emitting unsolicited renames.
        self.display = {i: record(o, self.state[i]['binding']) for i, o in objects(self.sid).items()}
        self.last_candidate = None

    def send_edit(self, edit):
        if not self.cid or not self.connected:
            raise ValueError('尚未连接')
        if self.pending or self.conflict:
            raise ValueError('请先处理待确认操作或冲突')
        op = {'id': uuid.uuid4().hex, 'base': self.revision, **copy.deepcopy(edit)}
        self.client.send({'type': 'op', 'op': op})
        self.pending = op
        self.log({'event': 'submit', 'operation': op})
        self.status = '等待服务端确认'
        return op

    def publish(self, selection):
        if not self.sid or self.pending or self.conflict:
            raise ValueError('等待连接完成，或先处理待确认操作')
        creates = {}
        current = {}
        # Keep a non-selected original when publishing a Shift-D duplicate.
        for obj in sorted(bpy.context.scene.objects, key=lambda o: o in selection):
            if obj.get(SESSION) == self.sid and obj.get(ID):
                current.setdefault(obj[ID], obj)
        candidates = []
        for obj in selection:
            data = record(obj)
            if current.get(obj.get(ID)) == obj:
                continue
            oid = uuid.uuid4().hex
            creates[oid] = data
            candidates.append((obj, oid))
        if not creates:
            raise ValueError('请选择尚未共享的独立网格')
        validate({**self.state, **creates})
        for obj, oid in candidates:
            obj[ID], obj[SESSION] = oid, self.sid
        self.send_edit({'creates': creates})
        self.display.update(creates)

    def set_binding(self, target, source=None, weight=1.0, bias=0.0):
        if target.get(SESSION) != self.sid or target.get(ID) not in self.state:
            raise ValueError('目标必须已经共享')
        if source and (source.get(SESSION) != self.sid or source.get(ID) not in self.state):
            raise ValueError('源必须已经共享')
        b = {'source': source[ID], 'weight': float(weight), 'bias': float(bias)} if source else None
        self.send_edit({'changes': {target[ID]: {'binding': b}}})

    def resolve(self, retry=False):
        if not self.conflict:
            return
        self.export(self.logfile.with_name(f'before-resolution-{time.time_ns()}.json'))
        if retry and self.conflict.get('extra_local'):
            raise ValueError('存在多层未确认编辑，已导出恢复记录；采用服务端后手动恢复')
        op = self.conflict.get('operation')
        if retry and not op:
            raise ValueError('该记录需先导出，再手动恢复修改')
        self.log({'event': 'resolution', 'choice': 'retry-current' if retry else 'accept-remote',
                  'conflict': self.conflict})
        self.conflict = None
        self.apply()
        if retry:
            self.send_edit({k: op[k] for k in ('creates', 'changes', 'deletes') if k in op})
        else:
            self.status = '已采用服务端状态'

    def export(self, path):
        data = {'session': self.sid, 'revision': self.revision, 'accepted': self.state,
                'pending': self.pending, 'conflict': self.conflict, 'log': str(self.logfile)}
        try:
            data['local'] = self.scan() if self.sid else {}
        except ValueError as exc:
            data['local_scan_error'] = str(exc)
        Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')

    def close(self):
        if self.connected:
            try:
                self.export(self.logfile.with_suffix('.recovery.json'))
            finally:
                self.client.close()
                self.connected = False

    def tick(self, auto=True, force=False):
        if not self.connected:
            return
        self.inbox.extend(self.client.poll())
        if len(self.inbox) > 256:
            raise OSError('积压过多，停止连接并保留本地状态')
        if not self.cid and time.monotonic() - self.started > 10:
            raise OSError('连接握手超时')
        # Do not replace a mesh while Edit mode or a transform modal is active.
        window = bpy.context.window
        modal = bool(window and getattr(window, 'modal_operators', ()))
        if bpy.context.mode != 'OBJECT' or modal:
            self.status = '本地编辑中；完成操作后同步'
            return
        if self.sid and not self.conflict:
            local = self.scan()
            edit = difference(self.display, local)
            if nonempty(edit):
                if not auto and not force:
                    self.status = '有本地修改，点击“提交修改”'
                    return  # preserve generating revision while the user edits
                if edit != self.last_candidate:
                    self.last_candidate = edit
                    self.stable_since = time.monotonic()
                if not force and time.monotonic() - self.stable_since < 0.25:
                    return
                if self.pending:
                    # Never silently drop edits authored on an unacknowledged view.
                    self.conflict = {'reason': '等待确认时又产生修改，请审阅后重新提交',
                                     'operation': {'base': self.revision, **edit}, 'local': local}
                    self.log({'event': 'local-overlap', **self.conflict})
                else:
                    self.send_edit(edit)
                self.display = local
                self.last_candidate = None
        dirty = False
        for message in self.inbox:
            kind = message.get('type')
            if kind == 'error':
                raise OSError(message['reason'])
            if kind == 'presence':
                self.users = message['users']
                continue
            if kind == 'welcome':
                self.cid, self.sid = message['client'], message['session']
            if kind in ('welcome', 'commit', 'reject'):
                self.log({'event': kind, 'message': message})
                if message['revision'] >= self.revision:
                    self.revision, self.state = message['revision'], message['state']
                    dirty = True
                own = self.pending and message.get('op_id') == self.pending['id']
                if own:
                    if kind == 'reject':
                        self.conflict = {'reason': message['reason'], 'operation': self.pending,
                                         'witnesses': message.get('witnesses', []),
                                         'extra_local': self.conflict}
                        self.status = '冲突已保留，等待选择'
                    self.pending = None
                if kind in ('welcome', 'commit') and not self.conflict:
                    self.status = '已同步' + ('（独立修改已合并）' if message.get('merged') else '')
        self.inbox.clear()
        if dirty and not self.pending and not self.conflict:
            self.apply()
