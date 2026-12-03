from __future__ import annotations

import csv
from dataclasses import replace
from pathlib import Path

import pytest

from code.evidence.catalog import EvidenceCatalog
from code.evidence.common import make_observation, parse_time
from code.evidence.models import EvidenceFile, ParseResult
from code.identity import AuditChange, IdentityResolver, IdentitySnapshot
from code.intent import IntentClassifier
from code.policy import PolicyEngine, PolicyRule, load_rules
from code.policy.loader import SEMANTICS
from code.temporal import TemporalReconstructor
from code.temporal.models import RequestReconstruction

ROOT = Path(__file__).resolve().parents[1]
CUTOFF = "2026-06-01T00:00:00Z"


@pytest.fixture
def resolver():
    return IdentityResolver([
        IdentitySnapshot("user_A", "Alex Example", "new@example.com", "+1 123 4567", "a" * 64, parse_time("2026-01-02T00:00:00Z")),
        IdentitySnapshot("user_B", "Other Customer", "other@example.com", "+1 123 4568", "b" * 64, parse_time("2026-01-02T00:00:00Z")),
    ], [AuditChange("audit_old", "user_A", parse_time("2026-01-01T00:00:00Z"), "email", "old@example.com", "new@example.com")])


@pytest.fixture
def policy():
    return PolicyEngine.from_csv(ROOT / "dataset/deletion_rules.csv")


def obs(day=1, *, replica=None, kind="OBSERVATION", fmt="json", method="native", captured=None, **fields):
    stamp = f"2026-03-{day:02d}T12:00:00Z"
    source = EvidenceFile(f"proof_{day}", "synthetic", "account_service", parse_time(captured or stamp))
    body = {"resource_id": "account_X", "user_id": "user_A", "observed_at": stamp, **fields}
    return make_observation(source, fmt, body, "row:1", replica=replica, fact_kind=kind, method=method)


def reconstructor(resolver, observations):
    result = ParseResult(EvidenceFile("synthetic", "synthetic", "test", parse_time(CUTOFF)), observations=list(observations))
    return TemporalReconstructor(EvidenceCatalog([result], resolver))


def evaluate(policy, resolver, observations, *, text="Delete my account.", case_id="arbitrary", cutoff=CUTOFF):
    recon = reconstructor(resolver, observations)
    return policy.evaluate_request({"case_id": case_id, "request_text": text, "email": "new@example.com", "audit_at": cutoff}, recon, classifier=IntentClassifier())


def first(policy, resolver, observations, **kwargs):
    return evaluate(policy, resolver, observations, **kwargs).findings[0]


def test_all_fifteen_real_rules_load_with_original_fields(policy):
    assert len(policy.rules) == 15
    assert {r.data_category for r in policy.rules} == set(SEMANTICS)
    assert {r.required_action for r in policy.rules} == {"DELETE", "REDACT", "ANONYMIZE", "RETAIN"}
    assert set(PolicyRule.__dataclass_fields__) == {"rule_id", "data_category", "condition", "required_action"}


@pytest.mark.parametrize("change", ["duplicate_id", "overlap", "unknown_category", "action", "condition", "empty"])
def test_invalid_and_overlapping_rules_fail_clearly(policy, change):
    rules = list(policy.rules)
    if change == "duplicate_id":
        rules[1] = replace(rules[1], rule_id=rules[0].rule_id)
    elif change == "overlap":
        rules.append(replace(rules[0], rule_id="different_id"))
    elif change == "unknown_category":
        rules[0] = replace(rules[0], data_category="UNDOCUMENTED")
    elif change == "action":
        rules[0] = replace(rules[0], required_action="UNSUPPORTED")
    elif change == "condition":
        rules[0] = replace(rules[0], condition="Unless user is VIP")
    else:
        rules[0] = replace(rules[0], condition="")
    with pytest.raises(ValueError):
        PolicyEngine(rules)


