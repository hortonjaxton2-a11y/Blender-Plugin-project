"""Isolated adapters of existing cache mechanisms, with an explicit HC2 contract."""
import importlib.util
from pathlib import Path
import sys
import model
import oracle

ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/binding-semantics-v2/2026-11-30'
sys.path.insert(0,str(ROOT/'experiments/incremental-baselines-v1'))
from ib_support import read,save,encode,decode,typed,equal,digest,sha
sys.path.insert(0,str(HERE))
MODES=['full','components_fresh','exact_memo','cf1','prefix']


def load(relative,name):
    spec=importlib.util.spec_from_file_location(name,ROOT/relative)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


regional=load('experiments/reuse-coordination-v1/evidence_cache.py','bs2_regional');regional.engine=model
wire_certificate_key=regional.certificate_key


def certificate_key(initial,plan,region,epoch):
    wire_key,selected=wire_certificate_key(initial,plan,region,epoch)
    # Wire tags are not injective over the Python API's input types.
    raw=typed((epoch,{k:initial[k] for k in sorted(region)},[plan['events'][i] for i in selected]))
    return (wire_key,raw),selected


regional.certificate_key=certificate_key
prefix=load('experiments/prefix-reuse-v1/cache.py','bs2_prefix')
prefix.engine=model;prefix.EvidenceCache=regional.EvidenceCache
prefix.certificate_key=regional.certificate_key;prefix.closed_region=regional.closed_region
component=load('experiments/component-reuse-v1/cf_cache.py','bs2_component');component.engine=model
memo=load('experiments/incremental-baselines-v1/memo_control.py','bs2_memo')
memo.engine=model;memo.ComponentCache=component.ComponentCache


def factory(mode):
    if mode=='full':return None
    if mode=='prefix':return prefix.PrefixCache()
    if mode=='exact_memo':return memo.ExactQueryMemo()
    return component.ComponentCache(mode=='cf1')


def invoke(mode,instance,q,contract=model.CONTRACT):
    if mode=='full':return model.assess(q['initial'],q['history'],q['proposals'],q['edges'])
    return instance.query(q['initial'],q['history'],q['proposals'],q['edges'],q['epoch'],contract)


def independent(q):return oracle.assess(q['initial'],q['history'],q['proposals'],q['edges'])
