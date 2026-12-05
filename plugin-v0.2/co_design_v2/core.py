"""CoDesign 0.2 Room core: HC2-M1-FP2 engine, 3-policy switch, batch coordination, and counterfactual restricted undo."""
import copy
from fractions import Fraction as F
import uuid

try:
    from .codec import canonical_f32, finite_number, to_fraction
    from .guard import evaluate_step_sequence_guard, evaluate_x_guard, extract_x_substate
    from .hc2_engine import (
        cegar_plan_guarded, choose_canonical_order, expr_deps, fixed_past_edges,
        get_optional_z3, norm_expr, settle_x, step_x, _check_effect_step, prepare_effects,
    )
    from .lineage import DispositionLog
except ImportError:
    from codec import canonical_f32, finite_number, to_fraction
    from guard import evaluate_step_sequence_guard, evaluate_x_guard, extract_x_substate
    from hc2_engine import (
        cegar_plan_guarded, choose_canonical_order, expr_deps, fixed_past_edges,
        get_optional_z3, norm_expr, settle_x, step_x, _check_effect_step, prepare_effects,
    )
    from lineage import DispositionLog

AXES_OTHER = ('location.y', 'location.z', 'rotation.x', 'rotation.y', 'rotation.z', 'scale.x', 'scale.y', 'scale.z')
AXES = ('location.x',) + AXES_OTHER
FIELDS = set(AXES) | {'name', 'mesh', 'color', 'expr'}
POLICIES = ('hc2_v02', 'rw_v01', 'object_lock')
MAX_VERTICES = 5000
MAX_OBJECTS = 64
HISTORY = 128


def normalize_object(obj, valid_keys=None):
    if not isinstance(obj, dict):
        raise ValueError('对象记录必须是字典')
    raw = dict(obj)
    # Support legacy v0.1 single-input binding key cleanly if passed
    if 'binding' in raw and 'expr' not in raw:
        b = raw.pop('binding')
        if b is None:
            raw['expr'] = None
        else:
            raw['expr'] = dict(kind='affine', terms=[[b['source'], to_fraction(b['weight'])]], bias=to_fraction(b['bias']))
    elif 'binding' in raw:
        raw.pop('binding')
    if set(raw) != FIELDS:
        raise ValueError(f'对象字段不完整或超出支持范围: {sorted(set(raw) ^ FIELDS)}')
    if not isinstance(raw['name'], str) or not (1 <= len(raw['name']) <= 120):
        raise ValueError('对象名称无效')
    for ax in AXES_OTHER:
        if not finite_number(raw[ax]):
            raise ValueError(f'{ax} 必须为有限数值')
        raw[ax] = canonical_f32(float(raw[ax]))
    for a in 'xyz':
        if abs(raw['scale.' + a]) < 1e-6:
            raise ValueError('暂不支持零缩放')
    raw['location.x'] = to_fraction(raw['location.x'])
    if not finite_number(raw['location.x']):
        raise ValueError('location.x 超出数值范围')
    c = raw['color']
    if not isinstance(c, list) or len(c) != 4 or not all(finite_number(v, 1.0) and 0 <= float(v) <= 1 for v in c):
        raise ValueError('颜色无效')
    raw['color'] = [canonical_f32(float(v)) for v in c]
    mesh = raw['mesh']
    if not isinstance(mesh, dict) or set(mesh) != {'vertices', 'edges', 'faces'}:
        raise ValueError('网格格式无效')
    vs, es, fs = mesh['vertices'], mesh['edges'], mesh['faces']
    if not all(isinstance(x, list) for x in (vs, es, fs)):
        raise ValueError('网格数组无效')
    if any(not isinstance(v, list) or len(v) != 3 or not all(finite_number(x) for x in v) for v in vs):
        raise ValueError('顶点坐标无效')
    for items, lo_n, hi_n in ((es, 2, 2), (fs, 3, 256)):
        for face in items:
            if (not isinstance(face, list) or not (lo_n <= len(face) <= hi_n)
                    or any(type(i) is not int or not (0 <= i < len(vs)) for i in face)
                    or len(set(face)) != len(face)):
                raise ValueError('网格索引无效')
    raw['mesh'] = dict(
        vertices=[[canonical_f32(float(x)) for x in p] for p in vs],
        edges=sorted(sorted(e) for e in es),
        faces=[list(f) for f in fs],
    )
    raw['expr'] = norm_expr(raw['expr'], valid_keys)
    return raw


def validate_and_settle_scene(state):
    if len(state) > MAX_OBJECTS:
        raise ValueError('最多共享 64 个对象')
    keys = set(state.keys())
    out = {}
    total_v = 0
    for oid, obj in state.items():
        if not isinstance(oid, str) or not (1 <= len(oid) <= 80):
            raise ValueError('对象 ID 无效')
        norm = normalize_object(obj, keys)
        total_v += len(norm['mesh']['vertices'])
        if total_v > MAX_VERTICES:
            raise ValueError('会话总顶点上限为 5000')
        out[oid] = norm
    settled_x = settle_x({oid: dict(x=o['location.x'], expr=o['expr']) for oid, o in out.items()})
    for oid, x_row in settled_x.items():
        if not finite_number(x_row['x']):
            raise ValueError('依赖求值超出数值范围')
        out[oid]['location.x'] = x_row['x']
        out[oid]['expr'] = x_row['expr']
    return out