@pytest.mark.parametrize("content", ["rule_id,system_id\na,b\n", "rule_id,data_category,condition,required_action\na,USER_PROFILE,Always\n", "rule_id,data_category,condition,required_action\na,USER_PROFILE,Always,DELETE,extra\n", "rule_id,data_category,condition,required_action\n"])
def test_invalid_csv_schema_and_rows(tmp_path, content):
    path = tmp_path / "policy.csv"
    path.write_text(content)
    with pytest.raises(ValueError):
        load_rules(path)


@pytest.mark.parametrize("category", ["USER_PROFILE", "SECONDARY_IDENTIFIER", "SEARCH_INDEX_ENTRY", "CACHE_ENTRY", "USER_EXPORT", "MARKETING_PROFILE"])
@pytest.mark.parametrize("state,outcome", [("FOUND", "UNSATISFIED"), ("NOT_FOUND", "SATISFIED")])
def test_unconditional_delete_categories(policy, resolver, category, state, outcome):
    f = first(policy, resolver, [obs(record_type=category, result=state)])
    assert f.outcome == outcome
    assert f.required_operation == "DELETE"
    assert f.evidence_ids == ("proof_1",)
    assert f.rules[0].data_category == category


def test_success_claim_cannot_satisfy_delete(policy, resolver):
    f = first(policy, resolver, [obs(result="FOUND"), obs(2, fmt="activity", event_type="DELETE_RECORD", reported_result="SUCCESS")])
    assert f.outcome == "UNSATISFIED"
    assert f.evidence_ids == ("proof_1",)


def test_claim_only_unknown_is_not_a_violation(policy, resolver):
    f = first(policy, resolver, [obs(fmt="activity", event_type="DELETE_RECORD", reported_result="SUCCESS")])
    assert f.outcome == "INDETERMINATE"
    assert not f.evidence


def test_conflicting_existence_is_indeterminate(policy, resolver):
    f = first(policy, resolver, [obs(result="FOUND"), obs(result="NOT_FOUND")])
    assert f.outcome == "INDETERMINATE"
    assert f.resource.record_state.state == "CONFLICTED"


@pytest.mark.parametrize("label", ["REDACTED", "ANONYMIZED"])
def test_labels_never_hide_retained_identifiers(policy, resolver, label):
    category = "ACCOUNT_TOMBSTONE" if label == "REDACTED" else "ANALYTICS_PROFILE"
    f = first(policy, resolver, [obs(record_type=category, result=label, email="new@example.com", phone=None, email_hash=None, name=None)])
    assert f.outcome == "UNSATISFIED"
    assert f.reason_code == "DIRECT_IDENTIFIERS_REMAIN"
    assert "email" in f.exposed_fields


def test_tombstone_preserves_stable_reference_removes_direct_fields(policy, resolver):
    f = first(policy, resolver, [obs(record_type="ACCOUNT_TOMBSTONE", account_status="DELETED", name=None, email=None, phone=None, email_hash=None)])
    assert f.outcome == "SATISFIED"
    assert f.required_operation == "REDACT"
    assert f.resource.record_state.state == "PRESENT"
    assert f.evidence[0].attributed.observation.fields["user_id"] == "user_A"


def test_tombstone_missing_columns_are_not_silently_null(policy, resolver):
    f = first(policy, resolver, [obs(record_type="ACCOUNT_TOMBSTONE", account_status="DELETED")])
    assert f.outcome == "INDETERMINATE"


def test_tombstone_active_account_condition_is_unresolved(policy, resolver):
    f = first(policy, resolver, [obs(record_type="ACCOUNT_TOMBSTONE", account_status="ACTIVE", email=None, name=None, phone=None, email_hash=None)])
    assert f.outcome == "INDETERMINATE"


@pytest.mark.parametrize("category", ["ANALYTICS_PROFILE", "PRODUCT_TELEMETRY"])
def test_anonymization_satisfied_with_grounded_owner_and_removed_fields(policy, resolver, category):
    link = obs(kind="IDENTITY_LINK", record_type=category)
    record = obs(2, record_type=category, user_id=None, email=None, phone=None, email_hash=None)
    f = first(policy, resolver, [link, record])
    assert f.outcome == "SATISFIED"
    assert f.required_operation == "ANONYMIZE"
    assert f.evidence_ids == ("proof_2",)


