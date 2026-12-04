"""In-memory bounded admission queue; preserves original envelopes and rechecks WAIT."""
from copy import deepcopy

import admission


class Coordinator:
    def __init__(self,initial):
        self.initial=deepcopy(initial)
        result=admission.assess(self.initial,[],[])
        if result['status']!='SAFE':
            raise ValueError(result)
        self.state=result['state']
        self.history=[]
        self.requests={}
        self.decisions={}
        self.waiting={}
        self.rejected={}

    def _decide(self,event,updates):
        result=admission.assess(self.initial,self.history,[event])
        name=event['id']
        self.decisions[name]=deepcopy(result)
        if result['status']=='SAFE':
            self.history.append(deepcopy(event))
            self.state=deepcopy(result['state'])
            self.waiting.pop(name,None)
        elif result['status']=='WAIT':
            self.waiting[name]=deepcopy(event)
        else:
            self.waiting.pop(name,None)
            self.rejected[name]=dict(event=deepcopy(event),decision=deepcopy(result))
        updates.append(dict(id=name,status=result['status'],revision=len(self.history),
                            state=deepcopy(self.state),witness=result.get('witness')))
        return result['status']

    def submit(self,event):
        name=event.get('id')
        if not isinstance(name,str) or not name:
            return dict(status='INVALID',reason='missing id',revision=len(self.history),updates=[])
        if name in self.requests:
            if self.requests[name]!=event:
                return dict(status='INVALID',reason='id reused with different content',revision=len(self.history),updates=[])
            prior=self.decisions[name]['status']
            return dict(status='DUPLICATE' if prior=='SAFE' else prior,duplicate=True,
                        revision=len(self.history),state=deepcopy(self.state),updates=[])
        self.requests[name]=deepcopy(event)
        updates=[]
        status=self._decide(event,updates)
        if status=='SAFE':
            progress=True
            while progress:
                progress=False
                for waiting in list(self.waiting.values()):
                    decision=self._decide(waiting,updates)
                    if decision=='SAFE':
                        progress=True
        return dict(status=status,revision=len(self.history),state=deepcopy(self.state),updates=updates)
