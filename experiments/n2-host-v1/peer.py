"""Native peer with committed state and pending envelopes retained across rounds."""
import argparse
from copy import deepcopy
import importlib.util
from pathlib import Path
import socket
import sys
import traceback

import bpy

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'experiments/host-prefix-v1'))
from evidence import ROOT,encode,decode,digest,save

spec=importlib.util.spec_from_file_location('frozen_native_peer',ROOT/'experiments/reuse-coordination-v1/host_client.py')
adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter)
native=adapter.native


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,required=True)
    parser.add_argument('--client',required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:]);args.output.mkdir(parents=True,exist_ok=True)
    events=[];active=None;objects=None;sock=reader=None

    def record(kind,**values):
        row=dict(kind=kind,session=active['session'] if active else None,**deepcopy(values));events.append(row);return row

    def connect(resume=None):
        connection=socket.create_connection(('127.0.0.1',args.port),timeout=40);connection.settimeout(40)
        connection.sendall((encode(dict(type='hello',client=args.client,version=bpy.app.version_string,resume=resume))+'\n').encode())
        return connection,connection.makefile('rb')

    def send(message):
        sock.sendall((encode(message)+'\n').encode())

    def inspect(state):
        assert {k:obj.as_pointer() for k,obj in objects.items()}==active['object_ids'],'objects recreated inside session'
        values,sources=adapter.inspect(objects,state);expressions={}
        for key,row in state.items():
            expr=row['expr']
            if expr is None:
                expressions[key]=None;continue
            driver=next(f.driver for f in objects[key].animation_data.drivers if f.data_path=='location' and f.array_index==0)
            if expr['kind']=='affine':
                formula=repr(float(expr['bias']))+''.join(f'+({float(weight)!r})*v{i}' for i,(_,weight) in enumerate(expr['terms']))
            else:
                formula=f'v1 if v0 < {float(expr["threshold"])!r} else v2'
            assert driver.expression==formula,(key,driver.expression,formula)
            assert all(v.type=='SINGLE_PROP' and v.name==f'v{i}' and v.targets[0].data_path=='location.x' for i,v in enumerate(driver.variables))
            expressions[key]=driver.expression
        return dict(actual=values,driver_sources=sources,driver_expressions=expressions,object_ids=active['object_ids'])

    def capture(raw):
        assert raw['id'] not in active['pending'] and raw['base']==active['revision']
        before=native.values(objects)
        for key,patch in raw['writes'].items():
            if patch.get('expr',False) is None:
                assert 'x' in patch and before[key]==float(patch['x']),'frozen value differs at generation'
        operation=deepcopy(raw);adapter.apply_operation(objects,operation);after=native.values(objects)
        for key,patch in operation['writes'].items():
            if 'x' in patch:
                assert after[key].is_integer(),'outside exact integer host domain'
                patch['x']=int(after[key])
        assert operation==raw,'native capture changed operation envelope'
        active['pending'][operation['id']]=operation
        record('capture',revision=active['revision'],event=operation,before=before,after=after)

    def commit(message):
        packet=active['packet']
        assert message['epoch']==active['epoch'] and message['round_id']==active['round_id'] and message['digest']==packet['digest']
        revision=message['revision']
        if revision<=active['revision'] or revision in active['buffer']:
            active['duplicates']+=1;record('duplicate_commit',round_id=active['round_id'],revision=revision);return
        active['buffer'][revision]=deepcopy(message)
        while active['revision']+1 in active['buffer']:
            item=active['buffer'].pop(active['revision']+1)
            index=item['revision']-packet['base_revision']-1;name=packet['order'][index]
            assert item['event']==next(e for e in packet['events'] if e['id']==name)
            adapter.apply_operation(objects,item['event']);actual=inspect(item['state'])
            active['state']=deepcopy(item['state']);active['revision']=item['revision']
            active['history'].append(deepcopy(item['event']));active['applied'].append(item['revision'])
            active['pending'].pop(name,None)
            row=record('native_step',round_id=active['round_id'],revision=active['revision'],event=item['event'],**actual)
            send(dict(type='step_applied',client=args.client,record=row))
        if active['revision']==packet['base_revision']+len(packet['order']) and not active['ack_sent']:
            active['ack_sent']=True
            send(dict(type='applied',client=args.client,epoch=active['epoch'],digest=packet['digest'],revision=active['revision']))

    try:
        sock,reader=connect()
        while True:
            line=reader.readline()
            if not line:
                assert active is not None,'unexpected disconnect outside a session'
                record('disconnect',revision=active['revision'],pending=active['pending'])
                reader.close();sock.close()
                sock,reader=connect(dict(epoch=active['epoch'],round_id=active['round_id'],revision=active['revision'],pending=active['pending']))
                record('reconnected',revision=active['revision'],pending=active['pending'])
                continue
            message=decode(line);kind=message['type']
            if kind=='finish':
                assert active is None;break
            if kind=='start':
                assert active is None
                objects=native.load_scene(message['root_state'])
                active=dict(session=message['session'],epoch=message['epoch'],scenario=message['scenario'],history=[],
                            state=deepcopy(message['root_state']),revision=0,pending={},round_id=None,packet=None,
                            object_ids={k:obj.as_pointer() for k,obj in objects.items()})
                initial=inspect(active['state']);bootstrap=[]
                for item in message['bootstrap']:
                    assert item['revision']==active['revision']+1
                    adapter.apply_operation(objects,item['event']);actual=inspect(item['state'])
                    active['revision']=item['revision'];active['state']=deepcopy(item['state'])
                    active['history'].append(deepcopy(item['event']))
                    bootstrap.append(record('bootstrap_step',revision=active['revision'],event=item['event'],**actual))
                send(dict(type='started',client=args.client,revision=active['revision'],history=active['history'],steps=bootstrap,initial=initial))
            elif kind=='begin_round':
                assert active['epoch']==message['epoch'] and active['revision']==message['base_revision']
                assert active['state']==message['state'] and active['history']==message['history']
                baseline=inspect(active['state']);carried=deepcopy(active['pending'])
                active.update(round_id=message['round_id'],base=deepcopy(active['state']),buffer={},applied=[],duplicates=0,
                              ack_sent=False,stale_ready=message.get('stale_ready',False),previous_digest=active['packet']['digest'] if active['packet'] else None,packet=None)
                record('round_boundary',round_id=active['round_id'],revision=active['revision'],carried=carried,**baseline)
                # Carried operations are applied for preview, never recaptured at the new base.
                for operation in carried.values():
                    adapter.apply_operation(objects,operation)
                for operation in message['operations']:
                    capture(operation)
                for operation in active['pending'].values():
                    send(dict(type='proposal',client=args.client,event=operation))
                    if args.client=='alice':
                        send(dict(type='proposal',client=args.client,event=operation))
                record('preview',round_id=active['round_id'],pending=active['pending'],values=native.values(objects))
                send(dict(type='seal',client=args.client,ids=list(active['pending'])))
            elif kind in {'receipt','seal_result','ready_result'}:
                record(kind,round_id=active['round_id'],result=message['result'])
            elif kind=='prepare':
                assert digest({k:v for k,v in message.items() if k!='digest'})==message['digest']
                assert message['epoch']==active['epoch'] and message['round_id']==active['round_id']
                assert message['base_revision']==active['revision']
                assert set(message['order'])=={e['id'] for e in message['events']} and len(message['order'])==len(message['events'])
                positions={name:i for i,name in enumerate(message['order'])}
                assert all(positions[a]<positions[b] for a,b in message['extra_edges'])
                for name,event in active['pending'].items():
                    assert event==next(e for e in message['events'] if e['id']==name)
                native.load_scene(active['base'],objects);inspect(active['base']);active['packet']=message
                record('prepared',round_id=active['round_id'],revision=active['revision'],digest=message['digest'])
                if active['scenario']=='frozen_late' and active['round_id'].endswith(':r1') and args.client=='charlie':
                    capture(active['late_capture'])
                    send(dict(type='proposal',client=args.client,event=active['pending']['next']))
                    native.load_scene(active['base'],objects);inspect(active['base'])
                if active['scenario']=='timeout_retry' and active['round_id'].endswith(':r1') and args.client=='charlie':
                    send(dict(type='not_ready',client=args.client))
                else:
                    if active['stale_ready'] and args.client=='bob':
                        send(dict(type='ready',client=args.client,epoch=active['epoch'],digest=active['previous_digest']))
                    send(dict(type='ready',client=args.client,epoch=active['epoch'],digest=message['digest']))
            elif kind=='capture_later':
                active['late_capture']=message['event']
            elif kind=='repeat_ready':
                send(dict(type='ready',client=args.client,epoch=active['epoch'],digest=active['packet']['digest']))
            elif kind=='commit':
                commit(message)
            elif kind=='replay':
                assert message['result']['status']=='REPLAY'
                for item in message['result']['commits']:
                    commit(item)
                send(dict(type='replayed',client=args.client,revision=active['revision'],pending=active['pending']))
            elif kind=='abort':
                assert active['revision']==message['revision']
                native.load_scene(message['state'],objects);inspect(message['state']);active['state']=deepcopy(message['state'])
                record('aborted',round_id=active['round_id'],revision=active['revision'],pending=active['pending'])
            elif kind=='check':
                actual=inspect(message['state'])
                assert active['revision']==message['revision'] and active['history']==message['history']
                assert active['pending']==message['pending']
                expected=list(range(active['packet']['base_revision']+1,active['revision']+1)) if message['phase']=='COMMITTED' else []
                assert active['applied']==expected and not active['buffer']
                filename=f"{active['session']}-r{message['index']}.blend"
                bpy.ops.wm.save_as_mainfile(filepath=str((args.output/filename).resolve()))
                row=record('round_checked',round_id=active['round_id'],revision=active['revision'],pending=active['pending'],
                           applied=active['applied'],duplicates=active['duplicates'],blend=filename,**actual)
                send(dict(type='checked',client=args.client,record=row))
            elif kind=='end_case':
                assert active['pending']==message['pending'] and not active['buffer']
                send(dict(type='ended',client=args.client,revision=active['revision'],pending=active['pending']))
                record('ended',revision=active['revision'],pending=active['pending']);active=None
            else:
                raise ValueError('unexpected message '+kind)
        save(args.output/'result.json',dict(status='pass',client=args.client,version=bpy.app.version_string,events=events))
        print('CROSS_ROUND_NATIVE_OK',args.client,flush=True)
    except Exception as exc:
        save(args.output/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc(),events=events));raise
    finally:
        if reader is not None:reader.close()
        if sock is not None:sock.close()


if __name__=='__main__':
    main()
