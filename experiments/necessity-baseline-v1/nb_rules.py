"""Initial-only causal support: a small classical prerequisite baseline."""


def necessary_orders(initial, actions):
    added = {fact for action in actions for fact in action['add']}
    out = []
    for consumer in actions:
        for fact in sorted(set(consumer['pre']) & set(initial) - added):
            for threat in actions:
                if threat['id'] != consumer['id'] and fact in threat['delete']:
                    out.append(dict(fact=fact, before=consumer['id'], after=threat['id']))
    return out


def project(query):
    """Local legality projection, not an encoding of all HC2 intent effects."""
    initial = [target for target, row in query['initial'].items() if row['expr'] is None]
    actions = []
    for event in query['history'] + query['proposals']:
        action = dict(id=event['id'], pre=[], add=[], delete=[])
        for target, patch in event['writes'].items():
            assert target in query['initial'] and set(patch) <= {'x', 'expr'}
            if 'expr' in patch:
                if patch['expr'] is None:
                    action['add'].append(target)
                    if 'x' not in patch: action['pre'].append(target)
                else:
                    assert 'x' not in patch
                    action['delete'].append(target)
            elif 'x' in patch:
                action['pre'].append(target)
        actions.append(action)
    return initial, actions
