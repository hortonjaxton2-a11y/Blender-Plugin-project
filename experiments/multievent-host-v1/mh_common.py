"""MH1 multi-round (>5 events, up to 5 proposals/round) fixtures and isolated HC2-M1 protocol session."""
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/multievent-host-v1/2026-12-03'
PRIOR = ROOT / 'results/multievent-scale-v1/2026-12-03'

sys.path.insert(0, str(ROOT / 'experiments/multievent-scale-v1'))
sys.path.insert(0, str(ROOT / 'experiments/protocol-opportunities-v1'))
from po_common import bs2, planner, protocol, read, save, encode, decode, sha, DEPENDENCY
from po_cases import MEMBERS
import me_oracle
import me_summary
import me_plan

CONTRACT = 'HC2-M1-unbounded-same-value-binding-v1'
MODES = ['staged_enum', 'cegar_plan']
BINARIES = [Path(f'D:/Blender/blender-{v}-windows-x64/blender.exe') for v in ['4.5.15', '5.2.3']]
PEER_SCRIPT = ROOT / 'experiments/n2-host-v1/peer.py'
REOPEN_SCRIPT = ROOT / 'experiments/host-prefix-v1/reopen_peer.py'


def aff(terms, bias=0):
    return dict(kind='affine', terms=[[s, w] for s, w in terms], bias=bias)


def sel(control, threshold, low, high):
    return dict(kind='select', control=control, threshold=threshold, low=low, high=high)


def ev(eid, client, base, writes, parent=None):
    return dict(id=eid, client=client, base=base, parent=parent, writes=writes)


def rspec(events, expected='COMMITTED', carry=False, late=None):
    return dict(events=events, expected=expected, carry=carry, late=late)


def base_scene_10():
    st = {
        'a': dict(x=0, expr=None),
        'b': dict(x=2, expr=None),
        'c': dict(x=2, expr=None),
        'd': dict(x=1, expr=None),
        'z': dict(x=4, expr=None),
        'sa': dict(x=1, expr=None),
        'sb': dict(x=1, expr=None),
        't': dict(x=2, expr=aff([['a', 1], ['b', 1]], 0)),
        'u': dict(x=4, expr=aff([['t', 1], ['c', 1]], 0)),
        'w': dict(x=3, expr=aff([['u', 1], ['d', -1]], 0)),
    }
    return st


def select_scene_10():
    st = {
        'a': dict(x=1, expr=None),
        'b': dict(x=8, expr=None),
        'c': dict(x=2, expr=None),
        'ctrl': dict(x=1, expr=None),
        'z': dict(x=0, expr=None),
        'mux': dict(x=1, expr=sel('ctrl', 5, 'a', 'b')),
        't': dict(x=3, expr=aff([['mux', 1], ['c', 1]], 0)),
        'u': dict(x=3, expr=aff([['t', 1], ['z', 1]], 0)),
        'p0': dict(x=0, expr=None),
        'p1': dict(x=0, expr=None),
    }
    return st


