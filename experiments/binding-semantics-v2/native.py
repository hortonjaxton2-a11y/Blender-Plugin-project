"""Reuse the isolated native harness with HC2 authority and a read-only PC1 shadow."""
import argparse
from contextlib import contextmanager
from copy import deepcopy
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from types import SimpleNamespace
from runtime import ROOT,HERE,OUT,load,read,save,encode,sha,equal,factory,invoke,independent,model,oracle
from run import freeze


@contextmanager
def aliases(values):
    previous={key:sys.modules.get(key) for key in values}
    sys.modules.update(values)
    try:yield
    finally:
        for key,value in previous.items():
            if value is None:sys.modules.pop(key,None)
            else:sys.modules[key]=value


common=load('experiments/protocol-reuse-v1/common.py','bs2_protocol_common')
cases=load('experiments/protocol-reuse-v1/cases.py','bs2_protocol_cases')
with aliases(dict(common=common,cases=cases)):
    legacy=load('experiments/protocol-reuse-v1/runtime.py','bs2_protocol_runtime')
legacy.engine=model
scenario_module=load('experiments/host-prefix-v1/scenarios.py','bs2_native_scenarios')
evidence=load('experiments/host-prefix-v1/evidence.py','bs2_native_evidence')


class Session(legacy.Session):
    def reset_cache(self):
        self.primary=factory('components_fresh')
        self.shadow=factory('prefix') if self.mode=='prefix' else None

    def invoke(self,site,initial,history,proposals,edges,epoch):
        q=dict(initial=initial,history=history,proposals=proposals,edges=edges,epoch=epoch);before=deepcopy(q)
        start=time.perf_counter_ns();result=invoke('components_fresh',self.primary,q)
        shadow=invoke('prefix',self.shadow,q) if self.mode=='prefix' else None
        if shadow is not None:assert equal(result,shadow)
        assert q==before
        record=dict(site=site,action=self.action,round_id=self.round_id,ns=time.perf_counter_ns()-start,
                    status=result['status'],hit=bool(shadow and shadow.get('cache_hit')),
                    reuse=shadow.get('reuse_kind','recompute') if shadow else 'recompute',
                    nodes=result['work']['nodes_evaluated'],query=before,result=deepcopy(result),
                    shadow=deepcopy(shadow),authority='components_fresh')
        self.calls.append(record)
        return result


def replay(initial,events):
    work=dict(nodes_evaluated=0,state_evaluations=0);state=oracle.hc.kernel.settle(initial,work);steps=[]
    for i,event in enumerate(events):
        state=oracle.hc.step(state,event,work)
        steps.append(dict(revision=i+1,event=deepcopy(event),state=deepcopy(state)))
    return steps


def check_calls(calls):
    for c in calls:
        ref=independent(c['query']);assert equal(ref,c['result'])
        if c['shadow'] is not None:assert equal(ref,c['shadow'])
        c['reference']=ref


with aliases(dict(evidence=evidence,scenarios=scenario_module,
                  prepare=SimpleNamespace(Session=Session,snapshot=legacy.snapshot,replay=replay,check_calls=check_calls))):
    host=load('experiments/host-prefix-v1/host_run.py','bs2_native_harness')


def make_fixtures():
    original=next(c for c in scenario_module.scenarios() if c['name']=='ordered_binding');fixtures=[]
    for name,freeze_value in [('binding_follow',False),('explicit_freeze',True)]:
        c=deepcopy(original);c['name']=name
        follow=scenario_module.event('next','b',base=4,client='charlie',x=2)
        if freeze_value:follow['writes']['a']=dict(expr=None,x=1)
        c['follow']=follow;c['second']=[follow];models={}
        for mode in scenario_module.MODES:
            rooms=[];history=c['history']
            with Session(mode,True) as s:
                for i,proposals in [(1,c['first']),(2,c['second'])]:
                    s.action=f'r{i}.initialize';room=s.new_round(c['initial'],history,'epoch:'+name,name+f':r{i}')
                    s.action=f'r{i}.collect'
                    for event in proposals:room.submit(event['client'],event)
                    for client in scenario_module.MEMBERS:room.seal(client,[e['id'] for e in proposals if e['client']==client])
                    assert room.phase=='PREPARED'
                    s.action=f'r{i}.ready'
                    for client in scenario_module.MEMBERS:room.ready(client,room.epoch,room.packet['digest'])
                    assert room.phase=='COMMITTED';history=room.history;rooms.append(deepcopy(legacy.snapshot(room)))
                check_calls(s.calls)
                assert (room.state['a']['x'],room.state['b']['x'],room.state['t']['x'],room.state['u']['x'])==((1,2,3,6) if freeze_value else (2,2,4,8))
                models[mode]=dict(rooms=rooms,calls=deepcopy(s.calls))
        assert encode(models['original']['rooms'])==encode(models['prefix']['rooms'])
        root=oracle.hc.kernel.settle(c['initial'],dict(nodes_evaluated=0,state_evaluations=0))
        fixtures.append(dict(case=c,root_state=root,bootstrap=replay(c['initial'],c['history']),models=models))
    return fixtures


