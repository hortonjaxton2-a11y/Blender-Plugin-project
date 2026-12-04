"""Fixed IS1 streams; no selection using candidate outcomes."""
from copy import deepcopy
from fractions import Fraction
import random
from common import me_cases, read, ROOT

SEED = 2026120458
TIERS = [8, 16, 32, 64, 128]
FAMILIES = ['server_prefix', 'stale_parent', 'rebind_freeze', 'local_chain']


def streams():
    out = []
    for family in FAMILIES:
        for replicate in range(3):
            rng = random.Random(SEED + 100 * FAMILIES.index(family) + replicate)
            initial = {n: dict(x=i, expr=None) for i, n in enumerate(['a', 'b', 'c', 'd'])}
            for i in range(8):
                src = 'a' if i == 0 else f't{i-1}'
                initial[f't{i}'] = dict(x=0, expr=me_cases.aff([[src, Fraction(1, 3)], ['b', Fraction(2, 7)]], i))
            history = []
            state = me_cases._eval_settled(initial)
            if family != 'local_chain':
                for j in range(max(TIERS) - 2):
                    target = 'a' if j % 2 == 0 else 'b'
                    patch = {target: dict(x=Fraction(rng.randrange(-14, 15), 7))}
                    if family == 'rebind_freeze':
                        if j % 4 == 1:
                            patch = {'t0': dict(expr=me_cases.aff([['a', Fraction(1, 3)], ['b', Fraction(2, 7)]]))}
                        elif j % 4 == 2:
                            patch = {'t0': dict(expr=None, x=state['t0']['x'])}
                    history.append(me_cases.ev(f'h{j}', f'c{j % 3}', j, patch))
                    for target, fields in patch.items():
                        state[target].update(deepcopy(fields))
                    state = me_cases._eval_settled(state)
            queries = []
            for k in TIERS:
                if family == 'local_chain':
                    props = [me_cases.ev(f'p{j}', 'alice', 0, {'a': dict(x=Fraction(j + replicate, 7))},
                                        None if j == 0 else f'p{j-1}') for j in range(k)]
                    hist = []
                else:
                    hist = deepcopy(history[:k-2])
                    base = len(hist)
                    if family == 'stale_parent':
                        base = max(0, base - 4)
                        props = [me_cases.ev('p', 'alice', base, {'c': dict(x=7)}),
                                 me_cases.ev('q', 'alice', base, {'c': dict(x=9)}, 'p')]
                    elif family == 'rebind_freeze':
                        view = me_cases._apply_seq(initial, hist)
                        props = [me_cases.ev('p', 'alice', base, {'a': dict(x=Fraction(5, 7))}),
                                 me_cases.ev('q', 'bob', base, {'t0': dict(expr=None, x=view['t0']['x'])})]
                    else:
                        props = [me_cases.ev('p', 'alice', base, {'a': dict(x=Fraction(5, 7))}),
                                 me_cases.ev('q', 'bob', base, {'b': dict(x=Fraction(2, 3))})]
                queries.append(dict(name=f'{family}-{replicate}-k{k}', k=k,
                                    query=dict(initial=deepcopy(initial), history=hist, proposals=props, edges=[])))
            out.append(dict(name=f'{family}-{replicate}', family=family, queries=queries))
    return out


def inherited():
    rows = read(ROOT / 'results/c10-baseline-v1/2026-12-03/validated/inputs.json')['unique']
    out = [dict(name='CB1:' + r['name'], query=r['query']) for r in rows]
    out.extend(dict(name='ME1:' + r['name'], query=r['query']) for r in me_cases.manual_cases())
    out.extend(dict(name='ME1:' + r['name'], query=r['query']) for r in me_cases.generate_detection_suite())
    fixtures = read(ROOT / 'results/multievent-host-v1/2026-12-03/prepared/fixtures.json')
    for fixture in fixtures:
        for row in fixture['models']['cegar_plan']['calls']:
            out.append(dict(name='MH1:' + fixture['case']['name'], query=row['query']))
    return out


def boundaries():
    q = dict(initial={'a': dict(x=0, expr=None), 'b': dict(x=1, expr=None)},
             history=[me_cases.ev('h', 'alice', 0, {'a': dict(x=2)})],
             proposals=[me_cases.ev('p', 'bob', 1, {'b': dict(x=3)})], edges=[])
    out = [('warm', q, 'room-A')]
    for name, change in [
        ('root_changed', lambda x: x['initial']['a'].update(x=8)),
        ('payload_same_id', lambda x: x['history'][0]['writes']['a'].update(x=6)),
        ('base_changed', lambda x: x['proposals'][0].update(base=0)),
        ('missing_parent', lambda x: x['proposals'][0].update(parent='absent')),
        ('wrong_parent_client', lambda x: x['proposals'][0].update(parent='h')),
        ('invalid_history', lambda x: x['history'][0]['writes']['a'].update(expr=me_cases.aff([['a', 1]]))),
        ('float_type', lambda x: x['history'][0]['writes']['a'].update(x=2.0)),
        ('bool_type', lambda x: x['history'][0]['writes']['a'].update(x=True)),
        ('dict_fraction_collision', lambda x: x['history'][0]['writes']['a'].update(x={'$q': [2, 1]})),
        ('schedule_changed', lambda x: x.update(edges=[['p', 'h']])),
        ('history_trimmed', lambda x: x.update(history=[], proposals=[me_cases.ev('p', 'bob', 0, {'b': dict(x=3)})])),
    ]:
        case = deepcopy(q)
        change(case)
        out.append((name, case, 'room-A'))
        out.append((name + '_restore', deepcopy(q), 'room-A'))
    out.append(('room_changed', deepcopy(q), 'room-B'))
    return out
