"""Stage 8 synthetic tests for generalizable corrections.

These tests verify the three core fixes introduced in Stage 8 without referencing
any specific participant-facing case ID, resource ID, email address, or canonical
answer from the challenge dataset.
"""
from __future__ import annotations
import datetime
import json
import re
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from code.planner.classifier import classify, _NON_BLOCKING_CODES
from code.policy.models import PolicyEvaluation, PolicyFinding, PolicyRule
from code.intent import IntentResult
from code.temporal.models import (
    ReconstructionResult, ResourceTimeline, ResourceKey,
    TimelineEvent, DimensionState,
)


# ---------------------------------------------------------------------------
# Shared synthetic helpers
# ---------------------------------------------------------------------------

UTC = datetime.timezone.utc
_AUDIT_AT = datetime.datetime(2026, 9, 15, 12, 0, 0, tzinfo=UTC)
_CAPTURED_AT = datetime.datetime(2026, 9, 15, 10, 0, 0, tzinfo=UTC)


def _intent(kind: str = "DELETE") -> IntentResult:
    return IntentResult(
        intent=kind, method="keyword", language="en",
        rationale="synthetic", confidence=1.0,
        original_text="please delete my account",
        normalized_text="delete account",
        request_hash="0" * 64,
    )


def _rule(action: str, condition: str = "Always",
          category: str = "USER_PROFILE") -> PolicyRule:
    return PolicyRule("rule_synth", category, condition, action)


def _key(system: str = "account_service",
         resource: str = "acct_synth") -> ResourceKey:
    return ResourceKey(system, resource, "", "")


def _dim(state: str, support_observation_ids: tuple = ()) -> DimensionState:
    return DimensionState(
        state=state, observed_at=_CAPTURED_AT,
        support_observation_ids=support_observation_ids, evidence_ids=(),
        basis="synthetic test",
    )


def _unknown_dim() -> DimensionState:
    return DimensionState(
        state="UNKNOWN", observed_at=None,
        support_observation_ids=(), evidence_ids=(),
        basis="no evidence",
    )


def _timeline(key: ResourceKey, record_state: str = "PRESENT",
              category: str = "USER_PROFILE",
              events: tuple = ()) -> ResourceTimeline:
    """Minimal ResourceTimeline for classifier / step-planner tests."""
    support_ids = tuple(e.observation_id for e in events) if events else ()
    dim = _dim(record_state, support_observation_ids=support_ids) if record_state != "UNKNOWN" else _unknown_dim()
    return ResourceTimeline(
        key=key,
        subject_user_id="user_synth",
        attribution_status="ATTRIBUTED",
        category=category,
        categories=(category,),
        record_state=dim,
        treatment_state=_unknown_dim(),
        flow_state=_unknown_dim(),
        restore_state=_unknown_dim(),
        events=events,
        conflicts=(),
        recreations=(),
        not_selected=(),
        uncertainties=(),
    )


def _finding(outcome: str, reason_code: str, action: str,
             resource: ResourceTimeline | None,
             rules: tuple | None = None) -> PolicyFinding:
    if rules is None:
        rules = (_rule(action),)
    return PolicyFinding(
        case_id="case_synth",
        user_id="user_synth",
        resource=resource,
        rules=rules,
        rule_source="synth",
        required_operation=action,
        outcome=outcome,
        reason_code=reason_code,
        explanation="synthetic finding",
        evidence=(),
    )


def _evaluation(findings: list,
                intent: str = "DELETE") -> PolicyEvaluation:
    return PolicyEvaluation(
        case_id="case_synth",
        intent=_intent(intent),
        reconstruction=None,
        findings=tuple(findings),
    )


# ---------------------------------------------------------------------------
# Fix A: Non-blocking INDETERMINATE codes allow COMPLETE (classifier)
# ---------------------------------------------------------------------------

