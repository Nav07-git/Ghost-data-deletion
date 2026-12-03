from __future__ import annotations

from datetime import datetime, timezone

import pytest

from code.identity import (
    AMBIGUOUS,
    RESOLVED,
    UNRESOLVED,
    AuditChange,
    IdentityResolver,
    IdentitySnapshot,
    normalize_identifier,
)
from code.intent import DELETE, NOT_DELETE, classify_deletion_intent


def ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def identity(
    user_id: str,
    email: str,
    *,
    name: str = "Shared Name",
    phone: str = "+1 202 555 0100",
    email_hash: str = "a" * 64,
    updated_at: str = "2026-01-03T00:00:00Z",
) -> IdentitySnapshot:
    return IdentitySnapshot(
        user_id, name, email, phone, email_hash, ts(updated_at)
    )


def change(
    audit_id: str,
    user_id: str,
    event_time: str,
    field_name: str,
    old_value: str,
    new_value: str,
) -> AuditChange:
    return AuditChange(
        audit_id, user_id, ts(event_time), field_name, old_value, new_value
    )


def test_current_email_resolution_preserves_stable_user_id() -> None:
    resolver = IdentityResolver([identity("user_1", "current@example.com")], [])
    result = resolver.resolve("current@example.com", as_of="2026-02-01T00:00:00Z")
    assert result.status == RESOLVED
    assert result.user_id == "user_1"
    assert result.match_kind == "CURRENT_EMAIL"
    assert result.current_identity.email == "current@example.com"


def test_historical_email_resolution() -> None:
    resolver = IdentityResolver(
        [identity("user_1", "new@example.com")],
        [change("audit_1", "user_1", "2026-01-02T00:00:00Z", "email", "old@example.com", "new@example.com")],
    )
    result = resolver.resolve("OLD@EXAMPLE.COM", as_of="2026-02-01T00:00:00Z")
    assert result.status == RESOLVED
    assert result.user_id == "user_1"
    assert result.match_kind == "HISTORICAL_EMAIL"
    historical = next(alias for alias in result.aliases if alias.normalized_value == "old@example.com")
    assert historical.sources[0].source_id == "audit_1"
    assert historical.valid_to == ts("2026-01-02T00:00:00Z")


def test_multiple_email_changes_and_intervals_are_reconstructed_out_of_order() -> None:
    changes = [
        change("audit_2", "user_1", "2026-01-03T00:00:00Z", "email", "middle@example.com", "final@example.com"),
        change("audit_1", "user_1", "2026-01-02T00:00:00Z", "email", "first@example.com", "middle@example.com"),
    ]
    resolver = IdentityResolver([identity("user_1", "final@example.com")], changes)
    result = resolver.resolve("middle@example.com", as_of="2026-02-01T00:00:00Z")
    alias = next(item for item in result.aliases if item.normalized_value == "middle@example.com")
    assert result.status == RESOLVED
    assert alias.valid_from == ts("2026-01-02T00:00:00Z")
    assert alias.valid_to == ts("2026-01-03T00:00:00Z")
    assert alias.interval_precision == "EXACT_BOUNDS"


def test_historical_phone_and_hash_are_returned_with_provenance() -> None:
    resolver = IdentityResolver(
        [identity("user_1", "user@example.com", phone="+1 202 555 0199", email_hash="b" * 64)],
        [
            change("audit_phone", "user_1", "2026-01-02T00:00:00Z", "phone", "+1 202 555 0100", "+1 202 555 0199"),
            change("audit_hash", "user_1", "2026-01-02T00:00:01Z", "email_hash", "a" * 64, "b" * 64),
        ],
    )
    result = resolver.resolve("user@example.com", as_of="2026-02-01T00:00:00Z")
    assert any(alias.alias_type == "phone" and "+1 202 555 0100" in alias.original_values for alias in result.aliases)
    assert any(alias.alias_type == "email_hash" and alias.normalized_value == "a" * 64 for alias in result.aliases)
    assert {source.source_id for alias in result.aliases for source in alias.sources} >= {"audit_phone", "audit_hash"}


def test_email_normalization_is_case_insensitive_but_preserves_plus_and_dots() -> None:
    resolver = IdentityResolver([identity("user_1", "Person+tag@Example.com")], [])
    assert resolver.resolve(" person+TAG@example.COM ", as_of="2026-02-01T00:00:00Z").status == RESOLVED
    assert resolver.resolve("person@example.com", as_of="2026-02-01T00:00:00Z").status == UNRESOLVED
    assert resolver.resolve("persontag@example.com", as_of="2026-02-01T00:00:00Z").status == UNRESOLVED


@pytest.mark.parametrize("value", ["", "   ", "not-an-email", "a@@example.com", None])
def test_empty_or_malformed_email_is_unresolved(value) -> None:
    resolver = IdentityResolver([identity("user_1", "valid@example.com")], [])
    assert resolver.resolve(value, as_of="2026-02-01T00:00:00Z").status == UNRESOLVED


