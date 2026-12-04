"""CF1 with a predeclared structural gate; exact identity checks remain mandatory."""
from copy import deepcopy

from ib_support import engine,components,key_for


class GatedCache:
    def __init__(self):self.entries={};self.groups=None

    def query(self,initial,history,proposals,edges=(),epoch='experiment',contract=engine.CONTRACT):
        work=engine.new_work();details=[];state={};new_entries={};enabled=False;reason='invalid'
        if contract!=engine.CONTRACT:
            self.entries={};self.groups=None
            return dict(status='UNKNOWN',cache_hit=False,work=work,gate='contract_mismatch')
        try:
            plan=engine.plan_context(history,proposals,edges)
            engine.hc.kernel.evaluate(initial,{},work)
            parts=components(initial,plan);groups=frozenset(frozenset(nodes) for nodes in parts)
            enabled=len(parts)>1 and (self.groups is None or self.groups==groups)
            reason='multi_stable' if enabled else ('single' if len(parts)==1 else 'partition_changed')
            for nodes in parts:
                selected=[i for i,e in enumerate(plan['events']) if set(e['writes'])&nodes]
                key=key_for(initial,plan,nodes,selected,epoch) if enabled else None
                hit=enabled and key in self.entries
                if hit:local=deepcopy(self.entries[key])
                else:
                    result=engine.projected_check(initial,plan,selected,nodes,work)
                    if result['status']!='SAFE':raise ValueError('full priority fallback')
                    local=result['state']
                details.append(dict(nodes=sorted(nodes),events=[plan['events'][i]['id'] for i in selected],reused=hit))
                if enabled:new_entries[key]=deepcopy(local)
                state.update(local)
            self.entries=new_entries;self.groups=groups
            return dict(status='SAFE',state=state,cache_hit=any(c['reused'] for c in details),components=details,
                        work=work,gate=reason)
        except (engine.hc.Rejected,ValueError,TypeError):
            self.entries={};self.groups=None
        result=engine.assess(initial,history,proposals,edges)
        for name,value in work.items():result['work'][name]=result['work'].get(name,0)+value
        result.update(cache_hit=False,components=details,gate='fallback:'+reason)
        return result
