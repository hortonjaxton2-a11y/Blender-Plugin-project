"""Algorithm-blind new cases and lossless extraction of previously frozen queries."""
from copy import deepcopy
from fractions import Fraction
import random
from runtime import ROOT,read,decode,sha


def event(name,target,base=0,**patch):
    return dict(id=name,client=name,base=base,parent=None,writes={target:patch})


def affine(weight=1,bias=0):return dict(kind='affine',terms=[['b',weight]],bias=bias)
def initial(b=1):return {k:dict(x=v,expr=None) for k,v in [('a',0),('b',b),('c',3),('gate',-1)]}


def query(state,history,proposals,edges=None,epoch='bs2'):
    if edges is None:
        edges=[[a['id'],b['id']] for a,b in zip(history,history[1:])]
        if history:edges += [[history[-1]['id'],e['id']] for e in proposals]
    return dict(initial=state,history=history,proposals=proposals,edges=edges,epoch=epoch)


def scenario(family,b=1,weight=1,bias=0,new_b=2):
    s=initial(b);value=weight*b+bias
    assign=event('assign','a',x=value);bind=event('bind','a',expr=affine(weight,bias))
    update=event('update','b',base=2,x=new_b)
    if family==0:return query(s,[assign,bind],[update]),'SAFE'
    if family==1:
        assign['writes']['a']['expr']=None
        return query(s,[],[assign,bind],[['assign','bind']]),'CONFLICT'
    if family==2:
        assign['writes']['a']['x']+=1
        return query(s,[],[assign,bind],[['assign','bind']]),'CONFLICT'
    if family==3:
        bind['base']=1;assign['writes']['a'].update(expr=None,x=value+1)
        return query(s,[assign,bind],[update]),'SAFE'
    if family==4:return query(s,[],[assign,bind],[]),'CONFLICT'
    if family==5:
        freeze=event('freeze','a',base=2,expr=None,x=value);update['base']=3
        return query(s,[assign,bind,freeze],[update]),'SAFE'
    if family==6:
        assign['writes']['a']['x']=b
        bind['writes']['a']['expr']=dict(kind='select',control='gate',threshold=0,low='b',high='c')
        return query(s,[assign,bind],[event('switch','gate',base=2,x=1)]),'SAFE'
    if family==7:
        assign['writes']['a']['expr']=None
        return query(s,[assign,bind],[update]),'INVALID_HISTORY'
    raise ValueError(family)


def new_cases():
    names=['takeover_follow','freeze_binding','different_value','observed_rebind','unordered_pair','freeze_after_binding','control_switch','damaged_frozen_history']
    manual=[dict(name=name,query=scenario(i)[0],expected=scenario(i)[1]) for i,name in enumerate(names)]
    for name,w in [('zero_weight',0),('negative_weight',-2),('fractional_weight',Fraction(-1,2))]:
        q,label=scenario(0,weight=w);manual.append(dict(name=name,query=q,expected=label))
    q,_=scenario(0);q['proposals'][0]['base']=8;manual.append(dict(name='future_base',query=q,expected='WAIT'))
    q,_=scenario(0);q['proposals']=[event('raw','a',base=2,x=2)];q['edges']=[['assign','bind'],['bind','raw']]
    manual.append(dict(name='raw_assignment_bound',query=q,expected='INVALID'))
    q,_=scenario(0);q['proposals'] += [event('extra'+str(i),'c',base=2,x=i) for i in range(3)]
    manual.append(dict(name='six_events',query=q,expected='UNKNOWN'))
    q,_=scenario(0);q['edges'] += [['update','bind']]
    manual.append(dict(name='before_committed_history',query=q,expected='INVALID_SCHEDULE'))
    q,_=scenario(4);q['edges']=[['assign','bind'],['bind','assign']]
    manual.append(dict(name='schedule_cycle',query=q,expected='UNSCHEDULABLE'))
    q=query(initial(),[],[event('one','a',x=1),event('two','a',x=2),event('binding','a',expr=affine())],[['one','two'],['two','binding']])
    manual.append(dict(name='future_binding_does_not_hide_conflict',query=q,expected='CONFLICT'))
    rng=random.Random(2026113001);generated=[]
    values=[Fraction(-3,2),-1,0,Fraction(1,2),2,3]
    for family in range(8):
        for index in range(60):
            q,_=scenario(family,b=rng.choice(values),weight=rng.choice(values),bias=rng.choice(values),new_b=rng.choice(values))
            q['epoch']=f'generated:{family}:{index}'
            for j in range(index%4):q['initial']['isolated'+str(j)]=dict(x=rng.choice(values),expr=None)
            generated.append(dict(name=f'f{family}-{index:02d}',family=family,query=q))
    return manual,generated


