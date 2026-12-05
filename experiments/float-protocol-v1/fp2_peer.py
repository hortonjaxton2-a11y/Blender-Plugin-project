"""Isolated headless Blender peer for FP2: rational envelopes, identity/default FCurve checks, and fresh attestations."""
import argparse
from copy import deepcopy
from fractions import Fraction as F
import importlib.util
from pathlib import Path
import socket
import sys
import traceback

import bpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fp2_common import encode, decode, digest, save, me_summary, fp2_guard, f32

_nb_spec = importlib.util.spec_from_file_location('fp2_peer_blender_client', ROOT / 'experiments/semantic-v2/blender_client.py')
native_base = importlib.util.module_from_spec(_nb_spec)
_nb_spec.loader.exec_module(native_base)


def set_driver_with_mapping(obj, expr, objects, mapping_mode='identity'):
    assert mapping_mode in {'identity', 'default'}, mapping_mode
    native_base.driver(obj, expr, objects)
    if expr is not None and mapping_mode == 'identity':
        fc = next(f for f in obj.animation_data.drivers if f.data_path == 'location' and f.array_index == 0)
        fc.keyframe_points.clear()
        for mod in list(fc.modifiers):
            fc.modifiers.remove(mod)


def load_identity_scene(state, objects=None):
    if objects is None:
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        objects = {}
        for index, key in enumerate(sorted(state)):
            bpy.ops.mesh.primitive_cube_add(size=0.5, location=(0, index, 0))
            obj = bpy.context.object
            obj.name = key
            objects[key] = obj
    for key, row in state.items():
        objects[key].driver_remove('location', 0)
        objects[key].location.x = float(row['x'])
    for key, row in state.items():
        set_driver_with_mapping(objects[key], row['expr'], objects, 'identity')
    bpy.context.view_layer.update()
    return objects


def apply_operation_native(objects, event, mapping_mode='identity'):
    for key, patch in event['writes'].items():
        if 'expr' in patch:
            set_driver_with_mapping(objects[key], patch['expr'], objects, mapping_mode)
        if 'x' in patch:
            objects[key].location.x = float(patch['x'])
    bpy.context.view_layer.update()


def expected_formula(expr):
    if expr['kind'] == 'affine':
        return repr(float(expr['bias'])) + ''.join(f'+({float(w)!r})*v{i}' for i, (_, w) in enumerate(expr['terms']))
    return f'v1 if v0 < {float(expr["threshold"])!r} else v2'


def inspect_fcurves(objects, keys=None):
    target_keys = sorted(objects.keys()) if keys is None else sorted(keys)
    drivers = {}
    mapping_supported = True
    for key in target_keys:
        data = objects[key].animation_data
        curves = [f for f in data.drivers if f.data_path == 'location' and f.array_index == 0] if data else []
        if not curves:
            drivers[key] = None
            continue
        assert len(curves) == 1, (key, len(curves))
        fc = curves[0]
        d = fc.driver
        pts = [dict(co=[float(p.co[0]), float(p.co[1])], interpolation=p.interpolation) for p in fc.keyframe_points]
        mods = [
            dict(type=m.type, coefficients=(list(m.coefficients) if m.type == 'GENERATOR' else None))
            for m in fc.modifiers
        ]
        is_id = (len(pts) == 0 and len(mods) == 0)
        mapping_supported = mapping_supported and bool(d.is_valid) and bool(d.is_simple_expression) and is_id
        drivers[key] = dict(
            valid=bool(d.is_valid),
            simple=bool(d.is_simple_expression),
            expression=d.expression,
            sources=[v.targets[0].id.name for v in d.variables],
            mapping_points=pts,
            modifiers=mods,
            identity_mapping=is_id,
        )
    return dict(mapping_supported=mapping_supported, drivers=drivers)


