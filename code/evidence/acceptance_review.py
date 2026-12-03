"""Audit coverage gaps using source facts only; never read sample_output.csv."""
from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

from ..identity import normalize_identifier
from ..intent import IntentClassifier


def gap_review(catalog, resolver, requests_path):
    intent_classifier = IntentClassifier()
    source_texts = {}
    dataset_root = Path(requests_path).parent
    for result in catalog.results:
        if result.evidence.file_id == "system_activity":
            continue
        path = dataset_root / result.evidence.file_path
        if path.suffix.lower() in {".sql", ".json", ".log", ".txt"}:
            text = path.read_text(encoding="utf-8-sig")
        elif path.suffix.lower() == ".pdf":
            text = "\n".join(page["text"] for page in result.metadata.get("pages", []))
        else:
            text = "\n".join(word["text"] for word in result.metadata.get("words", []) + result.metadata.get("supplemental_words", []))
        source_texts[result.evidence.file_id] = text.casefold()
    activity_rows = [observation for observation in catalog.observations if observation.source_format == "activity"]
    rows = []
    with Path(requests_path).open(encoding="utf-8-sig", newline="") as stream:
        for request in csv.DictReader(stream):
            identity = resolver.resolve(request["email"], as_of=request["audit_at"])
            matches = catalog.observations_for_identity(identity, request["audit_at"])
            if any(match.observation.source_format != "activity" and match.status in {"ATTRIBUTED", "SHARED"} for match in matches):
                continue
            ambiguous_matches = [match for match in matches if match.observation.source_format != "activity" and match.status == "AMBIGUOUS"]
            keys = {(alias.alias_type, alias.normalized_value) for alias in identity.aliases if alias.alias_type != "name"}
            if identity.user_id:
                keys.add(("user_id", identity.user_id))
            # Include source mentions for diagnosis, while keeping them distinct
            # from supported subject/ownership matches used by the actual index.
            hits = []
            for observation in catalog.observations:
                identified = [identifier for identifier in observation.identifiers if (identifier.kind, normalize_identifier(identifier.kind, identifier.value)) in keys]
                if identified:
                    hits.append({"evidence_id": observation.evidence_id, "path": observation.source_path, "location": observation.location, "resource_id": observation.resource_id, "source_system": observation.source_system, "captured_at": observation.captured_at.isoformat(), "observed_at": observation.observed_at.isoformat() if observation.observed_at else None, "admissible": observation.admissible(identity.as_of), "roles": sorted({item.role for item in identified})})
            eligible = [hit for hit in hits if hit["admissible"]]
            raw_source_hits = []
            for evidence_id, text in source_texts.items():
                if any(re.search(r"(?<![\w@.+-])" + re.escape(value.casefold()) + r"(?![\w@.+-])", text) for kind, value in keys if value):
                    raw_source_hits.append(evidence_id)
            resources = {(hit["source_system"], hit["resource_id"]) for hit in hits if hit["resource_id"]}
            related_activities = [{"activity_id": item.evidence_id, "resource_id": item.resource_id, "event_time": item.observed_at.isoformat() if item.observed_at else None, "admissible": item.admissible(identity.as_of), "event_type": item.fields.get("event_type"), "details": item.fields.get("details")} for item in activity_rows if (item.source_system, item.resource_id) in resources]
            if ambiguous_matches:
                cause = "AMBIGUOUS_OWNERSHIP_RELATIONSHIP"
            elif not hits and raw_source_hits:
                cause = "PARSER_OR_IDENTIFIER_EXTRACTION_LIMITATION"
            elif not hits:
                cause = "NO_SUBJECT_EVIDENCE_OR_OWNERSHIP_LINK"
            elif not eligible:
                cause = "POST_CUTOFF_SUBJECT_EVIDENCE_ONLY"
            else:
                cause = "MENTION_INDEX_OR_RELATIONSHIP_REVIEW_REQUIRED"
            ambiguous_evidence = [{"evidence_id": match.observation.evidence_id, "location": match.observation.location, "resource_id": match.observation.resource_id, "uncertainties": list(match.uncertainties), "unverified_identifiers": [item.value for item in match.basis if item.kind == "unverified_subject_identifier"]} for match in ambiguous_matches]
            rows.append({"case_id": request["case_id"], "request_email": request["email"], "user_id": identity.user_id, "audit_at": request["audit_at"], "requested_at": request["requested_at"], "request_text": request["request_text"], "intent": intent_classifier.classify(request["request_text"]).intent, "cause": cause, "hits": hits, "ambiguous_evidence": ambiguous_evidence, "raw_source_hits": raw_source_hits, "related_activities_for_review_only": related_activities, "identity_source_ids": sorted({source.source_id for alias in identity.aliases for source in alias.sources}), "typed_aliases": sorted(keys)})
    return rows


def render_gap_review(review):
    lines = ["## Acceptance review: individual coverage gaps", "", "This review uses request identities, audit records, source observations and activities. Published sample outcomes were not read as ownership facts.", ""]
    for dataset, rows in review.items():
        lines += [f"### {dataset}", "", "| Case | Stable user | Audit cutoff | Root cause | Evidence references |", "| --- | --- | --- | --- | --- |"]
        for row in rows:
            references = "; ".join(f"{hit['evidence_id']} {hit['location']} ({hit['resource_id'] or 'no resource'}; {'admissible' if hit['admissible'] else 'after cutoff'})" for hit in row["hits"]) or "No exact typed subject identifier in extracted evidence or activities; no explicit ownership path."
            if row["ambiguous_evidence"]:
                references += "; " + "; ".join(f"{item['evidence_id']} {item['location']} ({item['resource_id']}; unverified subjects: {', '.join(item['unverified_identifiers'])})" for item in row["ambiguous_evidence"])
            lines.append(f"| {row['case_id']} | {row['user_id']} | {row['audit_at']} | {row['cause']} | {references} |")
        lines += ["", "Root-cause counts: " + str(dict(Counter(row["cause"] for row in rows))), ""]
        for row in rows:
            lines += [f"- `{row['case_id']}`: `{row['request_email']}`; intent `{row['intent']}`. Identity sources: {', '.join(row['identity_source_ids'])}. Request: {row['request_text']}"]
            lines += [f"  Raw-source literal matches: {', '.join(row['raw_source_hits']) or 'none'}. Related resource activities (review only, not subject links): " + ("; ".join(f"{item['activity_id']} / {item['resource_id']} / {item['event_time']} / {item['event_type']}" for item in row['related_activities_for_review_only']) or "none with a supported resource anchor") + "."]
    lines += ["", "An activity record sharing a resource ID with a later identity-bearing observation does not establish that user's ownership at an earlier cutoff. Empty tables, anonymous rows, names, and numeric suffixes supply no missing subject link."]
    return lines
