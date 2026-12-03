"""Trace-aware extraction for text, pipe, syslog, escaped runtime and JSON logs."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .common import ISO_TIME, SYSTEM, extract_identifiers, make_observation, parse_time
from .models import EvidenceFile, ParseResult

KV = re.compile(r'([A-Za-z_][\w.-]*)=("(?:\\.|[^"\\])*"|[^\s|]+)')


def parse_log(path: Path, evidence: EvidenceFile) -> ParseResult:
    result = ParseResult(evidence)
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError) as exc:
        result.status = "FAILED"
        result.limitations.append(f"Text read failed: {exc}")
        return result
    entries: list[tuple[int, str]] = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        if entries and line[:1].isspace() and not ISO_TIME.match(line.lstrip()):
            start, previous = entries[-1]
            entries[-1] = start, previous + "\n" + line
        else:
            entries.append((number, line))
    # Trace correlation stays file-local, system-local and time-filtered later.
    for number, raw in entries:
        fields: dict = {}
        timestamp = ISO_TIME.search(raw)
        if "{" in raw:
            try:
                value = json.loads(raw[raw.index("{"):])
                if isinstance(value, dict):
                    fields.update(value)
            except ValueError:
                pass
        for match in KV.finditer(raw):
            value = match[2]
            if value.startswith('"'):
                try:
                    value = json.loads(value)
                except ValueError:
                    value = value[1:-1]
            fields.setdefault(match[1], value)
        if isinstance(fields.get("message"), str) and "=" in fields["message"]:
            for match in KV.finditer(fields["message"]):
                fields.setdefault(match[1], match[2].strip('"'))
        system = fields.get("system") or fields.get("service") or fields.get("function")
        pipe = raw.split(" | ")
        if len(pipe) >= 5:
            system = pipe[2]
            fields.setdefault("trace_id", pipe[3])
            fields.setdefault("event", pipe[4])
        elif re.search(r"\[[A-Z]+\]\s+\[", raw):
            parts = re.findall(r"\[([^\]]+)\]", raw)
            if len(parts) >= 3:
                system = parts[1]
                fields.setdefault("trace_id", parts[2])
            event = re.search(r"\]\s+(\w+):", raw)
            if event:
                fields.setdefault("event", event[1])
        elif re.search(r"<\d+>1", raw):
            match = re.search(r"<\d+>1\s+\S+\s+(\S+)\s+(\S+)", raw)
            if match:
                system = match[1]
                fields.setdefault("trace_id", match[2])
        if fields.get("requestId") and not fields.get("trace_id"):
            fields["trace_id"] = fields["requestId"]
        # Shift handover has an explicit fixed delimiter schema.
        if raw.startswith("- ") and len(raw.split(" | ")) == 6:
            stamp, system, resource, category, state, subject = raw[2:].split(" | ")
            # This schema has no trace or event columns. A category must never
            # become a shared trace joining unrelated/anonymous records, nor a
            # treatment label become an operation-success claim.
            fields.pop("trace_id", None)
            fields.pop("event", None)
            fields.update(resource_id=resource, record_type=category, result=state, subject_reference=subject)
        event = str(fields.get("event", ""))
        category = {"attachment_pii_scan": "SUPPORT_ATTACHMENT", "message_pii_scan": "SUPPORT_MESSAGE", "message_read": "SUPPORT_MESSAGE", "support_ticket_read_started": "SUPPORT_MESSAGE", "support_ticket_read_completed": "SUPPORT_MESSAGE"}.get(event)
        if event == "contact_lookup_completed" and fields.get("correlation_key"):
            category = "SECONDARY_IDENTIFIER"
        if category:
            fields.setdefault("record_type", category)
        readback = any(part in event for part in ("read_completed", "lookup_completed", "query_completed", "profile_read", "record_lookup", "policy_read"))
        claim = any(part in event.lower() for part in ("delete", "sync", "restore_completed", "redact", "anonymize")) and not readback
        kind = "OPERATION_CLAIM" if claim else ("TRACE_CONTEXT" if not fields.get("resource_id") or event.endswith("started") else "OBSERVATION")
        # A completed read returning stored columns is a readback, not a worker
        # success claim. Lookup selectors and a bare 'completed' are insufficient.
        material_columns = {"email", "phone", "email_hash", "requester_email", "requester_name", "requester_phone",
                            "message_text", "message_excerpt", "audience_cohort", "metrics", "retention_until"}
        for name, value in list(fields.items()):
            if value == "null":
                fields[name] = None
        returned_columns = any(fields.get(name) not in (None, "") for name in material_columns)
        if (kind == "OBSERVATION" and event.endswith("_read_completed") and returned_columns
                and "reported_result" not in fields
                and str(fields.get("result", "")).upper() not in {"ERROR", "FAILED", "NOT_FOUND"}
                and str(fields.get("http_status", fields.get("status_code", ""))) not in {"404", "500"}):
            kind = "RECORD_READBACK"
        replica = fields.get("replica") or fields.get("pool") or (system if system and "replica" in system else None)
        fields["raw_line"] = raw
        result.observations.append(make_observation(evidence, "log", fields, f"line:{number}", system=system, replica=replica, observed_at=parse_time(timestamp[0]) if timestamp else None, raw=raw, method="log_native", fact_kind=kind))
    return result
