"""Private OC1 coordinator; unchanged native TCP clients and per-version readback."""
from copy import deepcopy
import os
import subprocess

from oc_support import ROOT,OUT,HERE,bs2,read,save,sha,freeze,exact,solve,equal
from oc_rules import search
from oc_cases import manual

base=bs2.load('experiments/joint-entry-v1/host.py','oc1_base_host')
calls=[]


def make_plan(initial,history,proposals,cache=None,epoch='experiment'):
    q=dict(initial=initial,history=history,proposals=proposals,edges=base.planner.fixed_past(history,proposals),epoch=epoch)
    a=search(q,'c7',True);b=search(q,'combined',True)
    assert all(a[k]==b[k] for k in ['status','min_edges','extra_edges'])
    calls.append(dict(query=deepcopy(q),baseline=a,candidate=b))
    if b['status']!='PLANNED':return b
    edges=q['edges']+b['extra_edges']
    return dict(b,mode='ORDERED' if b['extra_edges'] else 'DIRECT',edges=edges,order=base.planner.choose_order(history,proposals,edges))


def scenarios():
    selected={'two_necessary_edges_cycle':'fragment','two_different_assignments':'none',
        'binder_observation_cannot_repair_prefix':'none','causal_assignment_replaces':'reconnect',
        'same_assignments':'stale_ack','explicit_freeze_not_c9':'none','pair_can_coordinate':'reorder'}
    rows=[]
    for row in manual():
        if row['name'] not in selected:continue
        q=deepcopy(row['query']);assert not q['history'] and not q['edges']
        for e in q['proposals']:e['client']=dict(p='alice',q='bob',r='charlie')[e['client']]
        rows.append(dict(name=row['name'],initial=q['initial'],incoming=q['proposals'],fault=selected[row['name']],
            expected='COMMITTED' if row['expected']=='PLANNED' else 'ABORTED',mode=None))
    assert len(rows)==7
    return rows


base.protocol.make_plan=make_plan
base.harness.scenarios=scenarios


def main():
    assert read(OUT/'validated/summary.json')['status']=='pass'
    assert read(OUT/'measured/summary.json')['status']=='pass'
    data=scenarios();preflight=[]
    for c in data:
        q=dict(initial=c['initial'],history=[],proposals=c['incoming'],edges=[],epoch='oc1-host')
        ref=exact(q);r=search(q,'combined',True)
        assert (ref['status'],ref['min_edges'])==(r['status'],r['min_edges'])
        assert (ref['status']=='PLANNED')==(c['expected']=='COMMITTED')
        assert equal(solve(q),ref['attempts'][0]['result'])
        preflight.append(dict(name=c['name'],query=q,reference=ref,candidate=r))
    binaries=[]
    for b in base.harness.BINARIES:
        p=subprocess.run([str(b),'--version'],capture_output=True,text=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
        assert p.returncode==0 and p.stdout.startswith('Blender ')
        binaries.append(dict(path=str(b),sha256=sha(b),version=p.stdout))
    out=freeze('native',dict(scenarios=data,preflight=preflight,binaries=binaries,authority='combined',shadow='c7'))
    results=[]
    for b in base.harness.BINARIES:
        before=len(calls);r=base.harness.run_version(b,out/b.parent.name);invocations=calls[before:]
        assert len(invocations)==len(data)
        for c in invocations:
            ref=exact(c['query']);assert (ref['status'],ref['min_edges'])==(c['candidate']['status'],c['candidate']['min_edges'])
        save(out/b.parent.name/'planner-calls.json',invocations);results.append(r)
    files=list(out.glob('*/*/*.blend'));assert len(files)==42
    hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files};reopens=[]
    for b in base.harness.BINARIES:
        folder=out/b.parent.name;env=os.environ.copy()
        for k,name in [('BLENDER_USER_CONFIG','config'),('BLENDER_USER_SCRIPTS','scripts'),('BLENDER_USER_DATAFILES','datafiles')]:
            p=folder/'reopen-profile'/name;p.mkdir(parents=True);env[k]=str(p.resolve())
        cmd=[str(b),'--background','--factory-startup','--python-exit-code','7','--python',str(ROOT/'experiments/joint-entry-v1/reopen.py'),
             '--','--folder',str(folder.resolve()),'--inputs',str((out/'inputs.json').resolve())]
        with (folder/'reopen.log').open('w',encoding='utf-8') as log:
            p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=120,env=env,creationflags=subprocess.CREATE_NO_WINDOW)
        save(folder/'reopen-execution.json',dict(argv=cmd,exit_code=p.returncode));assert p.returncode==0
        reopens.append(read(folder/'reopen.json'))
    assert all(sha(ROOT/p)==h for p,h in hashes.items());save(out/'blend-hashes.json',hashes)
    from collections import Counter
    summary=dict(status='pass',versions=[r['versions'] for r in results],scenario_version_pairs=len(data)*len(results),client_checks=len(files),
        committed=sum(c['phase']=='COMMITTED' for r in results for c in r['cases']),aborted=sum(c['phase']=='ABORTED' for r in results for c in r['cases']),
        native_steps=sum(len(c['journal'])*3 for r in results for c in r['cases']),planner_calls=len(calls),
        certificates=dict(Counter((r['candidate']['certificate'] or {}).get('kind','none') for r in calls)),
        exit_codes=[r['exit_codes'] for r in results],reopened_files=sum(r['files'] for r in reopens),preserved_blend_bytes=True)
    save(out/'summary.json',summary);print(summary,flush=True)


if __name__=='__main__':main()
