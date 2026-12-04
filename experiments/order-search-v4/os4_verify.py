"""Independent entry-time coverage and committed-head checks."""
from itertools import permutations
from os4_support import bs2
from os3_verify import committed


def coverage(q,rows):
    rows=[r for r in rows if 'domain' in r]
    if not rows:return dict(status='pass',orders=0,node_checks=0,entry_checks=0,head_checks=0,entries=[])
    hc=bs2.oracle.hc;names,views=hc.context_views(q['history'],q['proposals']);events=q['history']+q['proposals']
    work=dict(nodes_evaluated=0,state_evaluations=0,orders=0);nodes=0;entries=[];orders=0;heads=0
    for row in rows:
        condition=row['condition'];binder=names[row['necessary']['after']]
        if condition['head_used']:
            assert committed(q) and binder['id'] not in {e['id'] for e in q['history']}
            state=hc.kernel.settle(q['initial'],work)
            for e in q['history']:state=hc.step(state,e,work)
            assert state==condition['head'];heads+=1
    for order in permutations(events):
        positions={e['id']:i for i,e in enumerate(order)}
        if any(positions[p]>=positions[e['id']] for e in order for p in views[e['id']]):continue
        if any(positions[a]>=positions[b] for a,b in q['edges']):continue
        orders+=1;state=hc.kernel.settle(q['initial'],work)
        for e in order:
            try:state=hc.step(state,e,work)
            except ValueError:break
            for row in rows:
                n=row['necessary']
                if e['id']!=n['after']:continue
                for source,domain in row['nodes'].items():
                    assert state[source]['x'] in domain,(source,state[source]['x'],domain);nodes+=1
                value=state[n['target']]['x'];assert value in row['domain'],(n,value,row)
                if row['condition']['atomic_used']:
                    for source in row['nodes']:
                        patch=e['writes'].get(source,{})
                        if 'x' in patch:assert state[source]['x']==patch['x'] and state[source]['expr'] is None
                        if 'expr' in patch:assert state[source]['expr']==patch['expr']
                entries.append(dict(order=[e['id'] for e in order],bind_id=e['id'],target=n['target'],value=value))
    return dict(status='pass',orders=orders,node_checks=nodes,entry_checks=len(entries),head_checks=heads,entries=entries,work=work)
