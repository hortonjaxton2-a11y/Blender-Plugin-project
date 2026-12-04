"""Read the pinned Linux links in WSL; do not reinterpret them as Windows links."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys

from sh_support import OUT, author, read, save, sha

assert sys.platform == 'linux', 'run in the existing WSL Ubuntu'
target = OUT / 'runtime-postcheck.json'
assert not target.exists(), 'preserve the existing runtime record'
runtime = author.runtime_check()
assert runtime == read(OUT / 'validated/plan.lock.json')['runtime']
save(target, dict(status='pass', checked_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
    runtime=runtime, script_sha256=sha(Path(__file__)), scope='Post-run WSL runtime/source hash check; no author verify calls'))
print('SV3_RUNTIME_POSTCHECK_OK', runtime['author_files'], runtime['z3_version'], flush=True)
