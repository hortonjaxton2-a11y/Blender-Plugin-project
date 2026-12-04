"""Concrete domain coverage using the separate full-state reference interpreter."""
from itertools import permutations
from os3_support import bs2


def contains(row,value):
    d=row['domain'];return d[0]<=value<=d[1] if row['mode']=='interval' else value in d


def coverage(q,rows):
    rows=[r for r in rows if 'domain' in r]
    if not rows:return dict(status='pass',orders=0,prefixes=0,node_checks=0,entry_checks=0,entries=[])
    hc=bs2.oracle.hc;names,views=hc.context_views(q['history'],q['proposals']);events=q['history']+q['proposals']
    work=dict(nodes_evaluated=0,state_evaluations=0,orders=0);prefixes=0;nodes=0;entries=[];orders=0
    def inspect(state):
        nonlocal nodes,prefixes
        prefixes+=1
        for row in rows:
            for source,domain in row['nodes'].items():
                assert contains(dict(mode=row['mode'],domain=domain),state[source]['x']),(source,state[source]['x'],domain)
                nodes+=1
    for order in permutations(events):
        positions={e['id']:i for i,e in enumerate(order)}
        if any(positions[p]>=positions[e['id']] for e in order for p in views[e['id']]):continue
        if any(positions[a]>=positions[b] for a,b in q['edges']):continue
        orders+=1;state=hc.kernel.settle(q['initial'],work);inspect(state)
        for e in order:
            try:state=hc.step(state,e,work)
            except ValueError:break
            inspect(state)
            for row in rows:
                n=row['necessary']
                if e['id']==n['after']:
                    value=state[n['target']]['x'];assert contains(row,value),(n,value,row)
                    entries.append(dict(order=[e['id'] for e in order],bind_id=e['id'],target=n['target'],value=value,mode=row['mode']))
    return dict(status='pass',orders=orders,prefixes=prefixes,node_checks=nodes,entry_checks=len(entries),entries=entries,work=work)


def committed(q):
    """True iff original causal + explicit order entails a committed past prefix."""
    try:names,views=bs2.oracle.hc.context_views(q['history'],q['proposals'])
    except (bs2.oracle.hc.ContextError,ValueError,KeyError,TypeError):return False
    predecessors={name:set(views[name]) for name in names}
    for a,b in q['edges']:
        if a not in names or b not in names:return False
        predecessors[b].add(a)
    for middle in names:
        for name in names:
            if middle in predecessors[name]:predecessors[name].update(predecessors[middle])
    history=[e['id'] for e in q['history']]
    return all(a in predecessors[b] for i,b in enumerate(history) for a in history[:i]) and all(
        a in predecessors[e['id']] for a in history for e in q['proposals'])
