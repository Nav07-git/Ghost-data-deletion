from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from code.evidence.catalog import EvidenceCatalog
from code.evidence.common import make_observation, parse_time
from code.evidence.models import EvidenceFile, ParseResult
from code.identity import AuditChange, IdentityResolver, IdentitySnapshot
from code.intent import IntentClassifier
from code.temporal import TemporalReconstructor


ROOT = Path(__file__).resolve().parents[1]
CUTOFF = "2026-06-01T00:00:00Z"


@pytest.fixture
def resolver():
    return IdentityResolver([
        IdentitySnapshot("user_A", "Example A", "new@example.com", "+1 123 4567", "a" * 64, parse_time("2026-01-02T00:00:00Z")),
        IdentitySnapshot("user_B", "Example B", "other@example.com", "+1 123 4568", "b" * 64, parse_time("2026-01-02T00:00:00Z")),
    ], [AuditChange("audit_old", "user_A", parse_time("2026-01-01T00:00:00Z"), "email", "old@example.com", "new@example.com")])


def obs(day=1, *, captured=None, fmt="json", kind="OBSERVATION", replica=None, method="native", oid=None, **fields):
    stamp = f"2026-03-{day:02d}T12:00:00Z"
    file = EvidenceFile(oid or f"proof_{day}", "synthetic", "account_service", parse_time(captured or stamp))
    body = {"resource_id": "account_X", "user_id": "user_A", "observed_at": stamp, **fields}
    return make_observation(file, fmt, body, "row:1", fact_kind=kind, replica=replica, method=method)


def engine(resolver, observations):
    result = ParseResult(EvidenceFile("synthetic", "synthetic", "test", parse_time(CUTOFF)))
    result.observations.extend(observations)
    return TemporalReconstructor(EvidenceCatalog([result], resolver))


def reconstruct(resolver, observations, cutoff=CUTOFF):
    return engine(resolver, observations).reconstruct(identity=resolver.resolve("new@example.com", as_of=cutoff), audit_at=cutoff)


@pytest.mark.parametrize("state,expected", [("FOUND", "PRESENT"), ("NOT_FOUND", "ABSENT"), ("IDENTIFIABLE", "PRESENT"), ("DELETED", "ABSENT")])
def test_explicit_snapshots(resolver, state, expected):
    resource = reconstruct(resolver, [obs(result=state)]).resources[0]
    assert resource.record_state.state == expected
    assert resource.record_state.evidence_ids == ("proof_1",)


@pytest.mark.parametrize("result,state", [("SUCCESS", "FOUND"), ("FAILED", "NOT_FOUND")])
def test_operation_claim_never_overrides_snapshot(resolver, result, state):
    observation = obs(result=state)
    claim = obs(2, fmt="activity", event_type="DELETE_RECORD", reported_result=result)
    resource = reconstruct(resolver, [claim, observation]).resources[0]
    assert resource.record_state.state == ("PRESENT" if state == "FOUND" else "ABSENT")
    assert resource.events[-1].fact.evidence_type == "OPERATION_CLAIM"
    assert "claim" in resource.not_selected[-1][1]


def test_recreation_requires_absence_same_instance_and_strict_time(resolver):
    records = [obs(result="FOUND"), obs(2, fmt="activity", event_type="DELETE_RECORD", reported_result="SUCCESS"),
               obs(3, result="NOT_FOUND"), obs(4, fmt="activity", event_type="SYNC_RECORD", reported_result="SUCCESS"), obs(5, result="FOUND")]
    resource = reconstruct(resolver, records[::-1]).resources[0]
    assert resource.record_state.state == "PRESENT"
    assert len(resource.recreations) == 1
    sequence = resource.recreations[0]
    assert sequence.prior_present_observation_ids == (records[0].observation_id,)
    assert sequence.intervening_claim_ids == (records[3].observation_id,)
    assert sequence.causal_relation == "NOT_ESTABLISHED"
    assert sequence.absent_at < sequence.present_at


def test_repeated_presence_and_sync_are_not_recreation(resolver):
    result = reconstruct(resolver, [obs(result="FOUND"), obs(2, fmt="activity", event_type="SYNC_RECORD", reported_result="SUCCESS"), obs(3, result="FOUND")])
    assert not result.resources[0].recreations


