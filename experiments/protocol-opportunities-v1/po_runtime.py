"""Observe the unchanged central protocol and replay commits to logical peers."""
from copy import deepcopy
from time import perf_counter_ns
from types import SimpleNamespace

from po_common import bs2, planner, protocol
from po_cases import MEMBERS


class Session:
    def __init__(self):
        self.calls, self.plans = [], []
        self.action = None
        self.round_id = None
        self.current_plan = None

    def __enter__(self):
        self.saved = protocol.engine, protocol.make_plan
        protocol.engine = SimpleNamespace(CONTRACT=bs2.model.CONTRACT, hc=bs2.model.hc,
            new_work=bs2.model.new_work, assess=self.initialize)
        protocol.make_plan = self.make_plan
        return self

    def __exit__(self, *exc):
        protocol.engine, protocol.make_plan = self.saved

    def invoke(self, site, initial, history, proposals, edges):
        query = dict(initial=initial, history=history, proposals=proposals, edges=edges)
        before = deepcopy(query)
        start = perf_counter_ns()
        result = bs2.model.assess(**query)
        elapsed = perf_counter_ns() - start
        assert before == query
        self.calls.append(dict(index=len(self.calls), site=site, action=self.action, round_id=self.round_id,
            plan_index=self.current_plan, query=before, result=deepcopy(result), ns=elapsed))
        return result

    def initialize(self, initial, history, proposals, edges):
        return self.invoke('initialize', initial, history, proposals, edges)

    def query(self, initial, history, proposals, edges=(), epoch='experiment'):
        return self.invoke('planning_search', initial, history, proposals, edges)

    def make_plan(self, initial, history, proposals, cache=None, epoch='experiment'):
        self.current_plan = len(self.plans)
        query = deepcopy(dict(initial=initial, history=history, proposals=proposals, edges=planner.fixed_past(history, proposals)))
        first = len(self.calls)
        start = perf_counter_ns()
        result = planner.make_plan(initial, history, proposals, self, epoch)
        elapsed = perf_counter_ns() - start
        self.plans.append(dict(index=self.current_plan, round_id=self.round_id, action=self.action,
            query=query, result=deepcopy(result), first_call=first, call_count=len(self.calls) - first, ns=elapsed))
        self.current_plan = None
        return result


