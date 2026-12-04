"""Artifact serialization and source snapshots only; no decision logic."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/reuse-coordination-v1/2026-11-25'
sys.path.append(str(ROOT/'experiments/semantic-v2'))
from codec import encode,decode


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def save(path,value):
    path.write_text(encode(value)+'\n',encoding='utf-8',newline='\n')


def freeze(run_id,inputs):
    out=OUT/run_id
    out.mkdir(parents=True,exist_ok=False)
    save(out/'inputs.json',inputs)
    paths=list(HERE.glob('*.py'))+list(HERE.glob('*.md'))
    paths.extend(ROOT/name for name in ['experiments/history-v1/admission.py','experiments/history-v1/oracle.py',
                    'experiments/semantic-v2/reference.py','experiments/semantic-v2/detector.py',
                    'experiments/semantic-v2/codec.py','experiments/semantic-v2/blender_client.py'])
    sources={}
    for path in paths:
        relative=path.relative_to(ROOT)
        destination=out/'source-snapshot'/relative
        destination.parent.mkdir(parents=True,exist_ok=True)
        destination.write_bytes(path.read_bytes())
        sources[relative.as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    save(out/'plan.lock.json',dict(created_at=datetime.now().astimezone().isoformat(timespec='seconds'),
                                  inputs_sha256=hashlib.sha256((out/'inputs.json').read_bytes()).hexdigest(),sources=sources))
    return out
