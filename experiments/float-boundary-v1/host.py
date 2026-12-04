"""Runs only in fresh --factory-startup Blender processes."""
from fractions import Fraction as F
import importlib.util
from pathlib import Path
import sys
import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / 'experiments/semantic-v2'))
from codec import decode, encode
from model import predictions, f32, EPS
spec = importlib.util.spec_from_file_location('fp1_native', ROOT / 'experiments/semantic-v2/blender_client.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


def main(mode, folder, inputs_path):
    folder = Path(folder)
    if mode == 'reopen':
        rows = [decode(line) for line in (folder / 'records.jsonl').read_text(encoding='utf-8').splitlines()]
        checks = []
        for row in rows:
            if not row.get('blend'):
                continue
            bpy.ops.wm.open_mainfile(filepath=str(folder / row['blend']))
            actual = native.values({key: bpy.data.objects[key] for key in row['actual']})
            assert actual == row['actual'], row['name']
            checks.append(dict(name=row['name'], blend=row['blend'], equal=True))
        (folder / 'reopened.json').write_text(encode(checks) + '\n', encoding='utf-8')
        return
    cases = decode(Path(inputs_path).read_text(encoding='utf-8'))
    with (folder / 'records.jsonl').open('w', encoding='utf-8') as f:
        for idx, case in enumerate(cases):
            for obj in list(bpy.data.objects):
                bpy.data.objects.remove(obj, do_unlink=True)
            objects = {}
            for key, row in case['initial'].items():
                obj = bpy.data.objects.new(key, None)
                bpy.context.scene.collection.objects.link(obj)
                obj.location.x = float(row['x'])
                objects[key] = obj
            for key, row in case['initial'].items():
                native.driver(objects[key], row['expr'], objects)
                if mode == 'identity' and row['expr'] is not None:
                    fc = objects[key].animation_data.drivers[0]
                    fc.keyframe_points.clear()
                    for modifier in list(fc.modifiers):
                        fc.modifiers.remove(modifier)
            actual = native.values(objects)
            predicted = predictions(case)
            errors = {key: abs(F.from_float(value) - predicted['values'][key]) for key, value in actual.items()}
            drivers = {}
            branches = {}
            mapping_supported = True
            for key, row in case['initial'].items():
                if row['expr'] is not None:
                    d = objects[key].animation_data.drivers[0].driver
                    fc = objects[key].animation_data.drivers[0]
                    mapping_supported &= len(fc.keyframe_points) == 0 and len(fc.modifiers) == 0
                    drivers[key] = dict(valid=d.is_valid, simple=d.is_simple_expression, expression=d.expression,
                                        mapping_points=[dict(co=list(p.co), interpolation=p.interpolation) for p in fc.keyframe_points],
                                        modifiers=[dict(type=m.type, coefficients=list(m.coefficients) if m.type == 'GENERATOR' else None)
                                                   for m in fc.modifiers])
                    assert d.is_valid
                    e = row['expr']
                    if e['kind'] == 'select':
                        chosen = e['low'] if actual[e['control']] < float(e['threshold']) else e['high']
                        if mode == 'identity':
                            assert actual[key] == actual[chosen], case['name']
                        branches[key] = dict(actual=chosen, ideal=predicted['guards'][key]['branch'],
                                             equal=chosen == predicted['guards'][key]['branch'])
            record = dict(name=case['name'], actual=actual, predictions=predicted, errors=errors,
                          output_error=errors[case['output']], branches=branches, drivers=drivers,
                          mode=mode, mapping_supported=mapping_supported,
                          accepted=predicted['accepted'] and mapping_supported,
                          f32_equal=all(f32(value) == value for value in actual.values()),
                          bounds_cover=all(errors[k] <= predicted['bounds'][k] for k in actual))
            if idx % 50 == 0:
                record['blend'] = f'{idx:03d}.blend'
                bpy.ops.wm.save_as_mainfile(filepath=str(folder / record['blend']))
            f.write(encode(record) + '\n')
            f.flush()
            if mode == 'identity':
                assert record['bounds_cover'], case['name']
            if record['accepted']:
                assert record['output_error'] <= EPS and all(b['equal'] for b in branches.values()), case['name']
            if idx % 25 == 0:
                print('FP1', idx, case['name'], flush=True)
    metadata = dict(version=bpy.app.version_string, build_hash=bpy.app.build_hash.decode(),
                    python=sys.version, cases=len(cases))
    (folder / 'environment.json').write_text(encode(metadata) + '\n', encoding='utf-8')


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    main(*args)
