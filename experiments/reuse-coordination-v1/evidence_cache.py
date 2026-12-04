"""Single SAFE certificate for a closed union component, with fresh exterior check."""
from copy import deepcopy
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parents[2]/'experiments/semantic-v2'))
from codec import encode
import engine


def closed_region(initial,plan):
    adjacency={key:set() for key in initial}
    def connect(a,b):
        if a not in adjacency or b not in adjacency:
            raise ValueError('missing structural endpoint')
        adjacency[a].add(b);adjacency[b].add(a)
    for key,row in initial.items():
        for source in engine.hc.kernel.dependencies(row['expr']):
            connect(key,source)
    for event in plan['events']:
        targets=list(event['writes'])
        for key,patch in event['writes'].items():
            connect(targets[0],key)
            if 'expr' in patch:
                for source in engine.hc.kernel.dependencies(patch['expr']):
                    connect(key,source)
    reached={key for event in plan['events'][plan['history_size']:] for key in event['writes']}
    todo=list(reached)
    while todo:
        for other in adjacency[todo.pop()]-reached:
            reached.add(other);todo.append(other)
    return reached


def certificate_key(initial,plan,region,epoch):
    selected=[i for i,e in enumerate(plan['events']) if set(e['writes'])&region]
    events=plan['events']
    contents=dict(contract=engine.CONTRACT,epoch=epoch,region=sorted(region),
                  rows={k:initial[k] for k in sorted(region)},events=[events[i] for i in selected],
                  roles=['history' if i<plan['history_size'] else 'proposal' for i in selected],
                  contexts=[[events[j]['id'] for j in plan['sequences'][i] if j in selected] for i in selected],
                  causal=[[events[j]['id'] for j in selected if plan['causal'][i]&(1<<j)] for i in selected],
                  execution=[[events[j]['id'] for j in selected if plan['execution'][i]&(1<<j)] for i in selected])
    return encode(contents),selected


class EvidenceCache:
    def __init__(self):
        self.entry=None

    def query(self,initial,history,proposals,edges=(),epoch='experiment',contract=engine.CONTRACT):
        if contract!=engine.CONTRACT:
            return dict(status='UNKNOWN',cache_hit=False,cache_reason='contract_mismatch',work=engine.new_work())
        work=engine.new_work()
        key=None
        reason='cold' if self.entry is None else 'certificate_changed'
        try:
            plan=engine.plan_context(history,proposals,edges)
            engine.hc.kernel.evaluate(initial,{},work)
            region=closed_region(initial,plan)
            key,selected=certificate_key(initial,plan,region,epoch)
            if proposals and self.entry is not None and self.entry['key']==key:
                exterior=[i for i in range(len(plan['events'])) if i not in selected]
                outside=engine.projected_check(initial,plan,exterior,initial.keys()-region,work)
                if outside['status']=='SAFE':
                    return dict(status='SAFE',state={**outside['state'],**deepcopy(self.entry['state'])},
                                contexts=engine.readable(plan),work=work,cache_hit=True,
                                cache_reason='closed_component_certificate',region=sorted(region))
                reason='exterior_not_safe'
        except (engine.hc.Rejected,ValueError):
            reason='context_or_structure_not_reusable'
        result=engine.assess(initial,history,proposals,edges)
        for name,value in work.items():
            result['work'][name]=result['work'].get(name,0)+value
        result.update(cache_hit=False,cache_reason=reason)
        if result['status']=='SAFE' and key is not None and proposals:
            self.entry=dict(key=key,state={k:deepcopy(result['state'][k]) for k in region})
        return result


class ExactMemo:
    """Ordinary immutable full-query memoization, included as a fair simple baseline."""
    def __init__(self):
        self.entry=None

    def query(self,initial,history,proposals,edges=(),epoch='experiment'):
        key=encode(dict(contract=engine.CONTRACT,epoch=epoch,initial=initial,history=history,proposals=proposals,edges=edges))
        if self.entry is not None and self.entry[0]==key:
            result=deepcopy(self.entry[1]);result.update(cache_hit=True,work=engine.new_work())
            return result
        result=engine.assess(initial,history,proposals,edges)
        self.entry=(key,deepcopy(result))
        return dict(result,cache_hit=False)
