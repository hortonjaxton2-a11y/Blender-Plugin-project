"""Build a conventional Blender add-on ZIP, excluding development artifacts."""
from pathlib import Path
import hashlib
import json
import zipfile

root = Path(__file__).resolve().parents[2]
package = root/'plugin/co_design'
output = root/'dist'
output.mkdir(exist_ok=True)
archive = output/'CoDesign-0.1.0.zip'
files = sorted(package.glob('*.py'))
for path in files:
    compile(path.read_text(encoding='utf8'), str(path), 'exec')
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
    for path in files:
        z.write(path, 'co_design/'+path.name)
manifest = {'archive': archive.name, 'sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
            'files': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
(output/'CoDesign-0.1.0.manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf8')
print(archive)