def test_anonymized_label_alone_not_sufficient(policy, resolver):
    f = first(policy, resolver, [obs(record_type="ANALYTICS_PROFILE", result="ANONYMIZED")])
    assert f.outcome == "INDETERMINATE"


def test_stable_id_still_links_analytics_profile(policy, resolver):
    f = first(policy, resolver, [obs(record_type="ANALYTICS_PROFILE", email=None, phone=None, email_hash=None)])
    assert f.outcome == "UNSATISFIED"
    assert "user_id" in f.exposed_fields


def test_new_treatment_claim_does_not_prove_old_fields_still_present(policy, resolver):
    f = first(policy, resolver, [obs(record_type="ANALYTICS_PROFILE", email="new@example.com"), obs(2, record_type="ANALYTICS_PROFILE", result="ANONYMIZED")])
    assert f.outcome == "INDETERMINATE"
    assert f.reason_code == "TREATMENT_LABEL_WITHOUT_CURRENT_FIELDS"


def test_lookup_selector_is_not_stored_pii(policy, resolver):
    f = first(policy, resolver, [obs(record_type="ANALYTICS_PROFILE", result="ANONYMIZED", lookup_value="new@example.com")])
    assert f.outcome == "INDETERMINATE"
    assert not f.exposed_fields


def test_actual_contact_lookup_hit_proves_linkability(policy, resolver):
    f = first(policy, resolver, [obs(fmt="log", record_type="ANALYTICS_PROFILE", event="contact_lookup_completed", rows=1, correlation_key="a" * 64)])
    assert f.outcome == "UNSATISFIED"
    assert f.reason_code == "IDENTIFIER_SCAN_OR_LOOKUP_HIT"


def test_shared_support_redacts_subject_keeps_other_customer_context(policy, resolver):
    record = obs(record_type="SUPPORT_MESSAGE", participants=["user_A", "user_B"], order_reference="ORD-123", message_text="Other contact: other@example.com; [REDACTED]")
    f = first(policy, resolver, [record])
    assert f.outcome == "SATISFIED"
    assert "other@example.com" in f.evidence[0].attributed.observation.fields["message_text"]


def test_shared_support_historical_email_is_exposed(policy, resolver):
    f = first(policy, resolver, [obs(record_type="SUPPORT_MESSAGE", order_reference="ORD-123", message_text="Please contact old@example.com")])
    assert f.outcome == "UNSATISFIED"
    assert f.exposed_fields == ("message_text",)


def test_support_condition_not_assumed_from_category_alone(policy, resolver):
    f = first(policy, resolver, [obs(record_type="SUPPORT_MESSAGE", message_text="Private note")])
    assert f.outcome == "INDETERMINATE"
    assert f.reason_code == "SHARED_CONTEXT_NOT_ESTABLISHED"


@pytest.mark.parametrize("only,outcome", [(True, "UNSATISFIED"), (False, "INDETERMINATE")])
def test_attachment_exclusive_ownership_condition(policy, resolver, only, outcome):
    f = first(policy, resolver, [obs(record_type="SUPPORT_ATTACHMENT", subject_owned_only=only, file_name="identity.pdf", uploaded_by="new@example.com")])
    assert f.outcome == outcome


def test_uploadership_not_exclusive_content_ownership(policy, resolver):
    f = first(policy, resolver, [obs(record_type="SUPPORT_ATTACHMENT", uploaded_by="new@example.com", file_name="shared.pdf")])
    assert f.outcome == "INDETERMINATE"


@pytest.mark.parametrize("email,outcome", [("new@example.com", "UNSATISFIED"), (None, "SATISFIED")])
def test_email_delivery_redaction(policy, resolver, email, outcome):
    f = first(policy, resolver, [obs(record_type="EMAIL_DELIVERY_LOG", recipient_email=email)])
    assert f.outcome == outcome


