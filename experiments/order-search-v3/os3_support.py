"""OS3 adapters; predecessor sources are imported without modifying them."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/order-search-v3/2026-12-01'
sys.path.insert(0,str(ROOT/'experiments/order-search-v2'))
import os2_support as previous
from os2_support import bs2,read,save,encode,decode,typed,equal,sha,key,solve,invoke,closure,final_contradiction,normalize,exact,total_orders
from staged import search as previous_search
from rules import evidence as previous_evidence,references
from reduce_cases import candidates
sys.path.insert(0,str(HERE))


def freeze(run_id,data):
    out=OUT/run_id;out.mkdir(parents=True,exist_ok=False);save(out/'inputs.json',data)
    prior=read(previous.OUT/'measured/plan.lock.json');paths={ROOT/p for p in prior['sources']}
    paths.update(HERE.glob('*.py'));paths.add(HERE/'PROTOCOL.md');sources={}
    for path in sorted(paths):
        rel=path.relative_to(ROOT);target=out/'source-snapshot'/rel;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(path.read_bytes());sources[rel.as_posix()]=sha(path)
    preserved={**prior['preserved'],'results/order-search-v2/2026-12-01/delivery-verification.json':sha(previous.OUT/'delivery-verification.json')}
    save(out/'plan.lock.json',dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),sources=sources,
        inputs_sha256=sha(out/'inputs.json'),preserved=preserved,dependency=prior['dependency']))
    return out
