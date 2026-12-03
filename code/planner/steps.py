"""Derive ordered operations from policy proofs; never read sample answers."""
from .classifier import classify
from .models import CasePlan, OPERATIONS, VERIFY, REMEDIATE, FIND, step_key
from ..temporal.timeline import exclusion_reasons


def proof_events(finding, cutoff):
    if not finding.resource:
        return ()
    action = finding.required_operation
    dimension = "flow" if action == "DISABLE_DATA_FLOW" else "restore" if action == "BLOCK_RESTORE" else "record"
    selected = set(finding.resource.dimensions[dimension].support_observation_ids)
    # Transformations require payload/scan proof, not only an existence flag.
    if action in {"REDACT", "ANONYMIZE"} and finding.reason_code != "REQUIRED_RECORD_ABSENT":
        selected = {event.observation_id for event in finding.evidence}
    candidates = [event for event in finding.evidence if event.observation_id in selected
                  and event.fact.reliable and not exclusion_reasons(event.fact, cutoff)
                  and event.attributed.status in {"ATTRIBUTED", "SHARED"}
                  and event.fact.evidence_type not in {"OPERATION_CLAIM", "TRACE_CONTEXT", "INFERRED_RELATIONSHIP"}]
    if action in {"REDACT", "ANONYMIZE"} and candidates and finding.reason_code != "REQUIRED_RECORD_ABSENT":
        # Condition evidence alone must never displace a current field payload.
        from ..policy.evaluator import payload
        field_candidates = [
            e for e in candidates
            if payload(e) is not None
            or e.attributed.observation.fields.get("detector") == "direct_identifier"
            or e.attributed.observation.fields.get("event") in {"contact_lookup_completed", "profile_lookup_completed"}
            or e.attributed.observation.fields.get("result") == "IDENTIFIABLE"
            or bool(e.attributed.observation.fields.get("requester_email"))
            or bool(e.attributed.observation.fields.get("requester_phone"))
        ]
        candidates = field_candidates
    return tuple(sorted(candidates, key=lambda e: (
        -e.fact.order_at.timestamp(),
        0 if e.fact.evidence_type == "DIRECT_SNAPSHOT" else 1,
        0 if e.attributed.status == "ATTRIBUTED" else 1,
        e.evidence_id, e.fact.source_order)))


def build_plan(evaluation):
    status, review = classify(evaluation)
    if status == "NOT_APPLICABLE":
        return CasePlan(evaluation.case_id, status, ())
    steps = {}
    issues = list(review)
    cutoff = evaluation.reconstruction.audit_at if evaluation.reconstruction else None

    def add(finding, phase, operation, evidence_id=""):
        if not finding.system_id or not finding.resource_id:
            raise ValueError("Cannot plan an operation without grounded system/resource IDs")
        state = dict(OPERATIONS[phase])[operation]
        step = dict(step_no=0, phase=phase, system_id=finding.system_id, resource_id=finding.resource_id,
                    operation=operation, state=state, evidence_id=evidence_id)
        key = (phase, operation, finding.system_id, finding.resource_id)
        # Replica scopes cannot be added to the official schema. Identical
        # actionable system/resource operations collapse, with one valid proof.
        previous = steps.get(key)
        if previous is None or evidence_id < previous["evidence_id"]:
            steps[key] = step

    for f in evaluation.findings:
        action = f.required_operation
        if f.outcome == "INDETERMINATE":
            # For RETAIN obligations where the record IS present, generate
            # VERIFY_RECORD_PRESENT even when retention period is uncertain.
            # The record's presence satisfies the retention requirement; we
            # just cannot confirm the period from available evidence.
            if (action == "RETAIN" and f.resource is not None
                    and f.resource.record_state.state == "PRESENT"
                    and f.reason_code in {
                        "RETENTION_PERIOD_NOT_ESTABLISHED",
                        "RETENTION_CONFLICT",
                        "RETENTION_EXPIRED_NO_ALTERNATIVE",
                        "LEGAL_HOLD_NOT_ESTABLISHED",
                        "LEGAL_HOLD_INACTIVE_OR_CONFLICTING",
                    }):
                # Use record-dimension support observations as proof.  The
                # retention period is uncertain but the record IS present.
                # proof_events() uses finding.evidence, which is empty for
                # INDETERMINATE, so fall back to the resource's record-state
                # support events directly.
                proofs = proof_events(f, cutoff)
                if not proofs:
                    ids = set(f.resource.record_state.support_observation_ids)
                    proofs = tuple(
                        e for e in f.resource.events
                        if e.observation_id in ids
                        and e.fact.reliable
                        and not (cutoff and exclusion_reasons(e.fact, cutoff))
                        and e.attributed.status in {"ATTRIBUTED", "SHARED"}
                        and e.fact.evidence_type not in {
                            "OPERATION_CLAIM", "TRACE_CONTEXT",
                            "INFERRED_RELATIONSHIP"}
                    )
                if proofs:
                    if status == "COMPLETE":
                        add(f, "VERIFICATION", VERIFY[action], proofs[0].evidence_id)
                    else:
                        add(f, "VERIFICATION", VERIFY[action])
            continue

        if action not in VERIFY:
            raise ValueError(f"Unsupported policy operation {action}")
        proofs = proof_events(f, cutoff)
        if not proofs:
            raise ValueError(f"{evaluation.case_id}: {f.reason_code} lacks admissible state/field proof")
        if status == "COMPLETE":
            add(f, "VERIFICATION", VERIFY[action], proofs[0].evidence_id)
        else:
            add(f, "VERIFICATION", VERIFY[action])
            if f.outcome == "UNSATISFIED":
                if action == "RETAIN" or f.reason_code == "REQUIRED_RECORD_ABSENT":
                    issues.append("REQUIRED_RECORD_MISSING_NO_ALLOWED_RESTORATION_OPERATION")
                    continue
                add(f, "FINDING", FIND[action], proofs[0].evidence_id)
                add(f, "REMEDIATION", REMEDIATE[action])
    ordered = sorted(steps.values(), key=step_key)
    for index, step in enumerate(ordered, 1):
        step["step_no"] = index
    return CasePlan(evaluation.case_id, status, tuple(ordered), tuple(sorted(set(issues))))