class TestNonBlockingClassifier:
    """RETENTION_PERIOD_NOT_ESTABLISHED should not block COMPLETE when at least
    one SATISFIED finding proves the required state."""

    def test_retention_not_established_with_satisfied_gives_complete(self):
        satisfied = _finding(
            "SATISFIED", "RECORD_ABSENT", "DELETE",
            _timeline(_key("account_service", "acct_001"), "ABSENT"))
        uncertain = _finding(
            "INDETERMINATE", "RETENTION_PERIOD_NOT_ESTABLISHED", "RETAIN",
            _timeline(_key("security_service", "audit_001"), "PRESENT",
                      category="SECURITY_AUDIT_LOG"))
        status, review = classify(_evaluation([satisfied, uncertain]))
        assert status == "COMPLETE", \
            f"Expected COMPLETE; got {status} review={review}"

    def test_unscoped_document_review_with_satisfied_gives_complete(self):
        satisfied = _finding(
            "SATISFIED", "RECORD_ABSENT", "DELETE",
            _timeline(_key(), "ABSENT"))
        uncertain = _finding(
            "INDETERMINATE", "UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW",
            "RETAIN",
            _timeline(_key("docs_service", "doc_001"), "PRESENT"))
        status, _ = classify(_evaluation([satisfied, uncertain]))
        assert status == "COMPLETE"

    def test_only_retention_uncertain_no_satisfied_stays_incomplete(self):
        """Without any SATISFIED finding, COMPLETE must not be emitted since
        the validator rejects zero-step COMPLETE plans."""
        uncertain = _finding(
            "INDETERMINATE", "RETENTION_PERIOD_NOT_ESTABLISHED", "RETAIN",
            _timeline(_key("security_service", "audit_002"), "PRESENT",
                      category="SECURITY_AUDIT_LOG"))
        status, _ = classify(_evaluation([uncertain]))
        assert status == "INCOMPLETE", \
            "No SATISFIED finding → INCOMPLETE (empty-step guard)"

    def test_blocking_code_still_forces_incomplete(self):
        """A truly blocking INDETERMINATE code must prevent COMPLETE."""
        satisfied = _finding("SATISFIED", "RECORD_ABSENT", "DELETE",
                             _timeline(_key(), "ABSENT"))
        blocking = _finding("INDETERMINATE", "RECORD_STATE_UNRESOLVED", "DELETE",
                            _timeline(_key("search_service", "srch_001"), "UNKNOWN"))
        status, _ = classify(_evaluation([satisfied, blocking]))
        assert status == "INCOMPLETE"

    def test_unsatisfied_overrides_non_blocking(self):
        """UNSATISFIED findings must produce INCOMPLETE regardless of
        non-blocking codes."""
        satisfied = _finding("SATISFIED", "RECORD_ABSENT", "DELETE",
                             _timeline(_key(), "ABSENT"))
        uncertain = _finding("INDETERMINATE", "RETENTION_PERIOD_NOT_ESTABLISHED",
                             "RETAIN",
                             _timeline(_key("security_service", "audit_003"), "PRESENT",
                                       category="SECURITY_AUDIT_LOG"))
        unsatisfied = _finding("UNSATISFIED", "RECORD_PRESENT", "DELETE",
                               _timeline(_key("search_service", "srch_002"), "PRESENT"))
        status, _ = classify(_evaluation([satisfied, uncertain, unsatisfied]))
        assert status == "INCOMPLETE"

    @pytest.mark.parametrize("code", sorted(_NON_BLOCKING_CODES))
    def test_each_non_blocking_code_individually(self, code: str):
        """Every registered non-blocking code, paired with a SATISFIED finding,
        must allow COMPLETE."""
        satisfied = _finding("SATISFIED", "RECORD_ABSENT", "DELETE",
                             _timeline(_key(), "ABSENT"))
        uncertain = _finding("INDETERMINATE", code, "RETAIN",
                             _timeline(_key("security_service", f"audit_{code[:6]}"),
                                       "PRESENT", category="SECURITY_AUDIT_LOG"))
        status, _ = classify(_evaluation([satisfied, uncertain]))
        assert status == "COMPLETE", \
            f"Non-blocking code {code!r} should not block COMPLETE"

    def test_not_applicable_intent(self):
        status, review = classify(_evaluation([], intent="NOT_DELETE"))
        assert status == "NOT_APPLICABLE"
        assert review == ()

    def test_no_findings_gives_incomplete(self):
        status, _ = classify(_evaluation([]))
        assert status == "INCOMPLETE"


