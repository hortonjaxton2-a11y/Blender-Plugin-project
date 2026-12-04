"""FP1 precision-failure diagnosis; records FCurve mapping separately."""
from pathlib import Path
import sys
import bpy
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from host import native
from model import cases, f32
from codec import encode

case = cases()[21]
rows = []
for configuration in ['default', 'clear_mapping']:
    objects = native.load_scene(case['initial'])
    if configuration == 'clear_mapping':
        for obj in objects.values():
            if obj.animation_data:
                for fc in obj.animation_data.drivers:
                    fc.keyframe_points.clear()
        bpy.context.view_layer.update()
    actual = native.values(objects)
    details = {}
    for key, obj in objects.items():
        if obj.animation_data:
            fc = obj.animation_data.drivers[0]
            d = fc.driver
            variables = {v.name: actual[v.targets[0].id.name] for v in d.variables}
            expr = eval(d.expression, {'__builtins__': {}}, variables)
            details[key] = dict(expression=d.expression, simple=d.is_simple_expression,
                                variables=variables, python_expression=expr, expression_f32=f32(expr),
                                fcurve_evaluate=fc.evaluate(f32(expr)), actual=actual[key],
                                extrapolation=fc.extrapolation,
                                points=[dict(co=list(p.co), interpolation=p.interpolation) for p in fc.keyframe_points],
                                modifiers=[dict(type=m.type) for m in fc.modifiers])
    rows.append(dict(configuration=configuration, actual=actual, details=details))
target = Path(sys.argv[sys.argv.index('--') + 1])
target.write_text(encode(dict(version=bpy.app.version_string, rows=rows)) + '\n', encoding='utf-8')
