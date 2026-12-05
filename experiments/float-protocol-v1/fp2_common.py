"""FP2 multi-round rational guarded protocol session, lineage log, 7 scenarios, and pure-Python preflight."""
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from fractions import Fraction as F
import hashlib
import importlib.util
from pathlib import Path
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/float-protocol-v1/2026-12-05'
PRIOR_RECEIPT = ROOT / '.research/verification/2026-12-04-antigravity-handoff-rev62.json'
DEPENDENCY = ROOT / 'tools/research-smt/oc1-python-20261202'
for _p in [DEPENDENCY, ROOT / 'experiments/multievent-scale-v1']:
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def _load(name, rel_path):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


codec = _load('fp2_ext_codec', 'experiments/semantic-v2/codec.py')
me_summary = _load('fp2_ext_me_summary', 'experiments/multievent-scale-v1/me_summary.py')
me_oracle = _load('fp2_ext_me_oracle', 'experiments/multievent-scale-v1/me_oracle.py')
ta1_guarded = _load('fp2_ext_ta1_guarded', 'experiments/me1-theory-audit-v1/guarded.py')
fp2_guard = _load('fp2_local_guard', 'experiments/float-protocol-v1/fp2_guard.py')

encode = codec.encode
decode = codec.decode
plain = codec.plain
EPS = fp2_guard.EPS
f32 = fp2_guard.f32

CONTRACT = 'HC2-M1-FP2-rational-guarded-host-v1'
BASE_CONTRACT = 'HC2-M1-unbounded-same-value-binding-v1'
MEMBERS = ['alice', 'bob', 'charlie']
MODES = ['staged_enum', 'cegar_plan']
REJECTION_CATEGORIES = {'SEMANTIC_CONFLICT', 'NUMERIC_GUARD', 'UNSUPPORTED_FCURVE', 'BUDGET_UNKNOWN'}
BINARIES = [Path(f'D:/Blender/blender-{v}-windows-x64/blender.exe') for v in ['4.5.15', '5.2.3']]
MUTABLE = {'.research/STATE.md', 'study/research-progress-2026-11-24.md'}


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def digest(obj):
    return hashlib.sha256(encode(obj).encode('utf-8')).hexdigest()


