"""Experiment plumbing; not imported by the independent SMT encoder."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/hc2-smt-v1/2026-11-30'
sys.path.insert(0,str(ROOT/'experiments/binding-semantics-v2'))
import runtime as bs2
sys.path.insert(0,str(HERE))
from encoding import assess as smt
from solver_env import z3
read,save,encode,decode,typed,equal,sha=bs2.read,bs2.save,bs2.encode,bs2.decode,bs2.typed,bs2.equal,bs2.sha


def key(q):return typed({k:q[k] for k in ('initial','history','proposals','edges')})
def solve(q,capture=False):return smt(q['initial'],q['history'],q['proposals'],q['edges'],capture)
def invoke(mode,q):
    if mode=='smt':return solve(q)
    return bs2.invoke(mode,bs2.factory(mode),q)


def freeze(run_id,inputs):
    out=OUT/run_id;out.mkdir(parents=True,exist_ok=False);save(out/'inputs.json',inputs)
    previous=read(bs2.OUT/'validated-fixed/plan.lock.json')
    paths={ROOT/name for name in previous['sources']}
    paths.update(HERE.glob('*.py'));paths.add(HERE/'PROTOCOL.md')
    sources={}
    for path in sorted(paths):
        relative=path.relative_to(ROOT);target=out/'source-snapshot'/relative
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(path.read_bytes());sources[relative.as_posix()]=sha(path)
    preserved=['results/binding-semantics-v2/2026-11-30/delivery-verification.json',
               'results/incremental-baselines-v1/2026-11-27/delivery-verification.json',
               'results/component-reuse-v1/2026-11-27/delivery-verification.json',
               'results/host-prefix-v1/2026-11-26/delivery-verification.json','dist/CoDesign-0.1.0.zip']
    dependency=ROOT/'tools/research-smt/wheels/z3_solver-4.15.4.0-py3-none-win_amd64.whl'
    save(out/'plan.lock.json',dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
         sources=sources,inputs_sha256=sha(out/'inputs.json'),preserved={p:sha(ROOT/p) for p in preserved},
         dependency=dict(path=dependency.relative_to(ROOT).as_posix(),sha256=sha(dependency),version=z3.get_version_string())))
    return out