def apply_scene_op(state, op):
    creates = op.get('creates', {})
    changes = op.get('changes', {})
    deletes = op.get('deletes', [])
    if not isinstance(creates, dict) or not isinstance(changes, dict) or not isinstance(deletes, list):
        raise ValueError('操作格式无效')
    groups = [set(creates), set(changes), set(deletes)]
    if not any(groups) or any(groups[i] & groups[j] for i in range(3) for j in range(i)):
        raise ValueError('空操作或重复目标')
    if set(creates) & set(state) or (set(changes) | set(deletes)) - set(state):
        raise ValueError('对象已存在或已被删除')
    nxt = {oid: copy.deepcopy(o) for oid, o in state.items()}
    for oid in deletes:
        del nxt[oid]
    valid_keys = set(nxt) | set(creates)
    for oid, obj in creates.items():
        nxt[oid] = normalize_object(obj, valid_keys)
    for oid, patch in changes.items():
        if not isinstance(patch, dict) or not patch:
            raise ValueError('空修改字段')
        p = dict(patch)
        if 'binding' in p and 'expr' not in p:
            b = p.pop('binding')
            p['expr'] = None if b is None else dict(kind='affine', terms=[[b['source'], to_fraction(b['weight'])]], bias=to_fraction(b['bias']))
        if set(p) - FIELDS:
            raise ValueError(f'未知修改字段: {sorted(set(p) - FIELDS)}')
        cur_expr = nxt[oid]['expr']
        if 'location.x' in p and p.get('expr', cur_expr) is not None:
            raise ValueError('绑定中的 X 由驱动求值；先显式解除绑定再编辑')
        if p.get('expr', False) is None and cur_expr is not None and 'location.x' not in p:
            raise ValueError('解除绑定必须同时携带显式冻结的 location.x 数值')
        if 'location.x' in p:
            p['location.x'] = to_fraction(p['location.x'])
        if 'expr' in p:
            p['expr'] = norm_expr(p['expr'], valid_keys)
        nxt[oid].update(copy.deepcopy(p))
    return validate_and_settle_scene(nxt)


def footprint_rw_v01(state, op):
    """Generalized CoDesign 0.1 historical R/W footprint (for fair A/B baseline comparison)."""
    reads, writes = set(), set()

    def source_reads(oid, expr_override=False, expr_val=None):
        e = expr_val if expr_override else state[oid]['expr']
        reads.add((oid, 'expr.control'))
        if e is None:
            return
        if e['kind'] == 'affine':
            for src, w in e['terms']:
                if w != 0:
                    reads.add((oid, f'expr.src.{src}'))
                    reads.update(((src, '$exists'), (src, 'location.x')))
                    if src in state:
                        source_reads(src)
        else:
            for src in (e['control'], e['low'], e['high']):
                reads.add((oid, f'expr.src.{src}'))
                reads.update(((src, '$exists'), (src, 'location.x')))
                if src in state:
                    source_reads(src)

    for oid, obj in op.get('creates', {}).items():
        writes.update((oid, f) for f in FIELDS | {'$exists', 'expr.control'})
        e = obj.get('expr')
        if e:
            source_reads(oid, True, norm_expr(e, set(state) | set(op.get('creates', {}))))
    for oid, patch in op.get('changes', {}).items():
        reads.add((oid, '$exists'))
        p = dict(patch)
        if 'binding' in p and 'expr' not in p:
            b = p.pop('binding')
            p['expr'] = None if b is None else dict(kind='affine', terms=[[b['source'], to_fraction(b['weight'])]], bias=to_fraction(b['bias']))
        writes.update((oid, k) for k in p if k != 'expr')
        if 'location.x' in p:
            reads.add((oid, 'expr.control'))
        if 'expr' in p:
            new_e = norm_expr(p['expr'], set(state))
            if state[oid]['expr'] != new_e:
                writes.add((oid, 'expr.control'))
            source_reads(oid)
            if new_e is not None:
                source_reads(oid, True, new_e)
                for s in expr_deps(new_e):
                    reads.add((s, '$exists'))
            writes.add((oid, 'location.x'))
    for oid in op.get('deletes', []):
        writes.update((oid, f) for f in FIELDS | {'$exists', 'expr.control'})

    changed = True
    while changed:
        changed = False
        for oid, obj in state.items():
            e = obj['expr']
            if e is None:
                continue
            active_deps = [s for s, w in e['terms'] if w != 0] if e['kind'] == 'affine' else [e['control'], e['low'], e['high']]
            if any((s, 'location.x') in writes for s in active_deps):
                reads.add((oid, 'expr.control'))
                if (oid, 'location.x') not in writes:
                    writes.add((oid, 'location.x'))
                    changed = True
    return reads, writes


def component_lock_set(state, op):
    """Coarse object + dependency-component lock set (Multi-user style object/dependency lock baseline)."""
    adj = {k: set() for k in state}
    for k, obj in state.items():
        for s in expr_deps(obj['expr']):
            if s in adj:
                adj[k].add(s)
                adj[s].add(k)
    touched = set(op.get('creates', {})) | set(op.get('changes', {})) | set(op.get('deletes', []))
    for oid, patch in op.get('changes', {}).items():
        if 'expr' in patch and patch['expr'] is not None:
            for s in expr_deps(norm_expr(patch['expr'], set(state))):
                touched.add(s)
    visited = set()
    stack = [k for k in touched if k in adj]
    while stack:
        cur = stack.pop()
        if cur in visited:
            continue
        visited.add(cur)
        stack.extend(adj[cur] - visited)
    return visited | touched