def cases():
    out = []

    # 1. five_round_sustained_modeling: 5 continuous rounds, k = 15 committed events, p up to 5
    out.append(dict(
        name='five_round_sustained_modeling',
        group='scripted_workflow',
        initial=base_scene_10(),
        history=[],
        rounds=[
            # Rounds 1-3 directly lift PO1/NH1 six_event_bound past the 5-event wall!
            rspec([
                ev('r1-a', 'alice', 0, {'a': dict(x=1)}),
                ev('r1-b', 'bob', 0, {'b': dict(x=3)}),
                ev('r1-c', 'charlie', 0, {'c': dict(x=3)}),
            ]),
            rspec([
                ev('r2-a', 'alice', 3, {'a': dict(x=2)}),
                ev('r2-b', 'bob', 3, {'b': dict(x=4)}),
            ]),
            rspec([
                ev('r3-c', 'charlie', 5, {'c': dict(x=4)}),
            ]),
            # Round 4 (base=6, p=4 -> k=10): local revision chain + same-value binding takeover (b=4)
            rspec([
                ev('r4-a0', 'alice', 6, {'a': dict(x=3)}),
                ev('r4-a1', 'alice', 6, {'a': dict(x=4)}, parent='r4-a0'),
                ev('r4-bind-a', 'bob', 6, {'a': dict(expr=aff([['b', 1]], 0))}),
                ev('r4-z', 'charlie', 6, {'z': dict(x=6)}),
            ]),
            # Round 5 (base=10, p=5 -> k=15): explicit captured freeze on `a` (x=4) + concurrent source & auxiliary updates
            rspec([
                ev('r5-freeze-a', 'alice', 10, {'a': dict(expr=None, x=4)}),
                ev('r5-sa', 'alice', 10, {'sa': dict(x=7)}, parent='r5-freeze-a'),
                ev('r5-b', 'bob', 10, {'b': dict(x=5)}),
                ev('r5-sb', 'bob', 10, {'sb': dict(x=9)}, parent='r5-b'),
                ev('r5-d', 'charlie', 10, {'d': dict(x=3)}),
            ]),
        ],
    ))

    # 2. four_round_cross_component_shortcut: 4 rounds, k = 12 committed, Theorem 3 shortcut + mid-commit reconnect + stale READY
    out.append(dict(
        name='four_round_cross_component_shortcut',
        group='scripted_workflow',
        initial=base_scene_10(),
        history=[],
        rounds=[
            rspec([
                ev('c1-sa', 'alice', 0, {'sa': dict(x=5)}),
                ev('c1-sb', 'bob', 0, {'sb': dict(x=7)}),
                ev('c1-c', 'charlie', 0, {'c': dict(x=3)}),
            ]),
            # Round 2 (base=3, p=4 -> k=7): single edge ['c2-p2', 'c2-q1'] resolves both `a` and `b` via parent chains!
            rspec([
                ev('c2-p1', 'alice', 3, {'a': dict(x=5)}),
                ev('c2-p2', 'alice', 3, {'b': dict(x=7)}, parent='c2-p1'),
                ev('c2-q1', 'bob', 3, {'b': dict(expr=aff([['sb', 1]], 0))}),
                ev('c2-q2', 'bob', 3, {'a': dict(expr=aff([['sa', 1]], 0))}, parent='c2-q1'),
            ]),
            # Round 3 (base=7, p=3 -> k=10): reactive source follow across both bound targets `a` and `b`
            rspec([
                ev('c3-sa', 'alice', 7, {'sa': dict(x=9)}),
                ev('c3-sb', 'bob', 7, {'sb': dict(x=11)}),
                ev('c3-d', 'charlie', 7, {'d': dict(x=2)}),
            ]),
            # Round 4 (base=10, p=2 -> k=12): explicit freeze of `a` at 9 + stale READY injection
            rspec([
                ev('c4-freeze-a', 'alice', 10, {'a': dict(expr=None, x=9)}),
                ev('c4-c', 'charlie', 10, {'c': dict(x=6)}),
            ]),
        ],
    ))

    # 3. frozen_late: 4 rounds, k = 11 committed, native `select` driver switching + post-PREPARE late proposal DEFER_NEXT_ROUND!
    # Note: peer.py triggers post-PREPARE late capture when scenario == 'frozen_late' and late event id == 'next' on charlie in r1!
    late_ev = ev('next', 'charlie', 0, {'p0': dict(x=6)})
    out.append(dict(
        name='frozen_late',
        group='scripted_workflow',
        initial=select_scene_10(),
        history=[],
        rounds=[
            rspec([
                ev('s1-a', 'alice', 0, {'a': dict(x=3)}),
                ev('s1-b', 'bob', 0, {'b': dict(x=10)}),
                ev('s1-ctrl', 'charlie', 0, {'ctrl': dict(x=2)}),
            ], late=late_ev),
            # Round 2 (base=3, k=6): charlie's carried `next` (base=0!) commits alongside new base=3 edits that flip `ctrl` >= 5!
            rspec([
                ev('s2-a', 'alice', 3, {'a': dict(x=4)}),
                ev('s2-ctrl', 'bob', 3, {'ctrl': dict(x=8)}),
                late_ev,
            ]),
            # Round 3 (base=6, k=9): zero-weight R1 binding on `z` concurrent with `a` edit
            rspec([
                ev('s3-a', 'alice', 6, {'a': dict(x=12)}),
                ev('s3-z', 'bob', 6, {'z': dict(expr=aff([['a', 0]], 5))}),
                ev('s3-c', 'charlie', 6, {'c': dict(x=4)}),
            ]),
            # Round 4 (base=9, k=11): rebind `z` to `mux` (10 -> 14) as `b` updates to 14
            rspec([
                ev('s4-b', 'bob', 9, {'b': dict(x=14)}),
                ev('s4-z', 'charlie', 9, {'z': dict(expr=aff([['mux', 1]], 0))}),
            ]),
        ],
    ))

    # 4. three_round_five_proposal_coordination: 3 rounds, k = 13 committed, back-to-back p = 5 batches with 2-edge coordination
    out.append(dict(
        name='three_round_five_proposal_coordination',
        group='scripted_workflow',
        initial=base_scene_10(),
        history=[],
        rounds=[
            rspec([
                ev('m1-a', 'alice', 0, {'a': dict(x=4)}),
                ev('m1-sa', 'alice', 0, {'sa': dict(x=8)}, parent='m1-a'),
                ev('m1-b', 'bob', 0, {'b': dict(x=6)}),
                ev('m1-sb', 'bob', 0, {'sb': dict(x=9)}, parent='m1-b'),
                ev('m1-c', 'charlie', 0, {'c': dict(x=5)}),
            ]),
            # Round 2 (base=5, p=5 -> k=10): 2-edge coordination ('m2-a' -> 'm2-bind-a' and 'm2-b' -> 'm2-bind-b')
            rspec([
                ev('m2-a', 'alice', 5, {'a': dict(x=8)}),
                ev('m2-bind-b', 'alice', 5, {'b': dict(expr=aff([['sb', 1]], 0))}, parent='m2-a'),
                ev('m2-bind-a', 'bob', 5, {'a': dict(expr=aff([['sa', 1]], 0))}),
                ev('m2-z', 'bob', 5, {'z': dict(x=11)}, parent='m2-bind-a'),
                ev('m2-b', 'charlie', 5, {'b': dict(x=9)}),
            ]),
            rspec([
                ev('m3-sa', 'alice', 10, {'sa': dict(x=10)}),
                ev('m3-sb', 'bob', 10, {'sb': dict(x=12)}),
                ev('m3-d', 'charlie', 10, {'d': dict(x=4)}),
            ]),
        ],
    ))

    # 5. Control 1: four_round_abort_retain_and_recover (7 committed -> r3 ABORTED at k=10 + reconnect -> r4 carried retry ABORTED)
    r3_wrong_entry = [
        ev('k3-p', 'alice', 7, {'a': dict(x=5)}),
        ev('k3-q', 'bob', 7, {'a': dict(x=5)}),
        ev('k3-r', 'charlie', 7, {'a': dict(expr=aff([['b', 1]], 0))}),  # b is 3 != 5!
    ]
    out.append(dict(
        name='four_round_abort_retain_and_recover',
        group='targeted_control',
        initial=base_scene_10(),
        history=[],
        rounds=[
            rspec([
                ev('k1-a', 'alice', 0, {'a': dict(x=1)}),
                ev('k1-b', 'bob', 0, {'b': dict(x=3)}),
                ev('k1-c', 'charlie', 0, {'c': dict(x=4)}),
                ev('k1-d', 'charlie', 0, {'d': dict(x=2)}, parent='k1-c'),
            ]),
            rspec([
                ev('k2-sa', 'alice', 4, {'sa': dict(x=6)}),
                ev('k2-sb', 'bob', 4, {'sb': dict(x=8)}),
                ev('k2-z', 'charlie', 4, {'z': dict(x=5)}),
            ]),
            rspec(r3_wrong_entry, expected='ABORTED'),
            rspec(deepcopy(r3_wrong_entry), expected='ABORTED', carry=True),
        ],
    ))

    # 6. Control 2: four_round_five_proposal_cycle_guard (9 committed -> r4 p=5 4-binding cycle at k=14 ABORTED cleanly)
    out.append(dict(
        name='four_round_five_proposal_cycle_guard',
        group='targeted_control',
        initial=base_scene_10(),
        history=[],
        rounds=[
            rspec([
                ev('g1-a', 'alice', 0, {'a': dict(x=2)}),
                ev('g1-b', 'bob', 0, {'b': dict(x=2)}),
                ev('g1-c', 'charlie', 0, {'c': dict(x=2)}),
            ]),
            rspec([
                ev('g2-z', 'alice', 3, {'z': dict(x=2)}),
                ev('g2-sa', 'bob', 3, {'sa': dict(x=3)}),
                ev('g2-sb', 'charlie', 3, {'sb': dict(x=4)}),
            ]),
            rspec([
                ev('g3-d', 'alice', 6, {'d': dict(x=5)}),
                ev('g3-sa', 'bob', 6, {'sa': dict(x=6)}),
                ev('g3-sb', 'charlie', 6, {'sb': dict(x=7)}),
            ]),
            # Round 4 (base=9, p=5 -> k=14): a<-b<-c<-z<-a (every 2- and 3-subset SAFE, 4-cycle UNRESOLVED!)
            rspec([
                ev('g4-ab', 'alice', 9, {'a': dict(expr=aff([['b', 1]], 0))}),
                ev('g4-bc', 'alice', 9, {'b': dict(expr=aff([['c', 1]], 0))}, parent='g4-ab'),
                ev('g4-cz', 'bob', 9, {'c': dict(expr=aff([['z', 1]], 0))}),
                ev('g4-za', 'bob', 9, {'z': dict(expr=aff([['a', 1]], 0))}, parent='g4-cz'),
                ev('g4-d', 'charlie', 9, {'d': dict(x=9)}),
            ], expected='ABORTED'),
        ],
    ))

    assert len(out) == 6
    return out


