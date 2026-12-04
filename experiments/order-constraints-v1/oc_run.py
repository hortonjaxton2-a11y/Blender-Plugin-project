"""Frozen validation, unchanged observed-call replay, and separate paired timing."""
from collections import Counter
import random
from statistics import median
import sys
from time import perf_counter_ns
import traceback

START=perf_counter_ns()
from oc_support import ROOT,OUT,bs2,read,save,decode,encode,key,sha,solve,exact,total_orders,equal,freeze
from oc_cases import corpus
from oc_rules import MODES,search
from oc_verify import NEW_KINDS,check,features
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
                verified={}
                for m,r in results.items():
                    assert tuple(r[k] for k in ('status','min_edges','base_label'))==tuple(ref[k] for k in ('status','min_edges','base_label')),(i,m,r,ref)
                    if r['status']=='PLANNED':
                        oracle=bs2.independent(dict(q,edges=q['edges']+r['extra_edges']))
                        assert oracle['status']=='SAFE' and oracle['state']==r['state']
                    cert=r['certificate']
                    if cert and cert['kind'] in NEW_KINDS and cert['kind'] not in verified:verified[cert['kind']]=check(q,cert)
                if row['kind']!='inherited' or verified:
                    check_smt(q,ref['attempts'][0]['result'],i)
                    if ref['base_label']=='CONFLICT':
                        for t in total_orders(q):check_smt(dict(q,edges=q['edges']+t['extra_edges']),t['result'],i)
                record=dict(index=i,**row,reference=ref,results=results,certificates_verified=verified)
                records.append(record);log.write(encode(record)+'\n');log.flush()
                if i%100==0:print(f'validated {i+1}/{len(data["unique"])}',flush=True)
            except Exception as exc:
                save(out/'failure.json',dict(index=i,row=row,error=repr(exc),trace=traceback.format_exc()));raise
    smt_file.close()
    for row,index in zip(data['entries'],data['mapping']):
        if 'expected' not in row:continue
        r=records[index]
        assert r['reference']['status']==row['expected'],(row['name'],r['reference']['status'])
        if row['expected_rule']:
            assert (r['results']['combined']['certificate'] or {}).get('kind')==row['expected_rule'],row['name']
        else:assert (r['results']['combined']['certificate'] or {}).get('kind') not in NEW_KINDS,row['name']
    save(out/'smt-uses.json',uses)
    inherited={key(r['query']) for r in data['entries'] if r['kind']=='inherited'}
    summary=dict(status='pass',source_entries=len(data['entries']),unique=len(records),new_distinct=sum(key(r['query']) not in inherited for r in records),
        source_kinds=dict(Counter(r['kind'] for r in data['entries'])),unique_kinds=dict(Counter(r['kind'] for r in records)),
        mode_comparisons=len(MODES)*len(records),statuses=dict(Counter(r['reference']['status'] for r in records)),
        independent_edge_attempts=sum(len(r['reference']['attempts']) for r in records),
        certificate_full_orders=sum(len(v['orders']) for r in records for v in r['certificates_verified'].values()),
        smt_unique=len(smt_cache),smt_uses=len(uses),
        certificates={m:dict(Counter((r['results'][m]['certificate'] or {}).get('kind','none') for r in records)) for m in MODES},
        checks={m:sum(r['results'][m]['counts']['checks'] for r in records) for m in MODES},import_ns=IMPORT_NS)
    save(out/'summary.json',summary);print(encode(summary),flush=True)