def _normalize_op_envelope(raw_op):
    if not isinstance(raw_op, dict):
        raise ValueError('操作必须是字典对象')
    allowed = {'id', 'base', 'parent', 'creates', 'changes', 'deletes'}
    if set(raw_op) - allowed:
        raise ValueError(f'未知操作字段: {sorted(set(raw_op) - allowed)}')
    op_id = raw_op.get('id')
    base = raw_op.get('base')
    parent = raw_op.get('parent', None)
    if not isinstance(op_id, str) or not (1 <= len(op_id) <= 80):
        raise ValueError('操作 ID 无效')
    if type(base) is not int or base < 0:
        raise ValueError('base 版本无效')
    if parent is not None and not isinstance(parent, str):
        raise ValueError('parent 字段无效')
    op = dict(id=op_id, base=base, parent=parent)
    if 'creates' in raw_op and raw_op['creates']:
        op['creates'] = copy.deepcopy(raw_op['creates'])
    if 'changes' in raw_op and raw_op['changes']:
        norm_ch = {}
        for oid, patch in raw_op['changes'].items():
            p = copy.deepcopy(patch)
            if 'binding' in p and 'expr' not in p:
                b = p.pop('binding')
                p['expr'] = None if b is None else dict(kind='affine', terms=[[b['source'], to_fraction(b['weight'])]], bias=to_fraction(b['bias']))
            if 'location.x' in p:
                p['location.x'] = to_fraction(p['location.x'])
            if 'expr' in p and p['expr'] is not None:
                p['expr'] = norm_expr(p['expr'])
            norm_ch[oid] = p
        op['changes'] = norm_ch
    if 'deletes' in raw_op and raw_op['deletes']:
        op['deletes'] = list(raw_op['deletes'])
    if not any(k in op for k in ('creates', 'changes', 'deletes')):
        raise ValueError('空操作')
    return op


def _project_to_x_envelope(op, client):
    writes = {}
    for oid, patch in op.get('changes', {}).items():
        w = {}
        if 'location.x' in patch:
            w['x'] = to_fraction(patch['location.x'])
        if 'expr' in patch:
            w['expr'] = copy.deepcopy(patch['expr'])
        if w:
            writes[oid] = w
    return dict(id=op['id'], client=client, base=op['base'], parent=op.get('parent'), writes=writes)


