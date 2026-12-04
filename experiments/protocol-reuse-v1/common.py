"""Existing implementations and immutable, run-local evidence files."""
from datetime import datetime, timezone, timedelta
import hashlib
import importlib.util
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/protocol-reuse-v1/2026-11-26'
for name in ['reuse-workloads-v1','prefix-reuse-v1','reuse-coordination-v1']:
    sys.path.insert(0,str(ROOT/'experiments'/name))
import engine
import reference
from evidence_cache import EvidenceCache,ExactMemo
from cache import PrefixCache
import partition_baseline
from codec import encode,decode
sys.path.insert(0,str(HERE))

spec=importlib.util.spec_from_file_location('observed_protocol',ROOT/'experiments/reuse-coordination-v1/protocol.py')
protocol=importlib.util.module_from_spec(spec)
spec.loader.exec_module(protocol)
MODES=['original','full','fresh_partition','regional','prefix','exact_memo']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def save(path,value):
    path.write_text(encode(value)+'\n',encoding='utf-8',newline='\n')


def read(path):
    return decode(path.read_text(encoding='utf-8'))


def freeze(run_id,inputs):
    out=OUT/run_id;out.mkdir(parents=True,exist_ok=False)
    save(out/'inputs.json',inputs)
    deps=['reuse-coordination-v1/'+n for n in ['protocol.py','planner.py','engine.py','reference.py','evidence_cache.py','records.py']]
    deps+=['history-v1/admission.py','history-v1/oracle.py','semantic-v2/detector.py','semantic-v2/reference.py',
           'semantic-v2/codec.py','prefix-reuse-v1/cache.py','reuse-workloads-v1/partition_baseline.py','reuse-workloads-v1/support.py']
    paths=list(HERE.glob('*.py'))+[HERE/'PROTOCOL.md']+[ROOT/'experiments'/n for n in deps]
    hashes={}
    for path in paths:
        relative=path.relative_to(ROOT);target=out/'source-snapshot'/relative
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(path.read_bytes())
        hashes[relative.as_posix()]=sha(path)
    save(out/'plan.lock.json',dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
                                  sources=hashes,inputs_sha256=sha(out/'inputs.json')))
    return out


def equal(a,b):
    return a['status']==b['status'] and (a['status']!='SAFE' or a['state']==b['state'])