def test_replica_drift_keeps_separate_proofs(resolver):
    result = reconstruct(resolver, [obs(result="NOT_FOUND", replica="primary", oid="p"), obs(result="FOUND", replica="regional", oid="r")])
    assert len(result.resources) == 2
    assert {r.record_state.state for r in result.resources} == {"PRESENT", "ABSENT"}
    assert len(result.replica_differences) == 1
    assert result.replica_differences[0].comparison == "CONTEMPORANEOUS_DIVERGENCE"
    assert not any(r.recreations for r in result.resources)


def test_different_replica_times_are_not_claimed_contemporaneous(resolver):
    result = reconstruct(resolver, [obs(result="NOT_FOUND", replica="primary"), obs(2, result="FOUND", replica="regional")])
    assert result.replica_differences[0].comparison == "DIFFERENT_OBSERVATION_TIMES"


def test_claim_only_unknown(resolver):
    r = reconstruct(resolver, [obs(fmt="activity", event_type="DELETE_RECORD", reported_result="SUCCESS")]).resources[0]
    assert r.record_state.state == "UNKNOWN"
    assert r.record_state.support_observation_ids == ()


def test_same_time_contradictions_do_not_use_capture_as_tiebreak(resolver):
    result = reconstruct(resolver, [obs(result="FOUND", oid="one"), obs(result="NOT_FOUND", oid="two", captured="2026-03-02T12:00:00Z")])
    r = result.resources[0]
    assert r.record_state.state == "CONFLICTED"
    assert len(r.record_state.evidence_ids) == 2
    assert r.conflicts[0].kind == "STATE_CONTRADICTION"
    assert not r.recreations


def test_later_readback_resolves_earlier_conflict_but_preserves_events(resolver):
    result = reconstruct(resolver, [obs(result="FOUND", oid="one"), obs(result="NOT_FOUND", oid="two"), obs(2, result="NOT_FOUND")])
    r = result.resources[0]
    assert r.record_state.state == "ABSENT"
    assert len(r.events) == 3
    assert any(c.kind == "HISTORICAL_STATE_CONTRADICTION" for c in r.conflicts)


def test_natural_source_order_on_equal_times(resolver):
    base = obs(result="FOUND")
    records = [replace(base, location=f"line:{n}", observation_id=f"id_{n}") for n in (10, 2, 1)]
    r = reconstruct(resolver, records).resources[0]
    assert [e.attributed.observation.location for e in r.events] == ["line:1", "line:2", "line:10"]


def test_missing_log_timestamp_is_unknown(resolver):
    o = replace(obs(fmt="log", result="FOUND"), observed_at=None, fields={"resource_id": "account_X", "user_id": "user_A", "result": "FOUND"})
    r = reconstruct(resolver, [o]).resources[0]
    assert r.record_state.state == "UNKNOWN"
    assert any("Missing observation" in issue for issue in r.uncertainties)


def test_missing_snapshot_time_uses_capture_bound(resolver):
    o = replace(obs(result="FOUND"), observed_at=None, fields={"resource_id": "account_X", "user_id": "user_A", "result": "FOUND"})
    r = reconstruct(resolver, [o]).resources[0]
    assert r.record_state.state == "PRESENT"
    assert "capture-bound" in r.events[0].fact.time_basis


def test_ambiguous_timestamp_does_not_silently_fall_back(resolver):
    r = reconstruct(resolver, [obs(observed_at="2026-03-01 12:00:00", result="FOUND")]).resources[0]
    assert r.record_state.state == "UNKNOWN"
    assert any("timezone-ambiguous" in issue for issue in r.uncertainties)


@pytest.mark.parametrize("field", ["observed_at", "event_time", "available_at", "received_at"])
def test_future_timestamp_excluded(resolver, field):
    result = reconstruct(resolver, [obs(result="FOUND", **{field: "2026-06-02T00:00:00Z"})])
    assert result.resources == ()
    assert len(result.excluded_evidence) == 1


