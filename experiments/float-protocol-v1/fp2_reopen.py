"""Read-only reopen verifier for FP2 saved .blend scenes in fresh --factory-startup Blender processes."""
import argparse
import importlib.util
from pathlib import Path
import sys
import traceback

import bpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fp2_common import read, save, sha, fp2_guard, EPS
from fp2_peer import inspect_fcurves, expected_formula

_nb_spec = importlib.util.spec_from_file_location('fp2_reopen_blender_client', ROOT / 'experiments/semantic-v2/blender_client.py')
native_base = importlib.util.module_from_spec(_nb_spec)
_nb_spec.loader.exec_module(native_base)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    records = []
    current = None
    try:
        result = read(args.source / 'summary.json')
        assert set(result['versions'].values()) == {bpy.app.version_string}
        for session in result['sessions']:
            protected = session['protected_outputs']
            for round_result in session['rounds']:
                state = round_result['room']['state']
                guard_eval = fp2_guard.evaluate_state_guard(state, protected)
                assert guard_eval['accepted']
                for client, check in round_result['checks'].items():
                    row = check['record']
                    path = args.source / client / row['blend']
                    current = str(path)
                    before = sha(path)
                    bpy.ops.wm.open_mainfile(filepath=str(path.resolve()), load_ui=False, use_scripts=False)
                    objects = {key: bpy.data.objects[key] for key in state}
                    assert set(objects) == set(bpy.data.objects.keys())
                    actual = native_base.values(objects)
                    fc_info = inspect_fcurves(objects)
                    assert fc_info['mapping_supported'], (current, fc_info)

                    sources, expressions = {}, {}
                    for key, st_row in state.items():
                        expr = st_row['expr']
                        d_info = fc_info['drivers'][key]
                        if expr is None:
                            assert d_info is None
                            sources[key] = []
                            expressions[key] = None
                        else:
                            assert d_info is not None and d_info['valid'] and d_info['simple']
                            assert d_info['expression'] == expected_formula(expr)
                            sources[key] = d_info['sources']
                            expressions[key] = d_info['expression']

                    assert actual == row['actual'], (current, actual, row['actual'])
                    assert sources == row['driver_sources'] and expressions == row['driver_expressions']
                    obs = fp2_guard.verify_host_observation(
                        actual, state, guard_eval, mapping_supported=True, require_accepted=True,
                    )
                    assert obs['max_error'] == row['max_error'] and obs['protected_max_error'] <= EPS
                    assert sha(path) == before, 'saved .blend bytes mutated during read-only reopen'
                    records.append(dict(
                        path=path.relative_to(ROOT).as_posix(),
                        sha256=before,
                        actual=actual,
                        max_error=obs['max_error'],
                        protected_max_error=obs['protected_max_error'],
                        branches=obs['branches'],
                        driver_sources=sources,
                        driver_expressions=expressions,
                        mapping_supported=True,
                    ))
        save(args.output, dict(
            status='pass',
            version=bpy.app.version_string,
            build_hash=bpy.app.build_hash.decode(),
            files=len(records),
            max_observed_error=max(r['max_error'] for r in records),
            records=records,
            scope='Read-only reopen verifying binary32 values, exact rational error envelopes <= 1e-5, branches, identity FCurves, and file SHA-256; pending/lineage logs stay in protocol sidecars',
        ))
        print('FP2_REOPEN_OK', bpy.app.version_string, len(records), flush=True)
    except Exception as exc:
        save(args.output.with_name('failure.json'), dict(
            error=repr(exc), current=current, completed=len(records), traceback=traceback.format_exc(),
        ))
        raise


if __name__ == '__main__':
    main()
