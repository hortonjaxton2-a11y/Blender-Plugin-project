"""JE1 contrasts and verdict-independent draws; unique module name avoids legacy cases."""
from copy import deepcopy
from fractions import Fraction
import random
from joint import ROOT
from os4_support import read, decode, key, OUT as OLD
from hs_cases import affine, select, state, event, query


def scenario(v=2):
    s = state(); s['b']['x'] = s['c']['x'] = 0
    p = [event('p', 'a', x=v), event('q', 'a', expr=dict(kind='affine', terms=[['b', 1], ['c', 1]], bias=0)),
         event('r', 'b', x=2)]
    p[2]['writes']['c'] = dict(x=2)
    return query(s, [], p)


def manual():
    rows = []
    def add(name, q, status, c7):
        rows.append(dict(kind='manual_new', name=name, query=q, expected=status, expected_c7=c7))
    add('sum_unreachable_mixed', scenario(), 'UNRESOLVED', True)
    add('sum_before_vector', scenario(0), 'PLANNED', False)
    add('sum_after_vector', scenario(4), 'PLANNED', False)
    q = scenario(2); q['proposals'][1]['writes']['a']['expr']['terms'][1][1] = -1
    add('difference_correlation', q, 'UNRESOLVED', True)
    q = scenario(0); q['proposals'][1]['writes']['a']['expr']['terms'][1][1] = -1
    add('difference_cancellation', q, 'PLANNED', False)
    q = scenario(5); q['proposals'][1]['writes']['a']['expr'] = select('b', 'c')
    q['initial']['c']['x'] = 3; q['proposals'][2]['writes'] = dict(b=dict(x=5), gate=dict(x=0))
    add('control_correlated_threshold', q, 'UNRESOLVED', True)
    q = deepcopy(q); q['proposals'][0]['writes']['a']['x'] = 3
    add('control_reachable_threshold', q, 'PLANNED', False)
    q = scenario(3); h = event('h', 'b', x=1); h['writes']['c'] = dict(x=1)
    q = query(q['initial'], [h], q['proposals'])
    add('committed_head_stale_source_writes', q, 'UNRESOLVED', False)
    q = deepcopy(q); q['edges'] = []
    add('unfenced_history_declines', q, 'UNRESOLVED', False)
    q = scenario(); q['proposals'][1].update(client='p', parent='p')
    add('observed_assignment_replaced', q, 'PLANNED', False)
    q = scenario(); q['proposals'][0]['writes']['a']['expr'] = None
    add('explicit_freeze', q, 'UNRESOLVED', False)
    q = scenario(); q['proposals'][1]['writes']['b'] = dict(x=2)
    add('binder_also_writes_source', q, 'PLANNED', False)
    return rows


def generated():
    rng = random.Random(2026120111); values = [-3, Fraction(-3, 2), -1, 0, Fraction(1, 2), 1, 2, 4]; rows = []
    for family in range(6):
        for i in range(24):
            q = scenario(); s = q['initial']; p = q['proposals']; h = []
            for r in s.values(): r['x'] = rng.choice(values)
            w1, w2 = rng.choice([-2, -1, 0, 1, 2]), rng.choice([-2, -1, 0, 1, 2])
            bias = rng.choice(values); b, c = rng.choice(values), rng.choice(values)
            p[1]['writes']['a']['expr'] = dict(kind='affine', terms=[['b', w1], ['c', w2]], bias=bias)
            p[2]['writes'] = dict(b=dict(x=b), c=dict(x=c))
            p[0]['writes']['a']['x'] = [w1*s['b']['x']+w2*s['c']['x']+bias, w1*b+w2*c+bias,
                                       w1*b+w2*s['c']['x']+bias, rng.choice(values)][i%4]
            if family == 1:
                p[1]['writes']['a']['expr'] = select('b', 'c')
                p[2]['writes'] = dict(b=dict(x=b), gate=dict(x=rng.choice([-1, 0, 1])))
                p[0]['writes']['a']['x'] = rng.choice([s['b']['x'], s['c']['x'], b, rng.choice(values)])
            elif family == 2:
                e = event('h', 'b', x=rng.choice(values)); e['writes']['c'] = dict(x=rng.choice(values)); h = [e]
                if i%2:
                    for e in p: e['base'] = 1
            elif family == 3:
                p[2]['writes']['b'] = dict(expr=affine('c', w1, bias))
            elif family == 4:
                p[1]['writes']['b'] = dict(x=rng.choice(values))
            elif family == 5:
                p[1].update(client='p', parent='p')
            q = query(s, h, p)
            if family == 2 and i%6 == 0: q['edges'] = []
            if i%7 == 0: q['edges'].append(['p', 'q'])
            rows.append(dict(kind='generated_new', name=f'j{family}-{i:02d}', query=q))
    return rows


def corpus():
    old = [decode(s) for s in (OLD/'validated-initial/records.jsonl').read_text(encoding='utf-8').splitlines()]
    entries = manual() + generated() + [dict(kind='inherited', name=r['name'], query=r['query'], old_index=r['index']) for r in old]
    unique = []; lookup = {}; mapping = []
    for row in entries:
        k = key(row['query'])
        if k not in lookup:
            lookup[k] = len(unique); unique.append(row)
        mapping.append(lookup[k])
    return dict(entries=entries, unique=unique, mapping=mapping)