def test_future_capture_cannot_backdate_snapshot(resolver):
    result = reconstruct(resolver, [obs(result="FOUND", captured="2026-06-02T00:00:00Z")])
    assert not result.resources
    assert "captured_at after audit cutoff" in result.excluded_evidence[0].reasons


def test_later_available_relationship_cannot_backfill_ownership(resolver):
    link = obs(kind="IDENTITY_LINK", available_at="2026-06-02T00:00:00Z")
    record = replace(obs(2, result="FOUND"), identifiers=())
    result = reconstruct(resolver, [link, record])
    assert not result.resources
    assert record.observation_id in result.unattributed_candidate_ids


@pytest.mark.parametrize("complete,covered,expected", [(True, True, "ABSENT"), (False, True, "UNKNOWN"), (True, False, "UNKNOWN")])
def test_complete_scope_absence_requires_explicit_resource_coverage(resolver, complete, covered, expected):
    scope = obs(kind="SCOPE", complete=complete, scope_resource_ids=["account_X"] if covered else [], records=[])
    r = reconstruct(resolver, [scope]).resources[0]
    assert r.record_state.state == expected


def test_empty_unattributed_scope_never_assigned_to_known_user(resolver):
    scope = replace(obs(kind="SCOPE", complete=True, records=[]), resource_id=None, identifiers=())
    result = reconstruct(resolver, [scope])
    assert not result.resources


def test_historical_identifier_has_exact_stage3_provenance(resolver):
    r = reconstruct(resolver, [obs(user_id=None, email="old@example.com", result="FOUND")]).resources[0]
    assert r.record_state.state == "PRESENT"
    assert "audit_old" in r.events[0].attributed.basis[0].identity_source_ids


def test_shared_participants_remain_shared(resolver):
    r = reconstruct(resolver, [obs(user_id=None, participants=["user_A", "user_B"], result="FOUND")]).resources[0]
    assert r.attribution_status == "SHARED"
    assert r.events[0].attributed.user_ids == ("user_A", "user_B")


def test_conflicting_subjects_are_not_confirmed_states(resolver):
    r = reconstruct(resolver, [obs(email="other@example.com", result="FOUND")]).resources[0]
    assert r.attribution_status == "AMBIGUOUS"
    assert r.record_state.state == "UNKNOWN"
    assert any(c.kind == "ATTRIBUTION_UNRESOLVED" for c in r.conflicts)


@pytest.mark.parametrize("enabled,state", [(True, "ACTIVE"), (False, "DISABLED"), ("false", "DISABLED"), (1, "ACTIVE")])
def test_flow_configuration_is_separate_from_record_state(resolver, enabled, state):
    r = reconstruct(resolver, [obs(resource_id="data_flow_X", system="integration_service", record_type="DATA_FLOW", enabled=enabled)]).resources[0]
    assert r.flow_state.state == state
    assert r.record_state.state == "PRESENT"
    assert r.restore_state.state == "UNKNOWN"


def test_execution_does_not_prove_current_flow_active(resolver):
    r = reconstruct(resolver, [obs(resource_id="data_flow_X", record_type="DATA_FLOW", fmt="activity", event_type="SYNC_RECORD", reported_result="SUCCESS")]).resources[0]
    assert r.flow_state.state == "UNKNOWN"


@pytest.mark.parametrize("allowed,state", [(True, "ENABLED"), (False, "BLOCKED")])
def test_restore_configuration_is_independent(resolver, allowed, state):
    r = reconstruct(resolver, [obs(resource_id="backup_X", system="backup_service", record_type="BACKUP_ARCHIVE", restore_allowed=allowed)]).resources[0]
    assert r.record_state.state == "PRESENT"
    assert r.restore_state.state == state
    assert r.flow_state.state == "UNKNOWN"


def test_conflicting_restore_flags_remain_conflicted(resolver):
    r = reconstruct(resolver, [obs(resource_id="backup_X", record_type="BACKUP_ARCHIVE", restore_allowed=True, restore_enabled=False)]).resources[0]
    assert r.restore_state.state == "CONFLICTED"