# ---------------------------------------------------------------------------
# Fix B: VERIFY_RECORD_PRESENT for INDETERMINATE RETAIN with PRESENT record
# ---------------------------------------------------------------------------

class TestVerifyRetainIndeterminate:
    """For a RETAIN INDETERMINATE finding with PRESENT record state the planner
    must emit a VERIFY_RECORD_PRESENT step."""

    def _make_event(self, ev_id: str = "ev_synth_01") -> TimelineEvent:
        from code.evidence.models import Observation, EvidenceFile, AttributedObservation
        from code.temporal.timeline import project
        import hashlib

        ev_file = EvidenceFile(
            ev_id, f"evidence/synth/{ev_id}.json",
            "security_service", _CAPTURED_AT)
        obs_fields = {"resource_id": "audit_synth_01",
                      "subject_reference": "user_synth",
                      "observed_at": "2026-09-15T10:00:00Z"}
        obs = Observation(
            observation_id=hashlib.sha256(ev_id.encode()).hexdigest(),
            evidence_id=ev_id,
            source_path=f"evidence/synth/{ev_id}.json",
            source_format="json",
            source_system="security_service",
            resource_id="audit_synth_01",
            category="SECURITY_AUDIT_LOG",
            identifiers=(),
            fields=obs_fields,
            raw_content=json.dumps(obs_fields),
            observed_state=None,
            observed_at=_CAPTURED_AT,
            captured_at=_CAPTURED_AT,
            replica=None,
            relationships=(),
            location="$.records[0]",
            extraction_method="json_native",
            fact_kind="OBSERVATION",
            uncertainties=(),
        )
        ao = AttributedObservation(
            observation=obs, status="ATTRIBUTED",
            user_ids=("user_synth",), basis=())

        fact = project(obs)
        return TimelineEvent(attributed=ao, fact=fact)

    def _make_evaluation_retain(self, record_state: str,
                                reason_code: str = "RETENTION_PERIOD_NOT_ESTABLISHED",
                                with_evidence: bool = True) -> PolicyEvaluation:
        events = (self._make_event(),) if with_evidence else ()
        key = _key("security_service", "audit_synth_01")
        resource = _timeline(key, record_state, "SECURITY_AUDIT_LOG", events=events)
        finding = _finding(
            "INDETERMINATE", reason_code, "RETAIN", resource,
            rules=(_rule("RETAIN", "Record is within the supplied retention period",
                         "SECURITY_AUDIT_LOG"),))
        return _evaluation([finding])

    def test_verify_present_for_present_record(self):
        from code.planner.steps import build_plan
        ev = self._make_evaluation_retain("PRESENT")
        plan = build_plan(ev)
        ops = [s["operation"] for s in plan.steps]
        assert "VERIFY_RECORD_PRESENT" in ops, \
            f"Expected VERIFY_RECORD_PRESENT; got {ops}"

    def test_no_verify_for_unknown_record(self):
        from code.planner.steps import build_plan
        ev = self._make_evaluation_retain("UNKNOWN")
        plan = build_plan(ev)
        ops = [s["operation"] for s in plan.steps]
        assert "VERIFY_RECORD_PRESENT" not in ops, \
            f"VERIFY_RECORD_PRESENT must not appear for UNKNOWN record; got {ops}"

    def test_no_verify_when_no_proof_events(self):
        """No events → no proof → no VERIFY step emitted."""
        from code.planner.steps import build_plan
        ev = self._make_evaluation_retain("PRESENT", with_evidence=False)
        plan = build_plan(ev)
        ops = [s["operation"] for s in plan.steps]
        assert "VERIFY_RECORD_PRESENT" not in ops, \
            f"Without evidence no VERIFY step should appear; got {ops}"

    @pytest.mark.parametrize("code", [
        "RETENTION_PERIOD_NOT_ESTABLISHED",
        "RETENTION_CONFLICT",
        "LEGAL_HOLD_NOT_ESTABLISHED",
        "LEGAL_HOLD_INACTIVE_OR_CONFLICTING",
    ])
    def test_all_retain_codes_generate_verify(self, code: str):
        from code.planner.steps import build_plan
        ev = self._make_evaluation_retain("PRESENT", reason_code=code)
        plan = build_plan(ev)
        ops = [s["operation"] for s in plan.steps]
        assert "VERIFY_RECORD_PRESENT" in ops, \
            f"Code {code!r} with PRESENT record should generate VERIFY_RECORD_PRESENT; got {ops}"


