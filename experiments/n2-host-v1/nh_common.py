"""NH1 fixtures and a private adapter to the unchanged sealed-round protocol."""
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/n2-host-v1/2026-12-03'
sys.path.insert(0, str(ROOT / 'experiments/protocol-opportunities-v1'))
from po_common import bs2, planner, protocol, search, exact, read, save, encode, decode, sha, DEPENDENCY
from po_cases import MEMBERS, corpus
import ae_n2_lean
from ae_support import oc1

MODES = ['oc1', 'n2_lean']
BINARIES = [Path(f'D:/Blender/blender-{v}-windows-x64/blender.exe') for v in ['4.5.15', '5.2.3']]
PRIOR = ROOT / 'results/protocol-opportunities-v1/2026-12-03'


def cases():
    rows = corpus()
    names = ['independent_adjustments', 'binding_then_source_follow',
             'local_revisions_then_link', 'freeze_then_source_follow']
    result = [deepcopy(next(c for c in rows if c['task'] == name and c['nodes'] == 8 and c['delivery'] == 'normal')) for name in names]
    for c in result: c['name'] = c['task']
    refusal = deepcopy(next(c for c in rows if c['task'] == 'same_values_wrong_entry'))
    refusal['rounds'].append(deepcopy(refusal['rounds'][0]))
    refusal['rounds'][1]['carry'] = True
    result += [refusal, deepcopy(next(c for c in rows if c['task'] == 'six_event_bound'))]
    assert all(not c['history'] for c in result)
    return result


def freeze(stage, inputs):
    receipt = read(PRIOR / 'delivery-verification.json')
    prior = read(PRIOR / 'measured/plan.lock.json')
    assert sha(PRIOR / 'measured/plan.lock.json') == receipt['artifacts'][(PRIOR / 'measured/plan.lock.json').relative_to(ROOT).as_posix()]
    for p, h in prior['sources'].items(): assert sha(ROOT / p) == h, p
    dep = read(DEPENDENCY / 'installation.lock.json')
    for p, h in dep['files'].items(): assert sha(DEPENDENCY / p) == h, p
    paths = {ROOT / p for p in prior['sources']}
    paths.update(p for p in HERE.iterdir() if p.suffix in {'.py', '.md', '.diff'})
    paths.update(ROOT / 'experiments/host-prefix-v1' / p for p in ['peer.py', 'reopen_peer.py', 'evidence.py'])
    paths.update(ROOT / p for p in ['experiments/reuse-coordination-v1/host_client.py', 'experiments/semantic-v2/blender_client.py'])
    pending = [m for m in list(sys.modules.values()) if isinstance(m, ModuleType)] + [bs2, planner, protocol]
    visited = set()
    while pending:
        m = pending.pop()
        if id(m) in visited: continue
        visited.add(id(m))
        location = getattr(m, '__file__', None)
        if not location: continue
        p = Path(location).resolve()
        if ROOT / 'experiments' not in p.parents or p.suffix != '.py': continue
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
    save(out / 'plan.lock.json', dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        inputs_sha256=sha(out / 'inputs.json'), sources=sources, python=sys.version, executable=sys.executable,
        prior_receipt=sha(PRIOR / 'delivery-verification.json'), dependency_path=DEPENDENCY.relative_to(ROOT).as_posix(), dependency=dep,
        binaries={str(p): sha(p) for p in BINARIES}))
    return out


def verify_snapshot(folder):
    lock = read(folder / 'plan.lock.json')
    assert sha(folder / 'inputs.json') == lock['inputs_sha256']
    for p, h in lock['sources'].items():
        assert sha(ROOT / p) == sha(folder / 'snapshot' / p) == h, p
    for p, h in lock['binaries'].items(): assert sha(Path(p)) == h, p