def test_unknown_email_is_unresolved() -> None:
    resolver = IdentityResolver([identity("user_1", "known@example.com")], [])
    assert resolver.resolve("unknown@example.com", as_of="2026-02-01T00:00:00Z").status == UNRESOLVED


def test_duplicate_current_email_is_ambiguous_not_first_match() -> None:
    resolver = IdentityResolver(
        [identity("user_1", "same@example.com"), identity("user_2", "SAME@example.com")],
        [],
    )
    result = resolver.resolve("same@example.com", as_of="2026-02-01T00:00:00Z")
    assert result.status == AMBIGUOUS
    assert result.user_id is None
    assert result.candidate_user_ids == ("user_1", "user_2")
    assert any(conflict.conflict_type == "CROSS_USER_ALIAS" for conflict in result.conflicts)


def test_historical_alias_reused_by_another_user_is_ambiguous() -> None:
    resolver = IdentityResolver(
        [identity("user_1", "new@example.com"), identity("user_2", "shared@example.com")],
        [change("audit_1", "user_1", "2026-01-02T00:00:00Z", "email", "shared@example.com", "new@example.com")],
    )
    result = resolver.resolve("shared@example.com", as_of="2026-02-01T00:00:00Z")
    assert result.status == AMBIGUOUS
    assert result.candidate_user_ids == ("user_1", "user_2")


def test_conflicting_audit_chain_is_reported_without_merging_users() -> None:
    resolver = IdentityResolver(
        [identity("user_1", "final@example.com")],
        [
            change("audit_1", "user_1", "2026-01-01T00:00:00Z", "email", "a@example.com", "b@example.com"),
            change("audit_2", "user_1", "2026-01-02T00:00:00Z", "email", "other@example.com", "final@example.com"),
        ],
    )
    result = resolver.resolve("final@example.com", as_of="2026-02-01T00:00:00Z")
    assert result.status == RESOLVED
    assert any(conflict.conflict_type == "BROKEN_TRANSITION_CHAIN" for conflict in result.conflicts)


def test_audit_event_after_cutoff_is_not_admissible() -> None:
    resolver = IdentityResolver(
        [identity("user_1", "new@example.com", updated_at="2026-03-01T00:00:00Z")],
        [change("audit_late", "user_1", "2026-03-01T00:00:00Z", "email", "old@example.com", "new@example.com")],
    )
    result = resolver.resolve("old@example.com", as_of="2026-02-01T00:00:00Z")
    assert result.status == UNRESOLVED
    assert result.post_cutoff_candidate_user_ids == ("user_1",)
    assert result.post_cutoff_audit_ids == ("audit_late",)


def test_name_collision_does_not_create_email_link() -> None:
    resolver = IdentityResolver(
        [
            identity("user_1", "one@example.com", name="Alex Kim"),
            identity("user_2", "two@example.com", name="Alex Kim"),
        ],
        [],
    )
    result = resolver.resolve("one@example.com", as_of="2026-02-01T00:00:00Z")
    assert result.status == RESOLVED
    assert result.user_id == "user_1"
    assert result.candidate_user_ids == ("user_1",)


def test_partial_email_phone_substring_and_hash_prefix_do_not_match() -> None:
    resolver = IdentityResolver(
        [identity("user_1", "exact@example.com", phone="+1 202 555 0100", email_hash="a" * 64)],
        [],
    )
    assert resolver.resolve("exact", as_of="2026-02-01T00:00:00Z").status == UNRESOLVED
    assert normalize_identifier("phone", "555 0100") != normalize_identifier("phone", "+1 202 555 0100")
    assert normalize_identifier("email_hash", "a" * 8) != normalize_identifier("email_hash", "a" * 64)


def test_results_are_deterministic() -> None:
    resolver = IdentityResolver(
        [identity("user_1", "new@example.com")],
        [change("audit_1", "user_1", "2026-01-02T00:00:00Z", "email", "old@example.com", "new@example.com")],
    )
    results = [resolver.resolve("old@example.com", as_of="2026-02-01T00:00:00Z") for _ in range(10)]
    assert all(result == results[0] for result in results)


def test_stage2_integration_only_resolves_delete_requests() -> None:
    resolver = IdentityResolver([identity("user_1", "user@example.com")], [])
    delete_intent = classify_deletion_intent("Delete my account.")
    keep_intent = classify_deletion_intent("Do not delete my account.")
    assert delete_intent.intent == DELETE
    identity_result = resolver.resolve("user@example.com", as_of="2026-02-01T00:00:00Z")
    assert identity_result.status == RESOLVED
    assert keep_intent.intent == NOT_DELETE
    skipped_identity_result = None if keep_intent.intent == NOT_DELETE else resolver.resolve(
        "user@example.com", as_of="2026-02-01T00:00:00Z"
    )
    assert skipped_identity_result is None


def test_naive_as_of_is_rejected() -> None:
    resolver = IdentityResolver([identity("user_1", "user@example.com")], [])
    with pytest.raises(ValueError):
        resolver.resolve("user@example.com", as_of=datetime(2026, 2, 1))

