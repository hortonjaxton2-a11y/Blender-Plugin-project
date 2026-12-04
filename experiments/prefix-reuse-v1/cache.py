"""A sufficient SAFE reuse rule for confirming an already-certified event prefix."""
from copy import deepcopy
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'experiments/reuse-coordination-v1'))
import engine
from evidence_cache import EvidenceCache,certificate_key,closed_region

CERTIFICATE='PC1-confirmation-prefix-v2-typed'


def typed(value):
    """Preserve value types; the wire codec's reserved number tags are not identities."""
    if type(value) is dict:
        return (dict,tuple((key,typed(value[key])) for key in sorted(value)))
    if type(value) in (list,tuple):
        return (type(value),tuple(typed(item) for item in value))
    return (type(value),value)


def evidence(initial,plan,epoch):
    events=plan['events'];by_id={e['id']:e for e in events}
    def relation(masks):
        return {e['id']:sorted(events[j]['id'] for j in range(len(events)) if masks[i]&(1<<j)) for i,e in enumerate(events)}
    basis=dict(format=CERTIFICATE,contract=engine.CONTRACT,epoch=epoch,initial=initial,
               events=[by_id[name] for name in sorted(by_id)],
               views={e['id']:[events[j]['id'] for j in plan['sequences'][i]] for i,e in enumerate(events)},
               causal=relation(plan['causal']))
    return dict(basis=typed(basis),history=[e['id'] for e in events[:plan['history_size']]],
                execution=relation(plan['execution']))


def advances(previous,current):
    old=previous['history'];new=current['history']
    if previous['basis']!=current['basis'] or len(new)<=len(old) or new[:len(old)]!=old:
        return False
    if any(not set(preds)<=set(current['execution'][name]) for name,preds in previous['execution'].items()):
        return False
    done=set()
    for name in new:
        if not set(current['execution'][name])<=done:
            return False
        done.add(name)
    return True


class PrefixCache:
    def __init__(self):
        self.regional=EvidenceCache()
        self.proof=None

    def query(self,initial,history,proposals,edges=(),epoch='experiment',contract=engine.CONTRACT):
        plan=current=None
        if contract==engine.CONTRACT:
            try:
                plan=engine.plan_context(history,proposals,edges)
                current=evidence(initial,plan,epoch)
            except (engine.hc.Rejected,ValueError,TypeError):
                pass
        if current is not None and self.proof is not None and advances(self.proof,current):
            state=deepcopy(self.proof['state'])
            self.proof=dict(current,state=deepcopy(state))
            # The full SAFE proof also proves this current regional certificate.
            # Rebuild its identity/role key, rather than leave a stale pre-ACK entry.
            if proposals:
                region=closed_region(initial,plan)
                key,_=certificate_key(initial,plan,region,epoch)
                self.regional.entry=dict(key=key,state={k:deepcopy(state[k]) for k in region})
            else:
                self.regional.entry=None
            return dict(status='SAFE',state=state,cache_hit=True,cache_reason='confirmed_prefix',
                        reuse_kind='prefix',contexts=engine.readable(plan),work=engine.new_work())
        result=self.regional.query(initial,history,proposals,edges,epoch,contract)
        if result['status']=='SAFE' and current is not None:
            self.proof=dict(current,state=deepcopy(result['state']))
        result['reuse_kind']='regional' if result['cache_hit'] else 'recompute'
        return result
