"""Generate official steps solely from explicit, validated obligations."""
from ..planner.models import CasePlan, OPERATIONS, FIND, REMEDIATE, VERIFY, step_key
from ..planner.classifier import IntentReviewRequired


def decision(evaluation, obligations):
    if evaluation.intent.intent == 'NOT_DELETE':
        return 'NOT_APPLICABLE'
    if evaluation.intent.intent != 'DELETE':
        raise IntentReviewRequired('Deletion authorization unresolved')
    if not obligations or any(o.finding.outcome != 'SATISFIED' or o.unresolved_requirement for o in obligations):
        return 'INCOMPLETE'
    if evaluation.reconstruction and any(o.observation.fact_kind == 'DOCUMENT'
            for o in evaluation.reconstruction.unscoped_observations):
        return 'INCOMPLETE'
    return 'COMPLETE'


def build_plan(evaluation, obligations):
    status = decision(evaluation, obligations)
    if status == 'NOT_APPLICABLE':
        return CasePlan(evaluation.case_id, status, ())
    steps = {}
    for obligation in obligations:
        finding = obligation.finding
        for phase in obligation.necessary_phases:
            operation = {'FINDING': FIND, 'REMEDIATION': REMEDIATE, 'VERIFICATION': VERIFY}[phase][finding.required_operation]
            evidence = obligation.proof_evidence_ids[0] if phase == 'FINDING' or status == 'COMPLETE' else ''
            key = (phase, operation, finding.system_id, finding.resource_id)
            step = dict(step_no=0, phase=phase, system_id=finding.system_id, resource_id=finding.resource_id,
                operation=operation, state=dict(OPERATIONS[phase])[operation], evidence_id=evidence)
            # Identical output actions may serve multiple instances; the audit retains all instances.
            if key not in steps or evidence < steps[key]['evidence_id']:
                steps[key] = step
    ordered = sorted(steps.values(), key=step_key)
    for number, step in enumerate(ordered, 1):
        step['step_no'] = number
    return CasePlan(evaluation.case_id, status, tuple(ordered),
        tuple(sorted({o.unresolved_requirement for o in obligations if o.unresolved_requirement})))
