"""Frozen baseline imports and artifact handling; no new decision algorithm."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/reuse-workloads-v1/2026-11-25'
sys.path.insert(0,str(ROOT/'experiments/reuse-coordination-v1'))
import engine
import reference
from evidence_cache import EvidenceCache,ExactMemo,closed_region
from codec import encode,decode


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return decode(path.read_text(encoding='utf-8'))


def save(path,value):
    path.write_text(encode(value)+'\n',encoding='utf-8',newline='\n')


def freeze(run_id,inputs):
    out=OUT/run_id
    out.mkdir(parents=True,exist_ok=False)
    save(out/'inputs.json',inputs)
    dependencies=['reuse-coordination-v1/engine.py','reuse-coordination-v1/reference.py',
                  'reuse-coordination-v1/evidence_cache.py','history-v1/admission.py','history-v1/oracle.py',
                  'semantic-v2/detector.py','semantic-v2/reference.py','semantic-v2/codec.py']
    paths=list(HERE.glob('*.py'))+[HERE/'PROTOCOL.md']+[ROOT/'experiments'/p for p in dependencies]
    sources={}
    for path in paths:
        relative=path.relative_to(ROOT)
        target=out/'source-snapshot'/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(path.read_bytes())
        sources[relative.as_posix()]=sha(path)
    save(out/'plan.lock.json',dict(created_at=datetime.now().astimezone().isoformat(timespec='seconds'),
                                  sources=sources,inputs_sha256=sha(out/'inputs.json')))
    return out


def arguments(initial,query):
    return initial,query['history'],query['proposals'],query['edges']


def compact(result):
    keys=['status','cache_hit','cache_reason','work','witness']
    row={k:result[k] for k in keys if k in result}
    if result['status']=='SAFE':
        row['state_sha256']=digest(result['state'])
    return row


def equal(reference_result,result):
    return reference_result['status']==result['status'] and (result['status']!='SAFE' or reference_result['state']==result['state'])


def region_size(initial,query):
    try:
        return len(closed_region(initial,engine.plan_context(query['history'],query['proposals'],query['edges'])))
    except (engine.hc.Rejected,ValueError):
        return None
