"""Prespecified graph and query matrix, independent of decision outcomes."""
from copy import deepcopy
from itertools import product
import random

SEED=2026112504
SIZES=[32,128]
REGIONS=['quarter','half','near_all','all']
SHAPES=['chain','fan']
CONTEXTS=['independent','local_parent']
PROFILES=['repeat','foreign_history','definition_25','definition_50','definition_100','bridge_toggle']
LENGTH=12


def node(x=0,expr=None):
    return dict(x=x,expr=expr)


def affine(*sources,bias=0):
    return dict(kind='affine',terms=[[s,1] for s in sources],bias=bias)


def event(name,target,base=0,client='author',parent=None,**fields):
    return dict(id=name,client=client,base=base,parent=parent,writes={target:fields})


def definition(version):
    if version%2:
        return dict(kind='select',control='c',low='a',high='b',threshold=version)
    return affine('a','b',bias=version)


def fixture(size,region,shape,context):
    related={'quarter':size//4,'half':size//2,'near_all':size-2,'all':size}[region]
    rng=random.Random(SEED+size+REGIONS.index(region)*100+SHAPES.index(shape)*1000)
    initial={'a':node(1),'b':node(2),'c':node(-1),'t':node(expr=definition(1)),
             'u':node(),'z':node(3),'w':node(expr=affine('z'))}
    inside_padding=(related-7) if region=='all' else (related-5)
    previous='u'
    for i in range(inside_padding):
        key=f'r{i:03d}'
        initial[key]=node(expr=affine(previous if shape=='chain' else 'u',bias=rng.choice([-1,0,1])))
        previous=key
    previous='w'
    for i in range(size-len(initial)):
        key=f'o{i:03d}'
        initial[key]=node(expr=affine(previous if shape=='chain' else 'w',bias=rng.choice([-1,0,1])))
        previous=key
    history=[event('h0','t',expr=definition(0)),event('h1','u',base=1,expr=affine('t','z') if region=='all' else affine('t'))]
    p0=event('p0','a',base=2,client='alice',x=4)
    p1=event('p1','b',base=2,client='bob',x=5) if context=='independent' else event('p1','a',base=2,client='alice',parent='p0',x=5)
    seed=dict(history=history+[event('q_seed','z',base=2,client='third',x=6)],proposals=[p0,p1],edges=[],epoch='offline-family')
    return dict(id=f'{size}-{region}-{shape}-{context}',axes=dict(size=size,region=region,shape=shape,context=context),
                nominal_region_size=related,initial=initial,seed=seed)


def matrix():
    fixtures=[fixture(*axes) for axes in product(SIZES,REGIONS,SHAPES,CONTEXTS)]
    streams=[]
    for item in fixtures:
        for profile in PROFILES:
            queries=[]
            for step in range(LENGTH):
                query=deepcopy(item['seed'])
                if profile!='repeat':
                    query['history'][2]=event(f'q_{step}','z',base=2,client='third',x=6+step)
                version={'definition_25':(step+1)//4,'definition_50':(step+1)//2,'definition_100':step+1}.get(profile,0)
                if version:
                    query['history'][0]['writes']['t']['expr']=definition(version)
                if profile=='bridge_toggle' and step%2==0:
                    query['history'][1]['writes']['u']['expr']=affine('t') if item['axes']['region']=='all' else affine('t','z')
                queries.append(query)
            streams.append(dict(id=item['id']+'-'+profile,fixture=item['id'],profile=profile,queries=queries))
    return dict(seed=SEED,fixtures=fixtures,streams=streams,length=LENGTH,
                scope='Independent offline query branches; this is not a growing 12-commit room history')


def lifecycle():
    traces=[]
    for region,shape,atomic in product(['quarter','near_all','all'],SHAPES,[False,True]):
        f=fixture(32,region,shape,'local_parent')
        h=deepcopy(f['seed']['history'][:2]);p0,p1=deepcopy(f['seed']['proposals'])
        if atomic:
            # w=z=3 in the generation view; unbind explicitly captures that value.
            p0['writes']['w']=dict(expr=None,x=3)
        q=event('q','z',base=3,client='third',x=8)
        stages=[dict(history=h,proposals=[p0,p1]),dict(history=h+[p0],proposals=[p1]),
                dict(history=h+[p0,q],proposals=[p1]),dict(history=h+[p0,q,p1],proposals=[])]
        for stage in stages:
            stage.update(edges=[],epoch='lifecycle-'+f['id']+str(atomic))
        second=deepcopy(stages[1]);negative=[]
        changed=deepcopy(second);changed['proposals'][0]['parent']=None
        negative.append(dict(name='removed_parent',query=changed,expected='CONFLICT'))
        changed=deepcopy(second);changed['history']=h
        negative.append(dict(name='missing_parent',query=changed,expected='WAIT'))
        changed=deepcopy(second);changed['epoch']='another-lineage'
        negative.append(dict(name='changed_epoch',query=changed,expected='SAFE'))
        changed=deepcopy(second);changed['history'].append(event('bad','t',base=3,client='third',x=12))
        negative.append(dict(name='illegal_history',query=changed,expected='INVALID_HISTORY'))
        changed=deepcopy(stages[-1]);changed['proposals']=[event('sixth','z',base=5,client='third',x=9)]
        negative.append(dict(name='sixth_event',query=changed,expected='UNKNOWN'))
        traces.append(dict(id=f['id']+f'-atomic-{atomic}',initial=f['initial'],atomic=atomic,stages=stages,negative=negative))
    return traces
