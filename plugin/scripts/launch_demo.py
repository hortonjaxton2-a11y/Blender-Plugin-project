"""Open two isolated visible Blender clients, using the packaged add-on."""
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
args = parser.parse_args()
if not Path(args.blender).is_file():
    raise SystemExit('Blender not found; pass --blender with its full path')
if not (root/'dist/CoDesign-0.1.0.zip').is_file():
    raise SystemExit('Build the ZIP using plugin/scripts/package.py first')
folder = root/'results/codesign-v0.1'/('demo-'+time.strftime('%Y%m%d-%H%M%S'))
folder.mkdir(parents=True)
with socket.socket() as sock:
    sock.bind(('127.0.0.1', 0))
    port = sock.getsockname()[1]
token = uuid.uuid4().hex[:16]
processes = []
for index, user in enumerate(('Alice', 'Bob')):
    client = folder/user
    client.mkdir()
    (client/'config.json').write_text(json.dumps({'name': user, 'port': port, 'token': token,
                                                'host': index == 0}), encoding='utf8')
    env = {**os.environ, 'BLENDER_USER_RESOURCES': str(client/'resources'),
           'BLENDER_USER_SCRIPTS': str(client/'scripts'), 'BLENDER_USER_CONFIG': str(client/'config'),
           'PYTHONDONTWRITEBYTECODE': '1'}
    with (client/'console.log').open('w', encoding='utf8') as log:
        proc = subprocess.Popen([args.blender, '--factory-startup', '-p', str(35+index*940), '70', '920', '850',
                                 '--python', str(Path(__file__).with_name('gui_client.py')), '--', str(client)],
                                env=env, stdout=log, stderr=subprocess.STDOUT)
    processes.append({'user': user, 'pid': proc.pid, 'folder': str(client)})
(folder/'processes.json').write_text(json.dumps(processes, indent=2), encoding='utf8')
print(folder)
print('Both clients use isolated configs. Stop the session in Alice, then close both windows.')
