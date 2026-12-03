from dataclasses import replace
import json
import pytest
from test_policy import resolver, policy, obs, evaluate, CUTOFF, reconstructor
from code.planner import build_plan, validate_plan, validate_output
from code.planner.models import OPERATIONS, CasePlan, step_key
from code.planner.classifier import IntentReviewRequired


def plan(policy, resolver, observations, **kwargs):
    evaluation = evaluate(policy, resolver, observations, **kwargs)
    result = build_plan(evaluation)
    ids = {e.evidence_id for f in evaluation.findings if f.resource for e in f.resource.events}
    validate_plan(result, valid_evidence_ids=ids, evaluation=evaluation)
    return result


def test_not_deletion_skips_everything(policy, resolver):
    result = plan(policy, resolver, [], text="Send me a copy of my data.")
    assert result.deletion_status == "NOT_APPLICABLE" and result.steps == ()


def test_uncertain_intent_blocks_output(policy, resolver):
    with pytest.raises(IntentReviewRequired):
        plan(policy, resolver, [], text="Maybe someday.")


@pytest.mark.parametrize("category,fields,operation", [
    ("USER_PROFILE", {"result": "NOT_FOUND"}, "VERIFY_RECORD_ABSENT"),
    ("SECURITY_AUDIT_LOG", {"result": "FOUND", "retention_until": "2027-01-01T00:00:00Z"}, "VERIFY_RECORD_PRESENT"),
    ("ACCOUNT_TOMBSTONE", {"account_status": "DELETED", "name": None, "email": None, "phone": None, "email_hash": None}, "VERIFY_RECORD_REDACTED"),
    ("DATA_FLOW", {"enabled": False}, "VERIFY_DATA_FLOW_DISABLED"),
])
def test_complete_only_proven_verifications(policy, resolver, category, fields, operation):
    result = plan(policy, resolver, [obs(record_type=category, **fields)])
    assert result.deletion_status == "COMPLETE"
    assert [s["operation"] for s in result.steps] == [operation]
    assert result.steps[0]["evidence_id"] == "proof_1"


@pytest.mark.parametrize("category,fields,operations", [
    ("USER_PROFILE", {"result": "FOUND"}, ("REPORT_REMAINING_RECORD", "DELETE_RECORD", "VERIFY_RECORD_ABSENT")),
    ("ACCOUNT_TOMBSTONE", {"email": "new@example.com"}, ("REPORT_EXPOSED_PII", "REDACT_RECORD", "VERIFY_RECORD_REDACTED")),
    ("ANALYTICS_PROFILE", {"email": "new@example.com"}, ("REPORT_EXPOSED_PII", "ANONYMIZE_RECORD", "VERIFY_RECORD_ANONYMIZED")),
    ("DATA_FLOW", {"enabled": True}, ("REPORT_ACTIVE_DATA_FLOW", "DISABLE_DATA_FLOW", "VERIFY_DATA_FLOW_DISABLED")),
    ("BACKUP_ARCHIVE", {"restore_allowed": True}, ("REPORT_RESTORE_RISK", "BLOCK_RESTORE", "VERIFY_RECORD_PRESENT", "VERIFY_RESTORE_BLOCKED")),
])
def test_violation_derives_full_actions(policy, resolver, category, fields, operations):
    result = plan(policy, resolver, [obs(record_type=category, **fields)])
    assert result.deletion_status == "INCOMPLETE"
    assert tuple(s["operation"] for s in result.steps) == operations
    assert all(s["evidence_id"] == ("proof_1" if s["phase"] == "FINDING" else "") for s in result.steps)


@pytest.mark.parametrize("field,value", [("name", "Alex Example"), ("email", "new@example.com"), ("phone", "+1 123 4567"), ("email_hash", "a" * 64)])
def test_tombstone_each_direct_field(policy, resolver, field, value):
    content = dict(name=None, email=None, phone=None, email_hash=None)
    content[field] = value
    assert plan(policy, resolver, [obs(record_type="ACCOUNT_TOMBSTONE", **content)]).steps[0]["operation"] == "REPORT_EXPOSED_PII"


def test_replica_present_survives_primary_absence_and_deduplicates(policy, resolver):
    observations = [obs(replica="primary", result="NOT_FOUND"), obs(replica="regional", result="FOUND"), obs(replica="failover", result="FOUND")]
    result = plan(policy, resolver, observations)
    assert result.deletion_status == "INCOMPLETE" and len(result.steps) == 3


