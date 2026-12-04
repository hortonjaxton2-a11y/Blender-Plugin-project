"""Frozen predecessor adapters and stage-local experiment artifacts."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/order-search-v2/2026-12-01'
sys.path.insert(0,str(ROOT/'experiments/order-search-v1'))
import os_support as old
from os_support import bs2,read,save,encode,decode,typed,equal,sha,key,solve,invoke
from search import search as old_search,closure,final_contradiction,normalize
from verification import exact,check_certificate,total_orders
sys.path.insert(0,str(HERE))


def freeze(run_id,data):
    out=OUT/run_id;out.mkdir(parents=True,exist_ok=False);save(out/'inputs.json',data)
    previous=read(old.OUT/'measured/plan.lock.json');paths={ROOT/p for p in previous['sources']}
    paths.update(HERE.glob('*.py'));paths.add(HERE/'PROTOCOL.md');sources={}
    for path in sorted(paths):
        rel=path.relative_to(ROOT);target=out/'source-snapshot'/rel;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(path.read_bytes());sources[rel.as_posix()]=sha(path)
    preserved={**previous['preserved'],'results/order-search-v1/2026-11-30/delivery-verification.json':sha(old.OUT/'delivery-verification.json')}
    peer=ROOT/'results/peer-compare-v1/2026-11-30/delivery-verification.json'
    if peer.exists():preserved[peer.relative_to(ROOT).as_posix()]=sha(peer)
    save(out/'plan.lock.json',dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),sources=sources,
        inputs_sha256=sha(out/'inputs.json'),preserved=preserved,dependency=previous['dependency']))
    return out