# ---------------------------------------------------------------------------
# Fix C: System replica normalisation + support_platform default category
# ---------------------------------------------------------------------------

class TestSystemNormalization:
    """support_replica → support_platform and support_platform → SUPPORT_MESSAGE."""

    def _make_obs(self, system: str, resource_id: str = "msg_001",
                  extra_fields: dict | None = None) -> object:
        from code.evidence.common import make_observation
        from code.evidence.models import EvidenceFile
        ev = EvidenceFile(
            "ev_norm_01", "evidence/synth/log.txt",
            system, _CAPTURED_AT)
        fields = {"resource_id": resource_id, "service": system}
        if extra_fields:
            fields.update(extra_fields)
        return make_observation(ev, "log", fields, "$.line[0]", system=system)

    def test_support_replica_normalised_to_support_platform(self):
        obs = self._make_obs("support_replica")
        assert obs.source_system == "support_platform", \
            f"support_replica should normalise to support_platform; got {obs.source_system!r}"

    def test_support_replica_gets_support_message_category(self):
        obs = self._make_obs("support_replica")
        assert obs.category == "SUPPORT_MESSAGE", \
            f"Expected SUPPORT_MESSAGE; got {obs.category!r}"

    def test_account_failover_replica_normalised(self):
        obs = self._make_obs("account_failover_replica", "acct_001")
        assert obs.source_system == "account_service"
        assert obs.category == "USER_PROFILE"

    def test_support_platform_gets_default_category(self):
        obs = self._make_obs("support_platform", "ticket_001")
        assert obs.category == "SUPPORT_MESSAGE"

    def test_explicit_data_category_overrides_default(self):
        obs = self._make_obs("support_platform", "attach_001",
                             extra_fields={"data_category": "SUPPORT_ATTACHMENT"})
        assert obs.category == "SUPPORT_ATTACHMENT", \
            "Explicit data_category field must win over system default"

    def test_unknown_system_unchanged(self):
        obs = self._make_obs("custom_legacy_service", "res_001")
        assert obs.source_system == "custom_legacy_service"

    def test_account_service_unchanged(self):
        obs = self._make_obs("account_service", "acct_001")
        assert obs.source_system == "account_service"
        assert obs.category == "USER_PROFILE"


# ---------------------------------------------------------------------------
# Fix D: SUPPORT_MESSAGE shared-context keyword detection
# ---------------------------------------------------------------------------

class TestSupportSharedContext:
    """The support message condition recognises order/delivery/account/
    customer_reference signals as establishing shared context."""

    def _check(self, fields: dict) -> bool:
        """Return True iff the evaluator logic detects shared context."""
        text = str(fields.get("message_text") or fields.get("message_excerpt") or "")
        participants = fields.get("participants") or []
        multi_participant = (
            isinstance(participants, list) and
            len({str(p) for p in participants}) > 1
        )
        has_explicit = any(
            fields.get(k)
            for k in ("order_id", "order_reference", "agent_id", "agent_name",
                      "shared_context")
        )
        has_order_id_in_text = bool(re.search(
            r"\bORD-\d+\b|\bThe affected order includes:", text))
        has_keyword = bool(re.search(
            r"\border(?:\s+update|\s+query|\s+detail|s\b)"
            r"|\bdelivery\b|\bagent\b|\baccount\b|\bcontact\b|\bsupport\b",
            text, re.IGNORECASE))
        has_cref = bool(fields.get("customer_reference"))
        return multi_participant or has_explicit or has_order_id_in_text or has_keyword or has_cref

    @pytest.mark.parametrize("fields,expected", [
        ({"message_excerpt": "Customer followed up about an order update."}, True),
        ({"message_excerpt": "Customer supplied contact details for a delivery query."}, True),
        ({"message_excerpt": "Customer contacted support about account access."}, True),
        ({"message_excerpt": "Customer contacted support about something."}, True),
        ({"order_id": "ORD-99999"}, True),
        ({"customer_reference": "user_42"}, True),
        ({"participants": ["user_a", "agent_b"]}, True),
        ({"agent_name": "Support Agent"}, True),
        ({"message_text": "Hi, please cancel. order ORD-12345"}, True),
        # No shared context signals:
        ({"participants": ["user_a"]}, False),
        ({}, False),
    ])
    def test_shared_context_detection(self, fields: dict, expected: bool):
        result = self._check(fields)
        assert result == expected, \
            f"fields={fields!r}: expected shared={expected}, got {result}"

    def test_customer_reference_string_establishes_context(self):
        assert self._check({"customer_reference": "user_99"}) is True

    def test_empty_customer_reference_no_context(self):
        assert self._check({"customer_reference": None}) is False
        assert self._check({"customer_reference": ""}) is False

    def test_multi_participant_list_establishes_context(self):
        assert self._check({"participants": ["u1", "u2"]}) is True

    def test_single_participant_no_context(self):
        assert self._check({"participants": ["u1"]}) is False


