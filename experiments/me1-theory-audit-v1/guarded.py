"""Isolated planning boundary: unknown detection cannot establish infeasibility/minimality."""
import importlib.util
from pathlib import Path


class Indeterminate(Exception):
    def __init__(self, result):
        self.result = result


def plan(q, mode='cegar', detector=None, **kwargs):
    # A fresh namespace keeps the frozen baseline and other calls unchanged.
    path = Path(__file__).resolve().parents[1] / 'multievent-scale-v1/me_plan.py'
    spec = importlib.util.spec_from_file_location('ta1_isolated_planner', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    raw = detector or module.exact_summary
    checks = 0

    def checked(query):
        nonlocal checks
        checks += 1
        result = raw(query)
        if result['status'] in {'UNKNOWN', 'UNKNOWN_GUARD', 'BUDGET_EXCEEDED'}:
            raise Indeterminate(result)
        return result

    module.exact_summary = checked
    try:
        fn = module.cegar_plan if mode == 'cegar' else module.staged_enum_unbounded
        return fn(q, **kwargs)
    except Indeterminate as exc:
        return dict(status='UNKNOWN', min_edges=None, extra_edges=[], certificate=None,
                    detector_calls=checks, interrupted_decision=exc.result)
