"""One-entry, cross-context evidence reuse experiment; not production caching."""
from copy import deepcopy

from codec import encode
from detector import OutsideModel, decide_valid_base, dependencies, evaluate, new_work


class EvidenceCache:
    def __init__(self):
        self.entry = None

    def assess(self, state, operations, version):
        work = new_work()
        if not 2 <= len(operations) <= 3 or any(type(o.get('base')) is not int or o['base'] != version for o in operations):
            return dict(status='UNKNOWN', witness='context/group', cache_hit=False, work=work)
        try:
            base = evaluate(state, {}, work)
            key = encode([{k: v for k, v in o.items() if k != 'base'} for o in operations])
            e = self.entry
            reason = 'cold'
            if e is not None:
                reason = 'operation_changed'
                if key == e['key']:
                    region, boundary = e['region'], e['boundary']
                    reason = 'region_changed'
                    if all(base.get(k) == row for k, row in region.items()):
                        reason = 'boundary_changed'
                        if all(k in base and base[k]['x'] == x for k, x in boundary.items()):
                            reason = 'outgoing_cut_changed'
                            if not any(dependencies(row['expr']) & region.keys() for k, row in base.items() if k not in region):
                                result = deepcopy(e['result'])
                                result.update(cache_hit=True, cache_reason='certificate_valid', method='certificate_reuse', work=work)
                                if result['status'] == 'SAFE':
                                    result['state'] = {**base, **deepcopy(e['final_region'])}
                                return result
            result = decide_valid_base(base, operations, 'rules', work)
            result.update(cache_hit=False, cache_reason=reason)
            self.entry = dict(key=key, region={k: deepcopy(base[k]) for k in result['region']},
                              boundary={k: base[k]['x'] for k in result['boundary']}, result=deepcopy(result),
                              final_region={k: deepcopy(result['state'][k]) for k in result['region']} if result['status'] == 'SAFE' else None)
            # A cached decision must not retain or reuse an old complete scene.
            self.entry['result'].pop('state', None)
            return result
        except OutsideModel as exc:
            return dict(status='UNKNOWN', witness=str(exc), cache_hit=False, cache_reason='unsupported', work=work)
        except ValueError as exc:
            return dict(status='INVALID', witness=str(exc), cache_hit=False, cache_reason='invalid', work=work)
