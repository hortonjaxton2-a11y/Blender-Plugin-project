"""Blender main-thread adapter for CoDesign 0.2: native affine/select drivers, identity FCurve guard, local parent chains, and undo."""
import copy
from fractions import Fraction as F
from pathlib import Path
import time
import uuid

import bpy

from .codec import canonical_f32, encode, f32, to_fraction
from .core import AXES_OTHER, apply_scene_op, validate_and_settle_scene
from .guard import verify_host_x_values
from .transport import Client

ID = '_codesign_v2_id'
SESSION = '_codesign_v2_session'


def log_directory():
    return Path(bpy.utils.user_resource('CONFIG', path='co_design_v2', create=True))


def rounded(values):
    return [canonical_f32(float(v)) for v in values]


def expected_driver_formula(expr):
    if expr['kind'] == 'affine':
        return repr(float(expr['bias'])) + ''.join(f'+({float(w)!r})*v{i}' for i, (_, w) in enumerate(expr['terms']))
    return f'v1 if v0 < {float(expr["threshold"])!r} else v2'


def set_native_x_driver(obj, expr, obj_map, mapping_mode='identity'):
    """Create or remove Blender location.x SCRIPTED driver; clear default GENERATOR/BEZIER when identity."""
    obj.driver_remove('location', 0)
    if expr is None:
        return
    fc = obj.driver_add('location', 0)
    d = fc.driver
    d.type = 'SCRIPTED'
    sources = [s for s, _ in expr['terms']] if expr['kind'] == 'affine' else [expr['control'], expr['low'], expr['high']]
    for idx, src_id in enumerate(sources):
        var = d.variables.new()
        var.name = f'v{idx}'
        var.type = 'SINGLE_PROP'
        var.targets[0].id = obj_map[src_id]
        var.targets[0].data_path = 'location.x'
    d.expression = expected_driver_formula(expr)
    if mapping_mode == 'identity':
        fc.keyframe_points.clear()
        for mod in list(fc.modifiers):
            fc.modifiers.remove(mod)


def inspect_object_driver(obj):
    """Inspect animation_data on obj: verify only location[0] driver exists and check identity FCurve precondition."""
    ad = obj.animation_data
    if ad is None:
        return dict(has_driver=False, mapping_supported=True, detail=None)
    if ad.action is not None or ad.nla_tracks:
        raise ValueError(f'{obj.name}: 暂不支持关键帧 Action 或 NLA 动画轨道')
    other_drivers = [f for f in ad.drivers if not (f.data_path == 'location' and f.array_index == 0)]
    if other_drivers:
        raise ValueError(f'{obj.name}: 仅支持 location.x 参数化驱动，检测到其他通道驱动')
    x_drivers = [f for f in ad.drivers if f.data_path == 'location' and f.array_index == 0]
    if not x_drivers:
        return dict(has_driver=False, mapping_supported=True, detail=None)
    fc = x_drivers[0]
    d = fc.driver
    pts = [dict(co=[float(p.co[0]), float(p.co[1])], interpolation=p.interpolation) for p in fc.keyframe_points]
    mods = [dict(type=m.type) for m in fc.modifiers]
    is_id = (len(pts) == 0 and len(mods) == 0)
    ok = bool(d.is_valid) and bool(d.is_simple_expression) and is_id
    return dict(
        has_driver=True,
        mapping_supported=ok,
        valid=bool(d.is_valid),
        simple=bool(d.is_simple_expression),
        expression=d.expression,
        sources=[v.targets[0].id.get(ID) if v.targets[0].id else None for v in d.variables],
        mapping_points=pts,
        modifiers=mods,
    )


