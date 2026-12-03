"""Independent completeness audit: does not call the V2 step generator."""
from dataclasses import asdict
from ..planner.models import FIND, REMEDIATE, VERIFY, OPERATIONS
from ..planner.validator import validate_plan
from ..planner.steps import proof_events
from ..temporal.timeline import exclusion_reasons
from .obligations import RETAIN_REVIEW


def action_key(step):
    return tuple(step[k] for k in ('phase', 'operation', 'system_id', 'resource_id'))


def audit(evaluation, obligations, plan, valid_evidence_ids):
    validate_plan(plan, valid_evidence_ids=valid_evidence_ids)  # Official seven-key contract.
    errors, traces = [], []
    if tuple(o.finding for o in obligations) != evaluation.findings:
        errors.append('LOST_OR_DUPLICATED_POLICY_OBLIGATION')
    if len({o.obligation_id for o in obligations}) != len(obligations):
        errors.append('DUPLICATE_OBLIGATION_ID')
    expected, citations = set(), {}
    actual = {action_key(s): s for s in plan.steps}
    cutoff = evaluation.reconstruction.audit_at if evaluation.reconstruction else None
    if evaluation.intent.intent == 'NOT_DELETE':
        if plan.deletion_status != 'NOT_APPLICABLE' or plan.steps or obligations:
            errors.append('UNAUTHORIZED_DELETION_PLAN')
    else:
        if evaluation.intent.intent != 'DELETE' or plan.deletion_status == 'NOT_APPLICABLE':
            errors.append('INVALID_AUTHORIZATION_DECISION')
        if plan.deletion_status == 'COMPLETE' and (not obligations
                or any(o.finding.outcome != 'SATISFIED' or o.unresolved_requirement for o in obligations)
                or (evaluation.reconstruction and any(o.observation.fact_kind == 'DOCUMENT'
                    for o in evaluation.reconstruction.unscoped_observations))):
            errors.append('UNSUPPORTED_COMPLETE')
    for obligation in obligations:
        f = obligation.finding
        phases = []
        proofs = proof_events(f, cutoff)
        if f.outcome in {'SATISFIED', 'UNSATISFIED'}:
            phases.append('VERIFICATION')
            if f.outcome == 'UNSATISFIED' and f.required_operation != 'RETAIN' and f.reason_code != 'REQUIRED_RECORD_ABSENT':
                phases = ['FINDING', 'REMEDIATION', 'VERIFICATION']
        elif f.required_operation == 'RETAIN' and f.reason_code in RETAIN_REVIEW and f.resource and f.resource.record_state.state == 'PRESENT':
            supporting = set(f.resource.record_state.support_observation_ids)
            proofs = proofs or tuple(e for e in f.resource.events if e.observation_id in supporting
                and e.fact.reliable and e.attributed.status in {'ATTRIBUTED', 'SHARED'}
                and not exclusion_reasons(e.fact, cutoff)
                and e.fact.evidence_type not in {'OPERATION_CLAIM', 'TRACE_CONTEXT', 'INFERRED_RELATIONSHIP'})
            if proofs:
                phases.append('VERIFICATION')
        if phases and not proofs:
            errors.append('MISSING_ADMISSIBLE_PROOF:' + obligation.obligation_id)
        if f.resource and f.user_id != evaluation.reconstruction.identity.user_id:
            errors.append('CROSS_USER_OBLIGATION')
        for proof in proofs:
            if f.user_id not in proof.attributed.user_ids or proof.evidence_id not in valid_evidence_ids:
                errors.append('INVALID_OWNERSHIP_OR_EVIDENCE:' + obligation.obligation_id)
        emitted = {}
        for phase in phases:
            operation = {'FINDING': FIND, 'REMEDIATION': REMEDIATE, 'VERIFICATION': VERIFY}[phase].get(f.required_operation)
            if not operation:
                errors.append('UNSUPPORTED_OPERATION:' + obligation.obligation_id)
                continue
            key = (phase, operation, f.system_id, f.resource_id)
            expected.add(key)
            citations.setdefault(key, set()).update(e.evidence_id for e in proofs)
            emitted[phase] = key in actual
            if key not in actual:
                errors.append('MISSING_' + phase + ':' + obligation.obligation_id)
        if tuple(phases) != obligation.necessary_phases:
            errors.append('CORRUPTED_OBLIGATION_REQUIREMENTS:' + obligation.obligation_id)
        if set(obligation.proof_observation_ids) != {e.observation_id for e in proofs}:
            errors.append('CORRUPTED_OBLIGATION_PROOF:' + obligation.obligation_id)
        traces.append(dict(obligation_id=obligation.obligation_id, user_id=f.user_id,
            instance=asdict(obligation.instance) if obligation.instance else None,
            rule_source=f.rule_source, rules=[asdict(r) for r in f.rules], treatment=f.required_operation,
            supported_state={d: asdict(s) for d, s in f.resource.dimensions.items()} if f.resource else {},
            outcome=f.outcome, reason=f.reason_code, explanation=f.explanation,
            proof_observation_ids=[e.observation_id for e in proofs], evidence_ids=[e.evidence_id for e in proofs],
            necessary_phases=phases, emitted=emitted, unresolved=obligation.unresolved_requirement,
            omission_reason=None if phases else 'No admissible state/condition proof; no invented output step'))
    for key, step in actual.items():
        if key not in expected:
            errors.append('UNJUSTIFIED_EXTRA_STEP:' + str(key))
        if (step['phase'] == 'FINDING' or plan.deletion_status == 'COMPLETE') and step['evidence_id'] not in citations.get(key, set()):
            errors.append('UNSUPPORTED_CITATION:' + str(key))
    if evaluation.reconstruction:
        for resource in evaluation.reconstruction.resources:
            findings = [o.finding for o in obligations if o.instance == resource.key]
            if not findings:
                errors.append('LOST_REPLICA_OBLIGATION:' + str(resource.key))
            actions = {f.required_operation for f in findings}
            if resource.category == 'DATA_FLOW' and 'DISABLE_DATA_FLOW' not in actions:
                errors.append('MISSING_FLOW_CONTROL')
            if resource.category == 'BACKUP_ARCHIVE' and resource.record_state.state != 'ABSENT' and 'BLOCK_RESTORE' not in actions:
                errors.append('MISSING_RESTORE_CONTROL')
            for f in findings:
                if f.rules and f.required_operation not in {f.rules[0].required_action, 'BLOCK_RESTORE', 'DISABLE_DATA_FLOW'}:
                    errors.append('INCORRECT_POLICY_TREATMENT')
            if resource.category == 'BACKUP_ARCHIVE' and not any(f.required_operation == r.required_action for f in findings for r in f.rules):
                errors.append('MISSING_BACKUP_BASE_TREATMENT')
    return dict(valid=not errors, errors=sorted(set(errors)), obligations=traces,
        obligation_count=len(obligations), unresolved_count=sum(bool(o.unresolved_requirement) for o in obligations),
        required_actions=len(expected), emitted_required_actions=len(expected & actual.keys()),
        missing_obligation_count=sum(not all(t['emitted'].values()) for t in traces),
        extra_step_count=len(actual.keys() - expected))


def require_valid(evaluation, obligations, plan, valid_evidence_ids):
    report = audit(evaluation, obligations, plan, valid_evidence_ids)
    if not report['valid']:
        raise ValueError('V2 completeness audit failed: ' + '; '.join(report['errors']))
    return report
