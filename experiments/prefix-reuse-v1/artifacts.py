from datetime import datetime
import hashlib
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/prefix-reuse-v1/2026-11-26'
sys.path.insert(0,str(ROOT/'experiments/reuse-coordination-v1'))
import engine
import reference
from evidence_cache import EvidenceCache
from codec import encode,decode


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def save(path,value):
    path.write_text(encode(value)+'\n',encoding='utf-8',newline='\n')


def read(path):
    return decode(path.read_text(encoding='utf-8'))


def args(initial,q):
    return initial,q['history'],q['proposals'],q['edges']


def equal(ref,result):
    return ref['status']==result['status'] and (ref['status']!='SAFE' or ref['state']==result['state'])


def freeze(run_id,inputs):
    out=OUT/run_id;out.mkdir(parents=True,exist_ok=False);save(out/'inputs.json',inputs)
    dependencies=['reuse-coordination-v1/engine.py','reuse-coordination-v1/reference.py','reuse-coordination-v1/evidence_cache.py',
                  'history-v1/admission.py','history-v1/oracle.py','semantic-v2/detector.py','semantic-v2/reference.py','semantic-v2/codec.py']
    files=list(HERE.glob('*.py'))+[HERE/'PROTOCOL.md']+[ROOT/'experiments'/p for p in dependencies]
    hashes={}
    for p in files:
        relative=p.relative_to(ROOT);target=out/'source-snapshot'/relative;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(p.read_bytes());hashes[relative.as_posix()]=sha(p)
    save(out/'plan.lock.json',dict(created_at=datetime.now().astimezone().isoformat(timespec='seconds'),
                                  inputs_sha256=sha(out/'inputs.json'),sources=hashes))
    return out
