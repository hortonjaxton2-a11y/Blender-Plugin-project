"""Two continuous native rounds, with server-only PC1 reuse and original control."""
import argparse
from copy import deepcopy
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import traceback

from evidence import ROOT,HERE,OUT,encode,decode,read,save,sha,freeze
from scenarios import MEMBERS,MODES
from prepare import Session,snapshot,replay,check_calls

BINARIES=[Path('D:/Blender/blender-4.5.15-windows-x64/blender.exe'),Path('D:/Blender/blender-5.2.3-windows-x64/blender.exe')]


def equivalent_room(room):
    result=deepcopy(room);result.pop('applied',None);return result


def run_version(binary,out,fixtures):
    out.mkdir(parents=True,exist_ok=False)
    listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(4);listener.settimeout(40)
    port=listener.getsockname()[1];clients={};processes={};logs={};trace=[];sessions=[];commands={}
    start=time.perf_counter_ns()
    def record(event,**data):
        trace.append(dict(event=event,t_ns=time.perf_counter_ns()-start,**deepcopy(data)))
    def accept():
        conn,_=listener.accept();conn.settimeout(40);reader=conn.makefile('rb');raw=reader.readline()
        assert raw,'empty handshake';hello=decode(raw)
        assert hello['type']=='hello' and hello['client'] in MEMBERS
        record('connect',hello=hello);return hello,(conn,reader)
    def send(client,message,fragment=False):
        data=(encode(message)+'\n').encode()
        if fragment:
            clients[client][0].sendall(data[:7]);time.sleep(.002);clients[client][0].sendall(data[7:])
        else:
            clients[client][0].sendall(data)
        record('send',client=client,message=message,fragmented=fragment)
    def receive(client):
        raw=clients[client][1].readline()
        if not raw:raise EOFError('peer disconnected while awaiting '+client)
        message=decode(raw);record('receive',client=client,message=message);return message
    def disconnect(client):
        conn,reader=clients.pop(client);conn.shutdown(socket.SHUT_RDWR);reader.close();conn.close()
        hello,pair=accept();assert hello['client']==client;clients[client]=pair;return hello
    try:
        for client in MEMBERS:
            directory=out/client;directory.mkdir();logs[client]=(directory/'blender.log').open('w',encoding='utf-8')
            env=os.environ.copy()
            for key,folder in [('BLENDER_USER_CONFIG','config'),('BLENDER_USER_SCRIPTS','scripts'),('BLENDER_USER_DATAFILES','datafiles')]:
                profile=directory/'profile'/folder;profile.mkdir(parents=True);env[key]=str(profile.resolve())
            command=[str(binary),'--background','--factory-startup','--python-exit-code','7','--python',str(HERE/'peer.py'),
                     '--','--port',str(port),'--client',client,'--output',str(directory.resolve())]
            commands[client]=dict(argv=command,profiles={k:env[k] for k in ['BLENDER_USER_CONFIG','BLENDER_USER_SCRIPTS','BLENDER_USER_DATAFILES']})
            processes[client]=subprocess.Popen(command,stdout=logs[client],stderr=subprocess.STDOUT,env=env,cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW)
        versions={}
        for _ in MEMBERS:
            hello,pair=accept();assert hello['resume'] is None and hello['client'] not in clients
            clients[hello['client']]=pair;versions[hello['client']]=hello['version']
        for mode in MODES:
            for fixture in fixtures:
                case=fixture['case'];name=case['name'];epoch='epoch:'+name;label=mode+'-'+name
                with Session(mode,True) as session:
                    for client in MEMBERS:
                        send(client,dict(type='start',session=label,epoch=epoch,scenario=name,
                                         root_state=fixture['root_state'],bootstrap=fixture['bootstrap']),name=='affine_delivery')
                    started={client:receive(client) for client in MEMBERS}
                    for client,message in started.items():
                        assert message['type']=='started' and message['revision']==2 and message['history']==case['history']
                        assert len(message['steps'])==2
                        for native,expected in zip(message['steps'],fixture['bootstrap']):
                            assert native['event']==expected['event'] and native['revision']==expected['revision']
                            assert native['actual']=={k:float(row['x']) for k,row in expected['state'].items()}
                    history=case['history'];rounds=[]
                    for index in [1,2]:
                        if index==2 and name=='cache_loss':session.reset_cache()
                        session.action=f'r{index}.initialize'
                        room=session.new_round(case['initial'],history,epoch,name+f':r{index}')
                        proposals=case['first'] if index==1 else case['second']
                        for client in MEMBERS:
                            new=([e for e in proposals if e['client']==client] if index==1 or name not in {'timeout_retry','frozen_late'} else [])
                            send(client,dict(type='begin_round',round_id=room.round_id,epoch=epoch,base_revision=room.base_revision,
                                             history=history,state=room.state,operations=new),name=='affine_delivery')
                        duplicates=invalid_ready=0
                        session.action=f'r{index}.collect'
                        for client in MEMBERS:
                            while True:
                                message=receive(client)
                                if message['type']=='seal':
                                    assert message['ids']==[e['id'] for e in proposals if e['client']==client]
                                    send(client,dict(type='seal_result',result=room.seal(client,message['ids'])));break
                                assert message['type']=='proposal' and message['event'] in proposals
                                assert message['event']['client']==client
                                response=room.submit(client,message['event']);duplicates+=response['status']=='DUPLICATE'
                                send(client,dict(type='receipt',result=response))
                        assert room.phase=='PREPARED',(name,index,room.reason)
                        packet=room.prepare_message()
                        if name=='frozen_late' and index==1:
                            send('charlie',dict(type='capture_later',event=case['follow']))
                        for client in MEMBERS:send(client,packet,name=='affine_delivery')
                        session.action=f'r{index}.ready'
                        for client in MEMBERS:
                            while True:
                                message=receive(client)
                                if message['type']=='proposal':
                                    assert name=='frozen_late' and index==1 and client=='charlie' and message['event']==case['follow']
                                    response=room.submit(client,message['event']);assert response['status']=='DEFER_NEXT_ROUND'
                                    send(client,dict(type='receipt',result=response));continue
                                if message['type']=='not_ready':
                                    assert name=='timeout_retry' and index==1 and client=='charlie';break
                                assert message['type']=='ready'
                                response=room.ready(client,message['epoch'],message['digest'])
                                invalid_ready+=response['status']=='INVALID_ACK'
                                send(client,dict(type='ready_result',result=response))
                                if response['status']!='INVALID_ACK':break
                        if name=='timeout_retry' and index==1:
                            assert room.phase=='PREPARED' and not room.journal
                            room.abort('injected prepare timeout')
                        assert room.phase==(case['expected_first'] if index==1 else 'COMMITTED')
                        if name=='affine_delivery' and index==2:assert invalid_ready==1
                        expected_steps=replay(case['initial'],room.history)
                        for commit in room.journal:assert commit['state']==expected_steps[commit['revision']-1]['state']
                        native_steps={client:[] for client in MEMBERS};reconnection=None
                        def native_step(client,message):
                            assert message['type']=='step_applied'
                            observed=message['record'];expected=next(item for item in room.journal if item['revision']==observed['revision'])
                            assert observed['event']==expected['event']
                            assert observed['actual']=={k:float(row['x']) for k,row in expected['state'].items()}
                            assert observed['revision'] not in [row['revision'] for row in native_steps[client]]
                            native_steps[client].append(observed)
                        if room.phase=='COMMITTED':
                            # A genuine duplicate READY crosses TCP; it does not append a second commit.
                            calls_before=len(session.calls);saved_history=deepcopy(room.history)
                            send('alice',dict(type='repeat_ready'));message=receive('alice');assert message['type']=='ready'
                            response=room.ready('alice',message['epoch'],message['digest'])
                            assert response['status']=='ALREADY_COMMITTED' and room.history==saved_history and len(session.calls)==calls_before
                            send('alice',dict(type='ready_result',result=response))
                            partial=name=='local_chain_reconnect' and index==1
                            if partial:
                                send('bob',room.journal[0]);native_step('bob',receive('bob'))
                                hello=disconnect('bob');assert hello['resume']['revision']==3 and hello['resume']['pending']=={}
                                assert hello['resume']['epoch']==epoch and hello['resume']['round_id']==room.round_id
                                replay_result=room.resume('bob',epoch,3);assert [m['revision'] for m in replay_result['commits']]==[4]
                                send('bob',dict(type='replay',result=replay_result));reconnection=dict(hello=hello,result=replay_result)
                            for client in MEMBERS:
                                if partial and client=='bob':continue
                                messages=list(reversed(room.journal))+[room.journal[0]] if name in {'affine_delivery','branch_control'} else room.journal
                                for message in messages:send(client,message,name=='affine_delivery')
                            for client in MEMBERS:
                                while True:
                                    message=receive(client)
                                    if message['type']=='step_applied':native_step(client,message);continue
                                    assert message['type']=='applied'
                                    response=room.acknowledge_applied(client,message['epoch'],message['digest'],message['revision'])
                                    assert response['status']=='APPLIED';break
                                assert [r['revision'] for r in native_steps[client]]==list(range(room.base_revision+1,len(room.history)+1))
                            if partial:
                                message=receive('bob');assert message['type']=='replayed' and message['revision']==4
                            assert room.applied_members==set(MEMBERS)
                        else:
                            for client in MEMBERS:send(client,dict(type='abort',state=room.state,revision=len(room.history)))
                        accepted={e['id'] for e in room.history}
                        pending={client:{key:e for key,e in room.requests.items() if key not in accepted and e['client']==client} for client in MEMBERS}
                        for client in MEMBERS:
                            send(client,dict(type='check',index=index,phase=room.phase,revision=len(room.history),
                                             history=room.history,state=room.state,pending=pending[client]))
                        checks={client:receive(client) for client in MEMBERS}
                        for client,message in checks.items():
                            assert message['type']=='checked' and message['record']['pending']==pending[client]
                            assert message['record']['actual']=={key:float(row['x']) for key,row in room.state.items()}
                            assert message['record']['object_ids']==started[client]['steps'][0]['object_ids']
                            if name in {'affine_delivery','branch_control'}:assert message['record']['duplicates']==1
                        if name=='frozen_late' and index==1:
                            assert room.state['t']['x']==3 and pending['charlie']['next']['writes']['t']['x']==0
                            hello=disconnect('charlie')
                            assert hello['resume']==dict(epoch=epoch,round_id=room.round_id,revision=4,pending=pending['charlie'])
                            replay_result=room.resume('charlie',epoch,4);assert not replay_result['commits']
                            send('charlie',dict(type='replay',result=replay_result))
                            resumed=receive('charlie');assert resumed['type']=='replayed' and resumed['pending']==pending['charlie']
                            reconnection=dict(hello=hello,result=replay_result)
                        observed_room=deepcopy(snapshot(room))
                        assert encode(equivalent_room(observed_room))==encode(equivalent_room(fixture['models'][mode]['rooms'][index-1]))
                        rounds.append(dict(index=index,room=observed_room,native_steps=native_steps,checks=checks,
                                           duplicate_proposals=duplicates,invalid_ready=invalid_ready,reconnection=reconnection))
                        history=room.history
                    check_calls(session.calls)
                    model_calls=fixture['models'][mode]['calls']
                    assert encode([dict(site=c['site'],query=c['query']) for c in session.calls])==encode([dict(site=c['site'],query=c['query']) for c in model_calls])
                    assert [c['reuse'] for c in session.calls]==[c['reuse'] for c in model_calls]
                    for client in MEMBERS:send(client,dict(type='end_case'))
                    for client in MEMBERS:
                        message=receive(client);assert message['type']=='ended' and message['revision']==len(history)
                    sessions.append(dict(name=name,mode=mode,started=started,rounds=rounds,calls=deepcopy(session.calls)))
                print(binary.parent.name,mode,name,'TWO_ROUND_NATIVE_OK',flush=True)
        for fixture in fixtures:
            pair=[s for s in sessions if s['name']==fixture['case']['name']]
            assert len(pair)==2
            assert encode([r['room'] for r in pair[0]['rounds']])==encode([r['room'] for r in pair[1]['rounds']])
        for client in MEMBERS:send(client,dict(type='finish'))
        exits={client:p.wait(timeout=40) for client,p in processes.items()};assert set(exits.values())=={0},exits
        for client in MEMBERS:assert read(out/client/'result.json')['status']=='pass'
        result=dict(status='pass',binary=str(binary),binary_sha256=sha(binary),versions=versions,exit_codes=exits,
                    commands=commands,sessions=sessions,scope='Native integer driver operations over localhost TCP; controlled application scheduling')
        save(out/'summary.json',result);return result
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc(),completed=len(sessions)));raise
    finally:
        listener.close()
        for conn,reader in clients.values():
            try:conn.shutdown(socket.SHUT_RDWR)
            except OSError:pass
            reader.close();conn.close()
        forced=[]
        for client,p in processes.items():
            if p.poll() is None:
                forced.append(client);p.terminate();p.wait(timeout=10)
        for log in logs.values():log.close()
        probe=socket.socket();probe.settimeout(1);code=probe.connect_ex(('127.0.0.1',port));probe.close()
        save(out/'cleanup.json',dict(port=port,listener_connect_code=code,listener_closed=code!=0,
                                    forced_terminations=forced,exit_codes={client:p.poll() for client,p in processes.items()}))
        save(out/'trace.json',trace)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);parser.add_argument('--preflight',default='prepared');args=parser.parse_args()
    previous=OUT/args.preflight;assert read(previous/'summary.json')['status']=='pass'
    for name,value in read(previous/'plan.lock.json')['sources'].items():assert sha(ROOT/name)==value,(name,'changed since preflight')
    binaries=[]
    for binary in BINARIES:
        result=subprocess.run([str(binary),'--version'],capture_output=True,text=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
        assert result.returncode==0 and result.stdout.startswith('Blender ')
        binaries.append(dict(path=str(binary),sha256=sha(binary),version_output=result.stdout))
    fixtures=read(previous/'fixtures.json')
    out=freeze(args.run_id,dict(preflight=args.preflight,fixtures_sha256=sha(previous/'fixtures.json'),binaries=binaries,modes=MODES,members=MEMBERS))
    try:
        results=[run_version(binary,out/binary.parent.name,fixtures) for binary in BINARIES]
        sessions=[s for result in results for s in result['sessions']]
        summary=dict(status='pass',scenario_mode_version_pairs=len(sessions),rounds=sum(len(s['rounds']) for s in sessions),
                     client_round_checks=sum(len(r['checks']) for s in sessions for r in s['rounds']),
                     bootstrap_native_steps=sum(len(m['steps']) for s in sessions for m in s['started'].values()),
                     committed_native_steps=sum(len(v) for s in sessions for r in s['rounds'] for v in r['native_steps'].values()),
                     classifier_calls=sum(len(s['calls']) for s in sessions),prefix_hits=sum(c['reuse']=='prefix' for s in sessions for c in s['calls']),
                     reconnects=sum(r['reconnection'] is not None for s in sessions for r in s['rounds']),
                     processes=sum(len(result['exit_codes']) for result in results),
                     scope='Two persistent editing rounds; small integer native drivers; no performance or novelty claim')
        for binary in BINARIES:
            clean=read(out/binary.parent.name/'cleanup.json');assert clean['listener_closed'] and not clean['forced_terminations'] and set(clean['exit_codes'].values())=={0}
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc()));raise


if __name__=='__main__':
    main()
