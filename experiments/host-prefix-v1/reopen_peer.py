"""Read every saved scene with its producing Blender; do not save or alter files."""
import argparse
import importlib.util
from pathlib import Path
import sys
import traceback

import bpy

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from evidence import ROOT,read,save,sha
spec=importlib.util.spec_from_file_location('native_readback',ROOT/'experiments/reuse-coordination-v1/host_client.py')
adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:]);records=[];current=None
    try:
        result=read(args.source/'summary.json')
        assert set(result['versions'].values())=={bpy.app.version_string}
        for session in result['sessions']:
            for round_result in session['rounds']:
                state=round_result['room']['state']
                for client,check in round_result['checks'].items():
                    row=check['record'];path=args.source/client/row['blend'];current=str(path);before=sha(path)
                    bpy.ops.wm.open_mainfile(filepath=str(path.resolve()),load_ui=False,use_scripts=False)
                    objects={key:bpy.data.objects[key] for key in state}
                    assert set(objects)==set(bpy.data.objects.keys())
                    actual,sources=adapter.inspect(objects,state)
                    expressions={key:(next(f.driver.expression for f in obj.animation_data.drivers if f.data_path=='location' and f.array_index==0)
                                      if state[key]['expr'] is not None else None) for key,obj in objects.items()}
                    assert actual==row['actual'] and sources==row['driver_sources'] and expressions==row['driver_expressions']
                    assert sha(path)==before,'saved scene bytes changed during readback'
                    records.append(dict(path=path.relative_to(ROOT).as_posix(),sha256=before,actual=actual,driver_sources=sources,driver_expressions=expressions))
        save(args.output,dict(status='pass',version=bpy.app.version_string,files=len(records),records=records,
                              scope='Reopened saved native state only; pending operations are not restored from blend files'))
        print('READBACK_OK',bpy.app.version_string,len(records),flush=True)
    except Exception as exc:
        save(args.output.with_name('failure.json'),dict(error=repr(exc),current=current,completed=len(records),traceback=traceback.format_exc()));raise


if __name__=='__main__':main()