def frozen(run_id,inputs):
    out=freeze(run_id,inputs);lock=read(out/'plan.lock.json')
    old=read(ROOT/'results/host-prefix-v1/2026-11-26/native/plan.lock.json')
    for name in old['sources']:
        target=out/'source-snapshot'/name;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes());lock['sources'][name]=sha(ROOT/name)
    save(out/'plan.lock.json',lock);return out


def main(action,run_id):
    assert read(OUT/'validated-fixed/summary.json')['status']=='pass'
    if action=='prepare':
        out=frozen(run_id,dict(protocol=(HERE/'HOST_PROTOCOL.md').read_text(encoding='utf-8')))
        try:
            fixtures=make_fixtures();save(out/'fixtures.json',fixtures)
            save(out/'summary.json',dict(status='pass',cases=2,calls=sum(len(m['calls']) for f in fixtures for m in f['models'].values())))
        except Exception as exc:
            save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc()));raise
    elif action=='run':
        prepared=OUT/'native-prepared';assert read(prepared/'summary.json')['status']=='pass'
        for name,value in read(prepared/'plan.lock.json')['sources'].items():assert sha(ROOT/name)==value,('changed after preflight',name)
        binaries=[]
        for p in host.BINARIES:
            version=subprocess.run([str(p),'--version'],capture_output=True,text=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
            assert version.returncode==0 and version.stdout.startswith('Blender ')
            binaries.append(dict(path=str(p),sha256=sha(p),version_output=version.stdout))
        out=frozen(run_id,dict(binaries=binaries,fixtures_sha256=sha(prepared/'fixtures.json'),authority='components_fresh',shadow='prefix'))
        try:
            results=[host.run_version(Path(b['path']),out/Path(b['path']).parent.name,read(prepared/'fixtures.json')) for b in binaries]
            sessions=[s for r in results for s in r['sessions']]
            summary=dict(status='pass',sessions=len(sessions),rounds=sum(len(s['rounds']) for s in sessions),
                         client_round_checks=sum(len(r['checks']) for s in sessions for r in s['rounds']),
                         classifier_calls=sum(len(s['calls']) for s in sessions),
                         shadow_calls=sum(c['shadow'] is not None for s in sessions for c in s['calls']),
                         prefix_shadow_hits=sum(c['reuse']=='prefix' for s in sessions for c in s['calls']),
                         processes=sum(len(r['exit_codes']) for r in results),
                         native_steps=sum(len(v) for s in sessions for r in s['rounds'] for v in r['native_steps'].values()),
                         scope='HC2 central authority, PC1 shadow only; localhost functional checks, no host performance claim')
            for b in binaries:
                clean=read(out/Path(b['path']).parent.name/'cleanup.json')
                assert not clean['forced_terminations'] and set(clean['exit_codes'].values())=={0}
            save(out/'summary.json',summary);print(encode(summary),flush=True)
        except Exception as exc:
            save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc()));raise
    else:
        source=OUT/'native';out=frozen(run_id,dict(source='native'));config=read(source/'inputs.json');runs=[]
        before={p.relative_to(ROOT).as_posix():sha(p) for p in source.glob('*/*/*.blend')}
        for b in config['binaries']:
            binary=Path(b['path']);assert sha(binary)==b['sha256'];folder=out/binary.parent.name;folder.mkdir()
            env=os.environ.copy()
            for key,name in [('BLENDER_USER_CONFIG','config'),('BLENDER_USER_SCRIPTS','scripts'),('BLENDER_USER_DATAFILES','datafiles')]:
                path=folder/'profile'/name;path.mkdir(parents=True);env[key]=str(path.resolve())
            command=[str(binary),'--background','--factory-startup','--python-exit-code','7','--python',str(host.HERE/'reopen_peer.py'),
                     '--','--source',str((source/binary.parent.name).resolve()),'--output',str((folder/'summary.json').resolve())]
            with (folder/'blender.log').open('w',encoding='utf-8') as log:
                result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=env,cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=120)
            save(folder/'execution.json',dict(argv=command,exit_code=result.returncode));assert result.returncode==0
            summary=read(folder/'summary.json');assert summary['status']=='pass';runs.append(dict(version=summary['version'],files=summary['files']))
        assert all(sha(ROOT/name)==value for name,value in before.items())
        save(out/'summary.json',dict(status='pass',runs=runs,files=len(before),bytes_preserved=True));print('READBACK_PASS',len(before),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','run','reopen']);p.add_argument('--run-id',required=True)
    a=p.parse_args();main(a.action,a.run_id)