def record_blender_object(obj, baseline_obj=None):
    if (obj.type != 'MESH' or obj.parent or obj.modifiers or obj.constraints
            or obj.data.shape_keys or obj.data.animation_data
            or obj.rotation_mode != 'XYZ' or obj.library or obj.data.library
            or obj.data.users != 1 or obj.parent_type != 'OBJECT'):
        raise ValueError(f'{obj.name}: 仅支持独立、无父级/修改器/约束/形态键的 XYZ 单用户网格')
    if (any(abs(v) > 1e-6 for v in obj.delta_location)
            or any(abs(v) > 1e-6 for v in obj.delta_rotation_euler)
            or any(abs(v - 1) > 1e-6 for v in obj.delta_scale)):
        raise ValueError(f'{obj.name}: 暂不支持增量变换')
    drv_info = inspect_object_driver(obj)

    expr = baseline_obj.get('expr') if baseline_obj else None
    raw_x = canonical_f32(float(obj.location.x))
    if expr is not None:
        # Bound x is evaluated by native driver; preserve exact model Fraction to prevent float32 echo loops
        loc_x = baseline_obj['location.x']
    elif baseline_obj is not None and f32(baseline_obj['location.x']) == f32(raw_x):
        loc_x = baseline_obj['location.x']
    else:
        loc_x = to_fraction(raw_x)

    data = {
        'name': obj.name,
        'color': rounded(obj.color),
        'expr': copy.deepcopy(expr),
        'location.x': loc_x,
        'location.y': canonical_f32(float(obj.location.y)),
        'location.z': canonical_f32(float(obj.location.z)),
        'mesh': {
            'vertices': [rounded(v.co) for v in obj.data.vertices],
            'edges': sorted(sorted(e.vertices) for e in obj.data.edges),
            'faces': [list(p.vertices) for p in obj.data.polygons],
        },
    }
    for prefix, values in [('rotation', obj.rotation_euler), ('scale', obj.scale)]:
        data.update({f'{prefix}.{a}': v for a, v in zip('xyz', rounded(values))})
    return data, drv_info


def managed_objects(session_id):
    found = {}
    for obj in bpy.context.scene.objects:
        if obj.get(SESSION) == session_id and obj.get(ID):
            if obj[ID] in found:
                raise ValueError('复制产生重复共享 ID；请选择副本后点击“发布所选”')
            found[obj[ID]] = obj
    return found


def evaluated_x_floats(obj_map):
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    return {oid: float(obj.evaluated_get(graph).location.x) for oid, obj in obj_map.items()}


def difference(before, after):
    return {
        'creates': {i: o for i, o in after.items() if i not in before},
        'changes': {
            i: {k: v for k, v in o.items() if v != before[i][k]}
            for i, o in after.items() if i in before and o != before[i]
        },
        'deletes': [i for i in before if i not in after],
    }


def nonempty(edit):
    return any(edit.get(k) for k in ('creates', 'changes', 'deletes'))