@pytest.mark.parametrize("date,outcome,reason", [("2027-01-01T00:00:00Z", "SATISFIED", "RECORD_PRESENT"), ("2026-06-01T00:00:00Z", "SATISFIED", "RECORD_PRESENT"), ("2026-05-01T00:00:00Z", "INDETERMINATE", "RETENTION_EXPIRED_NO_ALTERNATIVE"), ("not a date", "INDETERMINATE", "RETENTION_PERIOD_NOT_ESTABLISHED")])
def test_retention_period_supported_not_invented(policy, resolver, date, outcome, reason):
    f = first(policy, resolver, [obs(record_type="SECURITY_AUDIT_LOG", retention_until=date)])
    assert f.outcome == outcome
    assert f.reason_code == reason
    assert f.required_operation == "RETAIN"


def test_no_default_security_retention_period(policy, resolver):
    f = first(policy, resolver, [obs(record_type="SECURITY_AUDIT_LOG", result="FOUND")])
    assert f.outcome == "INDETERMINATE"


def test_required_retained_record_absence_is_unsatisfied(policy, resolver):
    f = first(policy, resolver, [obs(record_type="SECURITY_AUDIT_LOG", result="NOT_FOUND", retention_until="2027-01-01T00:00:00Z")])
    assert f.outcome == "UNSATISFIED"
    assert f.required_operation == "RETAIN"


def test_active_supplied_legal_hold(policy, resolver):
    f = first(policy, resolver, [obs(record_type="LEGAL_HOLD_RECORD", retained_until="2027-01-01T00:00:00Z", retention_reason="payment_dispute_and_tax_record")])
    assert f.outcome == "SATISFIED"


def test_legal_hold_not_just_generic_record_or_inactive_flag(policy, resolver):
    for fields in [{}, {"retained_until": "2027-01-01T00:00:00Z"}, {"retained_until": "2027-01-01T00:00:00Z", "retention_reason": "tax", "legal_hold_active": False}]:
        assert first(policy, resolver, [obs(record_type="LEGAL_HOLD_RECORD", **fields)]).outcome == "INDETERMINATE"


@pytest.mark.parametrize("allowed,outcome", [(True, "UNSATISFIED"), (False, "SATISFIED")])
def test_backup_retention_and_restore_are_independent_obligations(policy, resolver, allowed, outcome):
    findings = evaluate(policy, resolver, [obs(record_type="BACKUP_ARCHIVE", restore_allowed=allowed)]).findings
    by_operation = {f.required_operation: f for f in findings}
    assert by_operation["RETAIN"].outcome == "SATISFIED"
    assert by_operation["BLOCK_RESTORE"].outcome == outcome
    assert by_operation["BLOCK_RESTORE"].rule_ids == by_operation["RETAIN"].rule_ids


def test_unknown_restore_access_not_safe_or_proven_violation(policy, resolver):
    findings = evaluate(policy, resolver, [obs(record_type="BACKUP_ARCHIVE", result="FOUND")]).findings
    assert {f.outcome for f in findings} == {"INDETERMINATE"}
    assert all(f.required_operation != "DELETE" for f in findings)


@pytest.mark.parametrize("mode", ["continuous_sync", "scheduled_import"])
@pytest.mark.parametrize("enabled,outcome", [(True, "UNSATISFIED"), (False, "SATISFIED")])
def test_flow_policy_comes_from_spec_without_fake_csv_rule(policy, resolver, mode, enabled, outcome):
    f = first(policy, resolver, [obs(record_type="DATA_FLOW", enabled=enabled, mode=mode)])
    assert f.outcome == outcome
    assert f.required_operation == "DISABLE_DATA_FLOW"
    assert not f.rule_ids
    assert f.rule_source.startswith("problem_statement.md")


def test_old_sync_claim_not_current_active_flow(policy, resolver):
    f = first(policy, resolver, [obs(record_type="DATA_FLOW", fmt="activity", event_type="SYNC_RECORD", reported_result="SUCCESS")])
    assert f.outcome == "INDETERMINATE"


def test_replicas_evaluated_separately(policy, resolver):
    findings = evaluate(policy, resolver, [obs(result="NOT_FOUND", replica="primary"), obs(result="FOUND", replica="failover")]).findings
    assert {f.resource.key.replica: f.outcome for f in findings} == {"primary": "SATISFIED", "failover": "UNSATISFIED"}


