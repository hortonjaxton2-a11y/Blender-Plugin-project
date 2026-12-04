"""Run reviewed supplied checks against the archived add-on, without installation."""
from pathlib import Path
import importlib
import json
import runpy
import sys

import bpy

config = json.loads(Path(sys.argv[sys.argv.index('--') + 1]).read_text(encoding='utf-8'))
out = Path(config['out'])
package = Path(config['package'])
tests = Path(config['tests'])
sys.dont_write_bytecode = True
sys.path.insert(0, str(package.parent))
addon = importlib.import_module('c1_collab')
addon.register()
registered = hasattr(bpy.types.WindowManager, 'c1_settings')
addon.unregister()
assert registered and not hasattr(bpy.types.WindowManager, 'c1_settings')
modules = {name: str(importlib.import_module(name).__file__) for name in
           ['c1_capture', 'c1_net', 'c1_replica', 'c1_round', 'c1_recover', 'sim_collab']}
assert all(Path(p).parent == package for p in modules.values()), modules
(out / 'environment.json').write_text(json.dumps({
    'blender': bpy.app.version_string, 'version': list(bpy.app.version), 'python': sys.version,
    'binary': bpy.app.binary_path, 'register_unregister': True, 'modules': modules,
}, indent=2), encoding='utf-8')

for strategy in ['C1C2RDB', 'C1C2RDBTOE']:
    original = (tests / 'test_undo.py').read_text(encoding='utf-8')
    assert original.count('sreg, "C1C2RDB")') == 1
    code = original.replace('sreg, "C1C2RDB")', f'sreg, "{strategy}")')
    (out / f'test_undo-{strategy}.py').write_text(code, encoding='utf-8')
    sys.argv = ['native_checks.py', '--', str(out / f'undo-{strategy}.json'), '4']
    exec(compile(code, str(tests / 'test_undo.py'), 'exec'),
         {'__name__': '__main__', '__file__': str(tests / 'test_undo.py')})

sys.argv = ['native_checks.py', '--', 'C1C2RDBTOE', 'box', '4', '4', '1', str(out / 'recover.json')]
runpy.run_path(str(tests / 'test_recover.py'), run_name='__main__')
summary = {'blender': bpy.app.version_string, 'registration': True}
for strategy in ['C1C2RDB', 'C1C2RDBTOE']:
    report = json.loads((out / f'undo-{strategy}.json').read_text(encoding='utf-8'))
    summary[strategy] = {'scenarios': len(report['scenarios']),
                         'passed_scenarios': sum(v['ok'] for v in report['scenarios'].values()),
                         'stress': report['stress'], 'failures': report['fail']}
summary['recover'] = json.loads((out / 'recover.json').read_text(encoding='utf-8'))
(out / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
print('PCOMP_NATIVE_DONE', json.dumps({'blender': summary['blender'],
      'undo_failures': {s: len(summary[s]['failures']) for s in ['C1C2RDB', 'C1C2RDBTOE']},
      'recover_converged': summary['recover']['converged_all']}), flush=True)