def execute(case):
    actions, rounds = [], []
    history = deepcopy(case['history'])
    peers = None
    with Session() as session:
        def act(name, function):
            session.action = name
            calls, plans = len(session.calls), len(session.plans)
            response = function()
            actions.append(dict(action=name, response=deepcopy(response), calls=len(session.calls) - calls,
                                plans=len(session.plans) - plans))
            return response

        for index, spec in enumerate(case['rounds']):
            label = f'r{index + 1}'
            session.round_id = label
            session.action = label + '.initialize'
            first = len(session.calls)
            room = protocol.Round(case['initial'], history, MEMBERS, 'po1:' + case['task'], label, session)
            actions.append(dict(action=session.action, response=dict(status='OPEN', revision=len(history)),
                                calls=len(session.calls) - first, plans=0))
            if peers is None:
                peers = {name: dict(revision=len(history), history=deepcopy(history), state=deepcopy(room.state), pending={}) for name in MEMBERS}
            initial_state, initial_history = deepcopy(room.state), deepcopy(room.history)
            proposals = deepcopy(spec['events'])
            ids = lambda client: [event['id'] for event in proposals if event['client'] == client]
            if case['delivery'] == 'reordered':
                for client in reversed(MEMBERS):
                    act(label + '.early_seal:' + client, lambda c=client: room.seal(c, ids(c)))
                for event in reversed(proposals):
                    act(label + '.delayed_submit:' + event['id'], lambda e=event: room.submit(e['client'], e))
            else:
                for event in proposals:
                    act(label + '.submit:' + event['id'], lambda e=event: room.submit(e['client'], e))
                    if case['delivery'] == 'recovery':
                        duplicate = act(label + '.duplicate_submit:' + event['id'], lambda e=event: room.submit(e['client'], e))
                        assert duplicate['status'] == 'DUPLICATE'
                for client in MEMBERS:
                    act(label + '.seal:' + client, lambda c=client: room.seal(c, ids(c)))
            if spec['late']:
                event = deepcopy(spec['late'])
                late = act(label + '.late_submit', lambda: room.submit(event['client'], event))
                assert late['status'] == 'DEFER_NEXT_ROUND'
            deliveries, applied = {name: [] for name in MEMBERS}, {name: [] for name in MEMBERS}
            if room.phase == 'PREPARED':
                token = room.packet['digest']
                if case['delivery'] == 'recovery':
                    stale = act(label + '.stale_ack', lambda: room.ready('bob', 'old-epoch', token))
                    assert stale['status'] == 'INVALID_ACK'
                for client in MEMBERS:
                    act(label + '.ready:' + client, lambda c=client: room.ready(c, room.epoch, token))
                    if case['delivery'] == 'recovery' and client == 'alice':
                        act(label + '.duplicate_ready', lambda: room.ready('alice', room.epoch, token))
                assert room.phase == 'COMMITTED'

                def receive(client, message, source):
                    peer = peers[client]
                    revision = message['revision']
                    deliveries[client].append(dict(revision=revision, event_id=message['event']['id'], source=source))
                    if revision <= peer['revision']:
                        assert peer['history'][revision - 1] == message['event']
                        return
                    if revision in peer['pending']: assert peer['pending'][revision] == message
                    peer['pending'][revision] = deepcopy(message)
                    while peer['revision'] + 1 in peer['pending']:
                        current = peer['pending'].pop(peer['revision'] + 1)
                        peer['state'] = bs2.model.hc.step(peer['state'], current['event'], bs2.model.new_work())
                        assert peer['state'] == current['state']
                        peer['history'].append(deepcopy(current['event']))
                        peer['revision'] = current['revision']
                        applied[client].append(dict(revision=peer['revision'], event=deepcopy(current['event']), state=deepcopy(peer['state'])))

                for client in MEMBERS:
                    messages = list(room.journal)
                    if case['delivery'] == 'recovery':
                        messages.reverse()
                        if client == 'charlie': messages = messages[:-1]
                        if messages: messages.append(messages[0])
                    for message in messages: receive(client, message, 'broadcast')
                    if case['delivery'] == 'recovery':
                        replay = act(label + '.resume:' + client, lambda c=client: room.resume(c, room.epoch, peers[c]['revision']))
                        assert replay['status'] == 'REPLAY'
                        for message in replay['commits']: receive(client, message, 'resume')
                    assert peers[client]['state'] == room.state and peers[client]['history'] == room.history
                    assert not peers[client]['pending']
                    act(label + '.applied:' + client, lambda c=client: room.acknowledge_applied(c, room.epoch, token, peers[c]['revision']))
            else:
                assert room.phase == 'ABORTED'
                assert room.state == initial_state and room.history == initial_history and not room.journal
                assert all(peer['state'] == room.state and peer['history'] == room.history for peer in peers.values())
            assert room.phase == spec['expected'], (case['name'], label, room.phase, room.reason)
            assert all(room.requests[event['id']] == event for event in proposals)
            rounds.append(dict(round_id=label, phase=room.phase, reason=room.reason, history=deepcopy(room.history),
                state=deepcopy(room.state), plan=deepcopy(room.plan), packet=deepcopy(room.packet), journal=deepcopy(room.journal),
                requests=deepcopy(room.requests), deferred=deepcopy(room.deferred), deliveries=deliveries, applied=applied,
                peers=deepcopy(peers)))
            history = deepcopy(room.history)
    return dict(name=case['name'], group=case['group'], task=case['task'], nodes=case['nodes'], delivery=case['delivery'],
                calls=session.calls, plans=session.plans, actions=actions, rounds=rounds)