class Session:
    def __init__(self, mode):
        self.mode, self.calls, self.plans = mode, [], []
        self.round_id = None
        self.engine = ae_n2_lean.engine if mode == 'n2_lean' else oc1.ENGINES['combined']

    def __enter__(self):
        self.saved = protocol.engine, protocol.make_plan, self.engine.invoke
        protocol.engine = SimpleNamespace(CONTRACT=bs2.model.CONTRACT, hc=bs2.model.hc,
            new_work=bs2.model.new_work, assess=self.initialize)
        protocol.make_plan = self.make_plan
        self.engine.invoke = self.invoke_search
        return self

    def __exit__(self, *exc):
        protocol.engine, protocol.make_plan, self.engine.invoke = self.saved

    def record(self, site, q, result):
        self.calls.append(deepcopy(dict(site=site, round_id=self.round_id, query=q, result=result)))
        return result

    def initialize(self, initial, history, proposals, edges):
        q = dict(initial=initial, history=history, proposals=proposals, edges=edges)
        return self.record('initialize', q, bs2.model.assess(**q))

    def invoke_search(self, mode, q):
        return self.record('search', q, self.saved[2](mode, q))

    def new_round(self, initial, history, epoch, round_id):
        self.round_id = round_id
        return protocol.Round(initial, history, MEMBERS, epoch, round_id, self)

    def make_plan(self, initial, history, proposals, cache=None, epoch='experiment'):
        q = deepcopy(dict(initial=initial, history=history, proposals=proposals, edges=planner.fixed_past(history, proposals)))
        start = len(self.calls)
        result = search(q, self.mode, True)
        assert len(self.calls) - start == result['counts']['checks']
        self.plans.append(deepcopy(dict(round_id=self.round_id, query=q, result=result)))
        if result['status'] != 'PLANNED':
            return dict(status=result['status'], reason=result['base_label'], checks=result['counts']['checks'])
        edges = q['edges'] + result['extra_edges']
        return dict(status='PLANNED', mode='ORDERED' if result['extra_edges'] else 'DIRECT',
            edges=edges, extra_edges=result['extra_edges'], edge_count=result['min_edges'],
            order=planner.choose_order(history, proposals, edges), state=result['state'],
            checks=result['counts']['checks'], cache_hits=0)


def replay(initial, events):
    work = dict(nodes_evaluated=0, state_evaluations=0)
    state = bs2.oracle.hc.kernel.settle(initial, work)
    rows = []
    for i, event in enumerate(events):
        state = bs2.oracle.hc.step(state, event, work)
        rows.append(dict(revision=i + 1, event=deepcopy(event), state=deepcopy(state)))
    return rows


def snapshot(room):
    return deepcopy(dict(phase=room.phase, state=room.state, history=room.history, journal=room.journal,
        packet=room.packet, requests=room.requests, reason=room.reason))


def verify_session(session):
    for row in session.calls:
        ref = bs2.independent(row['query'])
        assert ref['status'] == row['result']['status']
        if ref['status'] == 'SAFE': assert ref['state'] == row['result']['state']
    refs = []
    for row in session.plans:
        ref = exact(row['query']); result = row['result']
        assert all(result[k] == ref[k] for k in ['status', 'min_edges', 'base_label'])
        if result['status'] == 'PLANNED':
            independent = bs2.independent(dict(row['query'], edges=row['query']['edges'] + result['extra_edges']))
            assert independent['status'] == 'SAFE' and independent['state'] == ref['state'] == result['state']
        refs.append(ref)
    return refs


def prepare(stage):
    out = freeze(stage, dict(cases=cases(), modes=MODES, members=MEMBERS))
    fixtures = []
    for case in read(out / 'inputs.json')['cases']:
        models = {}
        for mode in MODES:
            rooms, history = [], deepcopy(case['history'])
            with Session(mode) as session:
                for index, spec in enumerate(case['rounds'], 1):
                    room = session.new_round(case['initial'], history, 'epoch:' + case['name'], case['name'] + f':r{index}')
                    for e in spec['events']: room.submit(e['client'], e)
                    for c in MEMBERS: room.seal(c, [e['id'] for e in spec['events'] if e['client'] == c])
                    if room.phase == 'PREPARED':
                        for c in MEMBERS: room.ready(c, room.epoch, room.packet['digest'])
                    assert room.phase == spec['expected'], (case['name'], index, room.reason)
                    steps = replay(case['initial'], room.history)
                    for item in room.journal: assert item['state'] == steps[item['revision'] - 1]['state']
                    rooms.append(snapshot(room)); history = room.history
                refs = verify_session(session)
                models[mode] = dict(rooms=rooms, calls=session.calls, plans=session.plans, references=refs)
        assert encode(models['oc1']['rooms']) == encode(models['n2_lean']['rooms'])
        fixtures.append(dict(case=case, models=models,
            root_state=bs2.oracle.hc.kernel.settle(case['initial'], dict(nodes_evaluated=0, state_evaluations=0)),
            bootstrap=replay(case['initial'], case['history'])))
    save(out / 'fixtures.json', fixtures)
    summary = dict(status='pass', cases=len(fixtures), modes=MODES,
        plans=sum(len(m['plans']) for f in fixtures for m in f['models'].values()),
        detector_calls=sum(len(m['calls']) for f in fixtures for m in f['models'].values()),
        reference_edge_attempts=sum(len(r['attempts']) for f in fixtures for m in f['models'].values() for r in m['references']),
        scope='Independent pure Python preflight, not native execution')
    save(out / 'summary.json', summary)
    print(encode(summary), flush=True)


if __name__ == '__main__':
    import traceback
    stage = sys.argv[1]
    assert not (OUT / stage).exists(), 'use a fresh stage; preserve previous attempts'
    try: prepare(stage)
    except Exception as exc:
        if (OUT / stage).exists(): save(OUT / stage / 'failure.json', dict(error=repr(exc), traceback=traceback.format_exc()))
        raise