@pytest.mark.parametrize("label", ["REDACTED", "ANONYMIZED"])
def test_treatment_label_preserves_direct_identifier_fields(resolver, label):
    r = reconstruct(resolver, [obs(result=label, email="new@example.com", phone="+1 123 4567")]).resources[0]
    assert r.treatment_state.state == label
    assert r.record_state.state == "PRESENT"
    assert r.events[0].attributed.observation.fields["email"] == "new@example.com"
    assert "not certified" in r.treatment_state.basis


def test_nested_snapshot_flags_and_fields(resolver):
    r = reconstruct(resolver, [obs(resource_id="backup_X", record_type="BACKUP_ARCHIVE", record={"resource_id": "backup_X", "restore_allowed": False, "phone": None})]).resources[0]
    assert r.restore_state.state == "BLOCKED"
    assert r.events[0].attributed.observation.fields["record"]["phone"] is None


def test_nested_other_resource_never_supplies_state(resolver):
    r = reconstruct(resolver, [obs(record={"resource_id": "other", "state": "ABSENT"})]).resources[0]
    assert r.record_state.state == "PRESENT"


def test_ocr_uncertainty_and_raw_identifier_preserved(resolver):
    observation = obs(fmt="png", method="tesseract_ocr", result="FOUND", text="ingrid.dahi@example.com $3://archive")
    r = reconstruct(resolver, [observation]).resources[0]
    assert r.record_state.state == "UNKNOWN"
    assert r.uncertainties
    assert r.events[0].attributed.observation.raw_content == observation.raw_content


def test_unattributed_and_candidate_contacts_are_not_identity_merges(resolver):
    link = obs(kind="IDENTITY_LINK")
    screenshot = obs(2, user_id=None, email="stranger@example.com", fmt="png", method="tesseract_ocr")
    r = reconstruct(resolver, [link, screenshot]).resources[0]
    assert r.record_state.state == "UNKNOWN"
    assert r.attribution_status == "AMBIGUOUS"
    assert any(c.kind == "ATTRIBUTION_UNRESOLVED" for c in r.conflicts)


def test_deterministic_independent_of_input_order(resolver):
    observations = [obs(3, result="FOUND"), obs(1, result="FOUND"), obs(2, result="NOT_FOUND")]
    assert reconstruct(resolver, observations) == reconstruct(resolver, observations[::-1])


def test_cutoff_inclusive_and_invalid_input(resolver):
    reconstruction = engine(resolver, [obs(result="FOUND", observed_at=CUTOFF, captured=CUTOFF)])
    identity = resolver.resolve("new@example.com", as_of=CUTOFF)
    assert reconstruction.reconstruct(identity=identity, audit_at=CUTOFF).resources
    with pytest.raises(ValueError):
        reconstruction.reconstruct(identity=identity, audit_at="2026-06-01")


def test_identity_is_reresolved_at_earlier_cutoff(resolver):
    reconstructor = engine(resolver, [obs(result="FOUND")])
    result = reconstructor.reconstruct(identity=resolver.resolve("new@example.com", as_of=CUTOFF), audit_at="2026-01-01T00:00:00Z")
    assert result.identity.as_of == parse_time("2026-01-01T00:00:00Z")
    assert not result.resources


@pytest.mark.parametrize("text,disposition", [("Show me my personal data.", "NOT_AUTHORIZED"), ("I might leave.", "INTENT_REVIEW_REQUIRED")])
def test_integration_intent_gate(resolver, text, disposition):
    result = engine(resolver, [obs(result="FOUND")]).reconstruct_request({"request_text": text, "email": "new@example.com", "audit_at": CUTOFF}, classifier=IntentClassifier())
    assert result.disposition == disposition
    assert result.identity is None and result.reconstruction is None


def test_integration_deletion_request(resolver):
    result = engine(resolver, [obs(result="FOUND")]).reconstruct_request({"request_text": "Delete my account.", "email": "new@example.com", "audit_at": CUTOFF}, classifier=IntentClassifier())
    assert result.disposition == "RECONSTRUCTED"
    assert result.reconstruction.resources[0].record_state.state == "PRESENT"


