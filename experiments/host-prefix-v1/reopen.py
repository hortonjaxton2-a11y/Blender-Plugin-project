"""Isolated readback following the raw-header audit failure; no experiment rerun."""
import argparse
from datetime import datetime,timezone,timedelta
import os
import subprocess

from evidence import ROOT,HERE,OUT,read,save,sha


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);args=parser.parse_args()
    source=OUT/'native';out=OUT/args.run_id;out.mkdir(parents=True,exist_ok=False)
    config=read(source/'inputs.json');sources={p.relative_to(ROOT).as_posix():sha(p) for p in [HERE/'reopen.py',HERE/'reopen_peer.py',HERE/'evidence.py',ROOT/'experiments/reuse-coordination-v1/host_client.py',ROOT/'experiments/semantic-v2/blender_client.py',ROOT/'experiments/semantic-v2/codec.py']}
    files={p.relative_to(ROOT).as_posix():sha(p) for p in source.glob('*/*/*.blend')}
    for name in sources:
        target=out/'source-snapshot'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
    save(out/'plan.lock.json',dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),sources=sources,blend_inputs=files,binaries=config['binaries']))
    runs=[]
    for binary in config['binaries']:
        from pathlib import Path
        path=Path(binary['path']);assert sha(path)==binary['sha256'];folder=out/path.parent.name;folder.mkdir()
        env=os.environ.copy()
        for key,name in [('BLENDER_USER_CONFIG','config'),('BLENDER_USER_SCRIPTS','scripts'),('BLENDER_USER_DATAFILES','datafiles')]:
            profile=folder/'profile'/name;profile.mkdir(parents=True);env[key]=str(profile.resolve())
        command=[str(path),'--background','--factory-startup','--python-exit-code','7','--python',str(HERE/'reopen_peer.py'),
                 '--','--source',str((source/path.parent.name).resolve()),'--output',str((folder/'summary.json').resolve())]
        with (folder/'blender.log').open('w',encoding='utf-8') as log:
            result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=env,cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=120)
        save(folder/'execution.json',dict(argv=command,exit_code=result.returncode))
        assert result.returncode==0,(path,result.returncode)
        summary=read(folder/'summary.json');assert summary['status']=='pass'
        runs.append(dict(version=summary['version'],files=summary['files'],exit_code=result.returncode))
        print('REOPENED',summary['version'],summary['files'],flush=True)
    assert all(sha(ROOT/name)==value for name,value in files.items())
    save(out/'summary.json',dict(status='pass',files=sum(r['files'] for r in runs),runs=runs,input_bytes_preserved=True))


if __name__=='__main__':main()
