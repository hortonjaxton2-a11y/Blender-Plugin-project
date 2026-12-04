"""Reuse frozen HC2 evaluators and artifact codec, without editing old stages."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/order-search-v1/2026-11-30'
sys.path.insert(0,str(ROOT/'experiments/hc2-smt-v1'))
import hs_support as hs
from hs_support import bs2,read,save,encode,decode,typed,equal,sha,key,solve,invoke
sys.path.insert(0,str(HERE))


def freeze(run_id,data):
    out=OUT/run_id;out.mkdir(parents=True,exist_ok=False);save(out/'inputs.json',data)
    previous=read(hs.OUT/'ordering/plan.lock.json');paths={ROOT/p for p in previous['sources']}
    paths.update(HERE.glob('*.py'));paths.add(HERE/'PROTOCOL.md');sources={}
    for path in sorted(paths):
        relative=path.relative_to(ROOT);target=out/'source-snapshot'/relative
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(path.read_bytes());sources[relative.as_posix()]=sha(path)
    preserved={**previous['preserved'],'results/hc2-smt-v1/2026-11-30/delivery-verification.json':sha(hs.OUT/'delivery-verification.json')}
    save(out/'plan.lock.json',dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),sources=sources,
         inputs_sha256=sha(out/'inputs.json'),preserved=preserved,dependency=previous['dependency']))
    return out
