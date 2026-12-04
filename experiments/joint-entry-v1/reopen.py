"""Read-only reopen of JE1's isolated scenes using their generating Blender."""
import argparse
import importlib.util
from pathlib import Path
import sys
import bpy

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'experiments/reuse-coordination-v1'))
from records import decode,save
def read(path):return decode(path.read_text(encoding='utf-8'))
spec=importlib.util.spec_from_file_location('je1_native_check',ROOT/'experiments/reuse-coordination-v1/host_client.py')
native=importlib.util.module_from_spec(spec);spec.loader.exec_module(native)
p=argparse.ArgumentParser();p.add_argument('--folder',type=Path);p.add_argument('--inputs',type=Path)
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
inputs=read(args.inputs);summary=read(args.folder/'summary.json');rows=[]
for case in summary['cases']:
    initial=next(c['initial'] for c in inputs['scenarios'] if c['name']==case['name'])
    state=case['journal'][-1]['state'] if case['journal'] else initial
    for client in ['alice','bob','charlie']:
        path=args.folder/client/(case['name']+'.blend');bpy.ops.wm.open_mainfile(filepath=str(path.resolve()))
        objects={k:bpy.data.objects[k] for k in state};values,sources=native.inspect(objects,state)
        for k,r in state.items():
            expr=r['expr']
            if expr is None:continue
            curve=next(d for d in objects[k].animation_data.drivers if d.data_path=='location' and d.array_index==0)
            expected=(repr(float(expr['bias']))+''.join(f'+({float(w)!r})*v{i}' for i,(_,w) in enumerate(expr['terms']))
                      if expr['kind']=='affine' else f'v1 if v0 < {float(expr["threshold"])!r} else v2')
            assert curve.driver.expression==expected
        rows.append(dict(file=path.name,client=client,values=values,sources=sources))
save(args.folder/'reopen.json',dict(status='pass',version=bpy.app.version_string,files=len(rows),records=rows))
