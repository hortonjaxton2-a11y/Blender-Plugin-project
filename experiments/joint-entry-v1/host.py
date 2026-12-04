"""Private HC2/C7 adapter of the existing three-peer TCP mechanism test."""
from contextlib import contextmanager
from copy import deepcopy
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

from joint import ROOT, search
from je_cases import manual
from os4_support import bs2, read, save, sha, exact, solve, equal, key

HERE = Path(__file__).resolve().parent
MEMBERS = ['alice', 'bob', 'charlie']
load = bs2.load
runner = load('experiments/joint-entry-v1/run.py', 'je1_runner')
OUT, freeze = runner.OUT, runner.freeze
assert OUT == ROOT/'results/joint-entry-v1/2026-12-01'


@contextmanager
def aliases(values):
    previous = {k:sys.modules.get(k) for k in values}; sys.modules.update(values)
    try: yield
    finally:
        for k,v in previous.items():
            if v is None: sys.modules.pop(k,None)
            else: sys.modules[k]=v


records_module = load('experiments/reuse-coordination-v1/records.py','je1_records')
planner = load('experiments/reuse-coordination-v1/planner.py','je1_planner'); planner.engine=bs2.model
protocol = load('experiments/reuse-coordination-v1/protocol.py','je1_protocol'); protocol.engine=bs2.model
plan_calls = []


def make_plan(initial,history,proposals,cache=None,epoch='experiment'):
    q=dict(initial=initial,history=history,proposals=proposals,edges=planner.fixed_past(history,proposals),epoch=epoch)
    a=search(q,'c6',True); b=search(q,'c7',True)
    assert all(a[k]==b[k] for k in ['status','min_edges','extra_edges'])
    plan_calls.append(dict(query=deepcopy(q),baseline=a,candidate=b))
    if b['status']!='PLANNED':return b
    edges=q['edges']+b['extra_edges']
    return dict(b, mode='ORDERED' if b['extra_edges'] else 'DIRECT',edges=edges,
                order=planner.choose_order(history,proposals,edges))


protocol.make_plan=make_plan


def scenarios():
    selected={'sum_unreachable_mixed':'fragment','sum_before_vector':'reconnect','sum_after_vector':'none',
              'control_correlated_threshold':'none','control_reachable_threshold':'stale_ack','explicit_freeze':'none'}
    result=[]
    for row in manual():
        if row['name'] not in selected:continue
        q=deepcopy(row['query']);assert not q['history']
        for e in q['proposals']:e['client']=dict(p='alice',q='bob',r='charlie')[e['client']]
        result.append(dict(name=row['name'],initial=q['initial'],incoming=q['proposals'],fault=selected[row['name']],
                           expected='COMMITTED' if row['expected']=='PLANNED' else 'ABORTED',mode=None))
    assert len(result)==6
    return result


with aliases(dict(records=records_module,protocol=protocol,host_cases=SimpleNamespace(MEMBERS=MEMBERS,scenarios=scenarios),
                  reference=SimpleNamespace(assess=bs2.oracle.assess,hc=bs2.oracle.hc))):
    harness=load('experiments/reuse-coordination-v1/host_run.py','je1_native_harness')


def main():
    assert read(OUT/'validated-final/summary.json')['status']=='pass'
    assert read(OUT/'measured/summary.json')['status']=='pass'
    data=scenarios(); preflight=[]
    for c in data:
        q=dict(initial=c['initial'],history=[],proposals=c['incoming'],edges=[],epoch='host-preflight')
        r=exact(q); candidate=search(q,'c7',True)
        assert (candidate['status'],candidate['min_edges'])==(r['status'],r['min_edges'])
        assert (r['status']=='PLANNED')==(c['expected']=='COMMITTED')
        assert equal(solve(q),r['attempts'][0]['result'])
        preflight.append(dict(name=c['name'],query=q,reference=r,candidate=candidate))
    binaries=[]
    for b in harness.BINARIES:
        p=subprocess.run([str(b),'--version'],capture_output=True,text=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
        assert p.returncode==0 and p.stdout.startswith('Blender ')
        binaries.append(dict(path=str(b),sha256=sha(b),version=p.stdout))
    out=freeze('native',dict(scenarios=data,preflight=preflight,binaries=binaries,authority='c7',shadow='c6'))
    extra=[HERE/'HOST_PROTOCOL.md']+[ROOT/'experiments/reuse-coordination-v1'/p for p in ['host_run.py','host_client.py','host_cases.py','records.py','protocol.py','planner.py']]
    extra.append(ROOT/'experiments/semantic-v2/blender_client.py')
    lock=read(out/'plan.lock.json')
    for p in extra:
        rel=p.relative_to(ROOT); target=out/'source-snapshot'/rel;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(p.read_bytes());lock['sources'][rel.as_posix()]=sha(p)
    save(out/'plan.lock.json',lock)
    results=[]
    for b in harness.BINARIES:
        before=len(plan_calls); r=harness.run_version(b,out/b.parent.name)
        calls=plan_calls[before:]
        assert len(calls)==6
        for c in calls:
            ref=exact(c['query']);assert (ref['status'],ref['min_edges'])==(c['candidate']['status'],c['candidate']['min_edges'])
        save(out/b.parent.name/'planner-calls.json',calls);results.append(r)
    files=list(out.glob('*/*/*.blend'));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files};reopens=[]
    assert len(files)==36
    for b in harness.BINARIES:
        folder=out/b.parent.name;env=os.environ.copy()
        for k,name in [('BLENDER_USER_CONFIG','config'),('BLENDER_USER_SCRIPTS','scripts'),('BLENDER_USER_DATAFILES','datafiles')]:
            p=folder/'reopen-profile'/name;p.mkdir(parents=True);env[k]=str(p.resolve())
        cmd=[str(b),'--background','--factory-startup','--python-exit-code','7','--python',str(HERE/'reopen.py'),
             '--','--folder',str(folder.resolve()),'--inputs',str((out/'inputs.json').resolve())]
        with (folder/'reopen.log').open('w',encoding='utf-8') as log:
            p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=120,env=env,creationflags=subprocess.CREATE_NO_WINDOW)
        save(folder/'reopen-execution.json',dict(argv=cmd,exit_code=p.returncode));assert p.returncode==0
        reopens.append(read(folder/'reopen.json'))
    assert all(sha(ROOT/p)==h for p,h in hashes.items())
    save(out/'blend-hashes.json',hashes)
    summary=dict(status='pass',versions=[r['versions'] for r in results],scenario_version_pairs=12,client_checks=36,
        committed=sum(c['phase']=='COMMITTED' for r in results for c in r['cases']),aborted=sum(c['phase']=='ABORTED' for r in results for c in r['cases']),
        native_steps=sum(len(c['journal'])*3 for r in results for c in r['cases']),planner_calls=len(plan_calls),
        joint_exclusions=sum((r['candidate']['certificate'] or {}).get('kind')=='joint_atomic_entry_exclusion' for r in plan_calls),
        exit_codes=[r['exit_codes'] for r in results],reopened_files=sum(r['files'] for r in reopens),preserved_blend_bytes=True)
    save(out/'summary.json',summary);print(summary,flush=True)


if __name__=='__main__':main()
