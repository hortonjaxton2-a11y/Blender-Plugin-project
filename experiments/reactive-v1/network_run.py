"""Reuse the frozen transport/host harness with RR1 decision interfaces."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'experiments/semantic-v2'))
from codec import encode
from corpus import affine,case,node,op,select
import admission
import oracle

spec=importlib.util.spec_from_file_location('rr_transport',ROOT/'experiments/semantic-v2/network_run.py')
transport=importlib.util.module_from_spec(spec)
spec.loader.exec_module(transport)


def scenarios():
    summed={'a':node(),'b':node(),'t':node(expr=affine(('a',1),('b',1))),'z':node()}
    selected={'a':node(2),'b':node(3),'c':node(-1),'t':node(expr=select()),'z':node()}
    linked={'a':node(1),'t':node(expr=affine(('a',1))),'z':node()}
    pair={'a':node(),'b':node(1),'z':node()}
    rows=[
        ('rr_sum_inputs',summed,[op('a',x=1),op('b',x=1)],'SAFE','fragment'),
        ('rr_control_reactive',selected,[op('a',x=8),op('c',x=1)],'SAFE','normal'),
        ('rr_captured_freeze',linked,[op('t',expr=None),op('a',x=2)],'SAFE','reconnect'),
        ('rr_reordered_commits',summed,[op('a',x=2),op('b',x=3)],'SAFE','reorder'),
        ('rr_competing_values',pair,[op('a',x=1),op('a',x=2)],'CONFLICT','normal'),
        ('rr_requires_precedence',pair,[op('a',x=1),op('a',expr=affine(('b',1)))],'CONFLICT','normal'),
        ('rr_stale_context',pair,[dict(op('a',x=2),base=-1),op('b',x=3)],'UNKNOWN','normal'),
    ]
    records=[]
    for name,state,operations,label,schedule in rows:
        _,normalized=admission.prepare(state,[],operations)
        assert (_,normalized)==oracle.prepare(state,[],operations)
        records.append(dict(case(name,state,normalized,label),schedule=schedule))
    return records


class HostInterface:
    evaluate=staticmethod(admission.kernel.evaluate)
    new_work=staticmethod(admission.kernel.new_work)
    execute=staticmethod(admission.kernel.execute)
    assess=staticmethod(admission.assess)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--run-id',required=True)
    args=parser.parse_args()
    out=ROOT/'results/reactive-v1/2026-11-25'/args.run_id
    out.mkdir(parents=True,exist_ok=False)
    paths=[HERE/name for name in ['network_run.py','admission.py','oracle.py','CONTRACT.md']]
    paths.extend(ROOT/'experiments/semantic-v2'/name for name in ['network_run.py','blender_client.py','codec.py','reference.py','detector.py'])
    manifest=dict(contract='RR1 v1',scenarios=scenarios(),
                  sources={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
                  limits='Fixed two-proposal barrier, scripted generation capture, no automatic precedence scheduler, exact small integers')
    (out/'inputs.lock.json').write_text(encode(manifest)+'\n',encoding='utf-8')
    # Only this private imported harness is rebound; frozen SR2 files stay unchanged.
    transport.detector=HostInterface
    transport.reference=oracle
    transport.scenarios=scenarios
    results=[transport.run_version(binary,out/binary.parent.name) for binary in transport.BINARIES]
    summary=dict(status='pass',contract='RR1 v1',versions=[r['versions'] for r in results],
                 scenario_version_pairs=sum(len(r['cases']) for r in results),
                 host_checks=sum(len(r['cases'])*2 for r in results),limits=manifest['limits'])
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(encode(summary),flush=True)


if __name__=='__main__':
    main()
