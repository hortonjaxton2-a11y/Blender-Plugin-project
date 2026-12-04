"""Isolated Blender peer: preview, prepare barrier, ordered native operations, replay."""
import argparse
from copy import deepcopy
import importlib.util
from pathlib import Path
import socket
import sys

import bpy

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from records import ROOT,encode,decode,digest,save

spec=importlib.util.spec_from_file_location('native_adapter',ROOT/'experiments/semantic-v2/blender_client.py')
native=importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


def apply_operation(objects,event):
    for key,patch in event['writes'].items():
        if 'expr' in patch:
            native.driver(objects[key],patch['expr'],objects)
        if 'x' in patch:
            objects[key].location.x=float(patch['x'])
    bpy.context.view_layer.update()


def inspect(objects,state):
    actual=native.values(objects)
    assert actual=={key:float(row['x']) for key,row in state.items()},(actual,state)
    sources={}
    for key,row in state.items():
        data=objects[key].animation_data
        drivers=[d for d in data.drivers if d.data_path=='location' and d.array_index==0] if data else []
        if row['expr'] is None:
            assert not drivers,key
            sources[key]=[]
        else:
            assert len(drivers)==1 and drivers[0].driver.is_valid,key
            expression=row['expr']
            expected=[s for s,w in expression['terms']] if expression['kind']=='affine' else [expression['control'],expression['low'],expression['high']]
            sources[key]=[v.targets[0].id.name for v in drivers[0].driver.variables]
            assert sources[key]==expected,(key,sources[key],expected)
    return actual,sources


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,required=True);parser.add_argument('--client',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    args.output.mkdir(parents=True,exist_ok=True)
    active=None;objects=None;events=[]
    def connect(resume=None):
        connection=socket.create_connection(('127.0.0.1',args.port),timeout=30)
        connection.settimeout(30)
        connection.sendall((encode(dict(type='hello',client=args.client,resume=resume))+'\n').encode())
        return connection,connection.makefile('rb')
    sock,reader=connect()
    def send(message):
        sock.sendall((encode(message)+'\n').encode())
    def commit(message):
        packet=active['prepare']
        assert message['epoch']==active['epoch'] and message['round_id']==active['name'] and message['digest']==packet['digest']
        revision=message['revision']
        if revision<=active['revision'] or revision in active['buffer']:
            active['duplicates']+=1
            return
        active['buffer'][revision]=message
        while active['revision']+1 in active['buffer']:
            item=active['buffer'].pop(active['revision']+1)
            index=item['revision']-packet['base_revision']-1
            expected_id=packet['order'][index]
            assert item['event']['id']==expected_id
            assert item['event']==next(e for e in packet['events'] if e['id']==expected_id)
            apply_operation(objects,item['event'])
            actual,sources=inspect(objects,item['state'])
            active['revision']=item['revision']
            active['applied'].append(item['revision'])
            active['pending'].pop(expected_id,None)
            events.append(dict(kind='native_step',case=active['name'],revision=item['revision'],event=item['event'],actual=actual,driver_sources=sources))
        if active['revision']==packet['base_revision']+len(packet['order']) and not active['ack_sent']:
            active['ack_sent']=True
            send(dict(type='applied',client=args.client,epoch=active['epoch'],digest=packet['digest'],revision=active['revision']))
    while True:
        line=reader.readline()
        if not line:
            assert active is not None
            reader.close();sock.close()
            events.append(dict(kind='disconnect',case=active['name'],revision=active['revision']))
            sock,reader=connect(dict(epoch=active['epoch'],round_id=active['name'],revision=active['revision']))
            continue
        message=decode(line)
        kind=message['type']
        if kind=='finish':
            break
        if kind=='init':
            objects=native.load_scene(message['state'])
            active=dict(name=message['name'],epoch=message['epoch'],base=message['state'],revision=message['base_revision'],
                        pending={},buffer={},applied=[],duplicates=0,ack_sent=False,prepare=None,fault=message['fault'],late=message.get('late'))
            for raw in message['operations']:
                operation=deepcopy(raw)
                apply_operation(objects,operation)
                values=native.values(objects)
                for key,patch in operation['writes'].items():
                    if 'x' in patch:
                        assert values[key].is_integer(),'outside exact-integer host domain'
                        patch['x']=int(values[key])
                assert operation==raw,'native capture changed declared operation'
                active['pending'][operation['id']]=operation
                send(dict(type='proposal',client=args.client,event=operation))
                if args.client=='alice':
                    send(dict(type='proposal',client=args.client,event=operation))
            events.append(dict(kind='local_preview',case=active['name'],values=native.values(objects),pending=deepcopy(active['pending'])))
            send(dict(type='seal',client=args.client,ids=list(active['pending'])))
        elif kind in {'receipt','seal_result','ready_result'}:
            events.append(dict(kind=kind,case=active['name'],result=message['result']))
        elif kind=='prepare':
            unsigned={k:v for k,v in message.items() if k!='digest'}
            assert digest(unsigned)==message['digest']
            assert message['epoch']==active['epoch'] and message['round_id']==active['name']
            assert message['base_revision']==active['revision']
            assert set(message['order'])=={e['id'] for e in message['events']} and len(message['order'])==len(message['events'])
            positions={name:i for i,name in enumerate(message['order'])}
            assert all(positions[a]<positions[b] for a,b in message['extra_edges'])
            for name,event in active['pending'].items():
                assert event==next(e for e in message['events'] if e['id']==name)
            native.load_scene(active['base'],objects)
            inspect(objects,active['base'])
            active['prepare']=message
            events.append(dict(kind='prepared_baseline',case=active['name'],digest=message['digest'],revision=active['revision']))
            if active['fault']=='late' and args.client=='alice':
                late=active['late'];active['pending'][late['id']]=late
                send(dict(type='proposal',client=args.client,event=late))
            if active['fault']=='timeout' and args.client=='charlie':
                send(dict(type='not_ready',client=args.client))
            else:
                if active['fault']=='stale_ack' and args.client=='bob':
                    send(dict(type='ready',client=args.client,epoch=active['epoch'],digest='obsolete-digest'))
                send(dict(type='ready',client=args.client,epoch=active['epoch'],digest=message['digest']))
        elif kind=='commit':
            commit(message)
        elif kind=='replay':
            assert message['result']['status']=='REPLAY'
            for item in message['result']['commits']:
                commit(item)
        elif kind=='abort':
            native.load_scene(message['state'],objects)
            inspect(objects,message['state'])
            events.append(dict(kind='aborted',case=active['name'],reason=message['reason'],retained=sorted(active['pending'])))
        elif kind=='check':
            actual,sources=inspect(objects,message['state'])
            assert active['revision']==message['revision']
            assert sorted(active['pending'])==message['retained_ids']
            if message['phase']=='COMMITTED':
                assert active['applied']==list(range(active['prepare']['base_revision']+1,message['revision']+1))
            else:
                assert not active['applied']
            bpy.ops.wm.save_as_mainfile(filepath=str((args.output/(active['name']+'.blend')).resolve()))
            record=dict(type='checked',client=args.client,case=active['name'],actual=actual,driver_sources=sources,
                        revision=active['revision'],applied=active['applied'],duplicates=active['duplicates'],retained_ids=sorted(active['pending']))
            events.append(record);send(record);active=None
        else:
            raise ValueError('unexpected server message '+kind)
    reader.close();sock.close()
    save(args.output/'result.json',dict(client=args.client,version=bpy.app.version_string,events=events))
    print('COORDINATED_NATIVE_CLIENT_OK',args.client,flush=True)


if __name__=='__main__':
    main()
