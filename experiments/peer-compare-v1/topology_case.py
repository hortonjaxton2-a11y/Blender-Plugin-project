"""One mesh dependency diagnostic with a direct coordinate reference."""
from copy import deepcopy
from pathlib import Path
import json
import sys
import bpy

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/peer-compare-v1/2026-11-30'
sys.dont_write_bytecode = True
sys.path.insert(0, str(OUT / 'runtime/c1_collab'))
import c1_capture as CAP
import c1_net as N
import c1_replica as RP
import c1_round as R

S = CAP.S


def state(bm):
    L, F = S.layers(bm)
    return {'vertices': {str(v[L]): list(v.co) for v in bm.verts},
            'faces': {str(f[F]): list(S._cycle([v[L] for v in f.verts])) for f in bm.faces},
            'edges': sorted([sorted([e.verts[0][L], e.verts[1][L]]) for e in bm.edges])}


def close(a, b):
    return len(a) == len(b) and all(abs(x-y) < 1e-5 for x, y in zip(a, b))


rows = []
for order in [[0, 1], [1, 0]]:
    reg = N.SeededRegistry(N.SERVER_BASE)
    rs = R.RoundServer(S.base_mesh('box', reg), reg, 'C1C2RDBTOE')
    reps = [RP.LocalReplica(rs.master.copy(), N.SeededRegistry((i+1)*N.RANGE), name)
            for i, name in enumerate(['alice', 'bob'])]
    initial = state(rs.master)
    fid = min((f for f, verts in initial['faces'].items()
               if all(abs(initial['vertices'][str(v)][2] - 1) < 1e-7 for v in verts)), key=int)
    selected = initial['faces'][fid]
    ops = [dict(uid='alice:1', type='extrude', sel={'f': [int(fid)]}, p={'vec': [0, 0, .4]}),
           dict(uid='bob:1', type='translate', sel={'v': selected}, p={'d': [.25, 0, 0]})]
    for rep, op in zip(reps, ops):
        rep.apply_local(deepcopy(op))
    proposals = [deepcopy(r.pending) for r in reps]
    merged = rs.process([(i, reps[i].pending) for i in order])
    for rep in reps:
        rep.install(merged)
    actual = state(rs.master)
    added = {k: v for k, v in actual['vertices'].items() if k not in initial['vertices']}
    expected_cap = [[initial['vertices'][str(v)][0] + .25,
                     initial['vertices'][str(v)][1], initial['vertices'][str(v)][2] + .4] for v in selected]
    expected_base = {str(v): [initial['vertices'][str(v)][0] + .25,
                              initial['vertices'][str(v)][1], initial['vertices'][str(v)][2]] for v in selected}
    matched = [next((k for k, pos in added.items() if close(pos, expected)), None) for expected in expected_cap]
    checks = dict(both_operations_kept=len(merged['kept']) == 2,
                  old_face_replaced=fid not in actual['faces'],
                  base_vertices_follow=all(close(actual['vertices'].get(k, []), pos) for k, pos in expected_base.items()),
                  four_expected_cap_vertices=len(added) == 4 and None not in matched and len(set(matched)) == 4,
                  expected_cap_face=any(set(map(str, verts)) == set(matched) for verts in actual['faces'].values()),
                  replicas_converged=all(state(r.bm) == actual and not r.pending for r in reps))
    rows.append(dict(order=order, initial=initial, proposals=proposals, merged=merged, actual=actual,
                     expected_cap=expected_cap, expected_base=expected_base, checks=checks,
                     ours_applicability='no_native_extrude_operation_in_CoDesign_0.1'))
    print(json.dumps({'order': order, 'checks': checks, 'counts': merged['counts']}))
    for rep in reps:
        rep.bm.free()
    rs.master.free()
path = OUT / ('topology-' + '.'.join(map(str, bpy.app.version)) + '.json')
assert not path.exists()
path.write_text(json.dumps(dict(blender=bpy.app.version_string, rows=rows), indent=2), encoding='utf-8')