class Room:
    """CoDesign 0.2 collaborative room supporting single/batch coordination, 3 policies, lineage, and restricted undo."""
    def __init__(self, policy='hc2_v02', allow_smt=None):
        assert policy in POLICIES, policy
        self.session = uuid.uuid4().hex
        self.policy = policy
        self.allow_smt = (get_optional_z3() is not None) if allow_smt is None else bool(allow_smt)
        self.revision = 0
        self.states = {0: {}}
        self.x_checkpoints = {0: {}}
        self.events = []
        self.undone_revisions = {}
        self.receipts = {}
        self.disposition = DispositionLog()
        self._batch_seq = 0

    @property
    def state(self):
        return self.states[self.revision]

    def snapshot(self):
        return dict(
            session=self.session,
            policy=self.policy,
            solver_backend=('exact_summary_z3' if (self.allow_smt and get_optional_z3() is not None) else 'poly_summary_stdlib'),
            revision=self.revision,
            state=copy.deepcopy(self.state),
            undone_revisions=copy.deepcopy(self.undone_revisions),
        )

    def submit(self, raw_op, client, sidecar=None, inspection=None, is_carried=False):
        res = self.submit_batch([dict(op=raw_op, client=client, sidecar=sidecar, inspection=inspection, is_carried=is_carried)])
        if res['type'] == 'commit_batch':
            first = res['commits'][0]
            return dict(
                type='commit',
                category='ACCEPTED',
                op_id=first['op']['id'],
                client=client,
                base=first['op']['base'],
                merged=first['merged'],
                operation=first['op'],
                extra_edges=res['extra_edges'],
                detector_calls=res['detector_calls'],
                **self.snapshot(),
            )
        return dict(
            type='reject',
            category=res['category'],
            reason=res['reason'],
            certificate=res['certificate'],
            op_id=(raw_op.get('id') if isinstance(raw_op, dict) else None),
            client=client,
            witnesses=res.get('witnesses', []),
            **self.snapshot(),
        )

    def submit_batch(self, items):
        """Jointly validate & coordinate 1 or more proposals (`[{op, client, sidecar, inspection, is_carried}, ...]`)."""
        self._batch_seq += 1
        batch_id = f'batch-{self._batch_seq}'
        if not items:
            return dict(type='reject', category='SEMANTIC_CONFLICT', reason='空批次', certificate=dict(kind='empty_batch'), **self.snapshot())

        # Single-item idempotent receipt replay
        if len(items) == 1 and isinstance(items[0].get('op'), dict):
            key = (items[0]['client'], items[0]['op'].get('id'))
            if key in self.receipts and not items[0].get('is_carried'):
                return copy.deepcopy(self.receipts[key])

        normalized = []
        op_ids = []
        try:
            for item in items:
                op = _normalize_op_envelope(item['op'])
                client = item['client']
                meta = item.get('sidecar') or {}
                insp = item.get('inspection')
                reg = self.disposition.register(batch_id, op, client, meta, bool(item.get('is_carried', False)))
                if not reg['ok']:
                    raise ValueError(reg['reason'])
                normalized.append(dict(op=op, client=client, sidecar=meta, inspection=insp))
                op_ids.append(op['id'])
        except ValueError as exc:
            cert = dict(kind='invalid_envelope', detail=str(exc))
            self.disposition.record_decision(batch_id, op_ids, 'REJECTED', 'SEMANTIC_CONFLICT', cert)
            return dict(type='reject', category='SEMANTIC_CONFLICT', reason=str(exc), certificate=cert, **self.snapshot())

        # 1. Check mapping precondition (Checkpoint 1: FCurve identity)
        bad_fcurve = []
        for row in normalized:
            map_mode = row['sidecar'].get('driver_mapping', 'identity')
            insp_ok = True if row['inspection'] is None else bool(row['inspection'].get('mapping_supported', True))
            if map_mode != 'identity' or not insp_ok:
                bad_fcurve.append(row['op']['id'])
        if bad_fcurve:
            cert = dict(kind='unsupported_fcurve_mapping', offending_ids=bad_fcurve)
            self.disposition.record_decision(batch_id, op_ids, 'REJECTED', 'UNSUPPORTED_FCURVE', cert)
            resp = dict(type='reject', category='UNSUPPORTED_FCURVE', reason='检测到不支持的默认 FCurve 关键帧点或修改器，请使用无映射驱动模式重提',
                        certificate=cert, **self.snapshot())
            if len(normalized) == 1:
                self.receipts[(normalized[0]['client'], normalized[0]['op']['id'])] = copy.deepcopy(resp)
            return resp

        # 2. Check base revisions (closed downward over concurrent history slice) are within retained history window
        if any(r['op']['base'] > self.revision for r in normalized):
            cert = dict(kind='expired_or_future_base', min_base=max(r['op']['base'] for r in normalized), head=self.revision)
            self.disposition.record_decision(batch_id, op_ids, 'REJECTED', 'SEMANTIC_CONFLICT', cert)
            return dict(type='reject', category='SEMANTIC_CONFLICT', reason='上下文版本已过期或超出当前服务端版本',
                        certificate=cert, **self.snapshot())
        min_base = min(r['op']['base'] for r in normalized)
        while True:
            older = [e['op']['base'] for e in self.events if e['revision'] > min_base and e['op']['base'] < min_base]
            if not older:
                break
            min_base = min(older)
        if min_base not in self.states:
            cert = dict(kind='expired_or_future_base', min_base=min_base, head=self.revision)
            self.disposition.record_decision(batch_id, op_ids, 'REJECTED', 'SEMANTIC_CONFLICT', cert)
            return dict(type='reject', category='SEMANTIC_CONFLICT', reason='上下文版本已过期或超出当前服务端版本',
                        certificate=cert, **self.snapshot())

        # Validate each proposal in its generating context (base + local parent chain inside batch)
        by_id_batch = {r['op']['id']: r for r in normalized}
        for row in normalized:
            op = row['op']
            gen_state = copy.deepcopy(self.states[op['base']])
            p_chain = []
            cur_p = op['parent']
            seen_p = {op['id']}
            try:
                while cur_p is not None:
                    if cur_p in seen_p:
                        raise ValueError('本地 parent 链存在环')
                    seen_p.add(cur_p)
                    if cur_p in by_id_batch:
                        prow = by_id_batch[cur_p]
                        if prow['client'] != row['client'] or prow['op']['base'] > op['base']:
                            raise ValueError('本地 parent 客户端或基线版本不匹配')
                        p_chain.insert(0, prow['op'])
                        cur_p = prow['op']['parent']
                    else:
                        hist_match = [e for e in self.events if e['op']['id'] == cur_p]
                        if not hist_match or hist_match[0]['client'] != row['client']:
                            raise ValueError(f'找不到本地前驱操作: {cur_p}')
                        if hist_match[0]['revision'] > op['base']:
                            p_chain.insert(0, hist_match[0]['op'])
                        break
                for pop in p_chain:
                    gen_state = apply_scene_op(gen_state, pop)
                apply_scene_op(gen_state, op)
            except ValueError as exc:
                cert = dict(kind='invalid_in_generating_context', op_id=op['id'], detail=str(exc))
                self.disposition.record_decision(batch_id, op_ids, 'REJECTED', 'SEMANTIC_CONFLICT', cert)
                return dict(type='reject', category='SEMANTIC_CONFLICT', reason=str(exc), certificate=cert, **self.snapshot())

        # 3. Policy dispatch: object_lock / rw_v01 / hc2_v02
        hist_slice = [e for e in self.events if e['revision'] > min_base]

        if self.policy == 'object_lock':
            return self._run_object_lock_policy(batch_id, normalized, op_ids, min_base, hist_slice)
        if self.policy == 'rw_v01':
            return self._run_rw_v01_policy(batch_id, normalized, op_ids, min_base, hist_slice)
        return self._run_hc2_v02_policy(batch_id, normalized, op_ids, min_base, hist_slice)

    def _run_object_lock_policy(self, batch_id, normalized, op_ids, min_base, hist_slice):
        witnesses = []
        locked_by_prop = []
        for row in normalized:
            op = row['op']
            base_st = self.states[op['base']]
            my_lock = component_lock_set(base_st, op)
            for ev in hist_slice:
                if ev['revision'] <= op['base']:
                    continue
                ev_lock = component_lock_set(self.states[ev['revision'] - 1], ev['op'])
                overlap = sorted(my_lock & ev_lock)
                if overlap:
                    witnesses.append(dict(revision=ev['revision'], client=ev['client'], kind='object_lock', objects=overlap))
            for prev_id, prev_client, prev_lock in locked_by_prop:
                if prev_client != row['client']:
                    overlap = sorted(my_lock & prev_lock)
                    if overlap:
                        witnesses.append(dict(op_id=prev_id, client=prev_client, kind='object_lock', objects=overlap))
            locked_by_prop.append((op['id'], row['client'], my_lock))
        if witnesses:
            cert = dict(kind='object_component_lock_conflict', witnesses=witnesses)
            self.disposition.record_decision(batch_id, op_ids, 'REJECTED', 'SEMANTIC_CONFLICT', cert)
            return dict(type='reject', category='SEMANTIC_CONFLICT', reason='对象/依赖分量锁冲突',
                        certificate=cert, witnesses=witnesses, **self.snapshot())
        order = [r['op']['id'] for r in normalized]
        return self._finalize_commits(batch_id, normalized, order, extra_edges=[], detector_calls=1, check_fp2_guard=True)

    def _run_rw_v01_policy(self, batch_id, normalized, op_ids, min_base, hist_slice):
        witnesses = []
        prop_rw = []
        for row in normalized:
            op = row['op']
            past = self.states[op['base']]
            r, w = footprint_rw_v01(past, op)
            for ev in hist_slice:
                if ev['revision'] <= op['base']:
                    continue
                ww = w & ev['rw_writes']
                rw = (r & ev['rw_writes']) | (w & ev['rw_reads'])
                if ww or rw:
                    witnesses.append(dict(
                        revision=ev['revision'], client=ev['client'],
                        kind=('write/write' if ww else 'dependency'),
                        fields=[list(v) for v in sorted(ww | rw)],
                    ))
            for pid, pclient, pr, pw in prop_rw:
                if pclient != row['client']:
                    ww = w & pw
                    rw = (r & pw) | (w & pr)
                    if ww or rw:
                        witnesses.append(dict(
                            op_id=pid, client=pclient,
                            kind=('write/write' if ww else 'dependency'),
                            fields=[list(v) for v in sorted(ww | rw)],
                        ))
            prop_rw.append((op['id'], row['client'], r, w))
        if witnesses:
            cert = dict(kind='rw_v01_footprint_conflict', witnesses=witnesses)
            self.disposition.record_decision(batch_id, op_ids, 'REJECTED', 'SEMANTIC_CONFLICT', cert)
            resp = dict(type='reject', category='SEMANTIC_CONFLICT', reason='检测到并发写入或依赖读写集冲突（v0.1基线）',
                        certificate=cert, witnesses=witnesses, **self.snapshot())
            if len(normalized) == 1:
                self.receipts[(normalized[0]['client'], normalized[0]['op']['id'])] = copy.deepcopy(resp)
            return resp
        order = [r['op']['id'] for r in normalized]
        return self._finalize_commits(batch_id, normalized, order, extra_edges=[], detector_calls=1, check_fp2_guard=False)

    def _check_non_x_orthogonality(self, normalized, hist_slice):
        """Check non-x fields (`location.y/z`, `rotation`, `scale`, `color`, `name`, `mesh`, `creates`, `deletes`)."""
        all_items = [
            dict(id=e['op']['id'], client=e['client'], base=e['op']['base'], parent=e['op'].get('parent'),
                 op=e['op'], committed_rev=e['revision'])
            for e in hist_slice
        ] + [
            dict(id=r['op']['id'], client=r['client'], base=r['op']['base'], parent=r['op'].get('parent'),
                 op=r['op'], committed_rev=None)
            for r in normalized
        ]
        by_id = {x['id']: i for i, x in enumerate(all_items)}
        obs = [set() for _ in all_items]
        for i, item in enumerate(all_items):
            for j, earlier in enumerate(all_items):
                if earlier['committed_rev'] is not None and earlier['committed_rev'] <= item['base']:
                    obs[i].add(j)
            cur_p = item['parent']
            while cur_p is not None and cur_p in by_id:
                pj = by_id[cur_p]
                obs[i].add(pj)
                obs[i].update(obs[pj])
                cur_p = all_items[pj]['parent']

        for i in range(len(all_items)):
            for j in range(i + 1, len(all_items)):
                if i in obs[j] or j in obs[i]:
                    continue
                op_i, op_j = all_items[i]['op'], all_items[j]['op']
                del_i, del_j = set(op_i.get('deletes', [])), set(op_j.get('deletes', []))
                touch_i = set(op_i.get('creates', {})) | set(op_i.get('changes', {})) | del_i
                touch_j = set(op_j.get('creates', {})) | set(op_j.get('changes', {})) | del_j
                refs_i, refs_j = set(), set()
                for c_obj in op_i.get('creates', {}).values():
                    refs_i |= expr_deps(c_obj.get('expr'))
                for c_patch in op_i.get('changes', {}).values():
                    if 'expr' in c_patch and c_patch['expr'] is not None:
                        refs_i |= expr_deps(c_patch['expr'])
                for c_obj in op_j.get('creates', {}).values():
                    refs_j |= expr_deps(c_obj.get('expr'))
                for c_patch in op_j.get('changes', {}).values():
                    if 'expr' in c_patch and c_patch['expr'] is not None:
                        refs_j |= expr_deps(c_patch['expr'])
                # Delete vs concurrent touch or driver reference
                if (del_i & (touch_j | refs_j)) or (del_j & (touch_i | refs_i)):
                    if del_i != del_j or (del_i & refs_j) or (del_j & refs_i):
                        return dict(kind='concurrent_delete_touch_conflict', ops=[op_i['id'], op_j['id']])
                for oid in set(op_i.get('changes', {})) & set(op_j.get('changes', {})):
                    pi, pj = op_i['changes'][oid], op_j['changes'][oid]
                    for f in (set(pi) & set(pj)) - {'location.x', 'expr'}:
                        if pi[f] != pj[f]:
                            return dict(kind='non_x_field_conflict', object=oid, field=f, ops=[op_i['id'], op_j['id']])
        return None

    def _run_hc2_v02_policy(self, batch_id, normalized, op_ids, min_base, hist_slice):
        non_x_issue = self._check_non_x_orthogonality(normalized, hist_slice)
        if non_x_issue is not None:
            self.disposition.record_decision(batch_id, op_ids, 'REJECTED', 'SEMANTIC_CONFLICT', non_x_issue)
            resp = dict(type='reject', category='SEMANTIC_CONFLICT', reason='并发非驱动字段或删除冲突',
                        certificate=non_x_issue, witnesses=[non_x_issue], **self.snapshot())
            if len(normalized) == 1:
                self.receipts[(normalized[0]['client'], normalized[0]['op']['id'])] = copy.deepcopy(resp)
            return resp

        # Check if all objects in base + creates exist for HC2 projection
        base_scene = copy.deepcopy(self.states[min_base])
        for e in hist_slice:
            for oid, obj in e['op'].get('creates', {}).items():
                if oid not in base_scene:
                    base_scene[oid] = normalize_object(dict(obj, expr=None), set(base_scene) | {oid})
        for r in normalized:
            for oid, obj in r['op'].get('creates', {}).items():
                if oid not in base_scene:
                    base_scene[oid] = normalize_object(dict(obj, expr=None), set(base_scene) | {oid})

        initial_x = extract_x_substate(base_scene)
        slice_ids = {e['op']['id'] for e in hist_slice} | {r['op']['id'] for r in normalized}
        history_x = []
        local_ckpts = {0: copy.deepcopy(initial_x)}
        cur_x = copy.deepcopy(initial_x)
        for idx, e in enumerate(hist_slice, 1):
            ev_x = _project_to_x_envelope(e['op'], e['client'])
            ev_x['base'] = e['op']['base'] - min_base
            if ev_x['parent'] is not None and ev_x['parent'] not in slice_ids:
                ev_x['parent'] = None
            # If created in history with an initial driver expr, project expr write (free creates already hold initial x in base_scene)
            for oid, obj in e['op'].get('creates', {}).items():
                c_expr = norm_expr(obj.get('expr'), set(initial_x))
                if c_expr is not None:
                    ev_x['writes'][oid] = dict(expr=c_expr)
            cur_x = step_x(cur_x, ev_x)
            history_x.append(ev_x)
            local_ckpts[idx] = copy.deepcopy(cur_x)

        proposals_x = []
        for r in normalized:
            ev_x = _project_to_x_envelope(r['op'], r['client'])
            ev_x['base'] = r['op']['base'] - min_base
            if ev_x['parent'] is not None and ev_x['parent'] not in slice_ids:
                ev_x['parent'] = None
            for oid, obj in r['op'].get('creates', {}).items():
                c_expr = norm_expr(obj.get('expr'), set(initial_x))
                if c_expr is not None:
                    ev_x['writes'][oid] = dict(expr=c_expr)
            proposals_x.append(ev_x)

        has_any_x_or_expr = any(ev['writes'] for ev in history_x + proposals_x)
        if not has_any_x_or_expr:
            order = [r['op']['id'] for r in normalized]
            return self._finalize_commits(batch_id, normalized, order, extra_edges=[], detector_calls=0, check_fp2_guard=True)

        q = dict(
            initial=initial_x,
            history=history_x,
            proposals=proposals_x,
            edges=fixed_past_edges(history_x, proposals_x),
        )
        plan = cegar_plan_guarded(q, allow_smt=self.allow_smt, prefix_checkpoints=local_ckpts)
        if plan['status'] == 'UNKNOWN':
            cert = dict(kind='budget_or_solver_unknown', detector_calls=plan['detector_calls'],
                        interrupted=plan.get('interrupted_decision'))
            self.disposition.record_decision(batch_id, op_ids, 'REJECTED', 'BUDGET_UNKNOWN', cert)
            return dict(type='reject', category='BUDGET_UNKNOWN',
                        reason='复杂耦合守卫超出当前纯 Python 摘要预算（未启用或超出 Z3 预算），已保守保留本地提案',
                        certificate=cert, **self.snapshot())
        if plan['status'] != 'PLANNED':
            cert = dict(kind='hc2_semantic_conflict', planner_status=plan['status'],
                        planner_certificate=plan.get('certificate'), detector_calls=plan['detector_calls'])
            self.disposition.record_decision(batch_id, op_ids, 'REJECTED', 'SEMANTIC_CONFLICT', cert)
            resp = dict(type='reject', category='SEMANTIC_CONFLICT',
                        reason='检测到 HC2-M1 依赖语义或同值接管冲突',
                        certificate=cert, witnesses=[cert], **self.snapshot())
            if len(normalized) == 1:
                self.receipts[(normalized[0]['client'], normalized[0]['op']['id'])] = copy.deepcopy(resp)
            return resp

        all_edges = q['edges'] + plan['extra_edges']
        order = choose_canonical_order(history_x, proposals_x, all_edges)
        return self._finalize_commits(
            batch_id, normalized, order,
            extra_edges=plan['extra_edges'],
            detector_calls=plan['detector_calls'],
            check_fp2_guard=True,
        )

    def _finalize_commits(self, batch_id, normalized, order, extra_edges, detector_calls, check_fp2_guard=True):
        lookup = {r['op']['id']: r for r in normalized}
        op_ids = [r['op']['id'] for r in normalized]
        cur_scene = copy.deepcopy(self.state)
        step_scenes = []
        try:
            for eid in order:
                cur_scene = apply_scene_op(cur_scene, lookup[eid]['op'])
                step_scenes.append(copy.deepcopy(cur_scene))
        except ValueError as exc:
            cert = dict(kind='sequential_execution_failed', detail=str(exc))
            self.disposition.record_decision(batch_id, op_ids, 'REJECTED', 'SEMANTIC_CONFLICT', cert)
            return dict(type='reject', category='SEMANTIC_CONFLICT', reason=str(exc), certificate=cert, **self.snapshot())

        if check_fp2_guard:
            guard = evaluate_step_sequence_guard(self.state, step_scenes, order)
            if not guard['accepted']:
                cert = dict(
                    kind='numeric_guard',
                    subreason=guard['subreason'],
                    failed_step=guard['failed_step'],
                    failed_event=guard['failed_event'],
                    intermediate_only_violation=guard['intermediate_only_violation'],
                    unstable_selects=guard['unstable_selects'],
                    exceeded_outputs=guard['exceeded_outputs'],
                )
                self.disposition.record_decision(batch_id, op_ids, 'REJECTED', 'NUMERIC_GUARD', cert)
                resp = dict(
                    type='reject',
                    category='NUMERIC_GUARD',
                    reason=f"触发原生 binary32 数值或阈值保护带 ({guard['subreason']})，请调整参数后重提",
                    certificate=cert,
                    witnesses=[cert],
                    **self.snapshot(),
                )
                if len(normalized) == 1:
                    self.receipts[(normalized[0]['client'], normalized[0]['op']['id'])] = copy.deepcopy(resp)
                return resp

        commits = []
        rev_map = {}
        for eid, next_scene in zip(order, step_scenes):
            row = lookup[eid]
            op = row['op']
            past = self.states[op['base']]
            r_past, w_past = footprint_rw_v01(past, op)
            r_cur, w_cur = footprint_rw_v01(self.state, op)
            self.revision += 1
            self.states[self.revision] = next_scene
            self.x_checkpoints[self.revision] = extract_x_substate(next_scene)
            self.events.append(dict(
                revision=self.revision,
                client=row['client'],
                op=copy.deepcopy(op),
                rw_reads=r_past | r_cur,
                rw_writes=w_past | w_cur,
            ))
            merged = (op['base'] < self.revision - 1)
            commits.append(dict(revision=self.revision, client=row['client'], op=copy.deepcopy(op), merged=merged))
            rev_map[eid] = self.revision

        cutoff = max(0, self.revision - HISTORY)
        self.states = {v: s for v, s in self.states.items() if v >= cutoff}
        self.x_checkpoints = {v: s for v, s in self.x_checkpoints.items() if v >= cutoff}
        self.events = [e for e in self.events if e['revision'] > cutoff]

        cert = dict(kind='committed', extra_edges=extra_edges, detector_calls=detector_calls)
        self.disposition.record_decision(batch_id, op_ids, 'COMMITTED', 'ACCEPTED', cert, rev_map=rev_map)

        out = dict(
            type='commit_batch',
            category='ACCEPTED',
            commits=commits,
            order=order,
            extra_edges=extra_edges,
            detector_calls=detector_calls,
            **self.snapshot(),
        )
        if len(normalized) == 1:
            single_resp = dict(
                type='commit', category='ACCEPTED', op_id=commits[0]['op']['id'], client=commits[0]['client'],
                base=commits[0]['op']['base'], merged=commits[0]['merged'], operation=commits[0]['op'],
                extra_edges=extra_edges, detector_calls=detector_calls, **self.snapshot(),
            )
            self.receipts[(normalized[0]['client'], normalized[0]['op']['id'])] = copy.deepcopy(single_resp)
            if len(self.receipts) > 256:
                del self.receipts[next(iter(self.receipts))]
        return out

    def submit_undo(self, target_revision, client, op_id=None):
        """Counterfactual suffix-equivalence Restricted Collaborative Undo."""
        op_id = op_id or f'undo-{target_revision}-{uuid.uuid4().hex[:8]}'

        def _reject_undo(category, reason, cert):
            self.disposition.record_undo(op_id, client, target_revision, 'REJECTED', category, certificate=cert)
            return dict(
                type='reject',
                category=category,
                op_id=op_id,
                client=client,
                undo_of_revision=target_revision,
                reason=reason,
                certificate=cert,
                witnesses=[cert],
                **self.snapshot(),
            )

        if type(target_revision) is not int or (target_revision - 1) not in self.states:
            return _reject_undo('UNDO_CONFLICT', '目标版本不在可撤销历史窗口内',
                                dict(kind='undo_outside_history_window', target_revision=target_revision))
        if target_revision in self.undone_revisions:
            return _reject_undo('UNDO_CONFLICT', f'版本 r{target_revision} 已被撤销，不能重复撤销',
                                dict(kind='already_undone', target_revision=target_revision,
                                     by_revision=self.undone_revisions[target_revision]))

        ev_matches = [e for e in self.events if e['revision'] == target_revision]
        if not ev_matches:
            return _reject_undo('UNDO_CONFLICT', '找不到目标提交记录',
                                dict(kind='missing_target_event', target_revision=target_revision))
        target_ev = ev_matches[0]
        if target_ev['client'] != client:
            return _reject_undo('UNDO_CONFLICT', '受限协同撤销仅允许撤销本人提交的操作',
                                dict(kind='undo_ownership_mismatch', owner=target_ev['client'], requester=client))

        t_op = target_ev['op']
        t_creates = set(t_op.get('creates', {}))
        t_deletes = set(t_op.get('deletes', []))
        t_changes = {oid: set(p.keys()) for oid, p in t_op.get('changes', {}).items()}

        suffix = [e for e in self.events if e['revision'] > target_revision]

        # 1. Direct superseding / overwrite / direct takeover check on target_ev's written fields
        for later in suffix:
            lop = later['op']
            lrev = later['revision']
            # Created object touched or referenced later
            for c_oid in t_creates:
                if c_oid in lop.get('changes', {}) or c_oid in lop.get('deletes', []):
                    return _reject_undo(
                        'UNDO_CONFLICT', f'版本 r{lrev} 已继续修改对象 {c_oid}，不能直接撤销创建',
                        dict(kind='created_object_modified_later', blocking_revision=lrev, blocking_op=lop['id'], object=c_oid),
                    )
                for _, lpatch in lop.get('changes', {}).items():
                    if 'expr' in lpatch and c_oid in expr_deps(lpatch['expr']):
                        return _reject_undo(
                            'UNDO_CONFLICT', f'版本 r{lrev} 已引用对象 {c_oid} 作为依赖源，不能撤销创建',
                            dict(kind='created_object_referenced_by_driver', blocking_revision=lrev, blocking_op=lop['id'], object=c_oid),
                        )
            for d_oid in t_deletes:
                if d_oid in lop.get('creates', {}):
                    return _reject_undo(
                        'UNDO_CONFLICT', f'对象 {d_oid} 已被重新创建，不能撤销删除',
                        dict(kind='deleted_object_recreated', blocking_revision=lrev, blocking_op=lop['id'], object=d_oid),
                    )
            for oid, fset in t_changes.items():
                if oid in lop.get('deletes', []):
                    return _reject_undo(
                        'UNDO_CONFLICT', f'目标对象已在 r{lrev} 删除',
                        dict(kind='target_deleted_later', blocking_revision=lrev, blocking_op=lop['id'], object=oid),
                    )
                if oid in lop.get('changes', {}):
                    lfields = set(lop['changes'][oid].keys())
                    overlap = fset & lfields
                    # Also block if target_ev wrote location.x and later committed a binding `expr` on oid!
                    took_over = ('location.x' in fset and 'expr' in lfields and lop['changes'][oid]['expr'] is not None)
                    edited_after_unbind = ('expr' in fset and 'location.x' in lfields)
                    if overlap or took_over or edited_after_unbind:
                        return _reject_undo(
                            'UNDO_CONFLICT', f'版本 r{lrev} 已覆盖或接管对象 {oid} 的相关属性，已阻断不安全撤销',
                            dict(kind='field_superseded_or_taken_over', blocking_revision=lrev, blocking_op=lop['id'], object=oid),
                        )

        # 2. Full Counterfactual Suffix Replay from S_{r-1} (catches transitive takeover, freeze & guard breaks!)
        cf_scene = copy.deepcopy(self.states[target_revision - 1])
        cf_steps = []
        cf_ids = []
        for later in suffix:
            lrev = later['revision']
            lop = later['op']
            real_before = self.states[lrev - 1]
            # Check explicit freeze pre-value invariance (`expr: None, location.x: v`)
            for oid, lpatch in lop.get('changes', {}).items():
                if lpatch.get('expr', False) is None and real_before[oid]['expr'] is not None:
                    if oid not in cf_scene or cf_scene[oid]['location.x'] != lpatch['location.x']:
                        return _reject_undo(
                            'UNDO_CONFLICT', f'撤销将破坏版本 r{lrev} 在对象 {oid} 上捕获冻结的历史前提',
                            dict(kind='downstream_explicit_freeze_premise_broken', blocking_revision=lrev, blocking_op=lop['id'], object=oid),
                        )
            try:
                next_cf = apply_scene_op(cf_scene, lop)
            except ValueError as exc:
                return _reject_undo(
                    'UNDO_CONFLICT', f'反事实重放 r{lrev} 失败: {exc}',
                    dict(kind='counterfactual_step_invalid', blocking_revision=lrev, blocking_op=lop['id'], detail=str(exc)),
                )

            # Check downstream same-value binding takeover invariance
            for oid, lpatch in lop.get('changes', {}).items():
                if lpatch.get('expr') is not None and real_before[oid]['expr'] is None:
                    real_after = self.states[lrev]
                    if real_before[oid]['location.x'] == real_after[oid]['location.x']:
                        if cf_scene[oid]['location.x'] != next_cf[oid]['location.x']:
                            return _reject_undo(
                                'UNDO_CONFLICT', f'撤销将破坏版本 r{lrev} 在对象 {oid} 上的同值绑定接管前提',
                                dict(kind='downstream_takeover_value_premise_broken', blocking_revision=lrev, blocking_op=lop['id'], object=oid),
                            )
            cf_scene = next_cf
            cf_steps.append(copy.deepcopy(cf_scene))
            cf_ids.append(lop['id'])

        if cf_steps:
            cf_guard = evaluate_step_sequence_guard(self.states[target_revision - 1], cf_steps, cf_ids)
            if not cf_guard['accepted']:
                return _reject_undo(
                    'NUMERIC_GUARD', f"反事实后缀重放在中间/最终步触发数值或阈值保护带 ({cf_guard['subreason']})",
                    dict(kind='undo_counterfactual_numeric_guard', subreason=cf_guard['subreason'],
                         failed_step=cf_guard['failed_step'], failed_event=cf_guard['failed_event']),
                )

        # 3. Synthesize explicit compensating operation delta_undo on current self.state -> cf_scene
        cur_s = self.state
        comp_creates = {oid: copy.deepcopy(cf_scene[oid]) for oid in cf_scene if oid not in cur_s}
        comp_deletes = [oid for oid in cur_s if oid not in cf_scene]
        comp_changes = {}
        before_target = self.states[target_revision - 1]
        for oid in t_changes:
            if oid in cur_s and oid in cf_scene:
                patch = {}
                for f in t_changes[oid]:
                    patch[f] = copy.deepcopy(before_target[oid][f])
                if 'expr' in patch:
                    if patch['expr'] is None and cur_s[oid]['expr'] is not None:
                        patch['location.x'] = before_target[oid]['location.x']
                    elif patch['expr'] is not None:
                        patch.pop('location.x', None)
                if patch:
                    comp_changes[oid] = patch

        comp_op = dict(id=op_id, base=self.revision, parent=None)
        if comp_creates:
            comp_op['creates'] = comp_creates
        if comp_changes:
            comp_op['changes'] = comp_changes
        if comp_deletes:
            comp_op['deletes'] = comp_deletes

        try:
            applied_comp = apply_scene_op(cur_s, comp_op)
        except ValueError as exc:
            return _reject_undo('UNDO_CONFLICT', str(exc), dict(kind='compensating_edit_invalid', detail=str(exc)))

        if applied_comp != cf_scene:
            return _reject_undo('UNDO_CONFLICT', '补偿编辑无法精确等价还原反事实状态',
                                dict(kind='counterfactual_state_mismatch', target_revision=target_revision))

        guard = evaluate_step_sequence_guard(cur_s, [applied_comp], [op_id])
        if not guard['accepted']:
            return _reject_undo('NUMERIC_GUARD', '撤销后的状态落入浮点/阈值保护带',
                                dict(kind='undo_numeric_guard', subreason=guard['subreason']))

        r_cur, w_cur = footprint_rw_v01(cur_s, comp_op)
        self.revision += 1
        self.states[self.revision] = applied_comp
        self.x_checkpoints[self.revision] = extract_x_substate(applied_comp)
        self.events.append(dict(
            revision=self.revision,
            client=client,
            op=copy.deepcopy(comp_op),
            undo_of_revision=target_revision,
            rw_reads=r_cur,
            rw_writes=w_cur,
        ))
        self.undone_revisions[target_revision] = self.revision
        cert = dict(kind='undo_committed', undo_of_revision=target_revision, committed_revision=self.revision)
        self.disposition.record_undo(op_id, client, target_revision, 'COMMITTED', 'ACCEPTED',
                                     committed_revision=self.revision, certificate=cert)
        return dict(
            type='commit',
            category='ACCEPTED',
            op_id=op_id,
            client=client,
            base=comp_op['base'],
            merged=(target_revision < self.revision - 1),
            undo_of_revision=target_revision,
            operation=comp_op,
            **self.snapshot(),
        )
