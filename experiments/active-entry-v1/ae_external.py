"""WSL-only health check of the fixed author executable, without rebuilding."""
from pathlib import Path
from hashlib import sha256
import importlib.util
import json
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'results/active-entry-v1/2026-12-03/external'
SOURCE=ROOT/'experiments/servois2-bridge-v1'
sys.path.insert(0,str(SOURCE))
spec=importlib.util.spec_from_file_location('ae1_external_executor',SOURCE/'execute.py')
runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)


def main():
    receipt=json.loads((ROOT/'results/servois2-bridge-v1/2026-12-02/delivery-verification.json').read_text(encoding='utf-8'))
    selected=[SOURCE/name for name in ['execute.py','bridge.py','sv_cases.py']]
    for p in selected:
        rel=p.relative_to(ROOT).as_posix();assert sha256(p.read_bytes()).hexdigest()==receipt['artifacts'][rel],rel
    runtime_record=ROOT/'results/servois2-bridge-v1/2026-12-02/runtime-verification.json'
    assert sha256(runtime_record.read_bytes()).hexdigest()==receipt['artifacts'][runtime_record.relative_to(ROOT).as_posix()]
    runtime=json.loads(runtime_record.read_text())
    for relative,digest in runtime['executable_and_linked_hashes'].items():
        path=Path(relative) if relative.startswith('/') else ROOT/'tools/servois2-runtime-v1'/relative
        assert sha256(path.read_bytes()).hexdigest()==digest,str(path)
    selected.append(ROOT/'tools/servois2-runtime-v1/build/servois2/src/_build/default/run.exe')
    runner.RESULTS=OUT;runner.smoke('author-health')
    record=dict(status='pass',scope='repeated author smoke only; no new HC2 cases or multievent mapping',
        verified={p.relative_to(ROOT).as_posix():sha256(p.read_bytes()).hexdigest() for p in selected},
        wrapper_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),python=sys.version,
        executable_and_linked_hashes=runtime['executable_and_linked_hashes'])
    runner.save(OUT/'author-health/recovery.json',record)


if __name__=='__main__':main()
