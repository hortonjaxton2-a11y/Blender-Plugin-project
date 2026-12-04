"""Launch two visible demo-only Blender processes for a named add-on."""
from pathlib import Path
import json
import os
import subprocess
import sys

root = Path(__file__).resolve().parent
plugin = sys.argv[1]
assert plugin in {'multi_user', 'meerkat'}
blender = Path(r'D:\Blender\blender-5.2.3-windows-x64\blender.exe')
processes = []
for user in ('Alice', 'Bob'):
    env = os.environ.copy()
    env['BLENDER_USER_RESOURCES'] = str(root / 'clients' / f'{plugin}-{user}-config')
    env['BLENDER_USER_SCRIPTS'] = str(root / 'scripts')
    env['PYTHONPATH'] = str(root / 'vendor') + os.pathsep + env.get('PYTHONPATH', '')
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    output = (root / 'logs' / f'{plugin}-{user}-console.log').open('w', encoding='utf-8')
    proc = subprocess.Popen([str(blender), '-p', '80', '50', '1180', '850',
                             '--factory-startup', '--python', str(root / 'client.py'),
                             '--', plugin, user], env=env, stdout=output,
                            stderr=subprocess.STDOUT)
    output.close()
    processes.append({'plugin': plugin, 'user': user, 'pid': proc.pid})
print(json.dumps(processes))