class Session:
    def __init__(self, host, port, token, name):
        self.client = Client(host, port, token, name)
        self.name = name
        self.cid = None
        self.sid = None
        self.policy = 'hc2_v02'
        self.solver_backend = 'poly_summary_stdlib'
        self.revision = 0
        self.state = {}
        self.display = {}
        self.undone_revisions = {}
        self.my_commits = []
        self.pending_chain = []
        self.staged_server_count = 0
        self.conflict = None
        self.last_lineage = None
        self.users = []
        self.inbox = []
        self.history = []
        self.status = '正在连接…'
        self.connected = True
        self.batch_mode = False
        self.last_candidate = None
        self.stable_since = 0
        self.logfile = log_directory() / f'client-{time.time_ns()}.jsonl'
        self.started = time.monotonic()

    def log(self, event):
        row = {'time': time.time(), **event}
        with self.logfile.open('a', encoding='utf-8') as f:
            f.write(encode(row) + '\n')
        self.history.append(row)
        self.history = self.history[-12:]

    def effective_state(self):
        """Committed state plus any locally queued parent-chain operations."""
        cur = copy.deepcopy(self.state)
        for item in self.pending_chain:
            cur = apply_scene_op(cur, item['op'])
        return cur

    def scan_with_inspections(self):
        eff = self.display if self.display else self.state
        out_state, inspections = {}, {}
        all_supported = True
        for oid, obj in managed_objects(self.sid).items():
            rec, drv = record_blender_object(obj, eff.get(oid))
            out_state[oid] = rec
            inspections[oid] = drv
            all_supported = all_supported and drv['mapping_supported']
        return out_state, dict(mapping_supported=all_supported, drivers=inspections)

    def scan(self):
        st, _ = self.scan_with_inspections()
        return st

    def apply(self, target_state=None):
        """Materialize target_state (default self.state) onto managed Blender objects with native identity drivers."""
        state_to_apply = self.state if target_state is None else target_state
        managed = managed_objects(self.sid)
        col_name = 'CoDesign2 ' + self.sid[:8]
        collection = bpy.data.collections.get(col_name)
        if collection is None:
            collection = bpy.data.collections.new(col_name)
            bpy.context.scene.collection.children.link(collection)

        for oid, obj in list(managed.items()):
            if oid not in state_to_apply:
                obj.driver_remove('location', 0)
                mesh = obj.data
                bpy.data.objects.remove(obj, do_unlink=True)
                if mesh.users == 0:
                    bpy.data.meshes.remove(mesh)

        managed = managed_objects(self.sid)
        for oid, data in state_to_apply.items():
            obj = managed.get(oid)
            old = self.display.get(oid)
            if obj is None:
                obj = bpy.data.objects.new(data['name'], bpy.data.meshes.new(data['name'] + ' Mesh'))
                collection.objects.link(obj)
                obj[ID], obj[SESSION] = oid, self.sid
                managed[oid] = obj
            if old is None or old['mesh'] != data['mesh']:
                prev_mesh = obj.data
                mesh = bpy.data.meshes.new(data['name'] + ' Mesh')
                mesh.from_pydata(data['mesh']['vertices'], data['mesh']['edges'], data['mesh']['faces'])
                mesh.update()
                obj.data = mesh
                if prev_mesh.users == 0:
                    bpy.data.meshes.remove(prev_mesh)
            obj.driver_remove('location', 0)
            obj.name = data['name']
            obj.rotation_mode = 'XYZ'
            obj.location = [float(data['location.x']), float(data['location.y']), float(data['location.z'])]
            obj.rotation_euler = [float(data['rotation.' + a]) for a in 'xyz']
            obj.scale = [float(data['scale.' + a]) for a in 'xyz']
            obj.color = [float(c) for c in data['color']]

        for oid, data in state_to_apply.items():
            set_native_x_driver(managed[oid], data['expr'], managed, mapping_mode='identity')

        actual_x = evaluated_x_floats(managed)
        obs = verify_host_x_values(actual_x, state_to_apply)
        self.display = {}
        for oid, obj in managed_objects(self.sid).items():
            rec, drv = record_blender_object(obj, state_to_apply[oid])
            assert drv['mapping_supported'], f'{obj.name}: 驱动未处于无映射 identity 状态'
            self.display[oid] = rec
        self.last_candidate = None
        return obs

    def send_edit(self, edit, sidecar=None, hold_in_batch=None, mapping_mode='identity'):
        if not self.cid or not self.connected:
            raise ValueError('尚未连接到服务')
        if self.conflict:
            raise ValueError('请先处置当前冲突或保护带拦截')
        use_batch = self.batch_mode if hold_in_batch is None else bool(hold_in_batch)
        if self.pending_chain and not use_batch:
            raise ValueError('存在在途待确认操作；如需连续本地编辑请开启“批次暂存模式”')

        parent_id = self.pending_chain[-1]['op']['id'] if (use_batch and self.pending_chain) else None
        base_rev = self.pending_chain[0]['op']['base'] if (use_batch and self.pending_chain) else self.revision
        op = {'id': uuid.uuid4().hex, 'base': base_rev, 'parent': parent_id, **copy.deepcopy(edit)}

        # Preview locally & inspect real Blender FCurves
        next_preview = apply_scene_op(self.effective_state(), op)
        if mapping_mode == 'identity':
            self.apply(next_preview)
            _, insp = self.scan_with_inspections()
        else:
            # Deliberate default-FCurve test path (preserves Blender 4.5.15 GENERATOR / 5.2.3 BEZIER for inspection!)
            managed = managed_objects(self.sid)
            for oid, patch in op.get('changes', {}).items():
                if 'expr' in patch:
                    set_native_x_driver(managed[oid], patch['expr'], managed, mapping_mode='default')
            bpy.context.view_layer.update()
            _, insp = self.scan_with_inspections()

        meta = dict(sidecar or {})
        meta.setdefault('driver_mapping', mapping_mode)
        self.pending_chain.append(dict(op=op, sidecar=meta, inspection=insp, staged=use_batch))
        self.client.send({
            'type': 'op',
            'op': op,
            'sidecar': meta,
            'inspection': insp,
            'hold_in_batch': use_batch,
        })
        self.log({'event': 'submit', 'hold_in_batch': use_batch, 'operation': op, 'sidecar': meta})
        self.status = '已暂存到服务端批次（可继续链式编辑）' if use_batch else '等待服务端确认…'
        return op

    def flush_batch(self):
        if not self.cid or not self.connected:
            raise ValueError('尚未连接')
        self.client.send({'type': 'flush_batch'})
        self.status = '正在请求服务端执行批次偏序协调…'

    def request_lineage(self):
        if not self.cid or not self.connected:
            raise ValueError('尚未连接')
        self.client.send({'type': 'get_lineage'})

    def publish(self, selection, hold_in_batch=None):
        if not self.sid or self.conflict:
            raise ValueError('请等待连接完成或先处理当前冲突')
        eff = self.effective_state()
        creates = {}
        current = {}
        for obj in sorted(bpy.context.scene.objects, key=lambda o: o in selection):
            if obj.get(SESSION) == self.sid and obj.get(ID):
                current.setdefault(obj[ID], obj)
        candidates = []
        for obj in selection:
            rec, _ = record_blender_object(obj)
            if current.get(obj.get(ID)) == obj:
                continue
            oid = uuid.uuid4().hex
            creates[oid] = rec
            candidates.append((obj, oid))
        if not creates:
            raise ValueError('请选择尚未共享的独立网格对象')
        validate_and_settle_scene({**eff, **creates})
        for obj, oid in candidates:
            obj[ID], obj[SESSION] = oid, self.sid
        return self.send_edit({'creates': creates}, hold_in_batch=hold_in_batch)

    def set_exact_x(self, target, value_q, hold_in_batch=None):
        if target.get(SESSION) != self.sid or target.get(ID) not in self.effective_state():
            raise ValueError('目标对象必须已共享')
        return self.send_edit({'changes': {target[ID]: {'location.x': to_fraction(value_q)}}}, hold_in_batch=hold_in_batch)

    def bind_affine(self, target, source1, weight1, bias=0, source2=None, weight2=0,
                    hold_in_batch=None, mapping_mode='identity'):
        eff = self.effective_state()
        if target.get(SESSION) != self.sid or target.get(ID) not in eff:
            raise ValueError('目标必须已经共享')
        if source1.get(SESSION) != self.sid or source1.get(ID) not in eff:
            raise ValueError('依赖源 1 必须已经共享')
        terms = [[source1[ID], to_fraction(weight1)]]
        if source2 is not None:
            if source2.get(SESSION) != self.sid or source2.get(ID) not in eff:
                raise ValueError('依赖源 2 必须已经共享')
            terms.append([source2[ID], to_fraction(weight2)])
        expr = dict(kind='affine', terms=terms, bias=to_fraction(bias))
        return self.send_edit(
            {'changes': {target[ID]: {'expr': expr}}},
            hold_in_batch=hold_in_batch,
            mapping_mode=mapping_mode,
        )

    def bind_select(self, target, control, threshold, low_obj, high_obj,
                    hold_in_batch=None, mapping_mode='identity'):
        eff = self.effective_state()
        for label, o in [('目标', target), ('控制源', control), ('低分支源', low_obj), ('高分支源', high_obj)]:
            if o is None or o.get(SESSION) != self.sid or o.get(ID) not in eff:
                raise ValueError(f'{label}对象必须已经共享')
        expr = dict(
            kind='select',
            control=control[ID],
            threshold=to_fraction(threshold),
            low=low_obj[ID],
            high=high_obj[ID],
        )
        return self.send_edit(
            {'changes': {target[ID]: {'expr': expr}}},
            hold_in_batch=hold_in_batch,
            mapping_mode=mapping_mode,
        )

    def unbind_freeze(self, target, hold_in_batch=None):
        eff = self.effective_state()
        if target.get(SESSION) != self.sid or target.get(ID) not in eff:
            raise ValueError('目标对象必须已共享')
        oid = target[ID]
        exact_val = eff[oid]['location.x']
        return self.send_edit(
            {'changes': {oid: {'expr': None, 'location.x': exact_val}}},
            sidecar={'capture_freeze_policy': 'rational_intent'},
            hold_in_batch=hold_in_batch,
        )

    def request_undo(self, target_revision=None):
        if not self.cid or not self.connected:
            raise ValueError('尚未连接')
        if self.pending_chain or self.conflict:
            raise ValueError('请先完成在途批次或处理当前冲突后再执行撤销')
        if target_revision is None or target_revision <= 0:
            avail = [r for r in self.my_commits if str(r) not in {str(k) for k in self.undone_revisions} and r not in self.undone_revisions]
            if not avail:
                raise ValueError('暂无本人可撤销的已提交版本')
            target_revision = avail[-1]
        op_id = f'undo-r{target_revision}-{uuid.uuid4().hex[:8]}'
        self.pending_chain.append(dict(op={'id': op_id, 'undo_target': target_revision}, sidecar={}, inspection={}, staged=False))
        self.client.send({'type': 'undo', 'target_revision': int(target_revision), 'op_id': op_id})
        self.log({'event': 'request_undo', 'target_revision': int(target_revision), 'op_id': op_id})
        self.status = f'正在验证版本 r{target_revision} 的反事实受限撤销…'
        return op_id

    def resolve(self, retry=False, adjusted_changes=None, remediation='retry_at_current_context'):
        if not self.conflict:
            return None
        self.export(self.logfile.with_name(f'before-resolution-{time.time_ns()}.json'))
        rejected_ops = self.conflict.get('rejected_ops') or ([self.conflict['operation']] if self.conflict.get('operation') else [])
        cat = self.conflict.get('category')
        self.log({'event': 'resolution', 'choice': ('retry-lineage' if retry else 'accept-remote'), 'conflict': self.conflict})
        self.conflict = None
        self.apply()
        if not retry:
            self.status = '已采用服务端权威状态'
            return None
        if cat == 'UNDO_CONFLICT' or not rejected_ops:
            raise ValueError('受限撤销被阻断后已恢复服务端权威状态，请审阅后重新编辑')
        orig_ids = [op['id'] for op in rejected_ops if 'id' in op]
        last_op = rejected_ops[-1]
        edit = {k: copy.deepcopy(last_op[k]) for k in ('creates', 'changes', 'deletes') if k in last_op}
        if adjusted_changes is not None:
            edit['changes'] = copy.deepcopy(adjusted_changes)
        sidecar = {
            'supersedes': orig_ids,
            'remediation': remediation,
            'driver_mapping': 'identity',
        }
        return self.send_edit(edit, sidecar=sidecar, hold_in_batch=False, mapping_mode='identity')

    def export(self, path):
        data = {
            'session': self.sid,
            'policy': self.policy,
            'solver_backend': self.solver_backend,
            'revision': self.revision,
            'accepted': self.state,
            'undone_revisions': self.undone_revisions,
            'pending_chain': self.pending_chain,
            'conflict': self.conflict,
            'lineage': self.last_lineage,
            'log': str(self.logfile),
        }
        try:
            data['local'] = self.scan() if self.sid else {}
        except ValueError as exc:
            data['local_scan_error'] = str(exc)
        Path(path).write_text(encode(data) + '\n', encoding='utf-8')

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
            raise OSError('消息积压过多，已停止连接并保留本地状态')
        if not self.cid and time.monotonic() - self.started > 10:
            raise OSError('连接握手超时')

        window = bpy.context.window
        modal = bool(window and getattr(window, 'modal_operators', ()))
        if bpy.context.mode != 'OBJECT' or modal:
            self.status = '本地编辑交互中；退出模态或编辑模式后同步'
            return

        if self.sid and not self.conflict:
            local, insp = self.scan_with_inspections()
            edit = difference(self.display, local)
            if nonempty(edit):
                if not auto and not force:
                    self.status = '检测到本地修改，点击“提交/暂存修改”'
                    return
                if edit != self.last_candidate:
                    self.last_candidate = edit
                    self.stable_since = time.monotonic()
                if not force and time.monotonic() - self.stable_since < 0.25:
                    return
                if self.pending_chain and not self.batch_mode:
                    self.conflict = {
                        'category': 'LOCAL_OVERLAP',
                        'reason': '等待单步确认期间产生新编辑；如需连续链式提交请开启批次暂存模式',
                        'operation': {'id': uuid.uuid4().hex, 'base': self.revision, **edit},
                    }
                    self.log({'event': 'local-overlap', **self.conflict})
                else:
                    self.send_edit(edit, mapping_mode=('identity' if insp['mapping_supported'] else 'default'))
                self.last_candidate = None

        dirty = False
        while self.inbox:
            message = self.inbox.pop(0)
            kind = message.get('type')
            if kind == 'error':
                raise OSError(message['reason'])
            if kind == 'presence':
                self.users = message['users']
                self.staged_server_count = message.get('staged_count', 0)
                continue
            if kind == 'staged':
                self.staged_server_count = message.get('staged_count', self.staged_server_count)
                continue
            if kind == 'lineage':
                self.last_lineage = message.get('disposition')
                continue
            if kind == 'welcome':
                self.cid = message['client']
                self.sid = message['session']
                self.policy = message.get('policy', 'hc2_v02')
                self.solver_backend = message.get('solver_backend', 'poly_summary_stdlib')
                self.staged_server_count = message.get('staged_count', 0)
                self.revision = message['revision']
                self.state = message['state']
                self.undone_revisions = {int(k): v for k, v in message.get('undone_revisions', {}).items()}
                dirty = True
                self.status = f'已连接 ({self.policy} / {self.solver_backend})'
            elif kind == 'commit':
                self.log({'event': 'commit', 'message': message})
                self.revision = message['revision']
                self.state = message['state']
                self.undone_revisions = {int(k): v for k, v in message.get('undone_revisions', {}).items()}
                if message.get('client') == self.cid and not message.get('undo_of_revision'):
                    self.my_commits.append(message['revision'])
                self.pending_chain = [p for p in self.pending_chain if p['op']['id'] != message.get('op_id')]
                dirty = True
                if not self.conflict:
                    if message.get('undo_of_revision'):
                        self.status = f"已安全撤销 r{message['undo_of_revision']} → 新版本 r{self.revision}"
                    else:
                        self.status = f'已同步 r{self.revision}' + ('（并发修改已无冲突合并）' if message.get('merged') else '')
            elif kind == 'commit_batch':
                self.log({'event': 'commit_batch', 'message': message})
                self.revision = message['revision']
                self.state = message['state']
                self.undone_revisions = {int(k): v for k, v in message.get('undone_revisions', {}).items()}
                committed_ids = {c['op']['id'] for c in message['commits']}
                for c in message['commits']:
                    if c['client'] == self.cid:
                        self.my_commits.append(c['revision'])
                self.pending_chain = [p for p in self.pending_chain if p['op']['id'] not in committed_ids]
                self.staged_server_count = 0
                dirty = True
                if not self.conflict:
                    edge_n = len(message.get('extra_edges', []))
                    self.status = f'批次协调提交至 r{self.revision}（新增协调边 {edge_n} 条）'
            elif kind == 'reject':
                self.log({'event': 'reject', 'message': message})
                if message.get('revision', -1) >= self.revision:
                    self.revision = message['revision']
                    self.state = message['state']
                    self.undone_revisions = {int(k): v for k, v in message.get('undone_revisions', {}).items()}
                rej_ops = message.get('rejected_ops')
                if not rej_ops:
                    matched = [p['op'] for p in self.pending_chain if p['op']['id'] == message.get('op_id')]
                    rej_ops = matched
                rej_ids = {o['id'] for o in rej_ops if 'id' in o}
                self.pending_chain = [p for p in self.pending_chain if p['op']['id'] not in rej_ids]
                self.conflict = {
                    'category': message.get('category', 'SEMANTIC_CONFLICT'),
                    'reason': message['reason'],
                    'certificate': message.get('certificate'),
                    'witnesses': message.get('witnesses', []),
                    'operation': (rej_ops[-1] if rej_ops and 'undo_target' not in rej_ops[-1] else None),
                    'rejected_ops': [o for o in rej_ops if 'undo_target' not in o],
                }
                self.status = f"[{self.conflict['category']}] 已拦截并保留提案"

        if dirty and not self.pending_chain and not self.conflict:
            self.apply()