def observed():
    assert read(OUT/'validated/summary.json')['status']=='pass'
    old=ROOT/'results/order-search-v4/2026-12-01/observed';rows=read(old/'records.json');uses=read(old/'uses.json')
    out=freeze('observed',dict(records=rows,uses=uses));records=[]
    for row in rows:
        q=row['query'];results={m:search(q,m,True) for m in MODES};ref=exact(q)
        for m,r in results.items():
            assert tuple(r[k] for k in ('status','min_edges','base_label'))==tuple(ref[k] for k in ('status','min_edges','base_label'))
            if r['status']=='PLANNED':assert bs2.independent(dict(q,edges=q['edges']+r['extra_edges']))['state']==r['state']
        try:f=features(q)
        except (bs2.oracle.hc.ContextError,ValueError,KeyError) as exc:f=dict(error=str(exc))
        records.append(dict(index=row['index'],query=q,features=f,reference=ref,results=results))
    def flags(r):
        f=r['features'];cert=r['results']['combined']['certificate'] or {}
        return dict(n1_structure=bool(f.get('requirements')),c8_structure=bool(f.get('cycle_nodes')),c9_structure=bool(f.get('free_pairs')),
                    new_exclusion=cert.get('kind') in NEW_KINDS)
    groups={}
    for group in ['all','previous_actual','hc2_native']:
        selected=[u for u in uses if group=='all' or u['source']==group];distinct={u['index'] for u in selected}
        groups[group]=dict(calls=len(selected),unique=len(distinct),call_flags=dict(Counter(k for u in selected for k,v in flags(records[u['index']]).items() if v)),
            unique_flags=dict(Counter(k for i in distinct for k,v in flags(records[i]).items() if v)))
    save(out/'records.json',records);save(out/'summary.json',dict(status='pass',calls=len(uses),unique=len(rows),mode_comparisons=len(MODES)*len(rows),groups=groups,new_host_runs=0))
    print(encode(groups),flush=True)


def measure():
    source=OUT/'validated';assert read(source/'summary.json')['status']=='pass'
    rows=[decode(s) for s in (source/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    for p,h in read(source/'plan.lock.json')['sources'].items():assert sha(ROOT/p)==h,p
    out=freeze('measured',dict(validation=sha(source/'summary.json'),queries=[r['query'] for r in rows],repeats=3,seed=2026120202))
    rng=random.Random(2026120202);samples=[]
    for m in MODES:search(rows[0]['query'],m)
    with (out/'samples.jsonl').open('w',encoding='utf-8') as log:
        for repeat in range(3):
            for r in rows:
                modes=MODES.copy();rng.shuffle(modes)
                for m in modes:
                    start=perf_counter_ns();result=search(r['query'],m);elapsed=perf_counter_ns()-start
                    assert all(result[k]==r['results'][m][k] for k in ['status','min_edges','extra_edges','counts','certificate'])
                    sample=dict(index=r['index'],repeat=repeat,mode=m,elapsed_ns=elapsed);samples.append(sample);log.write(encode(sample)+'\n');log.flush()
                if r['index']%250==0:print(f'measure {repeat+1}: {r["index"]+1}/{len(rows)}',flush=True)
    values={}
    for s in samples:values.setdefault((s['index'],s['mode']),[]).append(s['elapsed_ns'])
    paired=[]
    for r in rows:
        times={m:median(values[r['index'],m]) for m in MODES};cert=(r['results']['combined']['certificate'] or {}).get('kind')
        paired.append(dict(index=r['index'],kind=r['kind'],status=r['reference']['status'],certificate=cert,median_ns=times,
            ratios={m:times[m]/times['c7'] for m in MODES[1:]}))
    groups={}
    for scope in ['all','new','inherited','new_excluded','necessary_order_cycle','different_free_assignments_before_binding']:
        for status in ['all','PLANNED','UNRESOLVED','REJECTED']:
            selected=[p for p in paired if (scope=='all' or scope=='new' and p['kind']!='inherited' or scope=='inherited' and p['kind']=='inherited' or scope=='new_excluded' and p['certificate'] in NEW_KINDS or p['certificate']==scope) and (status=='all' or p['status']==status)]
            if selected:groups[scope+'/'+status]=dict(inputs=len(selected),ratios={m:dict(paired_median=median(p['ratios'][m] for p in selected),slower=sum(p['ratios'][m]>1 for p in selected)) for m in MODES[1:]},median_ms={m:median(p['median_ns'][m] for p in selected)/1e6 for m in MODES})
    save(out/'paired.json',paired);save(out/'summary.json',dict(status='pass',samples=len(samples),inputs=len(rows),groups=groups,import_ns=IMPORT_NS))
    print(encode(groups),flush=True)


if __name__=='__main__':{'validate':validate,'observed':observed,'measure':measure}[sys.argv[1]]()
