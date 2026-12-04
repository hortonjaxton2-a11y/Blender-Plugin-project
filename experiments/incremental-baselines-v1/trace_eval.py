"""Project-owned constructive value traces, not an implementation of Adapton."""
from collections import OrderedDict
from copy import deepcopy
from heapq import heappop,heappush

from ib_support import ROOT,load,typed


class TraceEvaluator:
    def __init__(self,kernel,values=True):
        self.kernel=kernel;self.reuse_values=values
        self.layouts=OrderedDict();self.values={}

    def evaluate(self,rows,fixed,work):
        k=self.kernel;result=deepcopy(rows);values=dict(fixed)
        for name,row in result.items():
            if not isinstance(name,str) or not name or set(row)!={'x','expr'}:
                raise k.OutsideModel('unsupported row')
            row['x']=k.exact(row['x'])
        layout_key=typed(([(name,result[name]['expr']) for name in sorted(result)],sorted(fixed)))
        layout=self.layouts.get(layout_key)
        work['layout_hits']=work.get('layout_hits',0)+int(layout is not None)
        if layout is None:
            degrees={};children={name:set() for name in rows}
            for name,row in result.items():
                refs=k.dependencies(row['expr'])
                if refs-(rows.keys()|fixed.keys()):raise ValueError('missing input')
                degrees[name]=len(refs&rows.keys())
                for source in refs&rows.keys():children[source].add(name)
            queue=[];order=[]
            for name,degree in degrees.items():
                if degree==0:heappush(queue,name)
            while queue:
                name=heappop(queue);order.append(name)
                for child in sorted(children[name]):
                    degrees[child]-=1
                    if degrees[child]==0:heappush(queue,child)
            if len(order)!=len(rows):raise ValueError('cyclic region')
            layout=(order,{name:typed(result[name]['expr']) for name in order} if self.reuse_values else None)
            self.layouts[layout_key]=layout
            if len(self.layouts)>64:self.layouts.popitem(last=False)
        order,expr_keys=layout
        work['state_evaluations']+=1
        for name in order:
            expr=result[name]['expr'];value=result[name]['x'];trace=None;hit=False
            if self.reuse_values:
                if expr is None:inputs=(value,)
                elif expr['kind']=='select':
                    branch='high' if values[expr['control']]>=expr['threshold'] else 'low'
                    inputs=(values[expr['control']],values[expr[branch]])
                else:inputs=tuple(values[source] for source,_ in expr['terms'])
                trace=(expr_keys[name],inputs)
                old=self.values.get(name)
                hit=old is not None and old[0]==trace
                if hit:value=old[1]
            if not hit:
                if expr is not None:
                    if expr['kind']=='select':
                        branch='high' if values[expr['control']]>=expr['threshold'] else 'low'
                        value=values[expr[branch]]
                    else:
                        value=k.exact(expr['bias'])
                        for source,coefficient in expr['terms']:value+=k.exact(coefficient)*values[source]
                work['nodes_evaluated']+=1
                if self.reuse_values:self.values[name]=(trace,value)
            else:work['value_hits']=work.get('value_hits',0)+1
            result[name]['x']=values[name]=value
        return result


class TraceDetector:
    def __init__(self,partitioned=True,values=True):
        self.engine=load(ROOT/'experiments/reuse-coordination-v1/engine.py','ib_engine')
        self.evaluator=TraceEvaluator(self.engine.hc.kernel,values)
        self.engine.hc.kernel.evaluate=self.evaluator.evaluate
        self.partitioned=partitioned;self.epoch=None
        if partitioned:
            self.module=load(ROOT/'experiments/component-reuse-v1/cf_cache.py','ib_components')
            self.module.engine=self.engine
            self.detector=self.module.ComponentCache(False)

    def query(self,initial,history,proposals,edges=(),epoch='experiment',contract=None):
        contract=self.engine.CONTRACT if contract is None else contract
        if self.epoch!=(epoch,contract):
            self.evaluator.layouts.clear();self.evaluator.values.clear();self.epoch=(epoch,contract)
        if contract!=self.engine.CONTRACT:
            return dict(status='UNKNOWN',cache_hit=False,work=self.engine.new_work())
        if self.partitioned:return self.detector.query(initial,history,proposals,edges,epoch,contract)
        return self.engine.assess(initial,history,proposals,edges)
