"""Traverse heterogeneous JSON, retaining exact resource and scope paths."""
from __future__ import annotations

from dataclasses import replace

import json
from pathlib import Path
from typing import Any

from .common import COLLECTIONS, make_observation, parse_time
from .models import EvidenceFile, ParseResult


def parse_json(path: Path, evidence: EvidenceFile) -> ParseResult:
    result = ParseResult(evidence)
    try:
        root = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, UnicodeError) as exc:
        result.status = "FAILED"
        result.limitations.append(f"JSON read failed: {exc}")
        return result

    def walk(value: Any, location: str, system=None, collection=None, observed_at=None, replica=None, time_context=()):
        if isinstance(value, dict):
            time_context = time_context + tuple((key, f"{location}.{key}", value[key]) for key in ("observed_at", "recorded_at", "captured_at", "exported_at", "available_at", "received_at") if key in value)
            system = value.get("system") or value.get("data_store") or value.get("origin_system") or system
            collection = value.get("collection") or value.get("collection_name") or collection
            replica = value.get("replica") or value.get("environment") or replica
            observed_at = parse_time(value.get("observed_at")) or parse_time(value.get("recorded_at")) or parse_time(value.get("captured_at")) or parse_time(value.get("exported_at")) or observed_at
            if isinstance(value.get("resource_id"), str):
                result.observations.append(replace(make_observation(evidence, "json", value, location, system=system, collection=collection, replica=replica, observed_at=observed_at, method="json_native"), time_context=time_context))
            for key, child in value.items():
                child_system = key if location.endswith(".service_exports") else system
                child_collection = key if key in COLLECTIONS else collection
                if isinstance(child, list) and not child:
                    result.observations.append(replace(make_observation(evidence, "json", {"collection": collection or key, "records": []}, f"{location}.{key}", system=system, replica=replica, observed_at=observed_at, fact_kind="SCOPE", method="json_native"), time_context=time_context))
                walk(child, f"{location}.{key}", child_system, child_collection, observed_at, replica, time_context)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, f"{location}[{index}]", system, collection, observed_at, replica, time_context)

    walk(root, "$")
    result.metadata["root_type"] = type(root).__name__
    if not result.observations:
        result.status = "LIMITED"
        result.limitations.append("Valid JSON contains no recognized resource IDs or collection scopes; retain source for review.")
    return result