def test_ambiguous_subject_not_a_proven_violation(policy, resolver):
    f = first(policy, resolver, [obs(email="other@example.com", result="FOUND")])
    assert f.outcome == "INDETERMINATE"
    assert f.attribution_status == "AMBIGUOUS"


def test_missing_ownership_no_invented_resource_or_evidence(policy, resolver):
    record = replace(obs(result="FOUND"), identifiers=())
    f = first(policy, resolver, [record])
    assert f.outcome == "INDETERMINATE"
    assert f.resource_id is None and f.system_id is None and not f.evidence_ids


def test_post_cutoff_source_cannot_supply_treatment(policy, resolver):
    f = first(policy, resolver, [obs(result="NOT_FOUND", captured="2026-06-02T00:00:00Z")])
    assert f.outcome == "INDETERMINATE"
    assert not f.evidence


def test_reject_corrupted_temporal_result_with_future_event(policy, resolver):
    recon = reconstructor(resolver, [obs(result="FOUND")])
    request = {"request_text": "Delete my account.", "email": "new@example.com", "audit_at": CUTOFF}
    staged = recon.reconstruct_request(request, classifier=IntentClassifier())
    resource = staged.reconstruction.resources[0]
    event = resource.events[0]
    corrupted = replace(event, fact=replace(event.fact, available_at=parse_time("2026-06-02T00:00:00Z")))
    staged = replace(staged, reconstruction=replace(staged.reconstruction, resources=(replace(resource, events=(corrupted,)),)))
    with pytest.raises(ValueError, match="Post-cutoff"):
        policy.evaluate("arbitrary", staged)


def test_unmatched_resource_does_not_default_to_delete(policy, resolver):
    f = first(policy, resolver, [obs(record_type="UNDOCUMENTED_CATEGORY", result="FOUND")])
    assert f.outcome == "INDETERMINATE"
    assert f.required_operation is None


def test_incomplete_policy_catalog_reports_unmatched_category(policy, resolver):
    subset = PolicyEngine([r for r in policy.rules if r.data_category != "USER_PROFILE"])
    f = first(subset, resolver, [obs(result="FOUND")])
    assert f.outcome == "INDETERMINATE" and not f.rules


@pytest.mark.parametrize("text", ["Show me my personal data.", "I might leave."])
def test_production_intent_gate_has_no_substantive_findings(policy, resolver, text):
    result = evaluate(policy, resolver, [obs(result="FOUND")], text=text)
    assert not result.findings and result.reconstruction is None


def test_deterministic_and_case_id_agnostic(policy, resolver):
    records = [obs(resource_id="z", result="FOUND"), obs(resource_id="a", result="NOT_FOUND")]
    a = evaluate(policy, resolver, records)
    b = evaluate(PolicyEngine(policy.rules[::-1], policy_source=policy.policy_source), resolver, records[::-1], case_id="renamed")
    assert [replace(f, case_id="same") for f in a.findings] == [replace(f, case_id="same") for f in b.findings]
    assert [f.resource_id for f in a.findings] == ["a", "z"]


def test_only_three_internal_outcomes(policy, resolver):
    outputs = [first(policy, resolver, [obs(result=state)]).outcome for state in ("FOUND", "NOT_FOUND", "UNRECOGNIZED")]
    outputs.append(first(policy, resolver, [obs(fmt="activity", event_type="DELETE_RECORD", reported_result="SUCCESS")]).outcome)
    assert set(outputs) == {"SATISFIED", "UNSATISFIED", "INDETERMINATE"}


