"""Reproducible Stage 4 ingestion, attribution, coverage and timing report."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
import tracemalloc
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from ..identity import IdentityResolver
from .catalog import EvidenceCatalog
from .ocr import TesseractOCR
from .acceptance_review import gap_review, render_gap_review
from .common import RESOURCE, ISO_TIME, tokens


def request_coverage(catalog, resolver, path):
    started = time.perf_counter()
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for request in csv.DictReader(stream):
            identity = resolver.resolve(request["email"], as_of=request["audit_at"])
            matches = catalog.observations_for_identity(identity, request["audit_at"])
            file_matches = [match for match in matches if match.observation.source_format != "activity"]
            rows.append({"case_id": request["case_id"], "matches": len(matches), "file_matches": sum(match.status in {"ATTRIBUTED", "SHARED"} for match in file_matches), "candidate_file_matches": len(file_matches), "ambiguous": sum(match.status == "AMBIGUOUS" for match in matches)})
    elapsed = (time.perf_counter() - started) * 1000
    return {"requests": len(rows), "with_file_evidence": sum(row["file_matches"] > 0 for row in rows), "with_candidate_file_evidence": sum(row["candidate_file_matches"] > 0 for row in rows), "with_any_evidence": sum(row["matches"] > 0 for row in rows), "no_file_evidence": [row["case_id"] for row in rows if not row["file_matches"]], "ambiguous_only_file_evidence": [row["case_id"] for row in rows if row["candidate_file_matches"] and not row["file_matches"]], "runtime_ms": elapsed, "average_lookup_ms": elapsed / len(rows) if rows else None}


def run(dataset: Path, *, cache_dir: Path | None = None):
    tracemalloc.start()
    resolver = IdentityResolver.from_csv(dataset / "user_identities.csv", dataset / "user_audit_log.csv")
    ocr = TesseractOCR(cache_dir=cache_dir)
    catalog = EvidenceCatalog.from_manifest(dataset / "evidence_files.csv", dataset, identity_resolver=resolver, activity_path=dataset / "system_activity.csv", ocr=ocr)
    cutoff = max(item.captured_at for item in catalog.observations)
    counts = Counter({"ATTRIBUTED": 0, "AMBIGUOUS": 0, "SHARED": 0, "UNATTRIBUTED": 0})
    for index, observation in enumerate(catalog.observations):
        match = catalog.index.attribute(index, resolver, cutoff)
        counts[match.status] += 1
    coverage = {name: request_coverage(catalog, resolver, dataset / filename) for name, filename in [("sample", "sample_deletion_requests.csv"), ("evaluation", "deletion_requests.csv")]}
    gap_findings = {name: gap_review(catalog, resolver, dataset / filename) for name, filename in [("sample", "sample_deletion_requests.csv"), ("evaluation", "deletion_requests.csv")]}
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    manifest_results = [result for result in catalog.results if result.evidence.file_id != "system_activity"]
    after_unchanged = all(result.content_hash == hashlib.sha256((dataset / result.evidence.file_path).read_bytes()).hexdigest() for result in manifest_results if result.content_hash)
    report = {
        "inventory": dict(sorted(Counter(Path(result.evidence.file_path).suffix for result in manifest_results).items())),
        "files_by_status": dict(Counter(result.status for result in manifest_results)),
        "observations_by_format": dict(Counter(item.source_format for item in catalog.observations)),
        "observations_by_system": dict(sorted(Counter(item.source_system or "UNKNOWN" for item in catalog.observations).items())),
        "observations_by_category": dict(sorted(Counter(item.category or "UNKNOWN" for item in catalog.observations).items())),
        "attribution": dict(counts),
        "replica_observations": sum(item.replica is not None for item in catalog.observations),
        "explicit_replica_table_observations": sum(bool(item.replica and "replica" in item.replica) for item in catalog.observations),
        "restore_configuration_observations": sum("restore_allowed" in item.fields or (isinstance(item.fields.get("record"), dict) and "restore_allowed" in item.fields["record"]) for item in catalog.observations),
        "activity_observations": sum(item.source_format == "activity" for item in catalog.observations),
        "activity_with_matching_resource_evidence": sum(item.source_format == "activity" and len(catalog.index.by_resource.get(item.resource_key, ())) > 1 for item in catalog.observations if item.resource_id),
        "coverage": coverage,
        "gap_findings": gap_findings,
        "ocr_review": [{"file_id": result.evidence.file_id, "path": result.evidence.file_path, "panel_gutter_x": result.metadata.get("panel_gutter_x"), "primary_words": len(result.metadata.get("words", [])), "supplemental_words": len(result.metadata.get("supplemental_words", [])), "structured_panel_owners": [{"resource_id": item.resource_id, "owner_label": item.fields["owner_label"], "owner_value": item.fields["owner_value"], "location": item.location, "uncertainties": list(item.uncertainties)} for item in result.observations if item.location.startswith("panel:")], "low_confidence_critical_primary_tokens": [{"text": word["text"], "confidence": word["confidence"], "bbox": word["bbox"]} for word in result.metadata.get("words", []) if word["confidence"] is not None and word["confidence"] < .8 and (tokens(word["text"]) or RESOURCE.search(word["text"]) or ISO_TIME.search(word["text"]))]} for result in manifest_results if Path(result.evidence.file_path).suffix.lower() == ".png"],
        "ingestion_ms": catalog.ingestion_ms,
        "indexing_ms": catalog.indexing_ms,
        "peak_python_memory_bytes": peak,
        "ocr_calls": ocr.calls,
        "ocr_cache_hits": ocr.cache_hits,
        "model_calls": 0,
        "model_tokens": None,
        "model_cost_usd": None,
        "evidence_files_unchanged": after_unchanged,
        "files": [{"file_id": result.evidence.file_id, "path": result.evidence.file_path, "status": result.status, "observations": len(result.observations), "limitations": result.limitations, "pages": [{"page_number": page["page_number"], "methods": page["methods"], "tables": len(page["tables"]), "limitations": page["limitations"]} for page in result.metadata.get("pages", [])]} for result in manifest_results],
    }
    return report


def render_markdown(report):
    lines = ["# Stage 4 evidence diagnostics", "", "Generated by `python -m code.evidence.diagnostics`. Counts describe extraction and attribution, not compliance accuracy.", "", "## Inventory and extraction", "", "| Format | Files | Observations |", "| --- | ---: | ---: |"]
    for extension, count in report["inventory"].items():
        lines.append(f"| {extension} | {count} | {report['observations_by_format'].get(extension[1:], 0)} |")
    lines += ["", "File status counts: " + json.dumps(report["files_by_status"], sort_keys=True), "", "## Attribution and source coverage", "", "```json", json.dumps({key: report[key] for key in ("attribution", "observations_by_system", "observations_by_category", "replica_observations", "explicit_replica_table_observations", "restore_configuration_observations", "activity_observations", "activity_with_matching_resource_evidence", "coverage")}, indent=2), "```", "", "## Measured performance and usage", "", "```json", json.dumps({key: report[key] for key in ("ingestion_ms", "indexing_ms", "peak_python_memory_bytes", "ocr_calls", "ocr_cache_hits", "model_calls", "model_tokens", "model_cost_usd", "evidence_files_unchanged")}, indent=2), "```", "", "Python memory uses tracemalloc and excludes memory allocated inside native libraries and external Tesseract processes. Timing includes local OCR/cache behavior shown above. No external model was selected or invoked.", "", "## File-by-file accounting", "", "| ID | Path | Status | Observations | Limitations |", "| --- | --- | --- | ---: | --- |"]
    for item in report["files"]:
        issues = "; ".join(item["limitations"]).replace("|", "\\|").replace("\n", " ") or "None"
        lines.append(f"| {item['file_id']} | {item['path']} | {item['status']} | {item['observations']} | {issues} |")
    lines += ["", "## PDF page methods", "", "| File | Page | Methods | Tables | Limitations |", "| --- | ---: | --- | ---: | --- |"]
    for item in report["files"]:
        for page in item["pages"]:
            lines.append(f"| {item['path']} | {page['page_number']} | {', '.join(page['methods'])} | {page['tables']} | {'; '.join(page['limitations']) or 'None'} |")
    lines += ["", "## Limitations", "", "- OCR spelling and layout associations remain reviewable evidence, not guaranteed exact identifiers. Low-confidence text is flagged; fuzzy repair is prohibited.", "- Empty SQL/JSON collections are scope observations and never imply global or user-specific absence.", "- Unattributed records include anonymized data, operational noise, decoys, and records without admissible ownership proof. Their raw contents remain available.", "- Activity and operation results remain claims. Temporal filtering excludes later capture and observation times; no final resource-state reduction is performed.", "- Native PDF tables retain split date/time cells exactly. Missing punctuation or incomplete timestamps are not invented.", "- Model fallback is optional, explicitly injected, schema validated, cached and metered; model interpretations retain review limitations."]
    lines += ["", *render_gap_review(report["gap_findings"]), "", "## OCR acceptance measurements", "", "| File | Primary / supplemental words | Bordered pane detected | Structured ownership observations | Critical primary tokens requiring review |", "| --- | ---: | --- | ---: | --- |"]
    for item in report["ocr_review"]:
        flagged = "; ".join(f"{token['text']} ({token['confidence']:.2f})" for token in item["low_confidence_critical_primary_tokens"]) or "None detected by token-confidence checks"
        lines.append(f"| {item['path']} | {item['primary_words']} / {item['supplemental_words']} | {item['panel_gutter_x'] is not None} | {len(item['structured_panel_owners'])} | {flagged} |")
    review_notes = Path(__file__).resolve().parents[2] / "docs/evidence_acceptance_review.md"
    if review_notes.is_file():
        lines += ["", review_notes.read_text(encoding="utf-8")]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--cache-dir", type=Path, default=Path(".cache/evidence"))
    parser.add_argument("--report", type=Path, default=Path("code/evaluation/evidence_diagnostics.md"))
    args = parser.parse_args()
    report = run(args.dataset, cache_dir=args.cache_dir)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key not in {"files", "gap_findings", "ocr_review"}}, indent=2))


if __name__ == "__main__":
    main()
