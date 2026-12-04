"""IS1: exact generation-prefix snapshots; no cached conflict decisions.

This isolated, sequential research adapter loads its own frozen ME1 module.
Snapshot keys are lossless pickle bytes (never unpickled), including types,
original base/parent and payload. They are not the lossy result JSON codec.
"""
from copy import deepcopy
import importlib.util
from pathlib import Path
import pickle

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    'is1_isolated_me', ROOT / 'experiments/multievent-scale-v1/me_summary.py')
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)
hc = model.hc


class Checkpoint:
    def __init__(self):
        self.scope = 'IS1'
        self.identity = None
        self.root = None
        self.nodes = 0
        self.last = {}

    def prepare(self, initial, events, sequences, masks, history_size, work):
        identity = (self.scope, pickle.dumps(initial, protocol=5))
        stats = dict(hits=0, replay_steps=0, resets=0, roots=0)
        self.last = stats
        if identity != self.identity:
            # Publish only a successfully evaluated root.
            state = hc.kernel.evaluate(initial, {}, work)
            self.root = (state, {})
            self.identity = identity
            self.nodes = 1
            stats.update(resets=1, roots=1)
        tokens = [pickle.dumps(event, protocol=5) for event in events]
        active = []
        for i, event in enumerate(events):
            try:
                node = self.root
                # These are exactly the observed base-prefix and parent chain.
                # Never append unobserved server history or scheduling edges.
                for j in [*sequences[i], i]:
                    token = tokens[j]
                    if token in node[1]:
                        node = node[1][token]
                        stats['hits'] += 1
                    else:
                        state = hc.step(node[0], events[j], work)
                        child = (state, {})
                        node[1][token] = child
                        node = child
                        self.nodes += 1
                        stats['replay_steps'] += 1
                after = node[0]
            except hc.kernel.OutsideModel as exc:
                raise hc.Rejected('UNKNOWN', str(exc)) from exc
            except ValueError as exc:
                raise hc.Rejected(
                    'INVALID_HISTORY' if i < history_size else 'INVALID',
                    dict(event=event['id'], reason=str(exc))) from exc
            # Unchanged causal-retirement logic; recomputed on every call.
            for key, fields in event['writes'].items():
                for field in fields:
                    removed_by = 0
                    for j, later in enumerate(events):
                        if masks[j] & (1 << i):
                            patch = later['writes'].get(key, {})
                            if field in patch or (field == 'x' and 'expr' in patch and patch['expr'] is not None):
                                removed_by |= 1 << j
                    active.append((1 << i, key, field, deepcopy(after[key][field]), removed_by))
        stats['stored_snapshots'] = self.nodes
        return active

    def assess(self, query, scope='IS1'):
        self.scope = scope
        self.last = {}
        # Only this isolated module's hook changes, for one synchronous call.
        original = hc.prepare_effects
        hc.prepare_effects = self.prepare
        try:
            return model.exact_summary(query)
        finally:
            hc.prepare_effects = original
