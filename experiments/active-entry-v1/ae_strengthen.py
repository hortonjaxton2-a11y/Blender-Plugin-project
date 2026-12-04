"""Post-review N2 baseline validation and fresh all-input full-query timings."""
from collections import Counter
import random
from statistics import median
import sys
from time import perf_counter_ns

from ae_support import OUT,ROOT,bs2,read,save,encode,decode,sha,freeze
from ae_rules import search as main_search
from ae_n2_lean import search as lean_search
from ae_verify import NEW_KINDS

MODES=['oc1','n2_lean','active']


def search(q,mode,capture=False):
    return lean_search(q,capture) if mode=='n2_lean' else main_search(q,mode,capture)


def source_rows():
    folder=OUT/'validated';assert read(folder/'summary.json')['status']=='pass'
    for p,h in read(folder/'plan.lock.json')['sources'].items():assert sha(ROOT/p)==h,p
    return [decode(s) for s in (folder/'records.jsonl').read_text(encoding='utf-8').splitlines()]


def validate():
    rows=source_rows();out=freeze('baseline-validated',dict(queries=[r['query'] for r in rows],reference_sha256=sha(OUT/'validated/records.jsonl')))
    records=[]
    for r in rows:
        q=r['query'];result=search(q,'n2_lean',True);ref=r['reference'];old=r['results']['orders']
        assert tuple(result[k] for k in ('status','min_edges','base_label'))==tuple(ref[k] for k in ('status','min_edges','base_label'))
        assert all(result[k]==old[k] for k in ['status','min_edges','base_label','extra_edges','counts'])
        assert (result['certificate'] or {}).get('kind')==(old['certificate'] or {}).get('kind')
        if result['status']=='PLANNED':
            independent=bs2.independent(dict(q,edges=q['edges']+result['extra_edges']))
            assert independent['status']=='SAFE' and independent['state']==result['state']
        records.append(dict(index=r['index'],result=result))
    save(out/'records.json',records);summary=dict(status='pass',inputs=len(rows),new_comparisons=len(rows),new_independent_inputs=0,
        independently_rechecked_accepts=sum(r['result']['status']=='PLANNED' for r in records),checks=sum(r['result']['counts']['checks'] for r in records),
        statuses=dict(Counter(r['result']['status'] for r in records)))
    save(out/'summary.json',summary);print(encode(summary),flush=True)


def measure():
    rows=source_rows();assert read(OUT/'baseline-validated/summary.json')['status']=='pass'
    lean=read(OUT/'baseline-validated/records.json')
    for p,h in read(OUT/'baseline-validated/plan.lock.json')['sources'].items():assert sha(ROOT/p)==h,p
    out=freeze('measured-strong',dict(queries=[r['query'] for r in rows],repeats=3,seed=2026120303,
        baseline_validation=sha(OUT/'baseline-validated/summary.json'),scope='post-review strengthening; no pooling with original measurement'))
    rng=random.Random(2026120303);samples=[]
    for mode in MODES:search(rows[0]['query'],mode)
    with (out/'samples.jsonl').open('w',encoding='utf-8') as log:
        for repeat in range(3):
            for r in rows:
                modes=MODES.copy();rng.shuffle(modes)
                for mode in modes:
                    start=perf_counter_ns();result=search(r['query'],mode);elapsed=perf_counter_ns()-start
                    expected=lean[r['index']]['result'] if mode=='n2_lean' else r['results'][mode]
                    assert all(result[k]==expected[k] for k in ['status','min_edges','extra_edges','counts','certificate'])
                    sample=dict(index=r['index'],repeat=repeat,mode=mode,elapsed_ns=elapsed);samples.append(sample);log.write(encode(sample)+'\n');log.flush()
                if r['index']%300==0:print(f'strong timing {repeat+1}: {r["index"]+1}/{len(rows)}',flush=True)
    values={}
    for s in samples:values.setdefault((s['index'],s['mode']),[]).append(s['elapsed_ns'])
    paired=[]
    for r in rows:
        times={m:median(values[r['index'],m]) for m in MODES}
        paired.append(dict(index=r['index'],kind=r['kind'],status=r['reference']['status'],new_order=bool(r['verified']['new_requirements']),
            certificate=(r['results']['active']['certificate'] or {}).get('kind'),median_ns=times,
            ratios=dict(n2_lean=times['n2_lean']/times['oc1'],active=times['active']/times['oc1'],active_vs_n2=times['active']/times['n2_lean'])))
    groups={}
    for scope in ['all','new','inherited','new_order','new_excluded',*sorted(NEW_KINDS)]:
        for status in ['all','PLANNED','UNRESOLVED','REJECTED']:
            chosen=[p for p in paired if (scope=='all' or scope=='new' and p['kind']!='inherited' or scope=='inherited' and p['kind']=='inherited' or scope=='new_order' and p['new_order'] or scope=='new_excluded' and p['certificate'] in NEW_KINDS or p['certificate']==scope) and (status=='all' or status==p['status'])]
            if chosen:groups[scope+'/'+status]=dict(inputs=len(chosen),ratios={m:dict(paired_median=median(p['ratios'][m] for p in chosen),slower=sum(p['ratios'][m]>1 for p in chosen)) for m in ['n2_lean','active','active_vs_n2']},median_ms={m:median(p['median_ns'][m] for p in chosen)/1e6 for m in MODES})
    save(out/'paired.json',paired);summary=dict(status='pass',samples=len(samples),inputs=len(rows),groups=groups)
    save(out/'summary.json',summary);print(encode(summary),flush=True)


if __name__=='__main__':{'validate':validate,'measure':measure}[sys.argv[1]]()