def choose_order_unbounded(history, proposals, edges):
    plan = me_summary.build_plan_unbounded(history, proposals, edges)
    done = (1 << len(history)) - 1
    ordered = []
    while len(ordered) < len(proposals):
        eligible = [
            i for i in range(len(history), len(plan['events']))
            if not (done & (1 << i)) and (plan['execution'][i] & done) == plan['execution'][i]
        ]
        if not eligible:
            raise ValueError('no permitted execution order')
        chosen = min(eligible, key=lambda i: plan['events'][i]['id'])
        ordered.append(plan['events'][chosen]['id'])
        done |= (1 << chosen)
    return ordered


def freeze(stage, inputs):
    receipt_path = PRIOR / 'delivery-verification.json'
    receipt = read(receipt_path)
    mutable = {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}
    for p, h in receipt['artifacts'].items():
        if p not in mutable:
            assert sha(ROOT / p) == h, p
    dep = read(DEPENDENCY / 'installation.lock.json')
    for p, h in dep['files'].items():
        assert sha(DEPENDENCY / p) == h, p

    prior_lock = read(PRIOR / 'validated/plan.lock.json')
    paths = {ROOT / p for p in prior_lock['sources']}
    paths.update(p for p in HERE.iterdir() if p.is_file() and p.suffix in {'.py', '.md'})
    paths.update([
        PEER_SCRIPT,
        REOPEN_SCRIPT,
        ROOT / 'experiments/host-prefix-v1/evidence.py',
        ROOT / 'experiments/reuse-coordination-v1/host_client.py',
        ROOT / 'experiments/semantic-v2/blender_client.py',
    ])
    pending = [m for m in list(sys.modules.values()) if isinstance(m, ModuleType)] + [bs2, planner, protocol]
    visited = set()
    while pending:
        m = pending.pop()
        if id(m) in visited:
            continue
        visited.add(id(m))
        loc = getattr(m, '__file__', None)
        if not loc:
            continue
        p = Path(loc).resolve()
        if ROOT / 'experiments' not in p.parents or p.suffix != '.py':
            continue
        paths.add(p)
        pending.extend(v for v in vars(m).values() if isinstance(v, ModuleType))

    out = OUT / stage
    out.mkdir(parents=True, exist_ok=False)
    save(out / 'inputs.json', inputs)
    sources = {}
    for p in sorted(paths):
        rel = p.relative_to(ROOT)
        dest = out / 'snapshot' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(p.read_bytes())
        sources[rel.as_posix()] = sha(p)

    save(out / 'plan.lock.json', dict(
        created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        stage=stage,
        contract=CONTRACT,
        inputs_sha256=sha(out / 'inputs.json'),
        sources=sources,
        python=sys.version,
        executable=sys.executable,
        prior_receipt_sha256=sha(receipt_path),
        dependency_path=DEPENDENCY.relative_to(ROOT).as_posix(),
        dependency=dep,
        binaries={str(p): sha(p) for p in BINARIES},
    ))
    return out


