"""Project already-extracted evidence into scoped, typed temporal assertions."""
from __future__ import annotations

import re
from datetime import datetime

from ..evidence.common import parse_time
from ..evidence.models import Observation
from .models import ResourceKey, StateAssertion, TemporalFact


NON_STATE_KINDS = {"OPERATION_CLAIM", "TRACE_CONTEXT", "IDENTITY_LINK"}
PRESENT = {"PRESENT", "FOUND", "HIT", "EXISTS", "IDENTIFIABLE"}
ABSENT = {"ABSENT", "NOT_FOUND", "DELETED"}


def source_order(observation):
    # Natural ordering preserves line:9 before line:10 and numeric array order.
    parts = re.split(r"(\d+)", observation.location)
    return (observation.evidence_id, tuple((1, int(part)) if part.isdigit() else (0, part) for part in parts), observation.observation_id)


def resource_fields(observation):
    """Only named record containers; never cross-join nested unrelated resources."""
    yield "", observation.fields
    for name in ("record", "document", "profile", "configuration"):
        child = observation.fields.get(name)
        if isinstance(child, dict) and child.get("resource_id", observation.resource_id) == observation.resource_id:
            yield name + ".", child


def boolean(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (str, int)) and str(value).lower() in {"0", "1", "true", "false"}:
        return str(value).lower() in {"1", "true"}
    return None


