"""Run-local files and frozen imports; no decision semantics."""
from datetime import datetime,timezone,timedelta
import hashlib
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/host-prefix-v1/2026-11-26'
sys.path.append(str(ROOT/'experiments/semantic-v2'))
from codec import encode,decode


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def read(path):
    return decode(path.read_text(encoding='utf-8'))


def save(path,value):
    path.write_text(encode(value)+'\n',encoding='utf-8',newline='\n')


def freeze(run_id,inputs):
    out=OUT/run_id;out.mkdir(parents=True,exist_ok=False);save(out/'inputs.json',inputs)
    dependencies=['protocol-reuse-v1/'+n for n in ['runtime.py','common.py','cases.py']]
    dependencies+=['reuse-coordination-v1/'+n for n in ['protocol.py','planner.py','engine.py','reference.py','evidence_cache.py','records.py','host_client.py']]
    dependencies+=['prefix-reuse-v1/cache.py','reuse-workloads-v1/partition_baseline.py','reuse-workloads-v1/support.py',
                   'history-v1/admission.py','history-v1/oracle.py','semantic-v2/detector.py','semantic-v2/reference.py',
                   'semantic-v2/codec.py','semantic-v2/blender_client.py']
    paths=list(HERE.glob('*.py'))+[HERE/'PROTOCOL.md']+[ROOT/'experiments'/name for name in dependencies]
    sources={}
    for path in paths:
        relative=path.relative_to(ROOT);target=out/'source-snapshot'/relative
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(path.read_bytes());sources[relative.as_posix()]=sha(path)
    save(out/'plan.lock.json',dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
                                  inputs_sha256=sha(out/'inputs.json'),sources=sources))
    return out