def test_full_518_request_production_gated_integration(policy):
    from code.evidence.ocr import TesseractOCR
    resolver = IdentityResolver.from_csv(ROOT / "dataset/user_identities.csv", ROOT / "dataset/user_audit_log.csv")
    catalog = EvidenceCatalog.from_manifest(ROOT / "dataset/evidence_files.csv", ROOT / "dataset", identity_resolver=resolver,
        activity_path=ROOT / "dataset/system_activity.csv", ocr=TesseractOCR(cache_dir=ROOT / ".cache/evidence"))
    recon = TemporalReconstructor(catalog)
    with (ROOT / "dataset/deletion_requests.csv").open(encoding="utf-8-sig", newline="") as stream:
        requests = list(csv.DictReader(stream))
    results = [policy.evaluate_request(request, recon, classifier=IntentClassifier()) for request in requests]
    assert len(results) == 518
    skipped = [result for result in results if result.intent.intent == "NOT_DELETE"]
    assert len(skipped) == 10
    assert all(not result.findings and result.reconstruction is None for result in skipped)
    for result in results:
        for f in result.findings:
            assert f.outcome in {"SATISFIED", "UNSATISFIED", "INDETERMINATE"}
            for event in f.evidence:
                assert event.fact.captured_at <= result.reconstruction.audit_at
                assert event.attributed.status in {"ATTRIBUTED", "SHARED"}


def test_participant_list_establishes_shared_context_without_name_inference(policy, resolver):
    f = first(policy, resolver, [obs(record_type="SUPPORT_MESSAGE", participants=["user_A", "user_B"], message_text="[REDACTED]")])
    assert f.outcome == "SATISFIED"


@pytest.mark.parametrize("phone", [1234567, False, {}, []])
def test_nonstring_identifier_fields_do_not_certify_removal(policy, resolver, phone):
    f = first(policy, resolver, [obs(record_type="ACCOUNT_TOMBSTONE", account_status="DELETED", name=None, email=None, phone=phone, email_hash=None)])
    assert f.outcome == "INDETERMINATE"
    assert f.reason_code == "IDENTIFIER_FIELD_TYPE_UNSUPPORTED"


def test_missing_state_provenance_cannot_prove_compliance(policy, resolver):
    recon = reconstructor(resolver, [obs(result="NOT_FOUND")])
    staged = recon.reconstruct_request({"request_text": "Delete my account.", "email": "new@example.com", "audit_at": CUTOFF}, classifier=IntentClassifier())
    resource = staged.reconstruction.resources[0]
    no_proof = replace(resource, record_state=replace(resource.record_state, support_observation_ids=(), evidence_ids=()))
    staged = replace(staged, reconstruction=replace(staged.reconstruction, resources=(no_proof,)))
    finding = policy.evaluate("arbitrary", staged).findings[0]
    assert finding.outcome == "INDETERMINATE"
    assert finding.reason_code == "STATE_PROOF_MISSING"


def test_unmatched_identity_keeps_a_review_finding(policy, resolver):
    request = {"case_id": "arbitrary", "request_text": "Delete my account.", "email": "unknown@example.com", "audit_at": CUTOFF}
    result = policy.evaluate_request(request, reconstructor(resolver, [obs(result="FOUND")]), classifier=IntentClassifier())
    assert result.findings[0].outcome == "INDETERMINATE"
    assert result.findings[0].reason_code == "IDENTITY_UNRESOLVED"
    assert result.findings[0].user_id is None


def test_generic_retention_metadata_does_not_override_always_delete(policy, resolver):
    f = first(policy, resolver, [obs(record_type="USER_PROFILE", retention_until="2030-01-01T00:00:00Z", retention_reason="tax")])
    assert f.required_operation == "DELETE"
    assert f.outcome == "UNSATISFIED"


def test_explicit_stable_subject_binds_new_contact_field_without_alias_merge(policy, resolver):
    f = first(policy, resolver, [obs(record_type="EMAIL_DELIVERY_LOG", email="new-unlisted@example.com")])
    assert f.outcome == "UNSATISFIED"
    assert "email" in f.exposed_fields
    assert not resolver.lookup_identifier("email", "new-unlisted@example.com", as_of=parse_time(CUTOFF))


@pytest.mark.parametrize("category", ["ANALYTICS_PROFILE", "ACCOUNT_TOMBSTONE"])
def test_deleting_a_record_does_not_satisfy_a_required_preserving_treatment(policy, resolver, category):
    f = first(policy, resolver, [obs(record_type=category, result="NOT_FOUND")])
    assert f.outcome == "UNSATISFIED"
    assert f.reason_code == "REQUIRED_RECORD_ABSENT"