def verify_snapshot(folder):
    lock = read(folder / 'plan.lock.json')
    assert sha(folder / 'inputs.json') == lock['inputs_sha256']
    for p, h in lock['sources'].items():
        assert sha(ROOT / p) == sha(folder / 'snapshot' / p) == h, p
    for p, h in lock['binaries'].items():
        assert sha(Path(p)) == h, p
    return lock


class Session:
    """Isolated protocol adapter binding Round to HC2-M1 exact_summary + staged_enum / cegar_plan."""
    def __init__(self, mode):
        assert mode in MODES
        self.mode = mode
        self.calls = []
        self.plans = []
        self.round_id = None

    def __enter__(self):
        self.saved = (protocol.engine, protocol.make_plan, me_plan.exact_summary)
        protocol.engine = SimpleNamespace(
            CONTRACT=CONTRACT,
            hc=me_summary.hc,
            new_work=me_summary.hc.kernel.new_work,
            assess=self.initialize,
        )
        protocol.make_plan = self.make_plan
        me_plan.exact_summary = self.invoke_search
        return self

    def __exit__(self, *exc):
        protocol.engine, protocol.make_plan, me_plan.exact_summary = self.saved

    def record(self, site, q, result):
        slim = dict(status=result['status'])
        if result['status'] == 'SAFE':
            slim['state'] = result['state']
        self.calls.append(deepcopy(dict(site=site, round_id=self.round_id, query=q, result=slim)))
        return result

    def initialize(self, initial, history, proposals, edges):
        q = dict(initial=initial, history=history, proposals=proposals, edges=edges)
        return self.record('initialize', q, self.saved[2](q))

    def invoke_search(self, q):
        return self.record('search', q, self.saved[2](q))

    def new_round(self, initial, history, epoch, round_id):
        self.round_id = round_id
        return protocol.Round(initial, history, MEMBERS, epoch, round_id, self)

    def make_plan(self, initial, history, proposals, cache=None, epoch='experiment'):
        q = deepcopy(dict(initial=initial, history=history, proposals=proposals, edges=planner.fixed_past(history, proposals)))
        start = len(self.calls)
        if self.mode == 'cegar_plan':
            result = me_plan.cegar_plan(q, capture=True)
        else:
            result = me_plan.staged_enum_unbounded(q, max_checks=1500)
        assert len(self.calls) - start == result['counts']['checks']
        self.plans.append(deepcopy(dict(round_id=self.round_id, query=q, result=result)))
        if result['status'] != 'PLANNED':
            return dict(status=result['status'], reason=result['base_label'], checks=result['counts']['checks'])
        edges = q['edges'] + result['extra_edges']
        return dict(
            status='PLANNED',
            mode='ORDERED' if result['extra_edges'] else 'DIRECT',
            edges=edges,
            extra_edges=result['extra_edges'],
            edge_count=result['min_edges'],
            order=choose_order_unbounded(history, proposals, edges),
            state=result['state'],
            checks=result['counts']['checks'],
            cache_hits=0,
        )