def save(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(encode(obj) + '\n', encoding='utf-8')


def read(path):
    return decode(Path(path).read_text(encoding='utf-8'))


def fixed_past(history, proposals):
    names = [e['id'] for e in history]
    later = [e['id'] for e in proposals]
    return [[a, b] for a in names for b in later] + [[names[i], names[i + 1]] for i in range(len(names) - 1)]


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


def settle_state(initial):
    work = me_summary.hc.kernel.new_work()
    return me_summary.hc.kernel.evaluate(initial, {}, work)


def replay_events(initial, events):
    work = me_summary.hc.kernel.new_work()
    state = me_summary.hc.kernel.evaluate(initial, {}, work)
    rows = []
    for i, ev_item in enumerate(events, 1):
        state = me_summary.hc.step(state, ev_item, work)
        rows.append(dict(revision=i, event=deepcopy(ev_item), state=deepcopy(state)))
    return rows


def aff(terms, bias=0):
    return dict(kind='affine', terms=[[s, F(w)] for s, w in terms], bias=F(bias))


def sel(control, threshold, low, high):
    return dict(kind='select', control=control, threshold=F(threshold), low=low, high=high)


def ev(eid, client, base, writes, parent=None):
    norm_writes = {}
    for k, patch in writes.items():
        np = {}
        if 'expr' in patch:
            np['expr'] = deepcopy(patch['expr'])
        if 'x' in patch:
            np['x'] = F(patch['x'])
        norm_writes[k] = np
    return dict(id=eid, client=client, base=base, parent=parent, writes=norm_writes)


def rspec(events, expected_phase='COMMITTED', expected_category='ACCEPTED', carry=False,
          sidecar=None, late=None, fault=None):
    return dict(
        events=events,
        expected_phase=expected_phase,
        expected_category=expected_category,
        carry=carry,
        sidecar=sidecar or {},
        late=late,
        fault=fault or {},
    )


def fp2_base_scene(a_val=F(1, 3), d_val=F(0)):
    st = {
        'a': dict(x=F(a_val), expr=None),
        'b': dict(x=F(2, 7), expr=None),
        'c': dict(x=F(3, 5), expr=None),
        'd': dict(x=F(d_val), expr=None),
        'sa': dict(x=F(3), expr=None),
        'ctrl': dict(x=F(0), expr=None),
        'lo': dict(x=F(-2, 7), expr=None),
        'hi': dict(x=F(5, 3), expr=None),
        't0': dict(x=F(0), expr=aff([['a', F(1, 3)], ['b', F(2, 7)]], F(1, 6))),
        'mux': dict(x=F(0), expr=sel('ctrl', F(1, 3), 'lo', 'hi')),
        'out': dict(x=F(0), expr=aff([['t0', F(1, 2)], ['mux', F(1, 3)]], F(1, 6))),
    }
    return settle_state(st)


def cases():
    out = []

    # 1. Sustained 4-round non-integer workflow (rev=12, fragmented TCP + out-of-order/duplicate commit)
    out.append(dict(
        name='rational_sustained_multistep_workflow',
        group='sustained_rational_workflow',
        initial=fp2_base_scene(),
        protected_outputs=sorted(fp2_base_scene().keys()),
        history=[],
        fragmented_tcp=True,
        rounds=[
            rspec([
                ev('r1-a', 'alice', 0, {'a': dict(x=F(10, 3))}),
                ev('r1-b', 'bob', 0, {'b': dict(x=F(5, 7))}),
                ev('r1-ctrl', 'charlie', 0, {'ctrl': dict(x=F(2, 15))}),
            ]),
            rspec([
                ev('r2-a0', 'alice', 3, {'a': dict(x=F(5, 7))}),
                ev('r2-a1', 'alice', 3, {'a': dict(x=F(6, 7))}, parent='r2-a0'),
                ev('r2-bind-a', 'bob', 3, {'a': dict(expr=aff([['sa', F(2, 7)]], 0))}),
                ev('r2-c', 'charlie', 3, {'c': dict(x=F(9, 5))}),
            ]),
            rspec([
                ev('r3-sa', 'alice', 7, {'sa': dict(x=F(7, 2))}),
                ev('r3-ctrl', 'bob', 7, {'ctrl': dict(x=F(8, 15))}),
                ev('r3-bind-c', 'charlie', 7, {'c': dict(expr=aff([['b', F(0)]], F(9, 5)))}),
            ]),
            rspec([
                ev('r4-freeze-t0', 'alice', 10, {'t0': dict(expr=None, x=F(69, 98))}),
                ev('r4-lo', 'bob', 10, {'lo': dict(x=F(-3, 7))}),
            ]),
        ],
    ))

    # 2. Select guard band (in-band + exact equality) -> 3-hop resubmission + stale READY + mid-commit reconnect
    g2_a = ev('g2-a', 'bob', 3, {'a': dict(x=F(4, 3))})
    out.append(dict(
        name='select_guard_band_reject_and_resubmit',
        group='numeric_guard_workflow',
        initial=fp2_base_scene(),
        protected_outputs=sorted(fp2_base_scene().keys()),
        history=[],
        fragmented_tcp=False,
        rounds=[
            rspec([
                ev('g1-lo', 'alice', 0, {'lo': dict(x=F(-3, 7))}),
                ev('g1-hi', 'bob', 0, {'hi': dict(x=F(7, 3))}),
                ev('g1-c', 'charlie', 0, {'c': dict(x=F(3, 7))}),
            ]),
            rspec([
                ev('g2-ctrl-band', 'alice', 3, {'ctrl': dict(x=F(1, 3) + F(1, 10**9))}),
                g2_a,
            ], expected_phase='ABORTED', expected_category='NUMERIC_GUARD'),
            rspec([
                ev('g3-ctrl-eq', 'alice', 3, {'ctrl': dict(x=F(1, 3))}),
                deepcopy(g2_a),
            ], expected_phase='ABORTED', expected_category='NUMERIC_GUARD',
               sidecar={'g3-ctrl-eq': dict(supersedes=['g2-ctrl-band'], remediation='test_exact_threshold_still_guarded')}),
            rspec([
                ev('g4-ctrl-safe', 'alice', 3, {'ctrl': dict(x=F(13, 30))}),
                ev('g4-sa', 'alice', 3, {'sa': dict(x=F(5, 2))}, parent='g4-ctrl-safe'),
                deepcopy(g2_a),
            ], sidecar={'g4-ctrl-safe': dict(supersedes=['g3-ctrl-eq'], remediation='shift_control_outside_guard_band')},
               fault=dict(stale_ready_client='bob', partial_commit_reconnect_client='alice')),
        ],
    ))

    # 3. Branch-stable large-scale > 1e-5 + intermediate-step-only guard violation -> clean resubmission
    s2_c = ev('s2-c', 'charlie', 2, {'c': dict(x=F(4, 5))})
    s3_a_safe = ev('s3-a-safe', 'alice', 2, {'a': dict(x=F(5, 3))})
    out.append(dict(
        name='intermediate_step_and_scale_bound_guard',
        group='numeric_guard_workflow',
        initial=fp2_base_scene(),
        protected_outputs=sorted(fp2_base_scene().keys()),
        history=[],
        fragmented_tcp=False,
        rounds=[
            rspec([
                ev('s1-a', 'alice', 0, {'a': dict(x=F(2, 3))}),
                ev('s1-ctrl', 'bob', 0, {'ctrl': dict(x=F(2))}),
            ]),
            rspec([
                ev('s2-scale', 'alice', 2, {'a': dict(x=F(1000000, 3))}),
                s2_c,
            ], expected_phase='ABORTED', expected_category='NUMERIC_GUARD'),
            rspec([
                s3_a_safe,
                ev('s3-b-band', 'bob', 2, {'ctrl': dict(x=F(1, 3) - F(1, 10**9))}),
                ev('s3-b-safe', 'bob', 2, {'ctrl': dict(x=F(2))}, parent='s3-b-band'),
                deepcopy(s2_c),
            ], expected_phase='ABORTED', expected_category='NUMERIC_GUARD',
               sidecar={'s3-a-safe': dict(supersedes=['s2-scale'], remediation='reduce_magnitude_within_eps_budget')}),
            rspec([
                deepcopy(s3_a_safe),
                ev('s4-b-clean', 'bob', 2, {'ctrl': dict(x=F(7, 3))}),
                deepcopy(s2_c),
            ], sidecar={'s4-b-clean': dict(supersedes=['s3-b-band', 's3-b-safe'], remediation='collapse_intermediate_unsafe_step')}),
        ],
    ))

    # 4. Default FCurve mapping (4.5.15 GENERATOR / 5.2.3 BEZIER) at BOTH gates + stale attestation rejection
    f2_sa = ev('f2-sa', 'alice', 2, {'sa': dict(x=F(9, 2))})
    f4_hi = ev('f4-hi', 'alice', 4, {'hi': dict(x=F(8, 3))})
    f4_bind_sa = ev('f4-bind-sa', 'bob', 4, {'sa': dict(expr=aff([['a', F(3)], ['b', F(0)]], F(1, 2)))})
    out.append(dict(
        name='default_fcurve_mapping_reject_and_resubmit',
        group='mapping_guard_workflow',
        initial=fp2_base_scene(),
        protected_outputs=sorted(fp2_base_scene().keys()),
        history=[],
        fragmented_tcp=False,
        rounds=[
            rspec([
                ev('f1-a', 'alice', 0, {'a': dict(x=F(4, 3))}),
                ev('f1-b', 'bob', 0, {'b': dict(x=F(6, 7))}),
            ]),
            rspec([
                f2_sa,
                ev('f2-bind-default', 'charlie', 2, {'c': dict(expr=aff([['a', F(1, 3)], ['b', F(2, 7)]], F(1, 6)))}),
            ], expected_phase='ABORTED', expected_category='UNSUPPORTED_FCURVE',
               sidecar={'f2-bind-default': dict(driver_mapping='default')}),
            rspec([
                deepcopy(f2_sa),
                ev('f3-bind-identity', 'charlie', 2, {'c': dict(expr=aff([['a', F(1, 3)], ['b', F(2, 7)]], F(1, 6)))}),
            ], sidecar={'f3-bind-identity': dict(
                driver_mapping='identity',
                supersedes=['f2-bind-default'],
                remediation='clear_fcurve_keyframes_and_modifiers',
            )}, fault=dict(stale_attestation_client='bob')),
            rspec([
                f4_hi,
                f4_bind_sa,
            ], expected_phase='ABORTED', expected_category='UNSUPPORTED_FCURVE',
               fault=dict(prepare_uncleaned_fcurve_client='bob')),
            rspec([
                deepcopy(f4_hi),
                deepcopy(f4_bind_sa),
            ], carry=True),
        ],
    ))

    # 5. Late DEFER_NEXT_ROUND (base=0 carried) + dyadic f32(1/3) freeze + f32!=1/3 takeover conflict + reconnect + exact resubmit
    late_c = ev('late-c', 'charlie', 0, {'c': dict(x=F(4, 5))})
    dyadic_third = F.from_float(f32(F(1, 3)))
    assert dyadic_third != F(1, 3) and abs(dyadic_third - F(1, 3)) < EPS
    d3_bind = ev('d3-bind-d', 'bob', 4, {'d': dict(expr=aff([['sa', F(1, 9)]], 0))})
    out.append(dict(
        name='dyadic_freeze_vs_rational_takeover_and_late_defer',
        group='freeze_semantics_and_defer',
        initial=fp2_base_scene(a_val=F(1), d_val=F(1, 3)),
        protected_outputs=sorted(fp2_base_scene(a_val=F(1), d_val=F(1, 3)).keys()),
        history=[],
        fragmented_tcp=False,
        rounds=[
            rspec([
                ev('d1-b', 'alice', 0, {'b': dict(x=F(3, 7))}),
                ev('d1-bind-d', 'bob', 0, {'d': dict(expr=aff([['a', F(1, 3)]], 0))}),
            ], late=late_c),
            rspec([
                ev('d2-freeze-f32', 'alice', 2, {'d': dict(expr=None, x=dyadic_third)}),
                late_c,
            ], sidecar={'d2-freeze-f32': dict(capture_freeze_policy='host_f32_dyadic')}),
            rspec([
                ev('d3-keep-f32', 'alice', 4, {'d': dict(x=dyadic_third)}),
                d3_bind,
            ], expected_phase='ABORTED', expected_category='SEMANTIC_CONFLICT',
               fault=dict(aborted_reconnect_client='bob')),
            rspec([
                ev('d4-align-exact', 'alice', 4, {'d': dict(x=F(1, 3))}),
                deepcopy(d3_bind),
            ], sidecar={'d4-align-exact': dict(
                supersedes=['d3-keep-f32'],
                remediation='align_free_write_from_dyadic_f32_to_exact_rational_intent',
            )}),
        ],
    ))

    # 6. TA1 budget UNKNOWN conservative abort (on 1-edge repairable batch!) + carried recovery
    u2_events = [
        ev('u2-raw-d', 'alice', 3, {'d': dict(x=F(2, 9))}),
        ev('u2-bind-d', 'bob', 3, {'d': dict(expr=aff([['sa', F(1, 3)]], 0))}),
    ]
    out.append(dict(
        name='budget_unknown_conservative_abort_and_recover',
        group='budget_guard_control',
        initial=fp2_base_scene(),
        protected_outputs=sorted(fp2_base_scene().keys()),
        history=[],
        fragmented_tcp=False,
        rounds=[
            rspec([
                ev('u1-a', 'alice', 0, {'a': dict(x=F(2, 3))}),
                ev('u1-sa', 'bob', 0, {'sa': dict(x=F(2, 3))}),
                ev('u1-c', 'charlie', 0, {'c': dict(x=F(2, 5))}),
            ]),
            rspec(u2_events, expected_phase='ABORTED', expected_category='BUDGET_UNKNOWN',
                  fault=dict(inject_unknown_call_index=2)),
            rspec(deepcopy(u2_events), carry=True),
        ],
    ))

    # 7. Unresolvable semantic conflict + unmodified CARRIED_RETRY still rejected
    x2_events = [
        ev('x2-p', 'alice', 3, {'d': dict(x=F(3, 7))}),
        ev('x2-q', 'bob', 3, {'d': dict(x=F(4, 7))}),
        ev('x2-r', 'charlie', 3, {'d': dict(expr=aff([['b', F(1, 3)]], 0))}),
    ]
    out.append(dict(
        name='unresolvable_conflict_carried_retry_guard',
        group='carried_retry_control',
        initial=fp2_base_scene(),
        protected_outputs=sorted(fp2_base_scene().keys()),
        history=[],
        fragmented_tcp=False,
        rounds=[
            rspec([
                ev('x1-a', 'alice', 0, {'a': dict(x=F(4, 3))}),
                ev('x1-b', 'bob', 0, {'b': dict(x=F(5, 7))}),
                ev('x1-c', 'charlie', 0, {'c': dict(x=F(6, 5))}),
            ]),
            rspec(x2_events, expected_phase='ABORTED', expected_category='SEMANTIC_CONFLICT'),
            rspec(deepcopy(x2_events), expected_phase='ABORTED', expected_category='SEMANTIC_CONFLICT', carry=True),
        ],
    ))

    assert len(out) == 7
    return out


class DispositionLog:
    """Sidecar tracker for immutable envelopes, duplicate/carried retries, and rejection->resubmission chains."""
    def __init__(self, epoch):
        self.epoch = epoch
        self.envelopes = {}
        self.submissions = []
        self.lineage_edges = []

    def register_submission(self, round_id, event, sidecar=None, is_carried=False):
        assert set(event) == {'id', 'client', 'base', 'parent', 'writes'}, set(event)
        meta = sidecar or {}
        op_id = event['id']
        if op_id in self.envelopes:
            if self.envelopes[op_id]['event'] != event:
                return dict(ok=False, reason='mutated_known_operation_id')
            kind = 'CARRIED_RETRY' if is_carried else 'DUPLICATE'
            self.submissions.append(dict(round_id=round_id, id=op_id, client=event['client'], kind=kind))
            return dict(ok=True, kind=kind)
        assert not is_carried, f'carried operation {op_id} missing from prior envelopes'
        sup = meta.get('supersedes', [])
        if isinstance(sup, str):
            sup = [sup]
        for orig_id in sup:
            assert orig_id in self.envelopes and orig_id != op_id, (orig_id, op_id)
            assert self.envelopes[orig_id]['event']['client'] == event['client']
            assert self.envelopes[orig_id]['committed_revision'] is None
            self.envelopes[orig_id]['superseded_by'].append(op_id)
            self.lineage_edges.append(dict(
                from_id=orig_id,
                to_id=op_id,
                round_id=round_id,
                client=event['client'],
                new_base=event['base'],
                new_parent=event['parent'],
                remediation=meta.get('remediation'),
            ))
        self.envelopes[op_id] = dict(
            event=deepcopy(event),
            first_round=round_id,
            driver_mapping=meta.get('driver_mapping', 'identity'),
            capture_freeze_policy=meta.get('capture_freeze_policy', 'rational_intent'),
            supersedes=list(sup),
            superseded_by=[],
            remediation=meta.get('remediation'),
            decisions=[],
            committed_revision=None,
        )
        self.submissions.append(dict(round_id=round_id, id=op_id, client=event['client'], kind='NEW'))
        return dict(ok=True, kind='NEW')

    def record_deferred(self, round_id, op_id):
        self.envelopes[op_id]['decisions'].append(dict(
            round_id=round_id, phase='DEFERRED', category='DEFER_NEXT_ROUND', committed_revision=None,
        ))

    def record_round_decision(self, round_id, sealed_ids, phase, category, certificate, journal):
        rev_map = {item['event']['id']: item['revision'] for item in journal}
        cert_kind = certificate['kind'] if certificate else None
        for op_id in sorted(sealed_ids):
            rev = rev_map.get(op_id)
            if rev is not None:
                self.envelopes[op_id]['committed_revision'] = rev
            self.envelopes[op_id]['decisions'].append(dict(
                round_id=round_id,
                phase=phase,
                category=category,
                certificate_kind=cert_kind,
                committed_revision=rev,
            ))

    def resolved_chains(self):
        roots = [
            op_id for op_id, info in sorted(self.envelopes.items())
            if not info['supersedes'] and info['superseded_by']
        ]
        chains = []
        for root_id in roots:
            hops = [root_id]
            cur = root_id
            while self.envelopes[cur]['superseded_by']:
                nxt = self.envelopes[cur]['superseded_by'][-1]
                hops.append(nxt)
                cur = nxt
            term = self.envelopes[cur]
            chains.append(dict(
                original_id=root_id,
                terminal_id=cur,
                client=term['event']['client'],
                hops=hops,
                hop_details=[
                    dict(
                        id=h,
                        base=self.envelopes[h]['event']['base'],
                        parent=self.envelopes[h]['event']['parent'],
                        driver_mapping=self.envelopes[h]['driver_mapping'],
                        capture_freeze_policy=self.envelopes[h]['capture_freeze_policy'],
                        remediation=self.envelopes[h]['remediation'],
                        decisions=deepcopy(self.envelopes[h]['decisions']),
                    )
                    for h in hops
                ],
                final_committed_revision=term['committed_revision'],
            ))
        return chains

    def snapshot(self):
        return deepcopy(dict(
            epoch=self.epoch,
            envelopes=self.envelopes,
            submissions=self.submissions,
            lineage_edges=self.lineage_edges,
            chains=self.resolved_chains(),
        ))


class FP2Session:
    """Isolated session binding GuardedRound to TA1 guarded.plan + exact_summary + FP2 step guard."""
    def __init__(self, mode, epoch):
        assert mode in MODES
        self.mode = mode
        self.epoch = epoch
        self.calls = []
        self.plans = []
        self.round_id = None
        self._round_call_idx = 0
        self._inject_unknown_idx = None
        self.disposition = DispositionLog(epoch)

    def assess_prefix(self, initial, history):
        q = dict(initial=initial, history=history, proposals=[], edges=fixed_past(history, []))
        return me_summary.exact_summary(q)

    def _invoke_detector(self, query):
        self._round_call_idx += 1
        if self._inject_unknown_idx is not None and self._round_call_idx == self._inject_unknown_idx:
            res = dict(status='UNKNOWN', reason='injected_z3_timeout_15000ms', injected=True)
            self.calls.append(deepcopy(dict(
                round_id=self.round_id, call_index=self._round_call_idx,
                injected=True, query=query, result=res,
            )))
            return res
        res = me_summary.exact_summary(query)
        slim = dict(status=res['status'])
        if res['status'] == 'SAFE':
            slim['state'] = res['state']
        self.calls.append(deepcopy(dict(
            round_id=self.round_id, call_index=self._round_call_idx,
            injected=False, query=query, result=slim,
        )))
        return res

    def plan_and_guard(self, initial, history, base_state, proposals, protected_outputs, inject_unknown_call_index=None):
        q = deepcopy(dict(initial=initial, history=history, proposals=proposals, edges=fixed_past(history, proposals)))
        self._round_call_idx = 0
        self._inject_unknown_idx = inject_unknown_call_index
        start_len = len(self.calls)
        mode_key = 'cegar' if self.mode == 'cegar_plan' else 'staged'
        kw = dict(capture=True) if mode_key == 'cegar' else dict(max_checks=1500)
        raw = ta1_guarded.plan(q, mode=mode_key, detector=self._invoke_detector, **kw)
        self._inject_unknown_idx = None

        checks = raw['detector_calls'] if raw['status'] == 'UNKNOWN' else raw['counts']['checks']
        assert len(self.calls) - start_len == checks, (len(self.calls) - start_len, checks)

        if raw['status'] == 'UNKNOWN':
            cert = dict(
                kind='budget_unknown',
                detector_calls=checks,
                interrupted_decision=deepcopy(raw['interrupted_decision']),
                certificate=None,
            )
            rec = dict(round_id=self.round_id, query=q, raw_plan=raw, decision='REJECTED',
                       category='BUDGET_UNKNOWN', detector_calls=checks, certificate=cert, guard=None)
            self.plans.append(deepcopy(rec))
            return rec

        if raw['status'] != 'PLANNED':
            cert = dict(
                kind='semantic_conflict',
                planner_status=raw['status'],
                base_label=raw.get('base_label'),
                planner_certificate=deepcopy(raw.get('certificate')),
                detector_calls=checks,
            )
            rec = dict(round_id=self.round_id, query=q, raw_plan=raw, decision='REJECTED',
                       category='SEMANTIC_CONFLICT', detector_calls=checks, certificate=cert, guard=None)
            self.plans.append(deepcopy(rec))
            return rec

        edges = q['edges'] + raw['extra_edges']
        order = choose_order_unbounded(history, proposals, edges)
        lookup = {e['id']: e for e in proposals}
        cur = deepcopy(base_state)
        step_states = []
        work = me_summary.hc.kernel.new_work()
        for name in order:
            cur = me_summary.hc.step(cur, lookup[name], work)
            step_states.append(deepcopy(cur))
        assert step_states[-1] == raw['state']

        guard = fp2_guard.evaluate_sequence_guard(base_state, step_states, order, protected_outputs)
        if not guard['accepted']:
            cert = dict(
                kind='numeric_guard',
                subreason=guard['subreason'],
                failed_step=guard['failed_step'],
                failed_event=guard['failed_event'],
                intermediate_only_violation=guard['intermediate_only_violation'],
                final_state_accepted=guard['final_state_accepted'],
                unstable_selects=guard['unstable_selects'],
                exceeded_outputs=guard['exceeded_outputs'],
                detector_calls=checks,
            )
            rec = dict(
                round_id=self.round_id, query=q, raw_plan=raw, decision='REJECTED',
                category='NUMERIC_GUARD', detector_calls=checks, order=order,
                extra_edges=raw['extra_edges'], min_edges=raw['min_edges'],
                certificate=cert, guard=guard,
            )
            self.plans.append(deepcopy(rec))
            return rec

        rec = dict(
            round_id=self.round_id, query=q, raw_plan=raw, decision='PLANNED',
            category='ACCEPTED', mode=('ORDERED' if raw['extra_edges'] else 'DIRECT'),
            edges=edges, extra_edges=raw['extra_edges'], min_edges=raw['min_edges'],
            order=order, state=raw['state'], step_states=step_states,
            detector_calls=checks, certificate=dict(kind='accepted_guarded_plan', detector_calls=checks),
            guard=guard,
        )
        self.plans.append(deepcopy(rec))
        return rec

    def new_round(self, initial, history, round_id, protected_outputs, inject_unknown_call_index=None):
        self.round_id = round_id
        return GuardedRound(
            initial=initial,
            history=history,
            members=MEMBERS,
            epoch=self.epoch,
            round_id=round_id,
            protected_outputs=protected_outputs,
            session=self,
            inject_unknown_call_index=inject_unknown_call_index,
        )


class GuardedRound:
    """Three-checkpoint central batch round with 4 explicit rejection categories and fresh attestation checks."""
    def __init__(self, initial, history, members, epoch, round_id, protected_outputs, session,
                 inject_unknown_call_index=None):
        self.initial = deepcopy(initial)
        self.history = deepcopy(history)
        self.members = set(members)
        self.epoch = epoch
        self.round_id = round_id
        self.protected_outputs = sorted(protected_outputs)
        self.session = session
        self.inject_unknown_call_index = inject_unknown_call_index

        prefix_res = session.assess_prefix(self.initial, self.history)
        if prefix_res['status'] != 'SAFE':
            raise ValueError('invalid committed prefix: ' + prefix_res['status'])
        self.state = deepcopy(prefix_res['state'])
        base_guard = fp2_guard.evaluate_state_guard(self.state, self.protected_outputs)
        assert base_guard['accepted'], 'committed base state violates numerical guard'
        self.base_guard = base_guard
        self.base_revision = len(self.history)
        self.context_hash = self.context_digest()

        self.phase = 'COLLECT'
        self.category = None
        self.reason = None
        self.certificate = None
        self.requests = {}
        self.proposal_inspections = {}
        self.sealed = {}
        self.deferred = {}
        self.ready_members = set()
        self.attestations = {}
        self.applied_members = set()
        self.journal = []
        self.packet = None
        self.plan = None

    def context_digest(self):
        return digest(dict(contract=CONTRACT, epoch=self.epoch, initial=self.initial, history=self.history))

    def submit(self, client, event, sidecar=None, inspection=None, is_carried=False):
        if client not in self.members or event.get('client') != client:
            return dict(status='INVALID', reason='participant mismatch')
        if set(event) != {'id', 'client', 'base', 'parent', 'writes'}:
            return dict(status='INVALID', reason='unexpected envelope fields')
        name = event.get('id')
        if not isinstance(name, str) or not name:
            return dict(status='INVALID', reason='missing operation id')
        if name in self.requests:
            if self.requests[name] == event:
                self.session.disposition.register_submission(self.round_id, event, sidecar, is_carried=False)
                return dict(status='DUPLICATE', reason='known id')
            return dict(status='INVALID', reason='mutated payload for known id')
        if any(e['id'] == name for e in self.history):
            prev = next(e for e in self.history if e['id'] == name)
            return dict(status=('ALREADY_COMMITTED' if prev == event else 'INVALID'))

        reg = self.session.disposition.register_submission(self.round_id, event, sidecar, is_carried=is_carried)
        if not reg['ok']:
            return dict(status='INVALID', reason=reg['reason'])

        self.requests[name] = deepcopy(event)
        meta = sidecar or {}
        insp = inspection if inspection is not None else dict(
            mapping_supported=(meta.get('driver_mapping', 'identity') == 'identity'),
            driver_mapping=meta.get('driver_mapping', 'identity'),
            drivers={},
        )
        self.proposal_inspections[name] = deepcopy(insp)

        if self.phase != 'COLLECT' or (client in self.sealed and name not in self.sealed[client]):
            self.deferred[name] = deepcopy(event)
            self.session.disposition.record_deferred(self.round_id, name)
            return dict(status='DEFER_NEXT_ROUND', id=name)

        self._maybe_prepare()
        return dict(status='RECEIVED', phase=self.phase, submission_kind=reg['kind'])

    def seal(self, client, ids):
        if client not in self.members or len(ids) != len(set(ids)):
            return dict(status='INVALID_SEAL')
        if client in self.sealed:
            return dict(status=('DUPLICATE' if self.sealed[client] == set(ids) else 'INVALID_SEAL'))
        if self.phase != 'COLLECT':
            return dict(status='ROUND_CLOSED')
        self.sealed[client] = set(ids)
        self._maybe_prepare()
        return dict(status='SEALED', phase=self.phase, category=self.category)

    def _maybe_prepare(self):
        if self.phase != 'COLLECT' or self.members != self.sealed.keys():
            return
        ids = set().union(*self.sealed.values())
        if not ids <= self.requests.keys():
            return
        if any(self.requests[name]['client'] != client for client, names in self.sealed.items() for name in names):
            self.abort('SEMANTIC_CONFLICT', dict(kind='seal_ownership_mismatch'), ids)
            return
        for name, event in self.requests.items():
            if name not in ids and name not in self.deferred:
                self.deferred[name] = deepcopy(event)
                self.session.disposition.record_deferred(self.round_id, name)

        # Checkpoint 1: Collect/Prepare mapping precondition check
        bad_map = sorted(name for name in ids if not self.proposal_inspections[name].get('mapping_supported', False))
        if bad_map:
            cert = dict(
                kind='proposal_unsupported_fcurve',
                stage='collect_prepare_gate',
                offending_ids=bad_map,
                inspections={k: deepcopy(self.proposal_inspections[k]) for k in bad_map},
            )
            self.abort('UNSUPPORTED_FCURVE', cert, ids)
            return

        proposals = [self.requests[name] for name in sorted(ids)]
        plan = self.session.plan_and_guard(
            self.initial, self.history, self.state, proposals,
            self.protected_outputs, self.inject_unknown_call_index,
        )
        self.plan = plan
        if plan['decision'] != 'PLANNED':
            self.abort(plan['category'], plan['certificate'], ids)
            return

        packet = dict(
            type='prepare',
            contract=CONTRACT,
            epoch=self.epoch,
            round_id=self.round_id,
            base_revision=self.base_revision,
            context_hash=self.context_hash,
            members=sorted(self.members),
            protected_outputs=self.protected_outputs,
            required_driver_mapping='identity',
            events=deepcopy(proposals),
            order=plan['order'],
            edges=plan['edges'],
            extra_edges=plan['extra_edges'],
            mode=plan['mode'],
            step_states=deepcopy(plan['step_states']),
            step_guards=deepcopy(plan['guard']['steps']),
            final_state=deepcopy(plan['state']),
        )
        packet['digest'] = digest(packet)
        self.packet = packet
        self.phase = 'PREPARED'
        self.category = 'PREPARED'

    def prepare_message(self):
        return deepcopy(self.packet)

    def ready(self, client, epoch, plan_digest, attestation=None):
        if client not in self.members or epoch != self.epoch or self.packet is None or plan_digest != self.packet['digest']:
            return dict(status='INVALID_ACK', reason='digest_or_epoch_mismatch', phase=self.phase)
        if self.phase == 'COMMITTED':
            return dict(status='ALREADY_COMMITTED', revision=len(self.history))
        if self.phase != 'PREPARED':
            return dict(status='ROUND_CLOSED', phase=self.phase)
        if (
            not isinstance(attestation, dict)
            or attestation.get('epoch') != self.epoch
            or attestation.get('round_id') != self.round_id
            or attestation.get('digest') != self.packet['digest']
            or attestation.get('client') != client
        ):
            return dict(status='INVALID_ACK', reason='stale_or_mismatched_mapping_attestation', phase=self.phase)

        self.attestations[client] = deepcopy(attestation)
        self.ready_members.add(client)
        if self.ready_members != self.members:
            return dict(status='WAIT_READY', remaining=sorted(self.members - self.ready_members))
        return self._commit()

    def _commit(self):
        sealed_ids = set().union(*self.sealed.values())
        if self.context_digest() != self.context_hash or len(self.history) != self.base_revision:
            return self.abort('SEMANTIC_CONFLICT', dict(kind='prepared_context_changed'), sealed_ids)

        # Checkpoint 3: Pre-commit verification of fresh client mapping attestations
        bad_clients = sorted(c for c, att in self.attestations.items() if not att.get('mapping_supported', False))
        if bad_clients:
            cert = dict(
                kind='prepare_attestation_unsupported_fcurve',
                stage='pre_commit_gate',
                offending_clients=bad_clients,
                attestations=deepcopy(self.attestations),
            )
            return self.abort('UNSUPPORTED_FCURVE', cert, sealed_ids)

        current = deepcopy(self.state)
        proposed_history = deepcopy(self.history)
        journal = []
        step_states = []
        lookup = {e['id']: e for e in self.packet['events']}
        work = me_summary.hc.kernel.new_work()
        for idx, name in enumerate(self.packet['order'], 1):
            event = lookup[name]
            current = me_summary.hc.step(current, event, work)
            step_states.append(deepcopy(current))
            proposed_history.append(deepcopy(event))
            step_guard = self.packet['step_guards'][idx]
            journal.append(dict(
                type='commit',
                epoch=self.epoch,
                round_id=self.round_id,
                digest=self.packet['digest'],
                revision=len(proposed_history),
                event=deepcopy(event),
                state=deepcopy(current),
                guard=deepcopy(step_guard),
            ))
        assert current == self.packet['final_state']
        recheck = fp2_guard.evaluate_sequence_guard(self.state, step_states, self.packet['order'], self.protected_outputs)
        assert recheck['accepted'], 'pre-commit guard recheck failed'

        self.history = proposed_history
        self.state = current
        self.journal = journal
        self.phase = 'COMMITTED'
        self.category = 'ACCEPTED'
        self.certificate = dict(kind='committed', revision=len(self.history), count=len(journal))
        self.session.disposition.record_round_decision(
            self.round_id, sealed_ids, 'COMMITTED', 'ACCEPTED', self.certificate, self.journal,
        )
        return dict(status='COMMITTED', category='ACCEPTED', revision=len(self.history), count=len(journal))

    def abort(self, category, certificate, sealed_ids=None):
        assert category in REJECTION_CATEGORIES, category
        if self.phase == 'COMMITTED':
            return dict(status='TOO_LATE', revision=len(self.history))
        self.phase = 'ABORTED'
        self.category = category
        self.reason = f"{category}:{certificate['kind']}"
        self.certificate = deepcopy(certificate)
        self.packet = None
        if sealed_ids is not None:
            self.session.disposition.record_round_decision(
                self.round_id, sealed_ids, 'ABORTED', category, self.certificate, [],
            )
        return dict(
            status='ABORTED',
            category=category,
            reason=self.reason,
            certificate=deepcopy(certificate),
            retained_ids=sorted(self.requests),
            revision=len(self.history),
        )

    def resume(self, client, epoch, revision):
        if client not in self.members or epoch != self.epoch or not (self.base_revision <= revision <= len(self.history)):
            return dict(status='RESYNC_REQUIRED')
        return dict(
            status='REPLAY',
            phase=self.phase,
            category=self.category,
            commits=deepcopy([m for m in self.journal if m['revision'] > revision]),
            revision=len(self.history),
            retained_ids=sorted(set(self.requests) - {e['id'] for e in self.history}),
        )

    def acknowledge_applied(self, client, epoch, plan_digest, revision):
        if (
            self.phase != 'COMMITTED' or client not in self.members or epoch != self.epoch
            or plan_digest != self.packet['digest'] or revision != len(self.history)
        ):
            return dict(status='INVALID_APPLIED_ACK')
        self.applied_members.add(client)
        return dict(status='APPLIED', all_applied=(self.applied_members == self.members))


def room_snapshot(room):
    return deepcopy(dict(
        round_id=room.round_id,
        phase=room.phase,
        category=room.category,
        reason=room.reason,
        certificate=room.certificate,
        state=room.state,
        base_guard=room.base_guard,
        history=room.history,
        journal=room.journal,
        packet=room.packet,
        requests=room.requests,
        deferred=room.deferred,
    ))


def freeze(stage, inputs):
    prior = read(PRIOR_RECEIPT)
    assert prior['revision'] == 62 and prior['status'] == 'pass_with_inherited_disclosed_gaps'
    for p, h in prior['artifacts'].items():
        if p not in MUTABLE:
            assert sha(ROOT / p) == h, p
    dep = read(DEPENDENCY / 'installation.lock.json')
    for p, h in dep['files'].items():
        assert sha(DEPENDENCY / p) == h, p
    for b in BINARIES:
        assert b.is_file(), b

    paths = set(p for p in HERE.iterdir() if p.is_file() and p.suffix in {'.py', '.md'})
    paths.update([
        ROOT / 'experiments/float-boundary-v1/model.py',
        ROOT / 'experiments/float-boundary-v1/host.py',
        ROOT / 'experiments/me1-theory-audit-v1/guarded.py',
        ROOT / 'experiments/multievent-scale-v1/me_summary.py',
        ROOT / 'experiments/multievent-scale-v1/me_plan.py',
        ROOT / 'experiments/multievent-scale-v1/me_oracle.py',
        ROOT / 'experiments/semantic-v2/codec.py',
        ROOT / 'experiments/semantic-v2/blender_client.py',
        ROOT / 'experiments/semantic-v2/detector.py',
        ROOT / 'experiments/history-v1/admission.py',
        ROOT / 'experiments/history-v1/oracle.py',
    ])
    pending = [m for m in list(sys.modules.values()) if isinstance(m, ModuleType)]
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
        base_contract=BASE_CONTRACT,
        inputs_sha256=sha(out / 'inputs.json'),
        sources=sources,
        python=sys.version,
        executable=sys.executable,
        prior_receipt=PRIOR_RECEIPT.relative_to(ROOT).as_posix(),
        prior_receipt_sha256=sha(PRIOR_RECEIPT),
        dependency_path=DEPENDENCY.relative_to(ROOT).as_posix(),
        dependency=dep,
        binaries={str(p): sha(p) for p in BINARIES},
    ))
    return out


