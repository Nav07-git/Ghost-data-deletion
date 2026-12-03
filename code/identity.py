"""Deterministic, time-aware historical identity resolution.

This module links an exact request email to a stable user ID and returns the
supported current and historical aliases for that user. It intentionally does
not inspect resource evidence or classify compliance.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType
from typing import Any, Iterable, Mapping, Sequence


RESOLVED = "RESOLVED"
AMBIGUOUS = "AMBIGUOUS"
UNRESOLVED = "UNRESOLVED"
ALIAS_TYPES = frozenset({"email", "phone", "email_hash", "name"})


@dataclass(frozen=True)
class IdentitySnapshot:
    user_id: str
    name: str
    email: str
    phone: str
    email_hash: str
    updated_at: datetime


@dataclass(frozen=True)
class AuditChange:
    audit_id: str
    user_id: str
    event_time: datetime
    field_name: str
    old_value: str
    new_value: str


@dataclass(frozen=True)
class AliasSource:
    source_id: str
    source_kind: str
    observed_at: datetime
    role: str
    original_value: str


@dataclass(frozen=True)
class IdentityAlias:
    user_id: str
    alias_type: str
    original_values: tuple[str, ...]
    normalized_value: str
    sources: tuple[AliasSource, ...]
    valid_from: datetime | None
    valid_to: datetime | None
    interval_precision: str


@dataclass(frozen=True)
class IdentityConflict:
    conflict_type: str
    message: str
    user_ids: tuple[str, ...]
    alias_type: str | None = None
    normalized_value: str | None = None
    source_ids: tuple[str, ...] = ()
    event_times: tuple[datetime, ...] = ()


@dataclass(frozen=True)
class IdentityResolution:
    status: str
    request_email: str
    normalized_request_email: str | None
    as_of: datetime
    user_id: str | None
    candidate_user_ids: tuple[str, ...]
    match_kind: str | None
    current_identity: IdentitySnapshot | None
    snapshot_admissible: bool | None
    aliases: tuple[IdentityAlias, ...]
    conflicts: tuple[IdentityConflict, ...]
    post_cutoff_candidate_user_ids: tuple[str, ...]
    post_cutoff_audit_ids: tuple[str, ...]
    reason: str


@dataclass
class _AliasAccumulator:
    user_id: str
    alias_type: str
    normalized_value: str
    original_values: set[str]
    sources: list[AliasSource]
    valid_from_boundaries: list[tuple[datetime, str]]
    valid_to_boundaries: list[tuple[datetime, str]]


class IdentityResolver:
    """Immutable indexes built once and reused for all request lookups."""

    def __init__(
        self,
        identities: Sequence[IdentitySnapshot],
        audit_changes: Sequence[AuditChange],
    ) -> None:
        identities_by_user: dict[str, IdentitySnapshot] = {}
        construction_conflicts: list[IdentityConflict] = []
        for identity in identities:
            if identity.user_id in identities_by_user:
                construction_conflicts.append(
                    IdentityConflict(
                        "DUPLICATE_USER_SNAPSHOT",
                        f"Multiple current snapshots exist for {identity.user_id}.",
                        (identity.user_id,),
                        source_ids=(f"identity:{identity.user_id}",),
                    )
                )
                continue
            identities_by_user[identity.user_id] = identity

        changes_by_user_field: dict[tuple[str, str], list[AuditChange]] = defaultdict(list)
        for change in audit_changes:
            if change.user_id not in identities_by_user:
                construction_conflicts.append(
                    IdentityConflict(
                        "UNKNOWN_AUDIT_USER",
                        f"Audit event {change.audit_id} references an unknown user.",
                        (change.user_id,),
                        alias_type=change.field_name,
                        source_ids=(change.audit_id,),
                        event_times=(change.event_time,),
                    )
                )
                continue
            if change.field_name not in {"email", "phone", "email_hash"}:
                construction_conflicts.append(
                    IdentityConflict(
                        "UNSUPPORTED_AUDIT_FIELD",
                        f"Audit event {change.audit_id} has unsupported field {change.field_name!r}.",
                        (change.user_id,),
                        alias_type=change.field_name,
                        source_ids=(change.audit_id,),
                        event_times=(change.event_time,),
                    )
                )
                continue
            changes_by_user_field[(change.user_id, change.field_name)].append(change)

        for changes in changes_by_user_field.values():
            changes.sort(key=lambda item: (item.event_time, item.audit_id))

        transition_conflicts = self._validate_transitions(
            identities_by_user, changes_by_user_field
        )
        accumulators = self._build_aliases(identities_by_user, changes_by_user_field)
        all_aliases = self._freeze_aliases(accumulators)

        alias_index: dict[str, dict[str, tuple[IdentityAlias, ...]]] = {
            alias_type: {} for alias_type in ALIAS_TYPES
        }
        index_lists: dict[str, dict[str, list[IdentityAlias]]] = {
            alias_type: defaultdict(list) for alias_type in ALIAS_TYPES
        }
        for alias in all_aliases:
            index_lists[alias.alias_type][alias.normalized_value].append(alias)
        alias_conflicts: list[IdentityConflict] = []
        for alias_type, by_value in index_lists.items():
            for normalized, aliases in by_value.items():
                ordered = tuple(sorted(aliases, key=lambda item: item.user_id))
                alias_index[alias_type][normalized] = ordered
                users = tuple(sorted({alias.user_id for alias in ordered}))
                if len(users) > 1:
                    alias_conflicts.append(
                        IdentityConflict(
                            "CROSS_USER_ALIAS",
                            f"The same {alias_type} is supported for multiple stable users.",
                            users,
                            alias_type,
                            normalized,
                            tuple(
                                sorted(
                                    {
                                        source.source_id
                                        for alias in ordered
                                        for source in alias.sources
                                    }
                                )
                            ),
                            tuple(
                                sorted(
                                    {
                                        source.observed_at
                                        for alias in ordered
                                        for source in alias.sources
                                    }
                                )
                            ),
                        )
                    )

        aliases_by_user: dict[str, list[IdentityAlias]] = defaultdict(list)
        for alias in all_aliases:
            aliases_by_user[alias.user_id].append(alias)
        self._identities_by_user = MappingProxyType(identities_by_user)
        self._audit_changes_by_user = MappingProxyType(
            {
                user_id: tuple(
                    sorted(
                        (
                            change
                            for (change_user, _), changes in changes_by_user_field.items()
                            if change_user == user_id
                            for change in changes
                        ),
                        key=lambda item: (item.event_time, item.audit_id),
                    )
                )
                for user_id in identities_by_user
            }
        )
        self._aliases_by_user = MappingProxyType(
            {
                user_id: tuple(
                    sorted(
                        aliases,
                        key=lambda item: (
                            item.alias_type,
                            item.normalized_value,
                            item.user_id,
                        ),
                    )
                )
                for user_id, aliases in aliases_by_user.items()
            }
        )
        self._alias_index = MappingProxyType(
            {
                alias_type: MappingProxyType(values)
                for alias_type, values in alias_index.items()
            }
        )
        self._conflicts = tuple(
            sorted(
                construction_conflicts + transition_conflicts + alias_conflicts,
                key=lambda item: (
                    item.conflict_type,
                    item.alias_type or "",
                    item.normalized_value or "",
                    item.user_ids,
                    item.source_ids,
                ),
            )
        )

    @classmethod
    def from_csv(
        cls,
        identities_path: str | Path,
        audit_log_path: str | Path,
    ) -> "IdentityResolver":
        identities = _read_identities(identities_path)
        audit_changes = _read_audit_changes(audit_log_path)
        return cls(identities, audit_changes)

    @property
    def conflicts(self) -> tuple[IdentityConflict, ...]:
        return self._conflicts

    @property
    def identity_count(self) -> int:
        return len(self._identities_by_user)

    def lookup_identifier(self, alias_type: str, value: str, *, as_of: datetime | str) -> tuple[IdentityAlias, ...]:
        """Exact typed lookup for evidence attribution; never merge stable users."""
        cutoff = _coerce_datetime(as_of)
        if alias_type == "user_id":
            return self.aliases_for_user(value, as_of=cutoff)
        if alias_type not in self._alias_index:
            return ()
        normalized = normalize_identifier(alias_type, value)
        return tuple(self._materialize_alias(alias, cutoff) for alias in self._alias_index[alias_type].get(normalized, ()) if any(source.observed_at <= cutoff for source in alias.sources))

    def alias_counts(self, *, as_of: datetime | str | None = None) -> dict[str, int]:
        cutoff = _coerce_datetime(as_of) if as_of is not None else None
        counts = {alias_type: 0 for alias_type in sorted(ALIAS_TYPES)}
        for aliases in self._aliases_by_user.values():
            for alias in aliases:
                if cutoff is None or any(
                    source.observed_at <= cutoff for source in alias.sources
                ):
                    counts[alias.alias_type] += 1
        return counts

    def resolve(
        self,
        request_email: str,
        *,
        as_of: datetime | str,
    ) -> IdentityResolution:
        cutoff = _coerce_datetime(as_of)
        normalized = normalize_identifier("email", request_email)
        if normalized is None or not _is_plausible_email(normalized):
            return IdentityResolution(
                UNRESOLVED,
                request_email if isinstance(request_email, str) else "",
                normalized,
                cutoff,
                None,
                (),
                None,
                None,
                None,
                (),
                (),
                (),
                (),
                "The request email is empty or malformed.",
            )

        indexed = self._alias_index["email"].get(normalized, ())
        admissible = [
            alias
            for alias in indexed
            if any(source.observed_at <= cutoff for source in alias.sources)
        ]
        candidate_users = tuple(sorted({alias.user_id for alias in admissible}))
        all_users = tuple(sorted({alias.user_id for alias in indexed}))
        post_cutoff = tuple(user_id for user_id in all_users if user_id not in candidate_users)

        if not candidate_users:
            reason = "No supported current or historical email matched by the audit cutoff."
            if post_cutoff:
                reason += " Matching identity evidence exists only after the cutoff."
            return IdentityResolution(
                UNRESOLVED,
                request_email,
                normalized,
                cutoff,
                None,
                (),
                None,
                None,
                None,
                (),
                self._relevant_conflicts(all_users, cutoff),
                post_cutoff,
                self._post_cutoff_audit_ids(all_users, cutoff),
                reason,
            )

        if len(candidate_users) > 1:
            return IdentityResolution(
                AMBIGUOUS,
                request_email,
                normalized,
                cutoff,
                None,
                candidate_users,
                None,
                None,
                None,
                (),
                self._relevant_conflicts(candidate_users, cutoff),
                post_cutoff,
                self._post_cutoff_audit_ids(candidate_users + post_cutoff, cutoff),
                "The exact email is supported for multiple stable users; no user was selected.",
            )

        user_id = candidate_users[0]
        identity = self._identities_by_user[user_id]
        aliases = self.aliases_for_user(user_id, as_of=cutoff)
        matching_alias = next(alias for alias in admissible if alias.user_id == user_id)
        has_snapshot_match = any(
            source.source_kind == "snapshot" and source.observed_at <= cutoff
            for source in matching_alias.sources
        )
        has_audit_match = any(
            source.source_kind == "audit" and source.observed_at <= cutoff
            for source in matching_alias.sources
        )
        match_kind = "CURRENT_EMAIL" if has_snapshot_match else "HISTORICAL_EMAIL"
        if has_snapshot_match and has_audit_match:
            match_kind = "CURRENT_AND_HISTORICAL_EMAIL"
        return IdentityResolution(
            RESOLVED,
            request_email,
            normalized,
            cutoff,
            user_id,
            candidate_users,
            match_kind,
            identity,
            identity.updated_at <= cutoff,
            aliases,
            self._relevant_conflicts(candidate_users, cutoff),
            post_cutoff,
            self._post_cutoff_audit_ids(candidate_users, cutoff),
            "Exactly one stable user is supported by admissible exact-email evidence.",
        )

    def aliases_for_user(
        self, user_id: str, *, as_of: datetime | str
    ) -> tuple[IdentityAlias, ...]:
        cutoff = _coerce_datetime(as_of)
        aliases = self._aliases_by_user.get(user_id, ())
        return tuple(
            self._materialize_alias(alias, cutoff)
            for alias in aliases
            if any(source.observed_at <= cutoff for source in alias.sources)
        )

    def _materialize_alias(
        self, alias: IdentityAlias, cutoff: datetime
    ) -> IdentityAlias:
        sources = tuple(
            source for source in alias.sources if source.observed_at <= cutoff
        )
        valid_from = alias.valid_from if alias.valid_from and alias.valid_from <= cutoff else None
        valid_to = alias.valid_to if alias.valid_to and alias.valid_to <= cutoff else None
        if valid_from is not None and valid_to is not None:
            precision = "EXACT_BOUNDS"
        elif valid_from is not None or valid_to is not None:
            precision = "ONE_SIDED_BOUND"
        else:
            precision = "UNKNOWN"
        return IdentityAlias(
            alias.user_id,
            alias.alias_type,
            tuple(
                sorted(
                    {
                        source.original_value
                        for source in sources
                    },
                    key=lambda value: (value.casefold(), value),
                )
            ),
            alias.normalized_value,
            sources,
            valid_from,
            valid_to,
            precision,
        )

    def _relevant_conflicts(
        self, user_ids: Iterable[str], cutoff: datetime
    ) -> tuple[IdentityConflict, ...]:
        users = set(user_ids)
        return tuple(
            conflict
            for conflict in self._conflicts
            if users.intersection(conflict.user_ids)
            and (not conflict.event_times or max(conflict.event_times) <= cutoff)
        )

    def _post_cutoff_audit_ids(
        self, user_ids: Iterable[str], cutoff: datetime
    ) -> tuple[str, ...]:
        return tuple(
            sorted(
                {
                    change.audit_id
                    for user_id in user_ids
                    for change in self._audit_changes_by_user.get(user_id, ())
                    if change.event_time > cutoff
                }
            )
        )

    @staticmethod
    def _validate_transitions(
        identities_by_user: Mapping[str, IdentitySnapshot],
        changes_by_user_field: Mapping[tuple[str, str], Sequence[AuditChange]],
    ) -> list[IdentityConflict]:
        conflicts: list[IdentityConflict] = []
        for (user_id, field_name), changes in changes_by_user_field.items():
            for previous, current in zip(changes, changes[1:]):
                previous_new = normalize_identifier(field_name, previous.new_value)
                current_old = normalize_identifier(field_name, current.old_value)
                if previous.event_time == current.event_time and (
                    previous.old_value != current.old_value
                    or previous.new_value != current.new_value
                ):
                    conflicts.append(
                        IdentityConflict(
                            "SIMULTANEOUS_TRANSITION_CONFLICT",
                            "Different transitions occur for the same field and timestamp.",
                            (user_id,),
                            field_name,
                            current_old,
                            (previous.audit_id, current.audit_id),
                            (previous.event_time, current.event_time),
                        )
                    )
                elif previous_new != current_old:
                    conflicts.append(
                        IdentityConflict(
                            "BROKEN_TRANSITION_CHAIN",
                            "An audit transition does not continue from the preceding new value.",
                            (user_id,),
                            field_name,
                            current_old,
                            (previous.audit_id, current.audit_id),
                            (previous.event_time, current.event_time),
                        )
                    )
            if changes:
                snapshot = identities_by_user[user_id]
                snapshot_value = normalize_identifier(field_name, getattr(snapshot, field_name))
                final_new = normalize_identifier(field_name, changes[-1].new_value)
                if snapshot_value != final_new:
                    conflicts.append(
                        IdentityConflict(
                            "SNAPSHOT_AUDIT_MISMATCH",
                            "The current snapshot does not equal the final audited new value.",
                            (user_id,),
                            field_name,
                            snapshot_value,
                            (changes[-1].audit_id, f"identity:{user_id}"),
                            (changes[-1].event_time, snapshot.updated_at),
                        )
                    )
        return conflicts

    @staticmethod
    def _build_aliases(
        identities_by_user: Mapping[str, IdentitySnapshot],
        changes_by_user_field: Mapping[tuple[str, str], Sequence[AuditChange]],
    ) -> dict[tuple[str, str, str], _AliasAccumulator]:
        accumulators: dict[tuple[str, str, str], _AliasAccumulator] = {}

        def add(
            user_id: str,
            alias_type: str,
            value: str,
            source: AliasSource,
            *,
            valid_from: tuple[datetime, str] | None = None,
            valid_to: tuple[datetime, str] | None = None,
        ) -> None:
            normalized = normalize_identifier(alias_type, value)
            if normalized is None:
                return
            key = (user_id, alias_type, normalized)
            if key not in accumulators:
                accumulators[key] = _AliasAccumulator(
                    user_id,
                    alias_type,
                    normalized,
                    set(),
                    [],
                    [],
                    [],
                )
            item = accumulators[key]
            item.original_values.add(value)
            item.sources.append(source)
            if valid_from:
                item.valid_from_boundaries.append(valid_from)
            if valid_to:
                item.valid_to_boundaries.append(valid_to)

        for user_id, identity in identities_by_user.items():
            for alias_type in sorted(ALIAS_TYPES):
                value = getattr(identity, alias_type)
                add(
                    user_id,
                    alias_type,
                    value,
                    AliasSource(
                        f"identity:{user_id}",
                        "snapshot",
                        identity.updated_at,
                        "current",
                        value,
                    ),
                )

        for (user_id, field_name), changes in changes_by_user_field.items():
            for change in changes:
                add(
                    user_id,
                    field_name,
                    change.old_value,
                    AliasSource(
                        change.audit_id,
                        "audit",
                        change.event_time,
                        "old_value",
                        change.old_value,
                    ),
                    valid_to=(change.event_time, change.audit_id),
                )
                add(
                    user_id,
                    field_name,
                    change.new_value,
                    AliasSource(
                        change.audit_id,
                        "audit",
                        change.event_time,
                        "new_value",
                        change.new_value,
                    ),
                    valid_from=(change.event_time, change.audit_id),
                )
        return accumulators

    @staticmethod
    def _freeze_aliases(
        accumulators: Mapping[tuple[str, str, str], _AliasAccumulator]
    ) -> tuple[IdentityAlias, ...]:
        aliases: list[IdentityAlias] = []
        for key in sorted(accumulators):
            item = accumulators[key]
            valid_from = (
                min(item.valid_from_boundaries, key=lambda boundary: boundary[0])[0]
                if item.valid_from_boundaries
                else None
            )
            valid_to = (
                min(item.valid_to_boundaries, key=lambda boundary: boundary[0])[0]
                if item.valid_to_boundaries
                else None
            )
            if valid_from is not None and valid_to is not None:
                precision = "EXACT_BOUNDS"
            elif valid_from is not None or valid_to is not None:
                precision = "ONE_SIDED_BOUND"
            else:
                precision = "UNKNOWN"
            aliases.append(
                IdentityAlias(
                    item.user_id,
                    item.alias_type,
                    tuple(
                        sorted(
                            item.original_values,
                            key=lambda value: (value.casefold(), value),
                        )
                    ),
                    item.normalized_value,
                    tuple(
                        sorted(
                            item.sources,
                            key=lambda source: (
                                source.observed_at,
                                source.source_id,
                                source.role,
                                source.original_value,
                            ),
                        )
                    ),
                    valid_from,
                    valid_to,
                    precision,
                )
            )
        return tuple(aliases)


def normalize_identifier(alias_type: str, value: Any) -> str | None:
    if alias_type not in ALIAS_TYPES and alias_type != "user_id":
        raise ValueError(f"Unsupported identifier type: {alias_type}")
    if not isinstance(value, str):
        return None
    normalized = unicodedata.normalize("NFKC", value).strip()
    if not normalized:
        return None
    if alias_type in {"email", "email_hash", "name"}:
        normalized = normalized.casefold()
    if alias_type in {"phone", "name"}:
        normalized = re.sub(r"\s+", " ", normalized)
    return normalized


def _is_plausible_email(value: str) -> bool:
    if any(character.isspace() for character in value):
        return False
    if value.count("@") != 1:
        return False
    local, domain = value.split("@", 1)
    return bool(local and domain and "." in domain and not domain.startswith("."))


def _parse_datetime(value: str, *, field_name: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except (AttributeError, ValueError) as exc:
        raise ValueError(f"Invalid {field_name}: {value!r}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field_name} must include a timezone: {value!r}")
    return parsed.astimezone(timezone.utc)


def _coerce_datetime(value: datetime | str) -> datetime:
    if isinstance(value, str):
        return _parse_datetime(value, field_name="as_of")
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("as_of must be a timezone-aware datetime or ISO-8601 string")
    return value.astimezone(timezone.utc)


def _read_identities(path: str | Path) -> list[IdentitySnapshot]:
    required = {"user_id", "name", "email", "phone", "email_hash", "updated_at"}
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or set(reader.fieldnames) != required:
            raise ValueError(f"Unexpected identity columns: {reader.fieldnames}")
        return [
            IdentitySnapshot(
                row["user_id"],
                row["name"],
                row["email"],
                row["phone"],
                row["email_hash"],
                _parse_datetime(row["updated_at"], field_name="updated_at"),
            )
            for row in reader
        ]


def _read_audit_changes(path: str | Path) -> list[AuditChange]:
    required = {
        "audit_id",
        "user_id",
        "event_time",
        "field_name",
        "old_value",
        "new_value",
    }
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or set(reader.fieldnames) != required:
            raise ValueError(f"Unexpected audit columns: {reader.fieldnames}")
        return [
            AuditChange(
                row["audit_id"],
                row["user_id"],
                _parse_datetime(row["event_time"], field_name="event_time"),
                row["field_name"],
                row["old_value"],
                row["new_value"],
            )
            for row in reader
        ]


def diagnose_requests(
    resolver: IdentityResolver, requests_path: str | Path
) -> dict[str, Any]:
    started = time.perf_counter()
    status_counts = {RESOLVED: 0, AMBIGUOUS: 0, UNRESOLVED: 0}
    match_counts = {"current": 0, "historical": 0, "current_and_historical": 0}
    exceptions: list[dict[str, Any]] = []
    post_cutoff_count = 0
    total = 0
    with Path(requests_path).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            total += 1
            result = resolver.resolve(row["email"], as_of=row["audit_at"])
            status_counts[result.status] += 1
            if result.match_kind == "CURRENT_EMAIL":
                match_counts["current"] += 1
            elif result.match_kind == "HISTORICAL_EMAIL":
                match_counts["historical"] += 1
            elif result.match_kind == "CURRENT_AND_HISTORICAL_EMAIL":
                match_counts["current_and_historical"] += 1
            if result.post_cutoff_audit_ids:
                post_cutoff_count += 1
            if result.status != RESOLVED:
                exceptions.append(
                    {
                        "case_id": row["case_id"],
                        "status": result.status,
                        "reason": result.reason,
                        "candidate_user_ids": list(result.candidate_user_ids),
                        "post_cutoff_candidate_user_ids": list(
                            result.post_cutoff_candidate_user_ids
                        ),
                        "post_cutoff_audit_ids": list(result.post_cutoff_audit_ids),
                    }
                )
    return {
        "total": total,
        "status_counts": status_counts,
        "match_counts": match_counts,
        "identity_conflicts": len(resolver.conflicts),
        "aliases_by_type": resolver.alias_counts(),
        "requests_affected_by_post_cutoff_identity_evidence": post_cutoff_count,
        "exceptions": exceptions,
        "runtime_ms": round((time.perf_counter() - started) * 1000, 3),
    }


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--identities", default="dataset/user_identities.csv")
    parser.add_argument("--audit-log", default="dataset/user_audit_log.csv")
    parser.add_argument("--requests", default="dataset/deletion_requests.csv")
    args = parser.parse_args()
    build_started = time.perf_counter()
    resolver = IdentityResolver.from_csv(args.identities, args.audit_log)
    index_build_ms = (time.perf_counter() - build_started) * 1000
    report = diagnose_requests(resolver, args.requests)
    report["index_build_ms"] = round(index_build_ms, 3)
    print(json.dumps(report, ensure_ascii=False, indent=2, default=_json_default))
    return 0


def _json_default(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat().replace("+00:00", "Z")
    if hasattr(value, "__dataclass_fields__"):
        return asdict(value)
    raise TypeError(f"Not JSON serializable: {type(value).__name__}")


if __name__ == "__main__":
    raise SystemExit(_main())

