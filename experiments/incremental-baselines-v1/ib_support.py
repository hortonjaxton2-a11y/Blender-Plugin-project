"""Load frozen research implementations without shadowing their support module."""
from datetime import datetime, timezone, timedelta
import hashlib
import importlib.util
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/incremental-baselines-v1/2026-11-27'
sys.path.insert(0,str(ROOT/'experiments/component-reuse-v1'))
from shared import engine,reference,typed,read,save,encode,decode,equal,digest
from cf_cache import ComponentCache,components,key_for
sys.path.insert(0,str(HERE))
MODES=['full','components_fresh','cf1','topology_components','trace_full','trace_components','gated']


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def freeze(run_id,inputs):
    out=OUT/run_id;out.mkdir(parents=True,exist_ok=False);save(out/'inputs.json',inputs)
    old=read(ROOT/'results/component-reuse-v1/2026-11-27/validated-fair/plan.lock.json')
    paths=[ROOT/name for name in old['sources']]+list(HERE.glob('*.py'))+[HERE/'PROTOCOL.md']
    sources={}
    for p in paths:
        relative=p.relative_to(ROOT);target=out/'source-snapshot'/relative
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(p.read_bytes());sources[relative.as_posix()]=sha(p)
    save(out/'plan.lock.json',dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
                                  sources=sources,inputs_sha256=sha(out/'inputs.json')))
    return out
