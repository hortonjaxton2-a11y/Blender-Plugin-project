"""Host-independent, bounded historical read/write conflict detector.

Original research prototype; NOT a COT implementation or a novelty claim.
Snapshots share immutable geometry. No caller may mutate Room.states directly.
"""
import copy
import json
import math
import struct
import uuid

AXES = tuple(f'{p}.{a}' for p in ('location', 'rotation', 'scale') for a in 'xyz')
FIELDS = set(AXES) | {'name', 'mesh', 'color', 'binding'}
MAX_VERTICES = 5000
MAX_OBJECTS = 64
HISTORY = 128


def number(x):
    return type(x) in (int, float) and math.isfinite(x) and abs(x) <= 1e6


def canonical(x):
    """Blender transform/mesh storage is float32; stabilize wire round trips."""
    return round(struct.unpack('<f', struct.pack('<f', x))[0], 6)


def validate(state):
    if len(state) > MAX_OBJECTS:
        raise ValueError('最多共享 64 个对象')
    vertices = 0
    for oid, obj in state.items():
        if not isinstance(oid, str) or not 1 <= len(oid) <= 80:
            raise ValueError('对象 ID 无效')
        if not isinstance(obj, dict) or set(obj) != FIELDS:
            raise ValueError('对象字段不完整或超出支持范围')
        if not isinstance(obj['name'], str) or not 1 <= len(obj['name']) <= 120:
            raise ValueError('对象名称无效')
        if not all(number(obj[k]) for k in AXES):
            raise ValueError('变换必须为有限数值')
        if any(abs(obj['scale.'+a]) < 1e-6 for a in 'xyz'):
            raise ValueError('暂不支持零缩放')
        c = obj['color']
        if not isinstance(c, list) or len(c) != 4 or not all(number(v) and 0 <= v <= 1 for v in c):
            raise ValueError('颜色无效')
        mesh = obj['mesh']
        if not isinstance(mesh, dict) or set(mesh) != {'vertices', 'edges', 'faces'}:
            raise ValueError('网格格式无效')
        vs, es, fs = mesh['vertices'], mesh['edges'], mesh['faces']
        if not all(isinstance(x, list) for x in (vs, es, fs)):
            raise ValueError('网格数组无效')
        vertices += len(vs)
        if vertices > MAX_VERTICES or len(es) > 15000 or len(fs) > 10000:
            raise ValueError('第一版会话总顶点上限为 5000')
        if any(not isinstance(v, list) or len(v) != 3 or not all(number(x) for x in v) for v in vs):
            raise ValueError('顶点坐标无效')
        for items, minimum, maximum in ((es, 2, 2), (fs, 3, 256)):
            for face in items:
                if (not isinstance(face, list) or not minimum <= len(face) <= maximum
                        or any(type(i) is not int or not 0 <= i < len(vs) for i in face)
                        or len(set(face)) != len(face)):
                    raise ValueError('网格索引无效')
        b = obj['binding']
        if b is not None:
            if (not isinstance(b, dict) or set(b) != {'source', 'weight', 'bias'}
                    or b['source'] not in state or b['source'] == oid
                    or not number(b['weight']) or not number(b['bias'])):
                raise ValueError('X 依赖的源、权重或偏移无效')
    # Structural cycles are forbidden even at weight zero.
    for oid in state:
        seen, cur = set(), oid
        while cur is not None:
            if cur in seen:
                raise ValueError('依赖形成环，操作未提交')
            seen.add(cur)
            b = state[cur]['binding']
            cur = b['source'] if b else None
    if len(json.dumps(state, ensure_ascii=False).encode('utf8')) > 512 * 1024:
        raise ValueError('第一版共享场景序列化上限为 512 KiB，请减少几何数据')


def evaluate(state):
    done = set()
    def visit(oid):
        if oid in done:
            return
        b = state[oid]['binding']
        if b:
            visit(b['source'])
            x = b['weight'] * state[b['source']]['location.x'] + b['bias']
            if not number(x):
                raise ValueError('依赖求值超出数值范围')
            state[oid]['location.x'] = canonical(x)
        done.add(oid)
    for oid in state:
        visit(oid)


def apply_edit(state, op):
    creates, changes, deletes = (op.get(k, default) for k, default in
                                  (('creates', {}), ('changes', {}), ('deletes', [])))
    if not isinstance(creates, dict) or not isinstance(changes, dict) or not isinstance(deletes, list):
        raise ValueError('操作格式无效')
    if any(not isinstance(i, str) for i in deletes):
        raise ValueError('删除目标无效')
    groups = [set(creates), set(changes), set(deletes)]
    if not any(groups) or any(groups[i] & groups[j] for i in range(3) for j in range(i)):
        raise ValueError('空操作或重复目标')
    if set(creates) & set(state) or (set(changes) | set(deletes)) - set(state):
        raise ValueError('对象已存在或已被删除')
    result = {i: dict(o) for i, o in state.items()}
    for i in deletes:
        del result[i]
    for i, obj in creates.items():
        result[i] = copy.deepcopy(obj)
    for i, patch in changes.items():
        if not isinstance(patch, dict) or not patch or set(patch) - FIELDS:
            raise ValueError('修改字段无效')
        if 'location.x' in patch and state[i]['binding'] and patch.get('binding', True) is not None:
            raise ValueError('绑定中的 X 由依赖求值；先解除绑定再编辑')
        result[i].update(copy.deepcopy(patch))
    validate(result)
    for oid in set(creates) | set(changes):
        fields = set(creates.get(oid, changes.get(oid, {})))
        for key in fields & set(AXES):
            result[oid][key] = canonical(result[oid][key])
        if 'color' in fields:
            result[oid]['color'] = [canonical(v) for v in result[oid]['color']]
        if 'mesh' in fields:
            result[oid]['mesh']['vertices'] = [[canonical(v) for v in p] for p in result[oid]['mesh']['vertices']]
    evaluate(result)
    return result