def verify_snapshot(folder):
    lock = read(folder / 'plan.lock.json')
    assert sha(folder / 'inputs.json') == lock['inputs_sha256']
    assert sha(ROOT / lock['prior_receipt']) == lock['prior_receipt_sha256']
    for p, h in lock['sources'].items():
        assert sha(ROOT / p) == sha(folder / 'snapshot' / p) == h, p
    for p, h in lock['binaries'].items():
        assert sha(Path(p)) == h, p
    for p, h in lock['dependency']['files'].items():
        assert sha(ROOT / lock['dependency_path'] / p) == h, p
    return lock


def verify_session_independent(session):
    """Verify every non-injected detector call, every determinate plan, and every step guard against independent oracles."""
    det_verifications = 0
    for row in session.calls:
        if row['injected']:
            assert row['result']['status'] == 'UNKNOWN'
            continue
        q = row['query']
        bfs = me_summary.ideal_bfs(q)
        smt = me_oracle.trace_smt_oracle(q, check_confluence=(len(q['history']) + len(q['proposals']) <= 8))
        assert bfs['status'] == smt['status'] == row['result']['status'], (row['round_id'], bfs['status'], smt['status'], row['result']['status'])
        if bfs['status'] == 'SAFE':
            assert bfs['state'] == smt['state'] == row['result']['state']
        det_verifications += 1

    plan_verifications = []
    guard_verifications = 0
    for row in session.plans:
        if row['category'] == 'BUDGET_UNKNOWN':
            assert row['raw_plan']['status'] == 'UNKNOWN' and row['raw_plan']['certificate'] is None
            # Also verify independently that without injection the underlying query IS 1-edge repairable!
            ind_ver = me_oracle.verify_plan_optimality_independent(
                row['query'],
                dict(status='PLANNED', base_label='CONFLICT', min_edges=1, extra_edges=[['u2-raw-d', 'u2-bind-d']],
                     state=me_summary.ideal_bfs(dict(
                         initial=row['query']['initial'],
                         history=row['query']['history'],
                         proposals=row['query']['proposals'],
                         edges=row['query']['edges'] + [['u2-raw-d', 'u2-bind-d']],
                     ))['state']),
                oracle_fn=me_summary.ideal_bfs,
            )
            assert ind_ver['verified']
            plan_verifications.append(dict(round_id=row['round_id'], verification_kind='budget_unknown_on_repairable_verified', verified=True))
            continue

        ver = me_oracle.verify_plan_optimality_independent(row['query'], row['raw_plan'], oracle_fn=me_summary.ideal_bfs)
        assert ver['verified']
        plan_verifications.append(dict(round_id=row['round_id'], verification_kind='determinate_plan_verified', **ver))

        if row['guard'] is not None:
            g = row['guard']
            base_st = g['steps'][0]
            # Reconstruct exact step states independently via oracle replay
            base_full = replay_events(row['query']['initial'], row['query']['history'])
            s0 = base_full[-1]['state'] if base_full else settle_state(row['query']['initial'])
            lookup = {e['id']: e for e in row['query']['proposals']}
            work = me_oracle.hc.kernel.new_work() if hasattr(me_oracle.hc.kernel, 'new_work') else dict(nodes_evaluated=0, state_evaluations=0)
            s_cur = deepcopy(s0)
            s_list = []
            for eid in row['order']:
                s_cur = me_oracle.hc.step(s_cur, lookup[eid], work)
                s_list.append(deepcopy(s_cur))
            ref_g = fp2_guard.verify_sequence_guard_independent(s0, s_list, row['order'], base_st['protected_outputs'])
            assert ref_g['accepted'] == g['accepted']
            assert ref_g['failed_step'] == g['failed_step'] and ref_g['failed_event'] == g['failed_event']
            assert ref_g['final_state_accepted'] == g['final_state_accepted']
            for gs, rs in zip(g['steps'], ref_g['steps']):
                assert gs['values'] == rs['values'] and gs['bounds'] == rs['bounds'] and gs['guards'] == rs['guards']
            guard_verifications += 1

    return dict(
        detector_verifications=det_verifications,
        plan_verifications=plan_verifications,
        guard_verifications=guard_verifications,
    )