def replay(initial, events):
    work = dict(nodes_evaluated=0, state_evaluations=0)
    state = bs2.oracle.hc.kernel.settle(initial, work)
    rows = []
    for i, event in enumerate(events):
        state = bs2.oracle.hc.step(state, event, work)
        rows.append(dict(revision=i + 1, event=deepcopy(event), state=deepcopy(state)))
    return rows


def snapshot(room):
    return deepcopy(dict(
        phase=room.phase,
        state=room.state,
        history=room.history,
        journal=room.journal,
        packet=room.packet,
        requests=room.requests,
        deferred=room.deferred,
        reason=room.reason,
    ))


def verify_session(session):
    """Cross-verify every detector call against ideal_bfs + trace_smt_oracle, and every plan via zero-trust optimality verifier."""
    for row in session.calls:
        q = row['query']
        bfs = me_summary.ideal_bfs(q)
        smt = me_oracle.trace_smt_oracle(q, check_confluence=(len(q['history']) + len(q['proposals']) <= 8))
        assert bfs['status'] == smt['status'] == row['result']['status']
        if bfs['status'] == 'SAFE':
            assert bfs['state'] == smt['state'] == row['result']['state']
    verifications = []
    for row in session.plans:
        ver = me_oracle.verify_plan_optimality_independent(row['query'], row['result'], oracle_fn=me_summary.ideal_bfs)
        assert ver['verified']
        verifications.append(ver)
    return verifications


