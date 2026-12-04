"""A same-scene/different-history witness under the existing HC1-S1 contract."""
import argparse
from copy import deepcopy
import sys
import traceback

from evidence import ROOT,HERE,OUT,read,save,sha,freeze,encode
from scenarios import event
sys.path.insert(0,str(ROOT/'experiments/protocol-reuse-v1'))
from common import engine,reference,PrefixCache
from planner import fixed_past
sys.path.insert(0,str(HERE))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True);parser.add_argument('--preflight',default='prepared');args=parser.parse_args()
    source=OUT/args.preflight;assert read(source/'summary.json')['status']=='pass'
    fixtures={f['case']['name']:f for f in read(source/'fixtures.json')}
    binding=fixtures['ordered_binding'];summed=fixtures['affine_delivery']
    rows=[]
    for name,base,expected in [('unobserved_binding',2,'CONFLICT'),('observed_binding',3,'SAFE')]:
        history=deepcopy(binding['models']['original']['rooms'][0]['history'])
        assert [e['id'] for e in history]==['h0','h1','p0','p1']
        history[-1]['base']=base
        rows.append(dict(name=name,initial=binding['case']['initial'],history=history,
                         incoming=[event('grow','b',base=4,client='charlie',x=2)],expected=expected))
    rows.append(dict(name='safe_but_changed_value',initial=summed['case']['initial'],
                     history=summed['models']['original']['rooms'][0]['history'],
                     incoming=[event('grow','b',base=4,client='charlie',x=4)],expected='SAFE'))
    out=freeze(args.run_id,dict(source=source.relative_to(ROOT).as_posix(),fixtures_sha256=sha(source/'fixtures.json'),
                               protocol=(HERE/'EXTENSION_PROBE.md').read_text(encoding='utf-8'),cases=rows))
    inputs=read(out/'inputs.json');records=[];current={}
    try:
        for case in inputs['cases']:
            current=case;initial=case['initial'];history=case['history'];incoming=case['incoming']
            old_edges=fixed_past(history,[]);new_edges=fixed_past(history,incoming)
            old_ref=reference.assess(initial,history,[],old_edges)
            old_full=engine.assess(initial,history,[],old_edges)
            assert old_ref['status']==old_full['status']=='SAFE' and old_ref['state']==old_full['state']
            cache=PrefixCache();cold=cache.query(initial,history,[],old_edges,'extension:'+case['name'])
            assert cold['status']=='SAFE' and cold['state']==old_ref['state']
            new_ref=reference.assess(initial,history,incoming,new_edges)
            new_full=engine.assess(initial,history,incoming,new_edges)
            result=cache.query(initial,history,incoming,new_edges,'extension:'+case['name'])
            assert result['status']==new_full['status']==new_ref['status']==case['expected']
            assert not result['cache_hit'] and result['reuse_kind']=='recompute'
            if result['status']=='SAFE':assert result['state']==new_ref['state']==new_full['state']
            records.append(dict(name=case['name'],old_reference=old_ref,old_full=old_full,cold=cold,
                                new_reference=new_ref,new_full=new_full,extended_cache=result))
        assert records[0]['old_reference']['state']==records[1]['old_reference']['state']
        assert inputs['cases'][0]['incoming']==inputs['cases'][1]['incoming']
        assert inputs['cases'][0]['initial']==inputs['cases'][1]['initial']
        old=records[2]['old_reference']['state'];new=records[2]['new_reference']['state']
        assert (old['t']['x'],old['u']['x'],new['t']['x'],new['u']['x'])==(3,6,5,10)
        save(out/'records.json',records)
        summary=dict(status='pass',cases=3,old_new_reference_queries=6,same_scene_different_decision=True,
                     same_scene_labels=[records[i]['new_reference']['status'] for i in [0,1]],
                     safe_old_values=dict(t=3,u=6),safe_new_values=dict(t=5,u=10),extension_cache_hits=0,
                     scope='Three constructed witnesses under existing HC1-S1; no new reuse algorithm, host result or novelty proof')
        save(out/'summary.json',summary);print(encode(summary),flush=True)
    except Exception as exc:
        save(out/'failure.json',dict(error=repr(exc),traceback=traceback.format_exc(),current=current,records=records));raise


if __name__=='__main__':main()