def test_actual_stage4_catalog_integration():
    from code.evidence.ocr import TesseractOCR
    import csv
    resolver = IdentityResolver.from_csv(ROOT / "dataset/user_identities.csv", ROOT / "dataset/user_audit_log.csv")
    catalog = EvidenceCatalog.from_manifest(ROOT / "dataset/evidence_files.csv", ROOT / "dataset", identity_resolver=resolver,
        activity_path=ROOT / "dataset/system_activity.csv", ocr=TesseractOCR(cache_dir=ROOT / ".cache/evidence"))
    reconstructor = TemporalReconstructor(catalog)
    with (ROOT / "dataset/sample_deletion_requests.csv").open(encoding="utf-8-sig", newline="") as stream:
        requests = list(csv.DictReader(stream))
    results = [reconstructor.reconstruct(identity=resolver.resolve(row["email"], as_of=row["audit_at"]), audit_at=row["audit_at"]) for row in requests]
    assert len(results) == 32
    assert any(result.resources for result in results)
    assert any(result.excluded_evidence for result in results)
    for result in results:
        for resource in result.resources:
            for event in resource.events:
                assert event.fact.captured_at <= result.audit_at
                assert event.fact.observed_at is None or event.fact.observed_at <= result.audit_at
                assert event.attributed.observation.admissible(result.audit_at)
    assert len(reconstructor.facts) == len(catalog.observations)


def test_json_ancestor_availability_and_provenance(tmp_path, resolver):
    from code.evidence.json_parser import parse_json
    path = tmp_path / "bundle.json"
    path.write_text('{"available_at":"2026-06-02T00:00:00Z","observed_at":"2026-03-01T00:00:00Z","records":[{"resource_id":"account_X","user_id":"user_A","result":"FOUND"}]}')
    result = parse_json(path, EvidenceFile("ancestor", "bundle.json", "account_service", parse_time("2026-03-02T00:00:00Z")))
    assert ("available_at", "$.available_at", "2026-06-02T00:00:00Z") in result.observations[0].time_context
    catalog = EvidenceCatalog([result], resolver)
    reconstructed = TemporalReconstructor(catalog).reconstruct(identity=resolver.resolve("new@example.com", as_of=CUTOFF), audit_at=CUTOFF)
    assert not reconstructed.resources
    assert any("$.available_at" in reason for reason in reconstructed.excluded_evidence[0].reasons)


def test_declared_capture_is_also_a_cutoff_bound(resolver):
    result = reconstruct(resolver, [obs(result="FOUND", captured_at="2026-06-02T00:00:00Z")])
    assert not result.resources


def test_event_after_capture_is_an_uncertain_clock(resolver):
    r = reconstruct(resolver, [obs(result="FOUND", event_time="2026-03-02T00:00:00Z")]).resources[0]
    assert r.record_state.state == "UNKNOWN"
    assert any("clock" in issue for issue in r.uncertainties)


def test_field_drift_without_existence_drift(resolver):
    result = reconstruct(resolver, [obs(result="FOUND", replica="primary", phone=None), obs(result="FOUND", replica="read_replica", phone="+1 123 4567")])
    assert not result.replica_differences
    assert result.replica_field_differences[0].field_paths == ("phone",)
    assert result.replica_field_differences[0].comparison == "CONTEMPORANEOUS_FIELD_DIFFERENCE"


def test_same_instance_field_conflict_is_preserved(resolver):
    r = reconstruct(resolver, [obs(result="FOUND", oid="a", phone=None), obs(result="FOUND", oid="b", phone="+1 123 4567")]).resources[0]
    assert r.record_state.state == "PRESENT"
    assert any(c.kind == "FIELD_CONTRADICTION" for c in r.conflicts)


def test_missing_field_is_not_silently_null(resolver):
    result = reconstruct(resolver, [obs(result="FOUND", replica="primary"), obs(result="FOUND", replica="read_replica", phone="+1 123 4567")])
    assert not result.replica_field_differences


def test_unresolved_identity_does_not_guess_resources(resolver):
    result = engine(resolver, [obs(result="FOUND")]).reconstruct(identity=resolver.resolve("unknown@example.com", as_of=CUTOFF), audit_at=CUTOFF)
    assert not result.resources
    assert "Identity unresolved" in result.uncertainties[0]