def inspect_scene(objects, state, guard_eval, expected_object_ids, require_identity=True, require_accepted=True):
    assert {k: obj.as_pointer() for k, obj in objects.items()} == expected_object_ids, 'objects recreated inside session'
    actual = native_base.values(objects)
    fc_info = inspect_fcurves(objects)
    sources = {}
    expressions = {}
    for key, row in state.items():
        expr = row['expr']
        d_info = fc_info['drivers'][key]
        if expr is None:
            assert d_info is None, (key, d_info)
            sources[key] = []
            expressions[key] = None
        else:
            assert d_info is not None and d_info['valid'] and d_info['simple'], (key, d_info)
            formula = expected_formula(expr)
            assert d_info['expression'] == formula, (key, d_info['expression'], formula)
            exp_src = [s for s, _ in expr['terms']] if expr['kind'] == 'affine' else [expr['control'], expr['low'], expr['high']]
            assert d_info['sources'] == exp_src, (key, d_info['sources'], exp_src)
            sources[key] = d_info['sources']
            expressions[key] = d_info['expression']

    mapping_ok = fc_info['mapping_supported']
    if require_identity:
        assert mapping_ok, fc_info
    obs = fp2_guard.verify_host_observation(
        actual, state, guard_eval,
        mapping_supported=mapping_ok,
        require_accepted=require_accepted,
    )
    return dict(
        actual=actual,
        driver_sources=sources,
        driver_expressions=expressions,
        driver_fcurves=fc_info['drivers'],
        mapping_supported=mapping_ok,
        object_ids=expected_object_ids,
        f32_equal=obs['f32_equal'],
        bounds_cover=obs['bounds_cover'],
        max_error=obs['max_error'],
        protected_max_error=obs['protected_max_error'],
        branches=obs['branches'],
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, required=True)
    parser.add_argument('--client', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    events = []
    active = None
    objects = None
    sock = reader = None

    def record(kind, **values):
        row = dict(kind=kind, session=(active['session'] if active else None), **deepcopy(values))
        events.append(row)
        return row

    def connect(resume=None):
        conn = socket.create_connection(('127.0.0.1', args.port), timeout=45)
        conn.settimeout(45)
        conn.sendall((encode(dict(
            type='hello', client=args.client, version=bpy.app.version_string,
            build_hash=bpy.app.build_hash.decode(), resume=resume,
        )) + '\n').encode())
        return conn, conn.makefile('rb')

    def send(message):
        sock.sendall((encode(message) + '\n').encode())

    def capture(raw, meta, preview_model):
        assert raw['id'] not in active['pending'] and raw['base'] == active['revision']
        map_mode = meta.get('driver_mapping', 'identity')
        freeze_policy = meta.get('capture_freeze_policy', 'rational_intent')
        assert freeze_policy in {'rational_intent', 'host_f32_dyadic'}, freeze_policy
        before = native_base.values(objects)
        preview_guard = fp2_guard.evaluate_state_guard(preview_model, active['protected_outputs'])

        for key, patch in raw['writes'].items():
            if patch.get('expr', False) is None:
                assert 'x' in patch, 'explicit unbind must carry x'
                if freeze_policy == 'rational_intent':
                    assert F(patch['x']) == F(preview_model[key]['x']), (key, patch['x'], preview_model[key]['x'])
                    assert abs(F.from_float(before[key]) - F(patch['x'])) <= preview_guard['bounds'][key]
                else:
                    assert F(patch['x']) == F.from_float(before[key]), (key, patch['x'], F.from_float(before[key]))

        next_model = me_summary.hc.step(preview_model, raw, me_summary.hc.kernel.new_work())
        operation = deepcopy(raw)
        apply_operation_native(objects, operation, mapping_mode=map_mode)
        after = native_base.values(objects)
        for key, patch in operation['writes'].items():
            if 'x' in patch:
                assert after[key] == f32(F(patch['x'])), (key, after[key], f32(F(patch['x'])))
        assert set(operation) == {'id', 'client', 'base', 'parent', 'writes'} and operation == raw

        touched_fc = inspect_fcurves(objects, keys=list(operation['writes'].keys()))
        inspection = dict(
            driver_mapping=map_mode,
            capture_freeze_policy=freeze_policy,
            mapping_supported=touched_fc['mapping_supported'],
            drivers=touched_fc['drivers'],
        )
        active['pending'][operation['id']] = operation
        active['pending_meta'][operation['id']] = dict(sidecar=deepcopy(meta), inspection=inspection)
        record('capture', revision=active['revision'], event=operation, sidecar=meta,
               inspection=inspection, before=before, after=after)
        return next_model

    def commit(message):
        packet = active['packet']
        assert message['epoch'] == active['epoch'] and message['round_id'] == active['round_id']
        assert message['digest'] == packet['digest']
        revision = message['revision']
        if revision <= active['revision'] or revision in active['buffer']:
            active['duplicates'] += 1
            record('duplicate_commit', round_id=active['round_id'], revision=revision)
            return
        active['buffer'][revision] = deepcopy(message)
        while active['revision'] + 1 in active['buffer']:
            item = active['buffer'].pop(active['revision'] + 1)
            index = item['revision'] - packet['base_revision'] - 1
            name = packet['order'][index]
            assert item['event'] == next(e for e in packet['events'] if e['id'] == name)
            apply_operation_native(objects, item['event'], mapping_mode='identity')
            actual = inspect_scene(
                objects, item['state'], item['guard'], active['object_ids'],
                require_identity=True, require_accepted=True,
            )
            active['state'] = deepcopy(item['state'])
            active['guard'] = deepcopy(item['guard'])
            active['revision'] = item['revision']
            active['history'].append(deepcopy(item['event']))
            active['applied'].append(item['revision'])
            active['pending'].pop(name, None)
            active['pending_meta'].pop(name, None)
            row = record('native_step', round_id=active['round_id'], revision=active['revision'],
                         event=item['event'], **actual)
            send(dict(type='step_applied', client=args.client, record=row))
        if active['revision'] == packet['base_revision'] + len(packet['order']) and not active['ack_sent']:
            active['ack_sent'] = True
            send(dict(type='applied', client=args.client, epoch=active['epoch'],
                      digest=packet['digest'], revision=active['revision']))

    try:
        sock, reader = connect()
        while True:
            line = reader.readline()
            if not line:
                assert active is not None, 'unexpected disconnect outside a session'
                record('disconnect', revision=active['revision'], pending=active['pending'])
                reader.close()
                sock.close()
                sock, reader = connect(dict(
                    epoch=active['epoch'], round_id=active['round_id'],
                    revision=active['revision'], pending=active['pending'],
                ))
                record('reconnected', revision=active['revision'], pending=active['pending'])
                continue
            message = decode(line)
            kind = message['type']
            if kind == 'finish':
                assert active is None
                break
            if kind == 'start':
                assert active is None
                objects = load_identity_scene(message['root_state'])
                obj_ids = {k: obj.as_pointer() for k, obj in objects.items()}
                active = dict(
                    session=message['session'],
                    epoch=message['epoch'],
                    scenario=message['scenario'],
                    protected_outputs=message['protected_outputs'],
                    history=[],
                    state=deepcopy(message['root_state']),
                    guard=deepcopy(message['root_guard']),
                    revision=0,
                    pending={},
                    pending_meta={},
                    round_id=None,
                    packet=None,
                    previous_digest=None,
                    previous_attestation=None,
                    object_ids=obj_ids,
                )
                initial = inspect_scene(objects, active['state'], active['guard'], obj_ids, True, True)
                bootstrap = []
                for item in message['bootstrap']:
                    assert item['revision'] == active['revision'] + 1
                    apply_operation_native(objects, item['event'], 'identity')
                    step_g = fp2_guard.evaluate_state_guard(item['state'], active['protected_outputs'])
                    actual = inspect_scene(objects, item['state'], step_g, obj_ids, True, True)
                    active['revision'] = item['revision']
                    active['state'] = deepcopy(item['state'])
                    active['guard'] = step_g
                    active['history'].append(deepcopy(item['event']))
                    bootstrap.append(record('bootstrap_step', revision=active['revision'], event=item['event'], **actual))
                send(dict(
                    type='started', client=args.client, revision=active['revision'],
                    history=active['history'], steps=bootstrap, initial=initial,
                ))
            elif kind == 'begin_round':
                assert active['epoch'] == message['epoch'] and active['revision'] == message['base_revision']
                assert active['state'] == message['state'] and active['history'] == message['history']
                baseline = inspect_scene(
                    objects, active['state'], message['base_guard'], active['object_ids'], True, True,
                )
                for old_id in message.get('supersede_drop_ids', []):
                    active['pending'].pop(old_id, None)
                    active['pending_meta'].pop(old_id, None)
                carried = deepcopy(active['pending'])
                fault = message.get('fault', {})
                active.update(
                    round_id=message['round_id'],
                    base=deepcopy(active['state']),
                    base_guard=deepcopy(message['base_guard']),
                    buffer={},
                    applied=[],
                    duplicates=0,
                    ack_sent=False,
                    late_capture=None,
                    stale_ready=(fault.get('stale_ready_client') == args.client),
                    stale_attestation=(fault.get('stale_attestation_client') == args.client),
                    prepare_uncleaned_fcurve=(fault.get('prepare_uncleaned_fcurve_client') == args.client),
                    previous_digest=(active['packet']['digest'] if active['packet'] else active['previous_digest']),
                    packet=None,
                )
                record('round_boundary', round_id=active['round_id'], revision=active['revision'],
                       carried=carried, **baseline)

                preview_model = deepcopy(active['state'])
                for op_id, operation in carried.items():
                    preview_model = me_summary.hc.step(preview_model, operation, me_summary.hc.kernel.new_work())
                    c_map = active['pending_meta'][op_id]['sidecar'].get('driver_mapping', 'identity')
                    apply_operation_native(objects, operation, mapping_mode=c_map)

                sidecar_map = message.get('sidecar', {})
                for raw_op in message['operations']:
                    preview_model = capture(raw_op, sidecar_map.get(raw_op['id'], {}), preview_model)

                for op_id, operation in active['pending'].items():
                    meta_bundle = active['pending_meta'][op_id]
                    is_carried = (op_id in carried)
                    payload = dict(
                        type='proposal',
                        client=args.client,
                        event=operation,
                        sidecar=meta_bundle['sidecar'],
                        inspection=meta_bundle['inspection'],
                        is_carried=is_carried,
                    )
                    send(payload)
                    if args.client == 'alice':
                        send(payload)
                record('preview', round_id=active['round_id'], pending=active['pending'], values=native_base.values(objects))
                send(dict(type='seal', client=args.client, ids=list(active['pending'])))
            elif kind == 'capture_later':
                active['late_capture'] = message['event']
            elif kind in {'receipt', 'seal_result', 'ready_result'}:
                record(kind, round_id=active['round_id'], result=message['result'])
            elif kind == 'prepare':
                assert digest({k: v for k, v in message.items() if k != 'digest'}) == message['digest']
                assert message['epoch'] == active['epoch'] and message['round_id'] == active['round_id']
                assert message['base_revision'] == active['revision']
                assert set(message['order']) == {e['id'] for e in message['events']}
                positions = {name: i for i, name in enumerate(message['order'])}
                assert all(positions[a] < positions[b] for a, b in message['extra_edges'])
                for name, event in active['pending'].items():
                    assert event == next(e for e in message['events'] if e['id'] == name)

                # Checkpoint 2: Cleanly restore base and dry-run candidate steps on live Blender to verify FCurves
                load_identity_scene(active['base'], objects)
                inspect_scene(objects, active['base'], active['base_guard'], active['object_ids'], True, True)
                ev_lookup = {e['id']: e for e in message['events']}
                dry_mode = 'default' if active['prepare_uncleaned_fcurve'] else 'identity'
                dry_supported = True
                step_fc_snapshots = []
                for step_name in message['order']:
                    apply_operation_native(objects, ev_lookup[step_name], mapping_mode=dry_mode)
                    fc_snap = inspect_fcurves(objects)
                    dry_supported = dry_supported and fc_snap['mapping_supported']
                    step_fc_snapshots.append(dict(event_id=step_name, mapping_supported=fc_snap['mapping_supported'],
                                                  drivers=fc_snap['drivers']))

                # Restore base scene cleanly while awaiting commit or abort
                load_identity_scene(active['base'], objects)
                inspect_scene(objects, active['base'], active['base_guard'], active['object_ids'], True, True)
                active['packet'] = message
                attestation = dict(
                    epoch=active['epoch'],
                    round_id=active['round_id'],
                    digest=message['digest'],
                    client=args.client,
                    mapping_supported=dry_supported,
                    step_count=len(message['order']),
                    step_fcurves=step_fc_snapshots,
                )
                active['current_attestation'] = deepcopy(attestation)
                record('prepared', round_id=active['round_id'], revision=active['revision'],
                       digest=message['digest'], mapping_supported=dry_supported)

                if active.get('late_capture') is not None:
                    late_ev = active['late_capture']
                    capture(late_ev, {}, deepcopy(active['base']))
                    meta_b = active['pending_meta'][late_ev['id']]
                    send(dict(
                        type='proposal', client=args.client, event=active['pending'][late_ev['id']],
                        sidecar=meta_b['sidecar'], inspection=meta_b['inspection'], is_carried=False,
                    ))
                    load_identity_scene(active['base'], objects)
                    inspect_scene(objects, active['base'], active['base_guard'], active['object_ids'], True, True)

                if active['stale_ready']:
                    assert active['previous_digest'] is not None
                    send(dict(type='ready', client=args.client, epoch=active['epoch'],
                              digest=active['previous_digest'], attestation=active['previous_attestation']))
                if active['stale_attestation']:
                    assert active['previous_attestation'] is not None
                    send(dict(type='ready', client=args.client, epoch=active['epoch'],
                              digest=message['digest'], attestation=active['previous_attestation']))
                send(dict(type='ready', client=args.client, epoch=active['epoch'],
                          digest=message['digest'], attestation=attestation))
                if dry_supported:
                    active['previous_attestation'] = deepcopy(attestation)
            elif kind == 'repeat_ready':
                send(dict(type='ready', client=args.client, epoch=active['epoch'],
                          digest=active['packet']['digest'], attestation=active['current_attestation']))
            elif kind == 'commit':
                commit(message)
            elif kind == 'replay':
                assert message['result']['status'] == 'REPLAY'
                for item in message['result']['commits']:
                    commit(item)
                send(dict(type='replayed', client=args.client, revision=active['revision'], pending=active['pending']))
            elif kind == 'abort':
                assert active['revision'] == message['revision']
                load_identity_scene(message['state'], objects)
                inspect_scene(objects, message['state'], message['base_guard'], active['object_ids'], True, True)
                active['state'] = deepcopy(message['state'])
                active['guard'] = deepcopy(message['base_guard'])
                record('aborted', round_id=active['round_id'], revision=active['revision'],
                       category=message['category'], reason=message['reason'], pending=active['pending'])
            elif kind == 'check':
                actual = inspect_scene(
                    objects, message['state'], message['guard'], active['object_ids'],
                    require_identity=True, require_accepted=True,
                )
                assert active['revision'] == message['revision'] and active['history'] == message['history']
                assert active['pending'] == message['pending']
                expected_app = (
                    list(range(active['packet']['base_revision'] + 1, active['revision'] + 1))
                    if message['phase'] == 'COMMITTED' else []
                )
                assert active['applied'] == expected_app and not active['buffer']
                filename = f"{active['session']}-r{message['index']}.blend"
                bpy.ops.wm.save_as_mainfile(filepath=str((args.output / filename).resolve()))
                row = record(
                    'round_checked', round_id=active['round_id'], revision=active['revision'],
                    phase=message['phase'], category=message['category'], pending=active['pending'],
                    applied=active['applied'], duplicates=active['duplicates'], blend=filename, **actual,
                )
                send(dict(type='checked', client=args.client, record=row))
            elif kind == 'end_case':
                assert active['pending'] == message['pending'] and not active['buffer']
                send(dict(type='ended', client=args.client, revision=active['revision'], pending=active['pending']))
                record('ended', revision=active['revision'], pending=active['pending'])
                active = None
            else:
                raise ValueError('unexpected message ' + kind)

        save(args.output / 'result.json', dict(
            status='pass', client=args.client, version=bpy.app.version_string,
            build_hash=bpy.app.build_hash.decode(), events=events,
        ))
        print('FP2_NATIVE_PEER_OK', args.client, flush=True)
    except Exception as exc:
        save(args.output / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc(), events=events))
        raise
    finally:
        if reader is not None:
            reader.close()
        if sock is not None:
            sock.close()


if __name__ == '__main__':
    main()
