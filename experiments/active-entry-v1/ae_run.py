"""Freeze and validate AE1; measure unchanged queries separately from oracles."""
from collections import Counter
import random
from statistics import median
import sys
from time import perf_counter_ns
import traceback

START=perf_counter_ns()
from ae_support import ROOT,OUT,bs2,read,save,encode,decode,key,sha,solve,exact,total_orders,equal,freeze
from ae_cases import corpus
from ae_rules import MODES,search
from ae_verify import NEW_KINDS,check,groups
IMPORT_NS=perf_counter_ns()-START


def validate():
    data=corpus();out=freeze('validated',data);records=[];smt_cache={};uses=[]
    smt_file=(out/'smt.jsonl').open('w',encoding='utf-8')
    def check_smt(q,ref,case):
        k=key(q)
        if k not in smt_cache:
            result=solve(q);index=len(smt_cache);smt_cache[k]=(index,result)
            smt_file.write(encode(dict(index=index,query=q,result=result))+'\n');smt_file.flush()
        index,result=smt_cache[k];assert equal(result,ref),(case,'smt',result,ref)
        uses.append(dict(case=case,smt=index))
    with (out/'records.jsonl').open('w',encoding='utf-8') as log:
        for i,row in enumerate(data['unique']):
            try:
                q=row['query'];ref=exact(q);results={m:search(q,m,True) for m in MODES}
                for m,r in results.items():
                    assert tuple(r[k] for k in ('status','min_edges','base_label'))==tuple(ref[k] for k in ('status','min_edges','base_label')),(i,m,r,ref)
                    if r['status']=='PLANNED':
                        oracle=bs2.independent(dict(q,edges=q['edges']+r['extra_edges']))
                        assert oracle['status']=='SAFE' and oracle['state']==r['state']
                verified=check(q,results['active'])
                if row['kind']!='inherited' or verified['new_requirements']:
                    check_smt(q,ref['attempts'][0]['result'],i)
                    if ref['base_label']=='CONFLICT':
                        for t in total_orders(q):check_smt(dict(q,edges=q['edges']+t['extra_edges']),t['result'],i)
                record=dict(index=i,**row,reference=ref,results=results,verified=verified)
                records.append(record);log.write(encode(record)+'\n');log.flush()
                if i%100==0:print(f'validated {i+1}/{len(data["unique"])}',flush=True)
            except Exception as exc:
                save(out/'failure.json',dict(index=i,row=row,error=repr(exc),trace=traceback.format_exc()));raise
    smt_file.close()
    for row,index in zip(data['entries'],data['mapping']):
        if 'expected' not in row:continue
        r=records[index];assert r['reference']['status']==row['expected'],(row['name'],r['reference']['status'])
        if row['certificate']:assert (r['results']['active']['certificate'] or {}).get('kind')==row['certificate'],row['name']
        else:assert (r['results']['active']['certificate'] or {}).get('kind') not in NEW_KINDS,row['name']
    save(out/'smt-uses.json',uses);old={key(r['query']) for r in data['entries'] if r['kind']=='inherited'}
    summary=dict(status='pass',source_entries=len(data['entries']),unique=len(records),new_distinct=sum(key(r['query']) not in old for r in records),
        source_kinds=dict(Counter(r['kind'] for r in data['entries'])),unique_kinds=dict(Counter(r['kind'] for r in records)),
        mode_comparisons=len(MODES)*len(records),statuses=dict(Counter(r['reference']['status'] for r in records)),
        independent_edge_attempts=sum(len(r['reference']['attempts']) for r in records),
        new_requirement_inputs=sum(bool(r['verified']['new_requirements']) for r in records),
        full_orders=sum(len(r['verified']['full_orders']) for r in records),
        reverse_orders=sum(bool(o['reversed']) for r in records for o in r['verified']['full_orders']),
        entry_checks=sum(len(r['verified']['entry_checks']) for r in records),smt_unique=len(smt_cache),smt_uses=len(uses),
        certificates={m:dict(Counter((r['results'][m]['certificate'] or {}).get('kind','none') for r in records)) for m in MODES},
        checks={m:sum(r['results'][m]['counts']['checks'] for r in records) for m in MODES},import_ns=IMPORT_NS)
    save(out/'summary.json',summary);print(encode(summary),flush=True)


