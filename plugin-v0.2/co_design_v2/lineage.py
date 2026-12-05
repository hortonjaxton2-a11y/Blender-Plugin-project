"""Self-contained sidecar disposition, resubmission lineage, and undo audit tracker for CoDesign 0.2."""
import copy


class DispositionLog:
    def __init__(self):
        self.envelopes = {}
        self.submissions = []
        self.lineage_edges = []
        self.undo_records = []

    def register(self, batch_id, op, client, sidecar=None, is_carried=False):
        meta = sidecar or {}
        op_id = op['id']
        if op_id in self.envelopes:
            if self.envelopes[op_id]['op'] != op:
                return dict(ok=False, reason='已知操作 ID 的载荷被篡改')
            kind = 'CARRIED_RETRY' if is_carried else 'DUPLICATE'
            self.submissions.append(dict(batch_id=batch_id, id=op_id, client=client, kind=kind))
            return dict(ok=True, kind=kind)

        sup = meta.get('supersedes', [])
        if isinstance(sup, str):
            sup = [sup]
        for orig_id in sup:
            if orig_id not in self.envelopes or orig_id == op_id:
                return dict(ok=False, reason=f'无效的被替代原操作 ID: {orig_id}')
            if self.envelopes[orig_id]['client'] != client:
                return dict(ok=False, reason='只能重提替代本人此前被拒提案')
            if self.envelopes[orig_id]['committed_revision'] is not None:
                return dict(ok=False, reason='已提交提案不能作为未决被拒提案重提')
            self.envelopes[orig_id]['superseded_by'].append(op_id)
            self.lineage_edges.append(dict(
                from_id=orig_id,
                to_id=op_id,
                batch_id=batch_id,
                client=client,
                new_base=op['base'],
                new_parent=op.get('parent'),
                remediation=meta.get('remediation', 'user_resubmit'),
            ))

        self.envelopes[op_id] = dict(
            op=copy.deepcopy(op),
            client=client,
            first_batch=batch_id,
            driver_mapping=meta.get('driver_mapping', 'identity'),
            supersedes=list(sup),
            superseded_by=[],
            remediation=meta.get('remediation'),
            decisions=[],
            committed_revision=None,
        )
        self.submissions.append(dict(batch_id=batch_id, id=op_id, client=client, kind='NEW'))
        return dict(ok=True, kind='NEW')

    def record_decision(self, batch_id, op_ids, status, category, certificate, rev_map=None):
        rev_map = rev_map or {}
        for oid in op_ids:
            if oid not in self.envelopes:
                continue
            rev = rev_map.get(oid)
            if rev is not None:
                self.envelopes[oid]['committed_revision'] = rev
            self.envelopes[oid]['decisions'].append(dict(
                batch_id=batch_id,
                status=status,
                category=category,
                certificate=copy.deepcopy(certificate),
                committed_revision=rev,
            ))

    def record_undo(self, op_id, client, target_revision, status, category, committed_revision=None, certificate=None):
        row = dict(
            op_id=op_id,
            client=client,
            undo_of_revision=target_revision,
            status=status,
            category=category,
            committed_revision=committed_revision,
            certificate=copy.deepcopy(certificate),
        )
        self.undo_records.append(row)
        return row

    def resolved_chains(self):
        roots = [
            oid for oid, info in sorted(self.envelopes.items())
            if not info['supersedes'] and info['superseded_by']
        ]
        chains = []
        for root_id in roots:
            hops = [root_id]
            cur = root_id
            while self.envelopes[cur]['superseded_by']:
                nxt = self.envelopes[cur]['superseded_by'][-1]
                hops.append(nxt)
                cur = nxt
            term = self.envelopes[cur]
            chains.append(dict(
                original_id=root_id,
                terminal_id=cur,
                client=term['client'],
                hops=hops,
                final_committed_revision=term['committed_revision'],
            ))
        return chains

    def snapshot(self):
        return copy.deepcopy(dict(
            envelopes=self.envelopes,
            submissions=self.submissions,
            lineage_edges=self.lineage_edges,
            undo_records=self.undo_records,
            chains=self.resolved_chains(),
        ))
