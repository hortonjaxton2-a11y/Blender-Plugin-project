"""AE1 stage location, inherited dependencies and immutable run snapshots."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/active-entry-v1/2026-12-03'
sys.path.insert(0,str(ROOT/'experiments/order-constraints-v1'))
from oc_support import bs2,je1,read,save,encode,decode,typed,equal,sha,key,solve,exact,total_orders,closure,DEPENDENCY
import oc_rules as oc1
sys.path.insert(0,str(HERE))


def freeze(name,data):
    prior=read(ROOT/'results/order-constraints-v1/2026-12-02/diagnosed/plan.lock.json')
    for p,h in {**prior['sources'],**prior['preserved']}.items():assert sha(ROOT/p)==h,p
    out=OUT/name;out.mkdir(parents=True,exist_ok=False);save(out/'inputs.json',data)
    paths={ROOT/p for p in prior['sources']}
    paths.update(p for p in HERE.iterdir() if p.is_file() and p.suffix in {'.py','.md'})
    sources={}
    for p in sorted(paths):
        rel=p.relative_to(ROOT);dest=out/'source-snapshot'/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(p.read_bytes());sources[rel.as_posix()]=sha(p)
    preserved=dict(prior['preserved'])
    preserved['results/order-constraints-v1/2026-12-02/delivery-verification.json']=sha(ROOT/'results/order-constraints-v1/2026-12-02/delivery-verification.json')
    dep=read(DEPENDENCY/'installation.lock.json')
    for p,h in dep['files'].items():assert sha(DEPENDENCY/p)==h,p
    save(out/'plan.lock.json',dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),sources=sources,preserved=preserved,
        inputs_sha256=sha(out/'inputs.json'),dependency_path=DEPENDENCY.relative_to(ROOT).as_posix(),dependency=dep,
        python_executable=sys.executable,python_version=sys.version))
    return out