def footprint(state, op):
    """Semantic writes include nonzero affine descendants, reads include guards.

    Binding replacement reads its old and new source chains. Zero weight cuts
    value dependencies, but the binding/control field remains in the read set.
    """
    reads, writes = set(), set()
    def source_reads(oid, binding=None):
        b = state[oid]['binding'] if binding is None else binding
        reads.add((oid, 'binding.weight'))
        if b and b['weight'] != 0:
            reads.add((oid, 'binding.source'))
            src = b['source']
            reads.update(((src, '$exists'), (src, 'location.x')))
            if src in state:
                source_reads(src)
    for oid, obj in op.get('creates', {}).items():
        writes.update((oid, f) for f in FIELDS | {'$exists', 'binding.source', 'binding.weight', 'binding.bias'})
        if obj.get('binding'):
            source_reads(oid, obj['binding'])
    for oid, patch in op.get('changes', {}).items():
        reads.add((oid, '$exists'))
        writes.update((oid, k) for k in patch if k != 'binding')
        if 'location.x' in patch:
            reads.update((oid, 'binding.'+k) for k in ('source', 'weight', 'bias'))
        if 'binding' in patch:
            old, new = state[oid]['binding'], patch['binding']
            for key in ('source', 'weight', 'bias'):
                if (old or {}).get(key) != (new or {}).get(key):
                    writes.add((oid, 'binding.'+key))
            source_reads(oid)
            b = patch['binding']
            if b:
                source_reads(oid, b)
                reads.add((b['source'], '$exists'))
            writes.add((oid, 'location.x'))
    for oid in op.get('deletes', []):
        writes.update((oid, f) for f in FIELDS | {'$exists', 'binding.source', 'binding.weight', 'binding.bias'})
    # ponytail: O(V^2) closure on <=64 objects; index adjacency if scale increases.
    changed = True
    while changed:
        changed = False
        for oid, obj in state.items():
            b = obj['binding']
            if b and (b['source'], 'location.x') in writes:
                reads.add((oid, 'binding.weight'))
                if b['weight'] != 0 and (oid, 'location.x') not in writes:
                    reads.add((oid, 'binding.source'))
                    writes.add((oid, 'location.x'))
                    changed = True
    return reads, writes


class Room:
    def __init__(self):
        self.session = uuid.uuid4().hex
        self.revision = 0
        self.states = {0: {}}
        self.events = []
        self.receipts = {}

    @property
    def state(self):
        return self.states[self.revision]

    def snapshot(self):
        return {'session': self.session, 'revision': self.revision, 'state': self.state}

    def submit(self, op, client):
        if not isinstance(op, dict):
            return {'type': 'reject', 'reason': '操作必须是对象', **self.snapshot()}
        op_id, base = op.get('id'), op.get('base')
        if not isinstance(op_id, str) or not 1 <= len(op_id) <= 80:
            return {'type': 'reject', 'reason': '操作 ID 无效', **self.snapshot()}
        key = (client, op_id)
        if key in self.receipts:
            return self.receipts[key]
        response = {'type': 'reject', 'op_id': op_id, 'client': client}
        try:
            if set(op) - {'id', 'base', 'creates', 'changes', 'deletes'}:
                raise ValueError('未知操作字段')
            if type(base) is not int or base not in self.states:
                raise ValueError('上下文已过期或无效，请重新连接并审阅后提交')
            past = self.states[base]
            # Check validity in the generating context, including proposed cycles.
            apply_edit(past, op)
            r, w = footprint(past, op)
            witnesses = []
            for event in self.events:
                if event['revision'] <= base:
                    continue
                ww = w & event['writes']
                rw = (r & event['writes']) | (w & event['reads'])
                if ww or rw:
                    witnesses.append({'revision': event['revision'], 'client': event['client'],
                                      'kind': 'write/write' if ww else 'dependency',
                                      'fields': [list(v) for v in sorted(ww | rw)]})
            if witnesses:
                response.update(reason='检测到并发写入或依赖上下文冲突', witnesses=witnesses)
            else:
                current = self.state
                result = apply_edit(current, op)
                cr, cw = footprint(current, op)
                self.revision += 1
                self.states[self.revision] = result
                self.events.append({'revision': self.revision, 'client': client,
                                    'reads': r | cr, 'writes': w | cw})
                response.update(type='commit', reason='accepted', base=base,
                                merged=base < self.revision - 1, operation=op)
                cutoff = max(0, self.revision - HISTORY)
                self.states = {v: s for v, s in self.states.items() if v >= cutoff}
                self.events = [e for e in self.events if e['revision'] > cutoff]
        except (ValueError, TypeError, KeyError, RecursionError) as exc:
            response['reason'] = str(exc)
        response.update(self.snapshot())
        self.receipts[key] = response
        # Bounded retry window; client never automatically resends after reconnect.
        if len(self.receipts) > 256:
            del self.receipts[next(iter(self.receipts))]
        return response
