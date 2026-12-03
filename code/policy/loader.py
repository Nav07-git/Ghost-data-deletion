"""Validate the actual four-column policy contract, without invented selectors."""
from __future__ import annotations

import csv
from pathlib import Path

from .models import PolicyRule

# Recognized official semantics, keyed by category rather than case or rule ID.
# A changed condition must be implemented explicitly, never silently ignored.
SEMANTICS = {
    "USER_PROFILE": "Always",
    "SECONDARY_IDENTIFIER": "Always",
    "SEARCH_INDEX_ENTRY": "Always",
    "CACHE_ENTRY": "Always",
    "SUPPORT_MESSAGE": "Conversation contains shared customer, agent, or order context that must be retained",
    "SUPPORT_ATTACHMENT": "Attachment belongs only to the deletion subject",
    "ANALYTICS_PROFILE": "Record is still attributable to a user",
    "PRODUCT_TELEMETRY": "Record is still attributable to a user",
    "USER_EXPORT": "Always",
    "MARKETING_PROFILE": "Always",
    "EMAIL_DELIVERY_LOG": "Log contains a user email address",
    "SECURITY_AUDIT_LOG": "Record is within the supplied retention period",
    "LEGAL_HOLD_RECORD": "A supplied legal hold is active",
    "BACKUP_ARCHIVE": "Restore access can be blocked",
    "ACCOUNT_TOMBSTONE": "Account is deleted and only a stable internal user_id is needed to preserve references to retained records",
}


def normalize_condition(value):
    return " ".join(value.split()).casefold()


def validate_rules(rules):
    seen_ids, seen_categories = set(), set()
    for rule in rules:
        if not all(isinstance(value, str) and value.strip() for value in (rule.rule_id, rule.data_category, rule.condition, rule.required_action)):
            raise ValueError("Policy rows require four nonempty strings")
        if rule.rule_id in seen_ids:
            raise ValueError(f"Duplicate rule identifier: {rule.rule_id}")
        seen_ids.add(rule.rule_id)
        if rule.data_category not in SEMANTICS:
            raise ValueError(f"Unsupported policy category: {rule.data_category}")
        condition = SEMANTICS[rule.data_category]
        if rule.required_action not in {"DELETE", "REDACT", "ANONYMIZE", "RETAIN"}:
            raise ValueError(f"Unsupported action: {rule.required_action}")
        if normalize_condition(rule.condition) not in {"always", normalize_condition(condition)}:
            raise ValueError(f"Unimplemented condition for {rule.data_category}: {rule.condition}")
        if rule.data_category in seen_categories:
            raise ValueError(f"Overlapping rules for {rule.data_category}; official policy defines no precedence")
        seen_categories.add(rule.data_category)
    if not rules:
        raise ValueError("Policy file contains no rules")
    return tuple(sorted(rules, key=lambda rule: rule.rule_id))


def load_rules(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["rule_id", "data_category", "condition", "required_action"]:
            raise ValueError("Expected rule_id,data_category,condition,required_action")
        rows = []
        for number, row in enumerate(reader, 2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Malformed policy CSV row {number}")
            rows.append(PolicyRule(**{key: value.strip() for key, value in row.items()}))
    return validate_rules(rows)
