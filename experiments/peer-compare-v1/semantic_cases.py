"""Compare supplied mesh patch semantics on identical geometry; no networking."""
from pathlib import Path
from copy import deepcopy
import json
import sys

import bpy

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/peer-compare-v1/2026-11-30'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'plugin/co_design'))
import core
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


def fixture():
    reg = N.SeededRegistry(N.SERVER_BASE)
    rs = R.RoundServer(S.base_mesh('box', reg), reg, 'C1C2RDBTOE')
    replicas = []
    for i in range(2):
        bm = rs.master.copy()
        replicas.append(RP.LocalReplica(bm, N.SeededRegistry((i+1)*N.RANGE), ['alice', 'bob'][i]))
    return rs, replicas


rows = []
for kind in ['different_vertices', 'different_values', 'equal_values', 'relative_translations']:
    for order in [[0, 1], [1, 0]]:
        rs, reps = fixture()
        initial = state(rs.master)
        ids = sorted(initial['vertices'], key=int)
        targets = [ids[0], ids[-1] if kind == 'different_vertices' else ids[0]]
        amounts = [.25, .25 if kind == 'equal_values' else .5]
        wanted = [deepcopy(initial['vertices'][k]) for k in targets]
        for i in range(2):
            wanted[i][0] += amounts[i]
            op = {'uid': reps[i].name + ':1', 'sel': {'v': [int(targets[i])]},
                  'type': 'translate' if kind == 'relative_translations' else 'raw',
                  'p': {'d': [amounts[i], 0, 0]} if kind == 'relative_translations' else {'geo': {targets[i]: wanted[i]}}}
            reps[i].apply_local(op)
        proposals = [deepcopy(r.pending) for r in reps]
        result = rs.process([(i, reps[i].pending) for i in order])
        for r in reps:
            r.install(result)
        actual = state(rs.master)
        assert all(state(r.bm) == actual and not r.pending for r in reps)
        row = {'case': kind, 'order': order, 'initial': initial, 'targets': targets, 'requested_values': wanted,
               'peer': {'proposals': proposals, 'kept': result['kept'], 'dropped': result['dropped'],
                        'why': result['why'], 'actual': actual, 'converged': True}}
        if kind == 'relative_translations':
            expected = initial['vertices'][ids[0]][0] + .75
            assert abs(actual['vertices'][ids[0]][0] - expected) < 1e-5
            row['direct_expected_x'] = expected
            row['ours'] = {'applicability': 'not_applicable_as_relative_operation',
                           'reason': 'CoDesign 0.1 captures absolute states; do not reinterpret as relative increments.'}
        else:
            index = {k: i for i, k in enumerate(ids)}
            mesh = {'vertices': [deepcopy(initial['vertices'][k]) for k in ids],
                    'edges': [[index[str(k)] for k in e] for e in initial['edges']],
                    'faces': [[index[str(k)] for k in f] for f in initial['faces'].values()]}
            obj = {k: (1.0 if k.startswith('scale') else 0.0) for k in core.AXES}
            obj.update(name='Shared', binding=None, color=[.3,.5,.8,1], mesh=mesh)
            room = core.Room()
            assert room.submit({'id': 'init', 'base': 0, 'creates': {'mesh': obj}}, 'init')['type'] == 'commit'
            ops = []
            for i in range(2):
                changed = deepcopy(mesh)
                changed['vertices'][index[targets[i]]] = wanted[i]
                ops.append({'id': ['alice:1', 'bob:1'][i], 'base': 1, 'changes': {'mesh': {'mesh': changed}}})
            responses = [room.submit(ops[i], ['alice', 'bob'][i]) for i in order]
            final = room.state['mesh']['mesh']['vertices']
            row['ours'] = {'responses': responses, 'mesh': room.state['mesh']['mesh'],
                           'requested_value_satisfied': [all(abs(a-b) < 1e-5 for a,b in zip(final[index[k]], want))
                                                         for k,want in zip(targets,wanted)]}
            row['peer']['requested_value_satisfied'] = [all(abs(a-b) < 1e-5 for a,b in zip(actual['vertices'][k], want))
                                                        for k,want in zip(targets,wanted)]
        rows.append(row)
        for r in reps:
            r.bm.free()
        rs.master.free()
report = {'blender': bpy.app.version_string, 'scope': 'Targeted diagnostic; identical initial mesh, raw/absolute patches distinct from translations.', 'rows': rows}
path = OUT / ('semantic-' + '.'.join(map(str,bpy.app.version)) + '.json')
assert not path.exists()
path.write_text(json.dumps(report, indent=2), encoding='utf-8')
for r in rows:
    print(r['case'], r['order'], 'peer kept', len(r['peer']['kept']),
          'peer values', r['peer'].get('requested_value_satisfied'),
          'ours', r['ours'].get('requested_value_satisfied', 'not applicable'))
