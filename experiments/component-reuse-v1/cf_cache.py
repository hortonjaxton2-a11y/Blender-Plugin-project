"""CF1: a previous SAFE query's closed components, with fresh global validity."""
from copy import deepcopy

from shared import engine,typed


def components(initial,plan):
    adjacency={key:set() for key in initial}
    def connect(a,b):
        if a not in adjacency or b not in adjacency:raise ValueError('missing structural endpoint')
        adjacency[a].add(b);adjacency[b].add(a)
    for key,row in initial.items():
        for source in engine.hc.kernel.dependencies(row['expr']):connect(key,source)
    for event in plan['events']:
        targets=list(event['writes'])
        if not targets:raise ValueError('empty event')
        for key,patch in event['writes'].items():
            connect(targets[0],key)
            if 'expr' in patch:
                for source in engine.hc.kernel.dependencies(patch['expr']):connect(key,source)
    unseen=set(initial);result=[]
    while unseen:
        reached={min(unseen)};todo=list(reached)
        while todo:
            new=adjacency[todo.pop()]-reached;reached.update(new);todo.extend(new)
        unseen-=reached;result.append(reached)
    return result


def key_for(initial,plan,nodes,selected,epoch):
    events=plan['events'];chosen=set(selected)
    def relation(name):
        return [[events[j]['id'] for j in selected if plan[name][i]&(1<<j)] for i in selected]
    return typed(dict(format='CF1-v1',contract=engine.CONTRACT,epoch=epoch,nodes=sorted(nodes),
                      initial={key:initial[key] for key in sorted(nodes)},events=[events[i] for i in selected],
                      roles=[i<plan['history_size'] for i in selected],
                      views=[[events[j]['id'] for j in plan['sequences'][i] if j in chosen] for i in selected],
                      causal=relation('causal'),execution=relation('execution')))


class ComponentCache:
    def __init__(self,reuse=True):
        self.reuse=reuse;self.entries={}

    def query(self,initial,history,proposals,edges=(),epoch='experiment',contract=engine.CONTRACT):
        work=engine.new_work();details=[];new_entries={};state={}
        if contract!=engine.CONTRACT:
            self.entries={}
            return dict(status='UNKNOWN',cache_hit=False,components=[],work=work,cache_reason='contract_mismatch')
        try:
            plan=engine.plan_context(history,proposals,edges)
            engine.hc.kernel.evaluate(initial,{},work)
            for nodes in components(initial,plan):
                selected=[i for i,e in enumerate(plan['events']) if set(e['writes'])&nodes]
                key=key_for(initial,plan,nodes,selected,epoch) if self.reuse else None
                hit=self.reuse and key in self.entries
                if hit:
                    local=deepcopy(self.entries[key])
                else:
                    result=engine.projected_check(initial,plan,selected,nodes,work)
                    if result['status']!='SAFE':
                        raise ValueError('component not SAFE; use complete label priority')
                    local=result['state']
                details.append(dict(nodes=sorted(nodes),events=[plan['events'][i]['id'] for i in selected],reused=hit))
                if self.reuse:new_entries[key]=deepcopy(local)
                state.update(local)
            self.entries=new_entries if self.reuse else {}
            return dict(status='SAFE',state=state,cache_hit=any(row['reused'] for row in details),components=details,
                        cache_reason='component_proofs',contexts=engine.readable(plan),work=work)
        except (engine.hc.Rejected,ValueError,TypeError):
            self.entries={}
        result=engine.assess(initial,history,proposals,edges)
        for name,value in work.items():result['work'][name]=result['work'].get(name,0)+value
        result.update(cache_hit=False,components=details,cache_reason='full_fallback')
        return result
