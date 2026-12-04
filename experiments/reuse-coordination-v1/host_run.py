"""Three isolated native peers on localhost; execute each committed operation."""
import argparse
from copy import deepcopy
import hashlib
import os
from pathlib import Path
import socket
import subprocess
import time
import traceback

from records import ROOT,HERE,decode,encode,freeze,save
from protocol import Round
from evidence_cache import EvidenceCache
from host_cases import MEMBERS,scenarios
import reference

BINARIES=[Path('D:/Blender/blender-4.5.15-windows-x64/blender.exe'),Path('D:/Blender/blender-5.2.3-windows-x64/blender.exe')]


def run_version(binary,out):
    out.mkdir(parents=True,exist_ok=False)
    listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(4);listener.settimeout(30)
    port=listener.getsockname()[1]
    clients={};processes={};logs={};trace=[];checked_cases=[];start=time.perf_counter_ns()
    def record(event,**values):
        trace.append(dict(event=event,t_ns=time.perf_counter_ns()-start,**deepcopy(values)))
    def accept():
        sock,_=listener.accept();sock.settimeout(30);reader=sock.makefile('rb');hello=decode(reader.readline())
        assert hello['type']=='hello' and hello['client'] in MEMBERS
        record('connect',hello=hello)
        return hello,(sock,reader)
    def send(client,message,fragment=False):
        data=(encode(message)+'\n').encode()
        if fragment:
            clients[client][0].sendall(data[:7]);time.sleep(.002);clients[client][0].sendall(data[7:])
        else:
            clients[client][0].sendall(data)
        record('send',client=client,message=message,fragmented=fragment)
    def receive(client):
        raw=clients[client][1].readline()
        if not raw:
            raise EOFError('disconnected while awaiting '+client)
        message=decode(raw);record('receive',client=client,message=message);return message
    try:
        for client in MEMBERS:
            directory=out/client;directory.mkdir()
            logs[client]=(directory/'blender.log').open('w',encoding='utf-8')
            environment=os.environ.copy()
            for key,folder in [('BLENDER_USER_CONFIG','config'),('BLENDER_USER_SCRIPTS','scripts'),('BLENDER_USER_DATAFILES','datafiles')]:
                profile=directory/'profile'/folder;profile.mkdir(parents=True)
                environment[key]=str(profile.resolve())
            command=[str(binary),'--background','--factory-startup','--python-exit-code','7','--python',str(HERE/'host_client.py'),
                     '--','--port',str(port),'--client',client,'--output',str(directory)]
            processes[client]=subprocess.Popen(command,stdout=logs[client],stderr=subprocess.STDOUT,env=environment,cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW)
        for _ in MEMBERS:
            hello,connection=accept();assert hello['resume'] is None and hello['client'] not in clients
            clients[hello['client']]=connection
        cache=EvidenceCache()
        for case in scenarios():
            room=Round(case['initial'],[],MEMBERS,binary.parent.name+':'+case['name'],case['name'],cache)
            for client in MEMBERS:
                send(client,dict(type='init',name=case['name'],epoch=room.epoch,base_revision=0,state=room.state,
                                 operations=[e for e in case['incoming'] if e['client']==client],fault=case['fault'],
                                 late=case.get('late') if client=='alice' else None),case['fault']=='fragment')
            duplicates=0;invalid_ready=0
            for client in MEMBERS:
                while True:
                    message=receive(client)
                    if message['type']=='seal':
                        reply=room.seal(client,message['ids']);send(client,dict(type='seal_result',result=reply));break
                    assert message['type']=='proposal'
                    assert message['event'] in case['incoming']
                    reply=room.submit(client,message['event'])
                    duplicates+=reply['status']=='DUPLICATE'
                    send(client,dict(type='receipt',result=reply))
            if room.phase=='PREPARED':
                packet=room.prepare_message()
                proof=reference.assess(case['initial'],[],case['incoming'],packet['edges'])
                assert proof['status']=='SAFE' and proof['state']==packet['final_state']
                for client in MEMBERS:
                    send(client,packet)
                for client in MEMBERS:
                    while True:
                        message=receive(client)
                        if message['type']=='proposal':
                            assert case['fault']=='late' and message['event']==case['late']
                            reply=room.submit(client,message['event']);assert reply['status']=='DEFER_NEXT_ROUND'
                            send(client,dict(type='receipt',result=reply));continue
                        if message['type']=='not_ready':
                            assert case['fault']=='timeout' and client=='charlie';break
                        assert message['type']=='ready'
                        reply=room.ready(client,message['epoch'],message['digest'])
                        invalid_ready+=reply['status']=='INVALID_ACK'
                        send(client,dict(type='ready_result',result=reply))
                        if reply['status']!='INVALID_ACK':
                            break
                if case['fault']=='timeout':
                    assert room.phase=='PREPARED' and not room.journal
                    time.sleep(.02)
                    room.abort('injected prepare timeout with one READY withheld')
            assert room.phase==case['expected'],(case['name'],room.phase,room.reason)
            if case['mode'] is not None:
                assert room.plan['mode']==case['mode']
            if room.phase=='COMMITTED':
                # Independent sequential replay verifies the state carried in every published step.
                state=reference.hc.kernel.settle(case['initial'],dict(nodes_evaluated=0,state_evaluations=0))
                for commit in room.journal:
                    state=reference.hc.step(state,commit['event'],dict(nodes_evaluated=0,state_evaluations=0))
                    assert state==commit['state']
                if case['fault']=='reconnect':
                    sock,reader=clients.pop('bob');sock.shutdown(socket.SHUT_RDWR);reader.close();sock.close()
                    hello,connection=accept();assert hello['client']=='bob' and hello['resume']['revision']==0
                    clients['bob']=connection
                    send('bob',dict(type='replay',result=room.resume('bob',hello['resume']['epoch'],hello['resume']['revision'])))
                for client in MEMBERS:
                    if case['fault']=='reconnect' and client=='bob':
                        continue
                    commits=list(reversed(room.journal))+[room.journal[0]] if case['fault']=='reorder' else room.journal
                    for commit in commits:
                        send(client,commit,case['fault']=='fragment')
                for client in MEMBERS:
                    message=receive(client);assert message['type']=='applied'
                    ack=room.acknowledge_applied(client,message['epoch'],message['digest'],message['revision'])
                    assert ack['status']=='APPLIED'
                assert room.applied_members==set(MEMBERS)
            else:
                for client in MEMBERS:
                    send(client,dict(type='abort',state=room.state,reason=room.reason))
            accepted={e['id'] for e in room.history}
            for client in MEMBERS:
                retained=sorted(name for name,e in room.requests.items() if e['client']==client and name not in accepted)
                send(client,dict(type='check',phase=room.phase,state=room.state,revision=len(room.history),retained_ids=retained))
            checks={client:receive(client) for client in MEMBERS}
            assert all(r['type']=='checked' for r in checks.values())
            assert checks['alice']['actual']==checks['bob']['actual']==checks['charlie']['actual']
            if case['fault']=='reorder':
                assert all(r['applied']==[1,2] and r['duplicates']==1 for r in checks.values())
            if case['fault']=='stale_ack':
                assert invalid_ready==1
            checked_cases.append(dict(name=case['name'],fault=case['fault'],phase=room.phase,plan=room.plan,
                                      duplicate_proposals_ignored=duplicates,invalid_ready_rejected=invalid_ready,
                                      journal=room.journal,clients=checks,retained=room.requests,deferred=room.deferred))
            print(binary.parent.name,case['name'],room.phase,'NATIVE_PROTOCOL_OK',flush=True)
        for client in MEMBERS:
            send(client,dict(type='finish'))
        exits={client:process.wait(timeout=30) for client,process in processes.items()}
        assert set(exits.values())=={0},exits
        versions={client:decode((out/client/'result.json').read_text(encoding='utf-8'))['version'] for client in MEMBERS}
        result=dict(status='pass',binary=str(binary),binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),versions=versions,
                    cases=checked_cases,exit_codes=exits,transport='localhost TCP; explicit application-level failure injection')
        save(out/'summary.json',result);return result
    except Exception:
        (out/'error.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
    finally:
        save(out/'trace.json',trace)
        listener.close()
        for sock,reader in clients.values():
            reader.close();sock.close()
        for process in processes.values():
            if process.poll() is None:
                process.terminate();process.wait(timeout=10)
        for log in logs.values():
            log.close()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);args=parser.parse_args()
    out=freeze(args.run_id,dict(members=MEMBERS,scenarios=scenarios(),binaries=[str(p) for p in BINARIES],
                scope='Native Blender scripted preview, prepare barrier, ordered steps and replay; fixed membership, small integers, in-memory server'))
    results=[run_version(binary,out/binary.parent.name) for binary in BINARIES]
    summary=dict(status='pass',versions=[r['versions'] for r in results],scenario_version_pairs=sum(len(r['cases']) for r in results),
                 client_checks=sum(len(r['cases'])*len(MEMBERS) for r in results),
                 native_committed_steps=sum(len(c['journal'])*len(MEMBERS) for r in results for c in r['cases']),
                 committed_scenario_version_pairs=sum(c['phase']=='COMMITTED' for r in results for c in r['cases']),
                 aborted_scenario_version_pairs=sum(c['phase']=='ABORTED' for r in results for c in r['cases']))
    save(out/'summary.json',summary);print(encode(summary),flush=True)


if __name__=='__main__':
    main()