def inherited():
    source=ROOT/'results/incremental-baselines-v1/2026-11-27/validated';data=read(source/'inputs.json')
    refs={(r['kind'],r['name']):r['reference'] for r in [decode(s) for s in (source/'records.jsonl').read_text(encoding='utf-8').splitlines()]}
    rows=[]
    for stream in data['streams']:
        for index,q in enumerate(stream['queries']):
            name=stream['name']+':'+str(index)
            rows.append(dict(name='main:'+name,reset=index==0,warm=None,query=dict(q,initial=stream['initial']),old_reference=refs[('main',name)]))
    for c in data['negative']:
        rows.append(dict(name='negative:'+c['name'],reset=True,warm=dict(c['warm'],initial=c['initial']),
                         query=dict(c['query'],initial=c['changed_initial']),old_reference=refs[('negative',c['name'])]))
    for c in data['regression']:
        warm=None if not c['warm'] else dict(c['warm']['query'],initial=c['warm']['initial'])
        rows.append(dict(name='regression:'+c['name'],reset=c['reset'],warm=warm,
                         query=dict(c['query'],initial=c['initial']),old_reference=refs[('regression',c['name'])]))
    return rows,[source/'inputs.json',source/'records.jsonl']


def actual_traces():
    folder=ROOT/'results/protocol-reuse-v1/2026-11-26/observed-active'
    meta=read(folder/'inputs.json');cases={c['name']:c for c in meta['main']+meta['controls']}
    paths=[folder/'inputs.json',folder/'traces.jsonl'];traces=[]
    def calls(rows,source,pointer,loss):
        return [dict(query=c['query'],site=c['site'],action=c['action'],round_id=c['round_id'],
                     reset_before=i==0 or (loss and c['action']=='r2.initialize'),
                     provenance=dict(file=source.relative_to(ROOT).as_posix(),pointer=pointer+f'/calls/{i}'),
                     old_reference=c['reference']) for i,c in enumerate(rows)]
    for index,line in enumerate((folder/'traces.jsonl').read_text(encoding='utf-8').splitlines()):
        r=decode(line);c=cases[r['name']]
        traces.append(dict(name='protocol:'+r['name'],group='protocol_control' if c['control'] else 'protocol_main',
                           canonical=True,calls=calls(r['calls'],paths[1],f'line:{index+1}',c['control']=='cache_loss')))
    for version in ['blender-4.5.15-windows-x64','blender-5.2.3-windows-x64']:
        path=ROOT/'results/host-prefix-v1/2026-11-26/native'/version/'summary.json';paths.append(path)
        for i,s in enumerate(read(path)['sessions']):
            traces.append(dict(name='native:'+version+':'+s['mode']+':'+s['name'],group='native',
                               canonical=version.startswith('blender-4.5') and s['mode']=='original',
                               calls=calls(s['calls'],path,f'/sessions/{i}',s['name']=='cache_loss')))
    assert len(traces)==72 and sum(len(t['calls']) for t in traces)==300
    assert sum(t['canonical'] for t in traces)==51
    return traces,paths


def corpus():
    manual,generated=new_cases();old,paths=inherited();traces,trace_paths=actual_traces()
    probe=ROOT/'results/host-prefix-v1/2026-11-26/extension-witness/inputs.json'
    witnesses=[]
    for c in read(probe)['cases']:
        witnesses.append(dict(name=c['name'],query=query(c['initial'],c['history'],c['incoming']),old_label=c['expected']))
    paths+=trace_paths+[probe]
    return dict(manual=manual,generated=generated,inherited=old,witnesses=witnesses,traces=traces,
                source_files={p.relative_to(ROOT).as_posix():sha(p) for p in paths})