def observed():
    assert read(OUT/'validated/summary.json')['status']=='pass'
    old=ROOT/'results/order-constraints-v1/2026-12-02/observed';inputs=read(old/'inputs.json')
    out=freeze('observed',inputs);rows=[]
    for row in inputs['records']:
        q=row['query'];results={m:search(q,m,True) for m in MODES};ref=exact(q)
        for r in results.values():
            assert tuple(r[k] for k in ('status','min_edges','base_label'))==tuple(ref[k] for k in ('status','min_edges','base_label'))
            if r['status']=='PLANNED':assert bs2.independent(dict(q,edges=q['edges']+r['extra_edges']))['state']==r['state']
        try:g=groups(q)
        except (bs2.oracle.hc.ContextError,ValueError,KeyError):g=[]
        rows.append(dict(index=row['index'],query=q,groups=g,reference=ref,results=results))
    def flags(r):
        return dict(multiple_assignment_shape=any(len(g['assignments'])>1 for g in r['groups']),
            new_order_used=any(n['kind']=='raw_assignment_before_sole_binding' for n in r['results']['active']['necessary']),
            new_exclusion=(r['results']['active']['certificate'] or {}).get('kind') in NEW_KINDS)
    groups_summary={}
    for name in ['all','previous_actual','hc2_native']:
        used=[u for u in inputs['uses'] if name=='all' or u['source']==name];ids={u['index'] for u in used}
        groups_summary[name]=dict(calls=len(used),unique=len(ids),call_flags=dict(Counter(k for u in used for k,v in flags(rows[u['index']]).items() if v)),
            unique_flags=dict(Counter(k for i in ids for k,v in flags(rows[i]).items() if v)))
    save(out/'records.json',rows);summary=dict(status='pass',calls=len(inputs['uses']),unique=len(rows),mode_comparisons=len(MODES)*len(rows),groups=groups_summary)
    save(out/'summary.json',summary);print(encode(summary),flush=True)


def measure():
    source=OUT/'validated';assert read(source/'summary.json')['status']=='pass'
    rows=[decode(s) for s in (source/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    for p,h in read(source/'plan.lock.json')['sources'].items():assert sha(ROOT/p)==h,p
    out=freeze('measured',dict(validation=sha(source/'summary.json'),queries=[r['query'] for r in rows],repeats=3,seed=2026120302))
    rng=random.Random(2026120302);samples=[]
    for m in MODES:search(rows[0]['query'],m)
    with (out/'samples.jsonl').open('w',encoding='utf-8') as log:
        for repeat in range(3):
            for r in rows:
                modes=MODES.copy();rng.shuffle(modes)
                for m in modes:
                    start=perf_counter_ns();result=search(r['query'],m);elapsed=perf_counter_ns()-start
                    assert all(result[k]==r['results'][m][k] for k in ['status','min_edges','extra_edges','counts','certificate'])
                    s=dict(index=r['index'],repeat=repeat,mode=m,elapsed_ns=elapsed);samples.append(s);log.write(encode(s)+'\n');log.flush()
                if r['index']%300==0:print(f'measure {repeat+1}: {r["index"]+1}/{len(rows)}',flush=True)
    values={}
    for s in samples:values.setdefault((s['index'],s['mode']),[]).append(s['elapsed_ns'])
    paired=[]
    for r in rows:
        times={m:median(values[r['index'],m]) for m in MODES}
        paired.append(dict(index=r['index'],kind=r['kind'],status=r['reference']['status'],new_order=bool(r['verified']['new_requirements']),
            certificate=(r['results']['active']['certificate'] or {}).get('kind'),median_ns=times,ratios={m:times[m]/times['oc1'] for m in MODES[1:]}))
    groups_summary={}
    for scope in ['all','new','inherited','new_order','new_excluded',*sorted(NEW_KINDS)]:
        for status in ['all','PLANNED','UNRESOLVED','REJECTED']:
            chosen=[p for p in paired if (scope=='all' or scope=='new' and p['kind']!='inherited' or scope=='inherited' and p['kind']=='inherited' or scope=='new_order' and p['new_order'] or scope=='new_excluded' and p['certificate'] in NEW_KINDS or p['certificate']==scope) and (status=='all' or status==p['status'])]
            if chosen:groups_summary[scope+'/'+status]=dict(inputs=len(chosen),ratios={m:dict(paired_median=median(p['ratios'][m] for p in chosen),slower=sum(p['ratios'][m]>1 for p in chosen)) for m in MODES[1:]},median_ms={m:median(p['median_ns'][m] for p in chosen)/1e6 for m in MODES})
    save(out/'paired.json',paired);summary=dict(status='pass',samples=len(samples),inputs=len(rows),groups=groups_summary,import_ns=IMPORT_NS)
    save(out/'summary.json',summary);print(encode(summary),flush=True)


if __name__=='__main__':{'validate':validate,'observed':observed,'measure':measure}[sys.argv[1]]()
