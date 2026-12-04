"""Stage-local dependencies and immutable inputs; no decision semantics."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]; HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/order-constraints-v1/2026-12-02'
DEPENDENCY=ROOT/'tools/research-smt/oc1-python-20261202'
sys.path.insert(0,str(DEPENDENCY))
import z3
assert z3.get_version()==(4,15,4,0)
sys.path.insert(0,str(ROOT/'experiments/joint-entry-v1'))
import joint as je1
from os4_support import bs2,read,save,encode,decode,typed,equal,sha,key,solve,exact,total_orders,closure
sys.path.insert(0,str(HERE))


def freeze(name,data):
    old=read(ROOT/'results/joint-entry-v1/2026-12-01/native/plan.lock.json')
    for p,h in {**old['sources'],**old['preserved']}.items():assert sha(ROOT/p)==h,p
    dep=read(DEPENDENCY/'installation.lock.json')
    for p,h in dep['files'].items():assert sha(DEPENDENCY/p)==h,p
    out=OUT/name;out.mkdir(parents=True,exist_ok=False);save(out/'inputs.json',data)
    sources={};paths={ROOT/p for p in old['sources']}|{p for p in HERE.iterdir() if p.is_file() and p.suffix in {'.py','.md'}}
    for p in sorted(paths):
        rel=p.relative_to(ROOT);target=out/'source-snapshot'/rel;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(p.read_bytes());sources[rel.as_posix()]=sha(p)
    preserved=dict(old['preserved'])
    for p in ['results/joint-entry-v1/2026-12-01/delivery-verification.json','results/servois2-bridge-v1/2026-12-02/delivery-verification.json']:
        preserved[p]=sha(ROOT/p)
    save(out/'plan.lock.json',dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),sources=sources,preserved=preserved,
        inputs_sha256=sha(out/'inputs.json'),python_executable=sys.executable,python_version=sys.version,
        dependency_path=DEPENDENCY.relative_to(ROOT).as_posix(),dependency=dep))
    return out
