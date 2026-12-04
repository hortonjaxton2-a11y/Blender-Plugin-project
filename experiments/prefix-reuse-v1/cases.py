"""New small-model confirmation cases; no outcome-based sampling."""
from copy import deepcopy
from fractions import Fraction
import random

SEED=2026112601


def node(x=0,expr=None):
    return dict(x=x,expr=expr)


def affine(source,weight=1,bias=0):
    return dict(kind='affine',terms=[[source,weight]],bias=bias)


def event(name,target,base=0,client='author',parent=None,**fields):
    return dict(id=name,client=client,base=base,parent=parent,writes={target:fields})


def query(history,proposals,edges,epoch):
    return dict(history=history,proposals=proposals,edges=edges,epoch=epoch)


def corpus():
    rng=random.Random(SEED);cases=[]
    for kind in ['independent','local_chain','ordered_binding']:
        for index in range(32):
            number=lambda:Fraction(rng.choice([-2,-1,0,1,2]),rng.choice([1,2]))
            a,b,c=number(),number(),number()
            if kind=='ordered_binding':
                a=b-1
            initial=dict(a=node(a),b=node(b),c=node(c),t=node(),u=node(),z=node(3),w=node(expr=affine('z')),v=node(expr=affine('u')))
            expr=(dict(kind='affine',terms=[['a',number()],['b',number()]],bias=number()) if index%2==0 else
                  dict(kind='select',control='c',low='a',high='b',threshold=number()))
            history=[event('h0','t',expr=expr),event('h1','u',base=1,expr=affine('t',number()))]
            p0=event('p0','a',base=2,client='alice',x=b if kind=='ordered_binding' else a+1)
            if kind=='independent':
                p1=event('p1','b',base=2,client='bob',x=b-1);orders=[['p0','p1'],['p1','p0']]
            elif kind=='local_chain':
                p1=event('p1','a',base=2,client='alice',parent='p0',x=a+2);orders=[['p0','p1']]
            else:
                p1=event('p1','a',base=2,client='bob',expr=affine('b'));orders=[['p0','p1']]
            edges=[['p0','p1']] if kind=='ordered_binding' else []
            seed=query(history,[p0,p1],edges,f'pc1-{kind}-{index}')
            sequences=[];lookup={p['id']:p for p in [p0,p1]}
            for order in orders:
                sequences.append([query(deepcopy(history)+[deepcopy(lookup[n]) for n in order[:count]],
                                        [deepcopy(lookup[n]) for n in order[count:]],deepcopy(edges),seed['epoch']) for count in [1,2]])
            advanced=deepcopy(sequences[0][0]);negatives=[]
            def add(name,q,expected=None,warm=None,state=None):
                negatives.append(dict(name=name,initial=deepcopy(initial if state is None else state),
                                      seed=deepcopy(seed if warm is None else warm),query=q,expected=expected))
            changed=deepcopy(initial);changed['z']['x']+=1
            add('changed_initial',deepcopy(advanced),state=changed)
            q=deepcopy(advanced);target=next(iter(q['proposals'][0]['writes']))
            patch=q['proposals'][0]['writes'][target]
            if 'x' in patch:
                patch['x']+=1
            else:
                patch['expr']['bias']+=1
            add('changed_payload',q)
            q=deepcopy(advanced);q['proposals'][0]['base']=3;add('changed_base',q)
            q=deepcopy(advanced);q['proposals'][0]['parent']='missing';add('missing_parent',q,'WAIT')
            q=deepcopy(advanced);q['epoch']='different-epoch';add('changed_epoch',q,'SAFE')
            q=deepcopy(advanced);q['history'][0],q['history'][1]=q['history'][1],q['history'][0];add('rewritten_history',q,'INVALID_HISTORY')
            q=deepcopy(advanced);q['history'].append(event('new','z',base=3,client='third',x=9));add('new_event',q,'SAFE')
            add('confirmation_rollback',deepcopy(seed),'SAFE',warm=advanced)
            if kind=='local_chain':
                q=deepcopy(advanced);q['proposals'][0]['parent']=None;add('removed_parent',q,'CONFLICT')
            if kind=='ordered_binding':
                q=deepcopy(advanced);q['edges']=[];add('removed_execution_guard',q,'CONFLICT')
            extra=[]
            if kind=='independent':
                q=deepcopy(advanced);q['edges']=[['p0','p1']];extra.append(q)
            cases.append(dict(name=f'{kind}-{index:02d}',kind=kind,initial=initial,seed=seed,
                              sequences=sequences,extra_restrictions=extra,negative=negatives))
    return cases
