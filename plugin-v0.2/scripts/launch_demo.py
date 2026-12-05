"""Open two isolated visible Blender clients with packaged dist/CoDesign-0.2.0.zip."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import time
import uuid

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--blender', default=r'D:\Blender\blender-5.2.3-windows-x64\blender.exe')
parser.add_argument('--blender-b', default='', help='Optional second Blender path for cross-version GUI demo')
parser.add_argument('--policy', default='hc2_v02', choices=('hc2_v02', 'rw_v01', 'object_lock'))
parser.add_argument('--z3-path', default='')
args = parser.parse_args()

blender_a = Path(args.blender)
blender_b = Path(args.blender_b) if args.blender_b else blender_a
if not blender_a.is_file() or not blender_b.is_file():
    raise SystemExit('Blender executable not found; pass --blender (and optional --blender-b)')
if not (root / 'dist/CoDesign-0.2.0.zip').is_file():
    raise SystemExit('Build dist/CoDesign-0.2.0.zip using plugin-v0.2/scripts/package.py first')

folder = root / 'results/codesign-v0.2' / ('demo-' + time.strftime('%Y%m%d-%H%M%S'))
folder.mkdir(parents=True)
with socket.socket() as sock:
    sock.bind(('127.0.0.1', 0))
    port = sock.getsockname()[1]
token = uuid.uuid4().hex[:16]

processes = []
for index, (user, exe) in enumerate((('Alice', blender_a), ('Bob', blender_b))):
    client = folder / user
    client.mkdir()
    (client / 'config.json').write_text(
        json.dumps({
            'name': user,
            'port': port,
            'token': token,
            'policy': args.policy,
            'z3_path': args.z3_path,
            'host': index == 0,
        }, ensure_ascii=False, indent=2),
        encoding='utf-8',
    )
    env = {
        **os.environ,
        'BLENDER_USER_RESOURCES': str(client / 'resources'),
        'BLENDER_USER_SCRIPTS': str(client / 'scripts'),
        'BLENDER_USER_CONFIG': str(client / 'config'),
        'PYTHONDONTWRITEBYTECODE': '1',
    }
    with (client / 'console.log').open('w', encoding='utf-8') as log:
        proc = subprocess.Popen(
            [str(exe), '--factory-startup', '-p', str(35 + index * 940), '70', '920', '850',
             '--python', str(Path(__file__).with_name('gui_client.py')), '--', str(client)],
            env=env, stdout=log, stderr=subprocess.STDOUT,
        )
    processes.append({'user': user, 'blender': str(exe), 'pid': proc.pid, 'folder': str(client)})

(folder / 'processes.json').write_text(json.dumps(processes, indent=2, ensure_ascii=False), encoding='utf-8')
print(folder)
print('Both clients use isolated configs. Stop the host in Alice, then close both windows.')