def test_explicit_order_not_alphabetic_and_input_independent(policy, resolver):
    observations = [obs(record_type="USER_PROFILE", resource_id="z", result="FOUND"),
        obs(record_type="USER_PROFILE", resource_id="a", result="FOUND"),
        obs(record_type="DATA_FLOW", resource_id="flow", enabled=True),
        obs(record_type="BACKUP_ARCHIVE", resource_id="archive", restore_allowed=True),
        obs(record_type="ANALYTICS_PROFILE", resource_id="metrics", email="new@example.com")]
    result = plan(policy, resolver, observations)
    assert result == plan(policy, resolver, list(reversed(observations)))
    keys = [step_key(s) for s in result.steps]
    assert keys == sorted(keys)
    remediation = [s["operation"] for s in result.steps if s["phase"] == "REMEDIATION"]
    assert remediation == ["DISABLE_DATA_FLOW", "BLOCK_RESTORE", "DELETE_RECORD", "DELETE_RECORD", "ANONYMIZE_RECORD"]


@pytest.mark.parametrize("violation", [False, True])
def test_unknown_never_becomes_an_invented_finding(policy, resolver, violation):
    observations = [obs(fmt="activity", event_type="DELETE_RECORD", reported_result="SUCCESS")]
    if violation:
        observations.append(obs(resource_id="independent", result="FOUND"))
    result = plan(policy, resolver, observations)
    assert result.deletion_status == "INCOMPLETE" and result.review_reasons
    assert all(s["resource_id"] == "independent" for s in result.steps)
    assert bool(result.steps) == violation


def test_ambiguous_and_postcutoff_are_not_citations(policy, resolver):
    result = plan(policy, resolver, [obs(user_id="user_B", email="new@example.com", result="FOUND"), obs(2, captured="2027-01-01T00:00:00Z", result="FOUND")])
    assert not result.steps and result.review_reasons


def test_missing_retained_record_has_no_invented_restore_operation(policy, resolver):
    result = plan(policy, resolver, [obs(record_type="SECURITY_AUDIT_LOG", result="NOT_FOUND", retention_until="2027-01-01T00:00:00Z")])
    assert [s["operation"] for s in result.steps] == ["VERIFY_RECORD_PRESENT"]
    assert "REQUIRED_RECORD_MISSING_NO_ALLOWED_RESTORATION_OPERATION" in result.review_reasons


def test_absent_tombstone_does_not_invent_exposed_pii(policy, resolver):
    result = plan(policy, resolver, [obs(record_type="ACCOUNT_TOMBSTONE", result="NOT_FOUND")])
    assert result.deletion_status == "INCOMPLETE"
    assert [s["operation"] for s in result.steps] == ["VERIFY_RECORD_REDACTED"]
    assert result.review_reasons


def test_complete_anonymization_uses_actual_fields_and_history(policy, resolver):
    link = obs(fmt="activity", kind="IDENTITY_LINK", record_type="ANALYTICS_PROFILE")
    clean = obs(2, record_type="ANALYTICS_PROFILE", user_id=None, email=None, phone=None, email_hash=None, metrics={"count": 8})
    result = plan(policy, resolver, [link, clean])
    assert result.deletion_status == "COMPLETE"
    assert result.steps[0]["operation"] == "VERIFY_RECORD_ANONYMIZED"
    assert result.steps[0]["evidence_id"] == "proof_2"


@pytest.mark.parametrize("phase,operation,state", [(p, op, s) for p, entries in OPERATIONS.items() for op, s in entries])
def test_every_allowed_operation_state_pair(phase, operation, state):
    step = dict(step_no=1, phase=phase, system_id="system", resource_id="resource", operation=operation, state=state, evidence_id="proof" if phase == "FINDING" else "")
    result = CasePlan("test", "INCOMPLETE", (step,))
    validate_plan(result, valid_evidence_ids={"proof"})
    with pytest.raises(ValueError, match="phase/operation/state"):
        validate_plan(replace(result, steps=({**step, "state": "WRONG"},)), valid_evidence_ids={"proof"})


@pytest.mark.parametrize("change", ["evidence", "extra_field", "number", "duplicate", "ordering", "wrong_resource"])
def test_validator_rejects_corrupted_plans(policy, resolver, change):
    evaluation = evaluate(policy, resolver, [obs(result="FOUND")])
    original = build_plan(evaluation)
    steps = [dict(s) for s in original.steps]
    if change == "evidence": steps[0]["evidence_id"] = "fabricated"
    if change == "extra_field": steps[0]["explanation"] = "bad"
    if change == "number": steps[0]["step_no"] = True
    if change == "duplicate": steps.append({**steps[0], "step_no": 4})
    if change == "ordering": steps[0], steps[1] = steps[1], steps[0]
    if change == "wrong_resource": steps[0]["resource_id"] = "other"
    with pytest.raises(ValueError):
        validate_plan(replace(original, steps=tuple(steps)), valid_evidence_ids={"proof_1"}, evaluation=evaluation)