def prepare(stage):
    out = freeze(stage, dict(cases=cases(), modes=MODES, members=MEMBERS, contract=CONTRACT, eps=EPS))
    fixtures = []
    for case in read(out / 'inputs.json')['cases']:
        models = {}
        for mode in MODES:
            epoch = 'epoch:' + case['name']
            session = FP2Session(mode, epoch)
            rooms = []
            history = deepcopy(case['history'])
            retained_by_client = {c: {} for c in MEMBERS}

            for index, spec in enumerate(case['rounds'], 1):
                fault = spec['fault']
                room = session.new_round(
                    case['initial'], history, f"{case['name']}:r{index}",
                    case['protected_outputs'], fault.get('inject_unknown_call_index'),
                )
                sidecar_map = spec['sidecar']
                # Handle superseding removals before submitting round proposals
                for ev_item in spec['events']:
                    meta = sidecar_map.get(ev_item['id'], {})
                    sup = meta.get('supersedes', [])
                    if isinstance(sup, str):
                        sup = [sup]
                    for old_id in sup:
                        retained_by_client[ev_item['client']].pop(old_id, None)

                for ev_item in spec['events']:
                    c = ev_item['client']
                    is_carried = (ev_item['id'] in retained_by_client[c])
                    meta = sidecar_map.get(ev_item['id'], {})
                    map_mode = meta.get('driver_mapping', 'identity')
                    insp = dict(
                        mapping_supported=(map_mode == 'identity'),
                        driver_mapping=map_mode,
                        drivers={},
                    )
                    res = room.submit(c, ev_item, sidecar=meta, inspection=insp, is_carried=is_carried)
                    assert res['status'] == 'RECEIVED', (case['name'], index, ev_item['id'], res)

                for c in MEMBERS:
                    room.seal(c, [e['id'] for e in spec['events'] if e['client'] == c])

                if room.phase == 'PREPARED':
                    if spec.get('late') is not None:
                        late_ev = spec['late']
                        late_res = room.submit(late_ev['client'], late_ev, sidecar={}, is_carried=False)
                        assert late_res['status'] == 'DEFER_NEXT_ROUND'
                    uncleaned_client = fault.get('prepare_uncleaned_fcurve_client')
                    for c in MEMBERS:
                        att = dict(
                            epoch=epoch,
                            round_id=room.round_id,
                            digest=room.packet['digest'],
                            client=c,
                            mapping_supported=(c != uncleaned_client),
                            step_count=len(room.packet['order']),
                            details=('simulated_uncleaned_fcurve' if c == uncleaned_client else 'identity_verified'),
                        )
                        room.ready(c, epoch, room.packet['digest'], att)

                assert room.phase == spec['expected_phase'], (case['name'], mode, index, room.phase, room.category)
                assert room.category == spec['expected_category'], (case['name'], mode, index, room.category, spec['expected_category'])
                steps = replay_events(case['initial'], room.history)
                for item in room.journal:
                    assert item['state'] == steps[item['revision'] - 1]['state']

                accepted_ids = {e['id'] for e in room.history}
                for c in MEMBERS:
                    cur_pending = dict(retained_by_client[c])
                    for k, e in room.requests.items():
                        if e['client'] == c and k not in accepted_ids:
                            cur_pending[k] = deepcopy(e)
                    for k in list(cur_pending):
                        if k in accepted_ids:
                            cur_pending.pop(k)
                    retained_by_client[c] = cur_pending

                rooms.append(room_snapshot(room))
                history = room.history

            vers = verify_session_independent(session)
            models[mode] = dict(
                rooms=rooms,
                calls=session.calls,
                plans=session.plans,
                disposition=session.disposition.snapshot(),
                verifications=vers,
            )

        for r_s, r_c in zip(models['staged_enum']['rooms'], models['cegar_plan']['rooms']):
            assert r_s['phase'] == r_c['phase'] and r_s['category'] == r_c['category']
            assert r_s['state'] == r_c['state'] and r_s['history'] == r_c['history']
            if r_s['packet'] is not None and r_c['packet'] is not None:
                assert len(r_s['packet']['extra_edges']) == len(r_c['packet']['extra_edges'])

        root_state = settle_state(case['initial'])
        root_guard = fp2_guard.evaluate_state_guard(root_state, case['protected_outputs'])
        assert root_guard['accepted']
        fixtures.append(dict(
            case=case,
            models=models,
            root_state=root_state,
            root_guard=root_guard,
            bootstrap=replay_events(case['initial'], case['history']),
        ))

    save(out / 'fixtures.json', fixtures)
    cat_counts = {}
    for r in [rm for f in fixtures for rm in f['models']['cegar_plan']['rooms']]:
        cat_counts[r['category']] = cat_counts.get(r['category'], 0) + 1
    chains = [ch for f in fixtures for ch in f['models']['cegar_plan']['disposition']['chains']]
    assert len(chains) == 6 and all(ch['final_committed_revision'] is not None for ch in chains)

    summary = dict(
        status='pass',
        contract=CONTRACT,
        base_contract=BASE_CONTRACT,
        cases=len(fixtures),
        modes=MODES,
        rounds_per_mode=sum(len(f['case']['rounds']) for f in fixtures),
        category_counts_per_mode=cat_counts,
        resolved_resubmission_chains_per_mode=len(chains),
        max_committed_revision=max(len(f['models']['cegar_plan']['rooms'][-1]['history']) for f in fixtures),
        detector_calls={m: sum(len(f['models'][m]['calls']) for f in fixtures) for m in MODES},
        plan_calls={m: sum(len(f['models'][m]['plans']) for f in fixtures) for m in MODES},
        guard_verifications={m: sum(f['models'][m]['verifications']['guard_verifications'] for f in fixtures) for m in MODES},
        scope='Pure-Python preflight with trace_smt_oracle + ideal_bfs + zero-trust plan optimality + clean-room multi-step FP1 guard verification',
    )
    save(out / 'summary.json', summary)
    print('FP2_PREPARED_OK', encode(summary), flush=True)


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
