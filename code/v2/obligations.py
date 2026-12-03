"""Explicit, instance-scoped obligations over the official policy evaluator."""
from dataclasses import dataclass
from ..policy.models import PolicyFinding
from ..planner.steps import proof_events
from ..temporal.timeline import exclusion_reasons


@dataclass(frozen=True)
class Obligation:
    obligation_id: str
    finding: PolicyFinding
    proof_observation_ids: tuple[str, ...]
    proof_evidence_ids: tuple[str, ...]
    necessary_phases: tuple[str, ...]
    unresolved_requirement: str | None

    @property
    def instance(self):
        return self.finding.resource.key if self.finding.resource else None


RETAIN_REVIEW = frozenset({
    'RETENTION_PERIOD_NOT_ESTABLISHED', 'RETENTION_CONFLICT',
    'RETENTION_EXPIRED_NO_ALTERNATIVE', 'LEGAL_HOLD_NOT_ESTABLISHED',
    'LEGAL_HOLD_INACTIVE_OR_CONFLICTING',
})


def obligations_for(evaluation):
    """Keep unknowns, replicas and independent controls; never synthesize ownership."""
    result = []
    cutoff = evaluation.reconstruction.audit_at if evaluation.reconstruction else None
    for index, finding in enumerate(evaluation.findings):
        proofs = proof_events(finding, cutoff)
        phases = ()
        unresolved = finding.reason_code if finding.outcome == 'INDETERMINATE' else None
        if (finding.outcome == 'INDETERMINATE' and finding.required_operation == 'RETAIN'
                and finding.reason_code in RETAIN_REVIEW and finding.resource
                and finding.resource.record_state.state == 'PRESENT'):
            # Presence is independently provable even if the retention condition is not.
            ids = set(finding.resource.record_state.support_observation_ids)
            proofs = proofs or tuple(e for e in finding.resource.events
                if e.observation_id in ids and e.fact.reliable
                and not exclusion_reasons(e.fact, cutoff)
                and e.attributed.status in {'ATTRIBUTED', 'SHARED'}
                and e.fact.evidence_type not in {'OPERATION_CLAIM', 'TRACE_CONTEXT', 'INFERRED_RELATIONSHIP'})
            if proofs:
                phases = ('VERIFICATION',)
        elif finding.outcome != 'INDETERMINATE':
            if not proofs:
                raise ValueError('Determinate obligation lacks admissible state proof')
            phases = ('VERIFICATION',)
            if finding.outcome == 'UNSATISFIED':
                if finding.required_operation == 'RETAIN' or finding.reason_code == 'REQUIRED_RECORD_ABSENT':
                    unresolved = 'REQUIRED_RECORD_MISSING_NO_ALLOWED_RESTORATION_OPERATION'
                else:
                    phases = ('FINDING', 'REMEDIATION', 'VERIFICATION')
        result.append(Obligation(f'obligation:{index}', finding,
            tuple(e.observation_id for e in proofs), tuple(e.evidence_id for e in proofs), phases, unresolved))
    return tuple(result)
