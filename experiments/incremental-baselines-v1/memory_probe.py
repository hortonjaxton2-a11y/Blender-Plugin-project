"""Retained Python-object estimates, separately from timed execution."""
import argparse
import sys
from fractions import Fraction

from ib_support import OUT,MODES,read,save,sha,freeze
from run import factory,invoke


def deep_size(value,seen=None):
    if seen is None:seen=set()
    if id(value) in seen:return 0
    seen.add(id(value));size=sys.getsizeof(value)
    if isinstance(value,dict):return size+sum(deep_size(k,seen)+deep_size(v,seen) for k,v in value.items())
    if isinstance(value,(tuple,list,set,frozenset)):return size+sum(deep_size(v,seen) for v in value)
    if isinstance(value,Fraction):return size+deep_size(value.numerator,seen)+deep_size(value.denominator,seen)
    return size


def measure(run_id,validation):
    source=OUT/validation;assert read(source/'summary.json')['status']=='pass';data=read(source/'inputs.json')
    out=freeze(run_id,dict(validation=validation,inputs_sha256=sha(source/'inputs.json')));records=[]
    for stream in data['streams']:
        for mode in MODES:
            instance=factory(mode);sizes=[];entries=[]
            for q in stream['queries']:
                invoke(mode,instance,stream['initial'],q)
                if hasattr(instance,'evaluator'):
                    values=[instance.evaluator.layouts,instance.evaluator.values]
                    count=dict(layouts=len(values[0]),node_traces=len(values[1]))
                elif hasattr(instance,'entries'):
                    values=[instance.entries,getattr(instance,'groups',None)];count=dict(components=len(instance.entries))
                else:values=[];count={}
                sizes.append(deep_size(values) if values else 0);entries.append(count)
            records.append(dict(stream=stream['name'],mode=mode,bytes_after_queries=sizes,max_observed_bytes=max(sizes),entries=entries))
    save(out/'records.json',records)
    save(out/'summary.json',dict(status='pass',streams=len(data['streams']),mode_flows=len(records),queries=len(records)*4,
                                scope='Retained cache object graph after calls, not RSS, not within-call peak; untimed'))
    print('MEMORY_PASS',len(records))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run-id',required=True);p.add_argument('--validation',default='validated');a=p.parse_args()
    measure(a.run_id,a.validation)