def test_independent_native_evidence_establishes_state_without_rewriting_ocr(resolver):
    native = obs(result="FOUND")
    ocr = obs(2, fmt="png", method="tesseract_ocr", result="FOUND", text="uncertain $3://")
    r = reconstruct(resolver, [native, ocr]).resources[0]
    assert r.record_state.state == "PRESENT"
    assert r.record_state.evidence_ids == (native.evidence_id,)
    assert r.events[-1].attributed.observation.fields["text"] == "uncertain $3://"
    assert r.uncertainties


def test_incompatible_counts_within_one_observation_are_conflicted(resolver):
    r = reconstruct(resolver, [obs(result="FOUND", rows=0)]).resources[0]
    assert r.record_state.state == "CONFLICTED"


def test_document_prose_does_not_become_unscoped_state(resolver):
    r = reconstruct(resolver, [obs(fmt="pdf", kind="DOCUMENT", text="The account was permanently deleted. State ABSENT.")]).resources[0]
    assert r.record_state.state == "UNKNOWN"


def test_unknown_snapshot_status_is_not_a_treatment_claim(resolver):
    r = reconstruct(resolver, [obs(result="RETAINED_FOR_REVIEW")]).resources[0]
    assert r.record_state.state == "PRESENT"
    assert r.treatment_state.state == "UNKNOWN"


@pytest.mark.parametrize("fmt", ["json", "sql"])
def test_deleted_logical_account_does_not_erase_present_tombstone(resolver, fmt):
    r = reconstruct(resolver, [obs(fmt=fmt, system="identity_service", record_type="ACCOUNT_TOMBSTONE", resource_id="tombstone_X", account_status="DELETED", email="new@example.com")]).resources[0]
    assert r.record_state.state == "PRESENT"
    assert r.events[0].attributed.observation.fields["account_status"] == "DELETED"
    assert r.events[0].attributed.observation.fields["email"] == "new@example.com"


def test_multiple_query_hits_prove_scoped_presence(resolver):
    r = reconstruct(resolver, [obs(fmt="log", hits=3)]).resources[0]
    assert r.record_state.state == "PRESENT"


def test_sql_historical_row_event_does_not_backdate_snapshot(resolver):
    observation = obs(fmt="sql", captured="2026-03-10T12:00:00Z", event_time="2026-03-01T00:00:00Z", result="FOUND")
    observation = replace(observation, fields={key: value for key, value in observation.fields.items() if key != "observed_at"})
    r = reconstruct(resolver, [observation]).resources[0]
    assert r.events[0].fact.observed_at == parse_time("2026-03-10T12:00:00Z")
    assert r.events[0].fact.event_at == parse_time("2026-03-01T00:00:00Z")


def test_json_snapshot_observation_and_historical_event_are_distinct(tmp_path, resolver):
    from code.evidence.json_parser import parse_json
    path = tmp_path / "snapshot.json"
    path.write_text('{"captured_at":"2026-03-10T12:00:00Z","records":[{"resource_id":"account_X","user_id":"user_A","event_time":"2026-03-01T00:00:00Z","result":"FOUND"}]}')
    parsed = parse_json(path, EvidenceFile("snapshot", "snapshot.json", "account_service", parse_time("2026-03-11T00:00:00Z")))
    reconstructor = TemporalReconstructor(EvidenceCatalog([parsed], resolver))
    r = reconstructor.reconstruct(identity=resolver.resolve("new@example.com", as_of=CUTOFF), audit_at=CUTOFF).resources[0]
    assert r.events[0].fact.observed_at == parse_time("2026-03-10T12:00:00Z")
    assert r.events[0].fact.event_at == parse_time("2026-03-01T00:00:00Z")


def test_claim_is_ordered_by_occurrence_not_later_report_time(resolver):
    claim = obs(5, fmt="activity", event_type="SYNC_RECORD", reported_result="SUCCESS", event_time="2026-03-02T12:00:00Z")
    r = reconstruct(resolver, [obs(3, result="FOUND"), claim]).resources[0]
    assert r.events[0].fact.evidence_type == "OPERATION_CLAIM"
    assert r.events[0].fact.observed_at == parse_time("2026-03-05T12:00:00Z")
    assert r.events[0].fact.order_at == parse_time("2026-03-02T12:00:00Z")