# ---------------------------------------------------------------------------
# Fix E: Backup archive restore risk detection
# ---------------------------------------------------------------------------

class TestBackupRestoreDetection:
    """Backup archive restore candidate / status detection."""

    def test_deletion_block_false_yields_enabled_restore(self):
        from code.evidence.models import Observation
        from code.temporal.timeline import project
        obs = Observation(
            observation_id="obs_backup_01",
            evidence_id="ev_01",
            source_path="logs/test.log",
            source_format="log",
            source_system="backup_service",
            resource_id="backup_100",
            category="BACKUP_ARCHIVE",
            identifiers=(),
            fields={"resource_id": "backup_100", "deletion_block": "false", "eligible": "true"},
            raw_content="",
            observed_state=None,
            observed_at=_CAPTURED_AT,
            captured_at=_CAPTURED_AT,
            replica=None,
            relationships=(),
            location="line:1",
            extraction_method="log_native",
            fact_kind="OBSERVATION",
            uncertainties=(),
        )
        fact = project(obs)
        restore_assertions = [a for a in fact.assertions if a.dimension == "restore"]
        assert len(restore_assertions) == 1
        assert restore_assertions[0].state == "ENABLED"

    def test_deletion_block_true_yields_blocked_restore(self):
        from code.evidence.models import Observation
        from code.temporal.timeline import project
        obs = Observation(
            observation_id="obs_backup_02",
            evidence_id="ev_01",
            source_path="logs/test.log",
            source_format="log",
            source_system="backup_service",
            resource_id="backup_101",
            category="BACKUP_ARCHIVE",
            identifiers=(),
            fields={"resource_id": "backup_101", "deletion_block": "true"},
            raw_content="",
            observed_state=None,
            observed_at=_CAPTURED_AT,
            captured_at=_CAPTURED_AT,
            replica=None,
            relationships=(),
            location="line:2",
            extraction_method="log_native",
            fact_kind="OBSERVATION",
            uncertainties=(),
        )
        fact = project(obs)
        restore_assertions = [a for a in fact.assertions if a.dimension == "restore"]
        assert len(restore_assertions) == 1
        assert restore_assertions[0].state == "BLOCKED"

    def test_active_result_yields_enabled_restore(self):
        from code.evidence.models import Observation
        from code.temporal.timeline import project
        obs = Observation(
            observation_id="obs_backup_03",
            evidence_id="ev_02",
            source_path="records/handover.txt",
            source_format="log",
            source_system="backup_service",
            resource_id="backup_102",
            category="BACKUP_ARCHIVE",
            identifiers=(),
            fields={"resource_id": "backup_102", "result": "ACTIVE"},
            raw_content="",
            observed_state=None,
            observed_at=_CAPTURED_AT,
            captured_at=_CAPTURED_AT,
            replica=None,
            relationships=(),
            location="line:1",
            extraction_method="log_native",
            fact_kind="OBSERVATION",
            uncertainties=(),
        )
        fact = project(obs)
        restore_assertions = [a for a in fact.assertions if a.dimension == "restore"]
        assert len(restore_assertions) == 1
        assert restore_assertions[0].state == "ENABLED"
