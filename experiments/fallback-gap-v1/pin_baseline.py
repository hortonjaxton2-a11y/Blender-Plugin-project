"""Extract only regular Servois2 source files from the fixed author archive."""
from datetime import datetime, timezone, timedelta
from hashlib import md5, sha256
from pathlib import Path
import json
import tarfile

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / 'references/algorithm-baselines/servois2-atva2023-v1'
archive = DEST / 'atva23_servois2_artifact.tar.gz'
data = archive.read_bytes()
assert md5(data).hexdigest() == '2f8ba6b80a8d7cbaf589f4ab5fefaec1'
source = DEST / 'source'
source.mkdir(exist_ok=False)
hashes = {}
with tarfile.open(archive) as tar:
    prefix = 'supplement/servois2/'
    head = tar.extractfile(prefix + '.git/HEAD').read().decode().strip()
    ref = head.removeprefix('ref: ')
    commit = tar.extractfile(prefix + '.git/' + ref).read().decode().strip()
    for member in tar.getmembers():
        if not member.isfile():
            continue
        if member.name == 'supplement/README_ARTIFACT.md':
            rel = Path('README_ARTIFACT.md')
        elif member.name.startswith(prefix) and '/.git/' not in member.name:
            rel = Path('servois2') / member.name[len(prefix):]
        else:
            continue
        path = (source / rel).resolve()
        assert path.is_relative_to(source.resolve()), member.name
        content = tar.extractfile(member).read()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        hashes[rel.as_posix()] = sha256(content).hexdigest()
lock = dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
            record='https://zenodo.org/records/7935263', version='v1', doi='10.5281/zenodo.7935263',
            archive_file=archive.name, md5=md5(data).hexdigest(), sha256=sha256(data).hexdigest(),
            embedded_git_ref=ref, embedded_git_commit=commit,
            version_identity='Archive SHA256 and exact extracted-file hashes; embedded HEAD alone does not prove a clean tree.',
            files=hashes, author_program_executed=False,
            extraction='Only regular Servois2 files and README_ARTIFACT; Git metadata and Veracity remain in the preserved archive.')
(DEST / 'source.lock.json').write_text(json.dumps(lock, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
assert all(sha256((source / p).read_bytes()).hexdigest() == h for p, h in hashes.items())
print(json.dumps({k: v for k, v in lock.items() if k != 'files'}))
print('files', len(hashes))