def prepare(stage):
    out = freeze(stage, dict(cases=cases(), modes=MODES, members=MEMBERS, contract=CONTRACT))
    fixtures = []
    for case in read(out / 'inputs.json')['cases']:
        models = {}
        for mode in MODES:
            rooms = []
            history = deepcopy(case['history'])
            with Session(mode) as session:
                for index, spec in enumerate(case['rounds'], 1):
                    room = session.new_round(case['initial'], history, 'epoch:' + case['name'], case['name'] + f':r{index}')
                    for e in spec['events']:
                        room.submit(e['client'], e)
                    for c in MEMBERS:
                        room.seal(c, [e['id'] for e in spec['events'] if e['client'] == c])
                    if room.phase == 'PREPARED':
                        if spec.get('late') is not None:
                            late_res = room.submit(spec['late']['client'], spec['late'])
                            assert late_res['status'] == 'DEFER_NEXT_ROUND'
                        for c in MEMBERS:
                            room.ready(c, room.epoch, room.packet['digest'])
                    assert room.phase == spec['expected'], (case['name'], mode, index, room.phase, room.reason)
                    steps = replay(case['initial'], room.history)
                    for item in room.journal:
                        assert item['state'] == steps[item['revision'] - 1]['state']
                    rooms.append(snapshot(room))
                    history = room.history
                vers = verify_session(session)
                models[mode] = dict(rooms=rooms, calls=session.calls, plans=session.plans, verifications=vers)
        # Verify exact room-by-room equivalence across staged_enum and cegar_plan!
        for r_s, r_c in zip(models['staged_enum']['rooms'], models['cegar_plan']['rooms']):
            assert r_s['phase'] == r_c['phase'] and r_s['state'] == r_c['state'] and r_s['history'] == r_c['history']
            if r_s['packet'] is not None:
                assert len(r_s['packet']['extra_edges']) == len(r_c['packet']['extra_edges'])
        fixtures.append(dict(
            case=case,
            models=models,
            root_state=bs2.oracle.hc.kernel.settle(case['initial'], dict(nodes_evaluated=0, state_evaluations=0)),
            bootstrap=replay(case['initial'], case['history']),
        ))
    save(out / 'fixtures.json', fixtures)
    summary = dict(
        status='pass',
        contract=CONTRACT,
        cases=len(fixtures),
        modes=MODES,
        rounds_per_mode=sum(len(f['case']['rounds']) for f in fixtures),
        max_committed_events=max(len(f['models']['cegar_plan']['rooms'][-1]['history']) for f in fixtures),
        max_attempted_events=max(
            len(p['query']['history']) + len(p['query']['proposals'])
            for f in fixtures for p in f['models']['cegar_plan']['plans']
        ),
        detector_calls={m: sum(len(f['models'][m]['calls']) for f in fixtures) for m in MODES},
        plan_calls={m: sum(len(f['models'][m]['plans']) for f in fixtures) for m in MODES},
        scope='Independent pure Python preflight with trace_smt_oracle + ideal_bfs + zero-trust plan optimality verification',
    )
    save(out / 'summary.json', summary)
    print('MH1_PREPARED_OK', encode(summary), flush=True)


if __name__ == '__main__':
    import traceback
    stage = sys.argv[1]
    assert not (OUT / stage).exists(), 'use a fresh stage; preserve previous attempts'
    try:
        prepare(stage)
    except Exception as exc:
        if (OUT / stage).exists():
            save(OUT / stage / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc()))
        raise
