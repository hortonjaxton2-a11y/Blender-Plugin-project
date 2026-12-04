"""Integer-only native fixtures, fixed before either implementation is executed."""
from copy import deepcopy

MEMBERS=['alice','bob','charlie']
MODES=['original','prefix']


def node(x=0,expr=None):
    return dict(x=x,expr=expr)


def affine(source,weight=1):
    return dict(kind='affine',terms=[[source,weight]],bias=0)


def event(name,target,base=2,client='alice',parent=None,**patch):
    return dict(id=name,client=client,base=base,parent=parent,writes={target:patch})


def scenarios():
    rows=[]
    for name in ['affine_delivery','local_chain_reconnect','ordered_binding','frozen_late','branch_control','timeout_retry','cache_loss']:
        root={key:node() for key in ['a','b','c','t','u','z','w']}
        root['z']['x']=3;root['w']['expr']=affine('z')
        definition=dict(kind='affine',terms=[['a',1],['b',1]],bias=0)
        first=[event('p0','a',x=1),event('p1','b',client='bob',x=2)]
        follow=event('next','c',base=4,client='charlie',x=1)
        if name=='local_chain_reconnect':
            first=[event('p0','a',x=1),event('p1','a',parent='p0',x=2)]
        elif name=='ordered_binding':
            root['b']['x']=1
            first=[event('p0','a',x=1),event('p1','a',client='bob',expr=affine('b'))]
        elif name=='frozen_late':
            follow=event('next','t',base=2,client='charlie',expr=None,x=0)
        elif name=='branch_control':
            root['b']['x']=3
            definition=dict(kind='select',control='c',low='a',high='b',threshold=1)
            first=[event('p0','a',x=1),event('p1','c',client='bob',x=2)]
            follow=event('next','b',base=4,client='charlie',x=4)
        history=[event('h0','t',base=0,client='author',expr=definition),event('h1','u',base=1,client='author',expr=affine('t',2))]
        rows.append(dict(name=name,initial=root,history=history,first=first,follow=follow,
                         second=deepcopy(first) if name=='timeout_retry' else [follow],
                         expected_first='ABORTED' if name=='timeout_retry' else 'COMMITTED',
                         expected_prefix=0 if name in {'timeout_retry','cache_loss'} else 1))
    return rows
