_NON_BLOCKING_CODES = frozenset({
    "RETENTION_PERIOD_NOT_ESTABLISHED",
    "RETENTION_CONFLICT",
    "LEGAL_HOLD_NOT_ESTABLISHED",
    "LEGAL_HOLD_INACTIVE_OR_CONFLICTING",
    "UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW",
})


class IntentReviewRequired(ValueError):
    """Uncertain authorization cannot safely be mapped to an official status."""


def classify(evaluation):
    if evaluation.intent.intent == "NOT_DELETE":
        return "NOT_APPLICABLE", ()
    if evaluation.intent.intent != "DELETE":
        raise IntentReviewRequired(f"{evaluation.case_id}: deletion authorization unresolved; output withheld")
    findings = evaluation.findings
    reasons = {f.reason_code for f in findings if f.outcome == "INDETERMINATE"}
    if evaluation.reconstruction:
        if any(o.observation.fact_kind == "DOCUMENT" for o in evaluation.reconstruction.unscoped_observations):
            reasons.add("UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW")
        if any(r.attribution_status == "AMBIGUOUS" for r in evaluation.reconstruction.resources):
            reasons.add("ATTRIBUTION_UNRESOLVED")
    review = tuple(sorted(reasons))
    if any(f.outcome == "UNSATISFIED" for f in findings):
        return "INCOMPLETE", review
    if findings and not review:
        return "COMPLETE", ()
    blocking = reasons - _NON_BLOCKING_CODES
    has_satisfied = any(f.outcome == "SATISFIED" for f in findings)
    if findings and not blocking and has_satisfied:
        return "COMPLETE", ()
    # The official format lacks an evidence-review status. This explicit export
    # convention means completion is NOT established, not that a violation is
    # proven. Never invent findings/remediation for these unresolved obligations.
    return "INCOMPLETE", review or ("NO_POLICY_PROOF",)