def project(observation: Observation, *, file_limitations=()) -> TemporalFact:
    fields = observation.fields
    key = ResourceKey(observation.source_system, observation.resource_id,
                      observation.replica or "", str(fields.get("environment") or "")) if observation.source_system and observation.resource_id else None
    issues = list(observation.uncertainties)
    is_ocr = "ocr" in observation.extraction_method or observation.source_format == "png" or "multimodal" in observation.extraction_method
    # All OCR carries its extraction limitations, including spelling/layout risk.
    if is_ocr:
        issues.extend(file_limitations)
        issues.append("OCR/model-derived text is not silently corrected or promoted over native evidence.")
    invalid_time = False
    times = {}
    bounds = []
    timestamp_fields = ("event_time", "timestamp", "observed_at", "recorded_at", "captured_at", "exported_at", "available_at", "received_at")
    contextual = [(name, path, value) for name, path, value in observation.time_context]
    contextual.extend((name, name, fields[name]) for name in timestamp_fields if name in fields)
    for name, path, value in contextual:
        if value not in (None, ""):
            times[name] = parse_time(value)
            if times[name] is None:
                invalid_time = True
                issues.append(f"Invalid or timezone-ambiguous {path}: {value!r}.")
            else:
                bounds.append((path, times[name]))
    event_at = times.get("event_time") or times.get("timestamp")
    observed = observation.observed_at
    available = times.get("available_at") or times.get("received_at")
    time_basis = "source observation/event timestamp"
    if observation.source_format == "sql":
        observed = times.get("observed_at") or times.get("captured_at") or observation.captured_at
        time_basis = "SQL snapshot observation/capture; row event time retained separately"
    elif observation.source_format == "json" and observation.time_context:
        observation_bounds = [(name, value) for name, _, value in observation.time_context
                              if name in {"observed_at", "recorded_at", "captured_at"}]
        if observation_bounds:
            observed = parse_time(observation_bounds[-1][1]) or observed
            time_basis = "nearest explicit JSON observation/recorded/capture context; row event time retained separately"
    if observed is None:
        if observation.source_format in {"sql", "json", "png", "pdf"}:
            observed = observation.captured_at
            time_basis = "capture-bound observation; underlying event time unspecified"
            issues.append("Underlying observation time unspecified; capture is the observation bound.")
        else:
            time_basis = "unknown observation time; capture only orders the unresolved fact"
            invalid_time = True
            issues.append("Missing observation/event timestamp; cannot select a current state.")
    order_at = ((event_at or observed) if observation.fact_kind in NON_STATE_KINDS else observed) or event_at or observation.captured_at
    if any(value > observation.captured_at for value in (observed, event_at) if value is not None):
        invalid_time = True
        issues.append("Observation/event time follows evidence capture; unresolved source clock/availability inconsistency.")
    kind = ("OCR_OBSERVATION" if is_ocr else "OPERATION_CLAIM" if observation.fact_kind == "OPERATION_CLAIM"
            else "INFERRED_RELATIONSHIP" if observation.fact_kind == "IDENTITY_LINK"
            else "SCOPE_OBSERVATION" if observation.fact_kind == "SCOPE"
            else "DIRECT_SNAPSHOT" if observation.source_format in {"sql", "json"} or observation.fact_kind == "RECORD_READBACK"
            else "DOCUMENT_OBSERVATION" if observation.source_format == "pdf"
            else "TRACE_CONTEXT" if observation.fact_kind == "TRACE_CONTEXT" else "EXPLICIT_STATE_OBSERVATION")
    assertions = []

    def add(dimension, state, basis):
        assertions.append(StateAssertion(dimension, state, basis))

    if key and observation.fact_kind not in NON_STATE_KINDS:
        if observation.fact_kind == "SCOPE":
            # This is an explicit upstream coverage contract, not inferred from an
            # empty table, a manifest, or the presence of snapshot_scope rows.
            if fields.get("complete") is True and observation.resource_id in fields.get("scope_resource_ids", []) and fields.get("records") == []:
                add("record", "ABSENT", "Explicit complete empty scope includes this exact resource and established subject.")
        elif observation.fact_kind != "DOCUMENT":
            labels = []
            for prefix, row in resource_fields(observation):
                # account_status describes the logical account, not the physical
                # row. In particular a DELETED account can have a PRESENT tombstone.
                for name in ("state", "result"):
                    if isinstance(row.get(name), str):
                        labels.append((row[name].upper(), prefix + name))
                if str(row.get("http_status", row.get("status_code"))) == "404":
                    labels.append(("NOT_FOUND", prefix + "http_status/status_code"))
                for name in ("rows", "hits"):
                    if re.fullmatch(r"\d+", str(row.get(name))):
                        labels.append(("NOT_FOUND" if int(row[name]) == 0 else "FOUND", prefix + name))
                if observation.category == "DATA_FLOW":
                    flag = boolean(row.get("enabled"))
                    if flag is not None:
                        add("flow", "ACTIVE" if flag else "DISABLED", prefix + "enabled configuration flag")
                if observation.category == "BACKUP_ARCHIVE":
                    for name in ("restore_allowed", "restore_enabled"):
                        flag = boolean(row.get(name))
                        if flag is not None:
                            add("restore", "ENABLED" if flag else "BLOCKED", prefix + name + " configuration flag")
                    if "deletion_block" in row:
                        block = boolean(row.get("deletion_block"))
                        if block is not None:
                            if block:
                                add("restore", "BLOCKED", prefix + "deletion_block flag")
                            elif boolean(row.get("eligible")) is True:
                                add("restore", "ENABLED", prefix + "eligible=true and deletion_block=false")
            for label, location in labels:
                if label in PRESENT | ABSENT:
                    add("record", "ABSENT" if label in ABSENT else "PRESENT", f"Explicit {location}={label}")
                elif label in {"REDACTED", "ANONYMIZED"}:
                    add("record", "PRESENT", f"Record returned with {location}={label}")
                    add("treatment", label, f"Source treatment label {location}={label}; fields retained for later evaluation, not certified.")
                elif label in {"ACTIVE", "DISABLED"} and observation.category == "DATA_FLOW":
                    add("flow", label, f"Explicit process {location}={label}")
                elif label in {"BLOCKED", "DISABLED"} and observation.category == "BACKUP_ARCHIVE":
                    add("restore", "BLOCKED", f"Explicit restore {location}={label}")
                elif label in {"ACTIVE", "ENABLED"} and observation.category == "BACKUP_ARCHIVE":
                    add("restore", "ENABLED", f"Explicit restore {location}={label}")
            # A positive identifier scan observes content in this exact resource.
            # Failed/negative scans and worker claims establish no presence.
            failed_scan = any(str(fields.get(name, "")).upper() in
                {"FAILED", "ERROR", "NOT_FOUND", "ABSENT", "NO_MATCH", "NOT_MATCHED"}
                for name in ("result", "status", "scan_status"))
            status_code = str(fields.get("http_status", fields.get("status_code", "")))
            failed_scan |= status_code.isdigit() and int(status_code) >= 400
            failed_scan |= boolean(fields.get("success")) is False
            failed_scan |= any(str(fields.get(name)) == "0" for name in ("rows", "hits", "match_count"))
            matched = fields.get("matched_value")
            if (observation.source_format == "log" and observation.fact_kind == "OBSERVATION"
                    and str(fields.get("event", "")).endswith("_pii_scan")
                    and fields.get("detector") == "direct_identifier"
                    and isinstance(matched, str) and matched.strip()
                    and not failed_scan and boolean(fields.get("matched")) is not False
                    and not any(a.dimension == "record" for a in assertions)):
                add("record", "PRESENT", "Positive direct-identifier scan observed a matched value in this resource.")
            # A native resource row is existence evidence even when no status
            # column exists. Query responses with explicit absence are different.
            if (observation.source_format in {"sql", "json"} or observation.fact_kind == "RECORD_READBACK") and not any(a.dimension == "record" for a in assertions):
                add("record", "PRESENT", "Native snapshot contains this explicit resource record.")
    # Document/OCR text is preserved, but free prose is not interpreted as an
    # unscoped status. Only structured extraction above can assert a state.
    reliable = not invalid_time and not is_ocr and not observation.uncertainties
    return TemporalFact(key, event_at, observed, observation.captured_at, available,
                        order_at, source_order(observation), kind, tuple(assertions),
                        time_basis, tuple(dict.fromkeys(issues)), reliable, tuple(dict.fromkeys(bounds)))


def exclusion_reasons(fact: TemporalFact, cutoff: datetime):
    return tuple(dict.fromkeys(f"{name} after audit cutoff" for name, value in (
        ("event_at", fact.event_at), ("observed_at", fact.observed_at),
        ("captured_at", fact.captured_at), ("available_at", fact.available_at), *fact.source_timestamps) if value is not None and value > cutoff))


def timeline_order(event):
    return event.fact.order_at, event.fact.captured_at, event.fact.source_order
