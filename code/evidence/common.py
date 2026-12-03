"""Exact token extraction and explicit schema conventions shared by parsers."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from .models import EvidenceFile, Identifier, Observation, Relationship

EMAIL = re.compile(r"(?<![\w.+-])[\w.!#$%&'*+/=?^`{|}~-]+@[\w-]+(?:\.[\w-]+)+(?![\w.-])")
USER = re.compile(r"(?<![\w])user_[A-Za-z0-9]+(?![\w])")
RESOURCE = re.compile(r"(?<![\w])(?:account|analytics|audit_record|backup|cache|data_flow|email_delivery|export|legal|marketing|object|search|support|tombstone)_[A-Za-z0-9]+(?![\w])")
PHONE = re.compile(r"(?<![\w])\+\d[\d ()-]{6,}\d(?![\w])")
ISO_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})")
SYSTEM = re.compile(r"\b(?:account_service|analytics_platform|backup_service|export_service|identity_service|integration_service|legal_service|marketing_platform|search_service|security_service|support_platform|cache_service|email_delivery_service|object_storage|object_store|account_failover_replica|support_replica)\b")

# Schema-to-category mappings, never user/case/resource-specific.
COLLECTIONS = {
    "backup_catalog": ("backup_service", "BACKUP_ARCHIVE"),
    "connector_configurations": ("integration_service", "DATA_FLOW"),
    "customer_analytics_reports": ("analytics_platform", "ANALYTICS_PROFILE"),
    "customer_export_jobs": ("export_service", "USER_EXPORT"),
    "retained_order_records": ("legal_service", "LEGAL_HOLD_RECORD"),
    "support_conversations": ("support_platform", "SUPPORT_MESSAGE"),
    "ticket_attachments": ("support_platform", "SUPPORT_ATTACHMENT"),
    "customer_profiles": ("account_service", "USER_PROFILE"),
    "profile_lookups": ("account_service", "USER_PROFILE"),
    "search_documents_primary": ("search_service", "SEARCH_INDEX_ENTRY"),
    "customer_search_documents": ("search_service", "SEARCH_INDEX_ENTRY"),
    "search_documents": ("search_service", "SEARCH_INDEX_ENTRY"),
    "index_queries": ("search_service", "SEARCH_INDEX_ENTRY"),
    "customer_analytics_profiles": ("analytics_platform", "ANALYTICS_PROFILE"),
    "analytics_profiles": ("analytics_platform", "ANALYTICS_PROFILE"),
    "customer_exports": ("export_service", "USER_EXPORT"),
    "export_jobs": ("export_service", "USER_EXPORT"),
    "connector_subscriptions": ("integration_service", "DATA_FLOW"),
    "connectors": ("integration_service", "DATA_FLOW"),
    "backup_restore_entries": ("backup_service", "BACKUP_ARCHIVE"),
    "archives": ("backup_service", "BACKUP_ARCHIVE"),
    "restore_policies": ("backup_service", "BACKUP_ARCHIVE"),
    "security_audit_records": ("security_service", "SECURITY_AUDIT_LOG"),
    "security_audit_events": ("security_service", "SECURITY_AUDIT_LOG"),
    "audit_records": ("security_service", "SECURITY_AUDIT_LOG"),
    "support_records": ("support_platform", "SUPPORT_MESSAGE"),
    "support_messages": ("support_platform", "SUPPORT_MESSAGE"),
    "support_tickets": ("support_platform", "SUPPORT_MESSAGE"),
    "tickets": ("support_platform", "SUPPORT_MESSAGE"),
    "support_attachments": ("support_platform", "SUPPORT_ATTACHMENT"),
    "attachments": ("support_platform", "SUPPORT_ATTACHMENT"),
    "deleted_customer_references": ("identity_service", "ACCOUNT_TOMBSTONE"),
    "legal_holds": ("legal_service", "LEGAL_HOLD_RECORD"),
    "marketing_profiles": ("marketing_platform", "MARKETING_PROFILE"),
    "product_telemetry": ("analytics_platform", "PRODUCT_TELEMETRY"),
    "email_delivery_logs": ("email_delivery_service", "EMAIL_DELIVERY_LOG"),
}


def parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.astimezone(timezone.utc) if parsed.tzinfo else None


def tokens(text: str, field: str = "text", role: str = "mention") -> tuple[Identifier, ...]:
    found = [Identifier("email", m.group(), field, role) for m in EMAIL.finditer(text)]
    found += [Identifier("user_id", m.group(), field, role) for m in USER.finditer(text)
              if m.group() != "user_id"]
    found += [Identifier("phone", m.group(), field, role) for m in PHONE.finditer(text)]
    for match in re.finditer(r"\b(?:user_id|owner_user_id|subject_reference|customer_reference)\s*[:=]\s*[\"']?([\w.-]+)", text):
        value = match[1]
        if not EMAIL.match(text[match.start(1):]) and not re.fullmatch(r"[0-9a-fA-F]{64}", value):
            found.append(Identifier("user_id", value, field, role))
    return tuple(found)


def resource_tokens(text):
    """Known schema tokens or explicitly labeled opaque IDs; never nearby guesses."""
    labeled = re.findall(r"\bresource_id\s*[:=]\s*[\"']?([\w.-]+)", text)
    return tuple(sorted(set(RESOURCE.findall(text)) | set(labeled)))


def extract_identifiers(fields: Any, prefix: str = "") -> tuple[Identifier, ...]:
    found: list[Identifier] = []
    if isinstance(fields, list):
        for i, value in enumerate(fields):
            if isinstance(value, str) and ("participants" in prefix or "subject_user_ids" in prefix):
                found.extend(tokens(value, f"{prefix}[{i}]", "participant"))
            else:
                found.extend(extract_identifiers(value, f"{prefix}[{i}]"))
    elif isinstance(fields, dict):
        for key, value in fields.items():
            location = f"{prefix}.{key}" if prefix else key
            if isinstance(value, (dict, list)):
                found.extend(extract_identifiers(value, location))
                continue
            if not isinstance(value, str) or value.lower() in {"null", "none", ""}:
                continue
            key = key.lower()
            if key in {"user_id", "subject_reference", "subject_ref", "subject_key", "customer_reference", "customer_ref", "owner_user_id", "uploaded_by", "lookup_value", "lookup_key", "correlation_key", "subject_selector"}:
                found.extend(tokens(value, location, "lookup" if "lookup" in key or key == "correlation_key" else "subject"))
                if key in {"user_id", "owner_user_id", "subject_reference", "subject_ref", "subject_key", "customer_reference", "customer_ref"} and re.fullmatch(r"[\w.-]+", value) and not re.fullmatch(r"[0-9a-fA-F]{64}", value):
                    found.append(Identifier("user_id", value, location, "subject"))
                if re.fullmatch(r"[0-9a-fA-F]{64}", value):
                    found.append(Identifier("email_hash", value, location, "lookup"))
            elif key == "matched_value" and fields.get("detector") == "direct_identifier":
                found.extend(tokens(value, location, "subject"))
            elif key in {"email_hash", "customer_email_hash", "subject_email_hash"}:
                found.append(Identifier("email_hash", value, location))
            elif key in {"phone", "customer_phone", "owner_phone", "requester_phone"}:
                found.append(Identifier("phone", value, location))
            elif key in {"email", "customer_email", "owner_email", "requester_email", "recipient_email"}:
                found.extend(tokens(value, location, "subject"))
            elif key in {"participants", "subject_user_ids"}:
                found.extend(tokens(value, location, "participant"))
            else:
                found.extend(tokens(value, location, "mention"))
    if "participants" in prefix or "subject_user_ids" in prefix:
        found = [Identifier(item.kind, item.value, item.field, "participant") for item in found]
    return tuple(sorted(set(found), key=lambda item: (item.kind, item.value, item.field, item.role)))


def make_observation(
    evidence: EvidenceFile, source_format: str, fields: dict[str, Any], location: str,
    *, system: str | None = None, collection: str | None = None,
    replica: str | None = None, observed_at: datetime | None = None,
    raw: str | None = None, method: str = "native", fact_kind: str = "OBSERVATION",
    identifiers: tuple[Identifier, ...] | None = None,
    uncertainties: tuple[str, ...] = (),
) -> Observation:
    operation = str(fields.get("operation") or fields.get("event_type") or "").upper()
    if fact_kind == "OBSERVATION" and ("reported_result" in fields or operation in {"DELETE_RECORD", "REDACT_RECORD", "ANONYMIZE_RECORD", "SYNC_RECORD", "RESTORE_BACKUP", "DISABLE_DATA_FLOW", "BLOCK_RESTORE"}):
        fact_kind = "OPERATION_CLAIM"
    system = fields.get("system") or fields.get("origin_system") or fields.get("data_store") or system
    collection = fields.get("collection_name") or fields.get("collection") or collection
    mapping = COLLECTIONS.get(collection or "", (None, None))
    system = system or mapping[0]
    if not system:
        system = {"account_admin_portal": "account_service", "search_index_admin": "search_service", "integration_admin": "integration_service", "account_history_service": "account_history_service"}.get(evidence.origin, evidence.origin)
    category = fields.get("record_type") or fields.get("data_category") or mapping[1]
    # Normalize replica system IDs to their canonical parent system so that
    # replica observations carry consistent system and category labels.
    REPLICA_SYSTEMS = {
        "support_replica": "support_platform",
        "account_failover_replica": "account_service",
    }
    if system in REPLICA_SYSTEMS:
        replica = replica or system
        system = REPLICA_SYSTEMS[system]
    # Native system schemas sometimes name a generic collection 'profiles'.
    if not category and (fact_kind != "OPERATION_CLAIM" or system != "support_platform"):
        category = {"account_service": "USER_PROFILE", "analytics_platform": "ANALYTICS_PROFILE", "search_service": "SEARCH_INDEX_ENTRY", "backup_service": "BACKUP_ARCHIVE", "integration_service": "DATA_FLOW", "security_service": "SECURITY_AUDIT_LOG", "export_service": "USER_EXPORT", "identity_service": "ACCOUNT_TOMBSTONE", "support_platform": "SUPPORT_MESSAGE"}.get(system)
    if not category:
        category = {"marketing_platform": "MARKETING_PROFILE", "cache_service": "CACHE_ENTRY", "email_delivery_service": "EMAIL_DELIVERY_LOG"}.get(system)
    if system == "support_platform" and (source_format in {"pdf", ".pdf"} or "attachment" in str(fields.get("text", "")).lower() or "attachment" in str(fields.get("raw_line", "")).lower() or "attachment" in str(getattr(evidence, "file_path", "")).lower()):
        category = "SUPPORT_ATTACHMENT"
    relationships = []
    for key in ("parent_resource_id", "source_resource_id", "target_resource_id"):
        if isinstance(fields.get(key), str):
            relationships.append(Relationship(key, fields[key], fields.get(key.replace("resource_id", "system"))))
    # Capture and record event time remain separate; updated_at is preserved in fields.
    event = observed_at
    for key in ("observed_at", "recorded_at", "event_time", "captured_at", "timestamp"):
        event = parse_time(fields.get(key)) or event
        if parse_time(fields.get(key)):
            break
    content = raw if raw is not None else json.dumps(fields, ensure_ascii=False, sort_keys=True)
    oid = hashlib.sha256(f"{evidence.file_id}\0{location}\0{content}".encode()).hexdigest()
    return Observation(
        oid, evidence.file_id, evidence.file_path, source_format, system,
        fields.get("resource_id"), category,
        extract_identifiers(fields) if identifiers is None else identifiers,
        fields, content, explicit_state(fields, fact_kind), event,
        evidence.captured_at, replica, tuple(relationships), location, method,
        fact_kind, uncertainties,
    )


def explicit_state(fields: dict[str, Any], fact_kind: str) -> str | None:
    if fact_kind in {"OPERATION_CLAIM", "TRACE_CONTEXT", "DOCUMENT", "SCOPE"}:
        return None
    for key in ("state", "result", "account_status"):
        if isinstance(fields.get(key), str):
            return fields[key]  # Retain source spelling; no policy interpretation.
    if fields.get("status_code") == 404 or str(fields.get("http_status")) == "404":
        return "NOT_FOUND"
    if "rows" in fields and str(fields["rows"]) in {"0", "1"}:
        return "NOT_FOUND" if str(fields["rows"]) == "0" else "FOUND"
    return None
