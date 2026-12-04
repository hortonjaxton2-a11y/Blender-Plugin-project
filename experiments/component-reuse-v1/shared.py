"""Frozen implementations and run artifacts; no new semantic reference code."""
from datetime import datetime,timezone,timedelta
import hashlib
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/component-reuse-v1/2026-11-27'
for name in ['reuse-workloads-v1','prefix-reuse-v1','reuse-coordination-v1']:
    sys.path.insert(0,str(ROOT/'experiments'/name))
import engine
import reference
from cache import PrefixCache,typed
from evidence_cache import EvidenceCache
import partition_baseline
from codec import encode,decode
sys.path.insert(0,str(HERE))
MODES=['full','fresh_partition','regional','prefix','components_fresh','components_cached']


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return decode(path.read_text(encoding='utf-8'))
def save(path,value):path.write_text(encode(value)+'\n',encoding='utf-8',newline='\n')
def digest(value):return hashlib.sha256(encode(value).encode()).hexdigest()
def equal(a,b):return a['status']==b['status'] and (a['status']!='SAFE' or a['state']==b['state'])


def freeze(run_id,inputs):
    out=OUT/run_id;out.mkdir(parents=True,exist_ok=False);save(out/'inputs.json',inputs)
    deps=['reuse-coordination-v1/'+p for p in ['engine.py','reference.py','evidence_cache.py','planner.py']]
    deps+=['prefix-reuse-v1/cache.py','reuse-workloads-v1/support.py','reuse-workloads-v1/partition_baseline.py',
           'history-v1/admission.py','history-v1/oracle.py','semantic-v2/detector.py','semantic-v2/reference.py','semantic-v2/codec.py']
    paths=list(HERE.glob('*.py'))+[HERE/'PROTOCOL.md']+[ROOT/'experiments'/name for name in deps];sources={}
    for p in paths:
        relative=p.relative_to(ROOT);target=out/'source-snapshot'/relative
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(p.read_bytes());sources[relative.as_posix()]=sha(p)
    save(out/'plan.lock.json',dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
                                  sources=sources,inputs_sha256=sha(out/'inputs.json')))
    return out
