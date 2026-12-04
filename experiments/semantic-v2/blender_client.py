"""Headless research adapter using native drivers; no installed add-on changes."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import socket
import sys

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from codec import decode, encode, plain


def driver(obj, expr, objects):
    obj.driver_remove('location', 0)
    if expr is None:
        return
    d = obj.driver_add('location', 0).driver
    d.type = 'SCRIPTED'
    if expr['kind'] == 'affine':
        sources = [source for source, _ in expr['terms']]
        formula = repr(float(expr['bias'])) + ''.join(f'+({float(w)!r})*v{i}' for i, (_, w) in enumerate(expr['terms']))
    else:
        sources = [expr['control'], expr['low'], expr['high']]
        formula = f'v1 if v0 < {float(expr["threshold"])!r} else v2'
    for index, source in enumerate(sources):
        variable = d.variables.new()
        variable.name = f'v{index}'
        variable.type = 'SINGLE_PROP'
        variable.targets[0].id = objects[source]
        variable.targets[0].data_path = 'location.x'
    d.expression = formula


def load_scene(state, objects=None):
    if objects is None:
        # --factory-startup runs in a separate process; only its new scene is cleared.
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
        driver(objects[key], row['expr'], objects)
    bpy.context.view_layer.update()
    return objects


def values(objects):
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    return {k: float(obj.evaluated_get(graph).location.x) for k, obj in objects.items()}


def connect(port, client, resume=None):
    s = socket.create_connection(('127.0.0.1', port), timeout=40)
    s.settimeout(40)
    reader = s.makefile('rb')
    s.sendall((encode(dict(type='hello', client=client, resume=resume)) + '\n').encode())
    return s, reader


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, required=True)
    parser.add_argument('--client', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    s, reader = connect(args.port, args.client)
    logs, active, objects = [], None, None
    while True:
        raw = reader.readline()
        if not raw:
            if active is None:
                raise RuntimeError('unexpected disconnect without active proposal')
            logs.append(dict(event='disconnect', case=active['name'], revision=active['revision']))
            reader.close()
            s.close()
            s, reader = connect(args.port, args.client, dict(case=active['name'], revision=active['revision'], pending=active['proposal_id']))
            continue
        msg = decode(raw)
        kind = msg['type']
        if kind == 'finish':
            break
        if kind == 'init':
            objects = load_scene(msg['state'])
            operation = deepcopy(msg['operation'])
            active = dict(name=msg['name'], revision=0, buffered={}, applied=[], duplicate_commits=0,
                          proposal_id=f'{msg["name"]}:{args.client}', operation=operation, retained=True)
            for key, patch in operation['writes'].items():
                if 'expr' in patch:
                    driver(objects[key], patch['expr'], objects)
                if 'x' in patch:
                    objects[key].location.x = float(patch['x'])
            bpy.context.view_layer.update()
            observed = values(objects)
            for key, patch in operation['writes'].items():
                if 'x' in patch:
                    value = observed[key]
                    if not value.is_integer():
                        raise AssertionError('host experiment left its exact-integer domain')
                    patch['x'] = int(value)
            payload = dict(type='proposal', id=active['proposal_id'], client=args.client, operation=operation)
            s.sendall((encode(payload) + '\n').encode())
            if args.client == 'alice':
                s.sendall((encode(payload) + '\n').encode())
            (args.output / f'{active["name"]}-local-proposal.json').write_text(encode(dict(proposal=payload, native_values=observed)) + '\n', encoding='utf-8')
        elif kind == 'commit':
            revision = msg['revision']
            if revision <= active['revision'] or revision in active['buffered']:
                active['duplicate_commits'] += 1
                continue
            active['buffered'][revision] = msg
            while active['revision'] + 1 in active['buffered']:
                next_msg = active['buffered'].pop(active['revision'] + 1)
                load_scene(next_msg['state'], objects)
                active['revision'] = next_msg['revision']
                active['applied'].append(next_msg['revision'])
                if active['proposal_id'] in next_msg.get('accepted_ids', []):
                    active['retained'] = False
        elif kind == 'snapshot':
            load_scene(msg['state'], objects)
            active['revision'] = msg['revision']
            active['buffered'].clear()
            active['applied'].append('snapshot:' + str(msg['revision']))
            if active['proposal_id'] in msg.get('accepted_ids', []):
                active['retained'] = False
        elif kind == 'reject':
            load_scene(msg['state'], objects)
            active['status'] = msg['status']
        elif kind == 'check':
            actual = values(objects)
            expected = {k: float(row['x']) for k, row in msg['state'].items()}
            assert actual == expected, dict(case=active['name'], actual=actual, expected=expected)
            native_sources = {}
            for key, row in msg['state'].items():
                data = objects[key].animation_data
                curves = [f for f in data.drivers if f.data_path == 'location' and f.array_index == 0] if data else []
                expr = row['expr']
                if expr is None:
                    assert not curves, key
                    native_sources[key] = []
                else:
                    assert len(curves) == 1 and curves[0].driver.is_valid, key
                    sources = [v.targets[0].id.name for v in curves[0].driver.variables]
                    expected_sources = [s for s, w in expr['terms']] if expr['kind'] == 'affine' else [expr['control'], expr['low'], expr['high']]
                    assert sources == expected_sources, (key, sources, expected_sources)
                    native_sources[key] = sources
            assert active['revision'] == msg['revision'], active
            assert active['retained'] == (msg['status'] != 'SAFE'), active
            bpy.ops.wm.save_as_mainfile(filepath=str((args.output / f'{active["name"]}.blend').resolve()))
            record = dict(event='checked', case=active['name'], actual=actual, expected=expected,
                          revision=active['revision'], applied=active['applied'], duplicate_commits=active['duplicate_commits'],
                          retained_proposal=active['retained'], status=msg['status'], native_driver_sources=native_sources)
            logs.append(record)
            s.sendall((encode(dict(type='checked', **record)) + '\n').encode())
            active = None
        else:
            raise ValueError('unexpected message ' + kind)
    reader.close()
    s.close()
    (args.output / 'result.json').write_text(json.dumps(dict(version=bpy.app.version_string, client=args.client, events=plain(logs)), indent=2) + '\n', encoding='utf-8')
    print('SR2_HOST_CLIENT_OK', args.client, len([r for r in logs if r['event'] == 'checked']), flush=True)


if __name__ == '__main__':
    main()
