"""Stage 5 read-only corpus diagnostics; never writes competition output."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
import tracemalloc
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from ..evidence.catalog import EvidenceCatalog
from ..evidence.ocr import TesseractOCR
from ..identity import IdentityResolver
from ..intent import IntentClassifier
from .reconstructor import TemporalReconstructor


def counts(values):
    return dict(sorted(Counter(values).items()))


def summarize(rows):
    resources = [resource for row in rows for resource in row["result"].resources]
    by_category = defaultdict(lambda: defaultdict(Counter))
    for resource in resources:
        for dimension, state in resource.dimensions.items():
            by_category[resource.category or "UNKNOWN"][dimension][state.state] += 1
    events = [event for resource in resources for event in resource.events]
    excluded = [e for row in rows for e in row["result"].excluded_evidence]
    conflicts = [c for resource in resources for c in resource.conflicts]
    multi_instance_groups = 0
    for row in rows:
        groups = Counter((r.key.system_id, r.key.resource_id) for r in row["result"].resources)
        multi_instance_groups += sum(number > 1 for number in groups.values())
    return {
        "requests_processed_and_structurally_reconstructed": len(rows),
        "intent_counts": counts(row["intent"] for row in rows),
        "production_authorized_reconstructions": sum(row["intent"] == "DELETE" for row in rows),
        "requests_with_resources": sum(bool(row["result"].resources) for row in rows),
        "requests_with_confirmed_file_observations": sum(any(event.attributed.status in {"ATTRIBUTED", "SHARED"} and event.attributed.observation.source_format != "activity" for resource in row["result"].resources for event in resource.events) for row in rows),
        "requests_with_confirmed_file_including_unscoped": sum(any(event.attributed.status in {"ATTRIBUTED", "SHARED"} and event.attributed.observation.source_format != "activity" for resource in row["result"].resources for event in resource.events) or any(item.status in {"ATTRIBUTED", "SHARED"} and item.observation.source_format != "activity" for item in row["result"].unscoped_observations) for row in rows),
        "resource_instances_across_requests": len(resources),
        "unique_resource_keys": len({resource.key for resource in resources}),
        "dimension_states": {dimension: counts(resource.dimensions[dimension].state for resource in resources) for dimension in ("record", "treatment", "flow", "restore")},
        "state_counts_by_category": {category: {dimension: dict(sorted(counter.items())) for dimension, counter in dims.items()} for category, dims in sorted(by_category.items())},
        "applicable_unknown_states": {"record": sum(r.record_state.state == "UNKNOWN" for r in resources),
                                      "flow_DATA_FLOW_only": sum(r.flow_state.state == "UNKNOWN" for r in resources if r.category == "DATA_FLOW"),
                                      "restore_BACKUP_ARCHIVE_only": sum(r.restore_state.state == "UNKNOWN" for r in resources if r.category == "BACKUP_ARCHIVE")},
        "conflicts": counts(c.kind for c in conflicts),
        "requests_with_conflicts": [row["case_id"] for row in rows if any(r.conflicts for r in row["result"].resources)],
        "requests_without_resources": [row["case_id"] for row in rows if not row["result"].resources],
        "evidence_type_contributions": counts(event.fact.evidence_type for event in events),
        "state_support_formats": counts(event.attributed.observation.source_format for resource in resources for event in resource.events if event.observation_id in {oid for state in resource.dimensions.values() for oid in state.support_observation_ids}),
        "observed_absent_to_present_sequences": sum(len(r.recreations) for r in resources),
        "active_configurations": sum(r.flow_state.state == "ACTIVE" for r in resources),
        "disabled_configurations": sum(r.flow_state.state == "DISABLED" for r in resources),
        "restore_enabled_observations_at_cutoff": sum(r.restore_state.state == "ENABLED" for r in resources),
        "restore_blocked_observations_at_cutoff": sum(r.restore_state.state == "BLOCKED" for r in resources),
        "restore_unknown_BACKUP_ARCHIVE_only": sum(r.restore_state.state == "UNKNOWN" for r in resources if r.category == "BACKUP_ARCHIVE"),
        "replica_state_differences": sum(len(row["result"].replica_differences) for row in rows),
        "logical_resources_with_multiple_attributed_instances": multi_instance_groups,
        "replica_field_differences": sum(len(row["result"].replica_field_differences) for row in rows),
        "post_cutoff_candidate_observations_excluded": len(excluded),
        "exclusion_reasons": counts(reason for e in excluded for reason in e.reasons),
        "unattributed_candidate_observations": sum(len(row["result"].unattributed_candidate_ids) for row in rows),
        "unscoped_attributed_observations": sum(len(row["result"].unscoped_observations) for row in rows),
        "runtime_ms": sum(row["runtime_ms"] for row in rows),
        "average_request_ms": sum(row["runtime_ms"] for row in rows) / len(rows) if rows else 0,
        "worst_request_ms": max((row["runtime_ms"] for row in rows), default=0),
    }


def run(dataset, cache_dir):
    dataset = Path(dataset)
    before = {str(path.relative_to(dataset)): hashlib.sha256(path.read_bytes()).hexdigest() for path in dataset.rglob("*") if path.is_file()}
    tracemalloc.start()
    started = time.perf_counter()
    resolver = IdentityResolver.from_csv(dataset / "user_identities.csv", dataset / "user_audit_log.csv")
    ocr = TesseractOCR(cache_dir=cache_dir)
    catalog = EvidenceCatalog.from_manifest(dataset / "evidence_files.csv", dataset, identity_resolver=resolver,
        activity_path=dataset / "system_activity.csv", ocr=ocr)
    reconstructor = TemporalReconstructor(catalog)
    initialization_ms = (time.perf_counter() - started) * 1000
    classifier = IntentClassifier()  # Explicit offline diagnostic; never mock inference.
    datasets = {}
    for name, filename in (("sample", "sample_deletion_requests.csv"), ("evaluation", "deletion_requests.csv")):
        rows = []
        with (dataset / filename).open(encoding="utf-8-sig", newline="") as stream:
            for request in csv.DictReader(stream):
                intent = classifier.classify(request["request_text"])
                tick = time.perf_counter()
                identity = resolver.resolve(request["email"], as_of=request["audit_at"])
                result = reconstructor.reconstruct(identity=identity, audit_at=request["audit_at"])
                rows.append({"case_id": request["case_id"], "intent": intent.intent,
                             "audit_at": request["audit_at"], "result": result,
                             "runtime_ms": (time.perf_counter() - tick) * 1000})
        datasets[name] = rows
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    after = {str(path.relative_to(dataset)): hashlib.sha256(path.read_bytes()).hexdigest() for path in dataset.rglob("*") if path.is_file()}
    return {"datasets": datasets, "summaries": {name: summarize(rows) for name, rows in datasets.items()},
            "initialization_ms": initialization_ms, "catalog_ingestion_ms": catalog.ingestion_ms,
            "observations_projected_once": len(reconstructor.facts), "peak_python_memory_bytes": peak,
            "ocr_calls": ocr.calls, "ocr_cache_hits": ocr.cache_hits, "model_calls": 0,
            "model_tokens": None, "model_cost_usd": None, "all_dataset_hashes_unchanged": before == after}


def cite(result, oid):
    event = next((event for resource in result.resources for event in resource.events if event.observation_id == oid), None)
    if event is None:
        return oid
    observation = event.attributed.observation
    return f"{observation.evidence_id} `{observation.source_path}` `{observation.location}` (observed {event.fact.observed_at}; captured {event.fact.captured_at})"


def render_markdown(report):
    lines = ["# Stage 5 temporal reconstruction diagnostics", "", "Generated by `python -m code.temporal.diagnostics`. No policy verdicts, remediation steps or competition output are generated.", "",
             "This read-only structural diagnostic reconstructs all inputs, including non-deletion rows to inspect cutoff/coverage behavior. Production `reconstruct_request()` gates on Stage 2 and skips identity/evidence reconstruction for NOT_DELETE/UNCERTAIN. Counts are request-resource instances unless stated otherwise; repeated requests can reference the same resource. Unknown treatment/flow/restore dimensions can be inapplicable, so applicable unknown counts are reported separately. These are coverage/fact measurements, not canonical accuracy.", ""]
    for name, summary in report["summaries"].items():
        lines += [f"## {name.title()} counts", "", "```json", json.dumps(summary, indent=2), "```", ""]
    lines += ["## Runtime, memory and source integrity", "", "```json", json.dumps({key: value for key, value in report.items() if key not in {"datasets", "summaries"}}, indent=2), "```", "",
              "Timing includes identity resolution plus indexed reconstruction, excludes intent classification and initialization. Memory is the measured Python allocation peak across ingestion and reconstruction; native libraries, Tesseract processes and filesystem caches are excluded. No live intent/model provider was selected by this offline diagnostic.", ""]
    for name, rows in report["datasets"].items():
        lines += [f"## {name.title()} case coverage and uncertainty", "", "| Case | Intent | Resource instances | Unknown record states | Conflict records | Post-cutoff exclusions |", "| --- | --- | ---: | ---: | ---: | ---: |"]
        for row in rows:
            result = row["result"]
            lines.append(f"| {row['case_id']} | {row['intent']} | {len(result.resources)} | {sum(r.record_state.state == 'UNKNOWN' for r in result.resources)} | {sum(len(r.conflicts) for r in result.resources)} | {len(result.excluded_evidence)} |")
        lines += ["", f"## {name.title()} source-backed conflicts, replica differences and reappearances", ""]
        for row in rows:
            result = row["result"]
            if not result.resources:
                refs = sorted({item.evidence_id for item in result.excluded_evidence})
                lines.append(f"- `{row['case_id']}`: no supported resource at `{row['audit_at']}`; excluded candidate evidence IDs: {', '.join(refs) or 'none'}. This is not ABSENT. {result.identity.reason}")
                for item in result.excluded_evidence:
                    lines.append(f"  - Excluded `{item.evidence_id}` `{item.source_path}` `{item.location}`: {', '.join(item.reasons)}. Timestamp bounds: " + "; ".join(f"{name}={value.isoformat()}" for name, value in item.timestamp_bounds) + ".")
            for resource in result.resources:
                for conflict in resource.conflicts:
                    lines.append(f"- `{row['case_id']}` / `{resource.key}` / **{conflict.kind}**: {conflict.explanation} Sources: " + "; ".join(cite(result, oid) for oid in conflict.observation_ids))
                for sequence in resource.recreations:
                    lines.append(f"- `{row['case_id']}` / `{resource.key}`: observed ABSENT → PRESENT ({sequence.absent_at} → {sequence.present_at}); causal process **not established**. Sources: " + "; ".join(cite(result, oid) for oid in sequence.absent_observation_ids + sequence.present_observation_ids) + f". Intervening operation claims: {sequence.intervening_claim_ids or 'none'}.")
            for difference in result.replica_differences:
                lines.append(f"- `{row['case_id']}`: replica dimension difference `{difference}`.")
            for difference in result.replica_field_differences:
                lines.append(f"- `{row['case_id']}`: replica field difference `{difference.system_id}/{difference.resource_id}`, `{difference.instances}`, fields `{difference.field_paths}`, comparison `{difference.comparison}`. Sources: " + "; ".join(cite(result, oid) for oid in difference.observation_ids))
        lines += ["", f"## {name.title()} flow and restore facts", "", "| Case | System / resource / instance | Dimension / state | Observation bound | Source IDs |", "| --- | --- | --- | --- | --- |"]
        for row in rows:
            for resource in row["result"].resources:
                for dimension in ("flow", "restore"):
                    state = resource.dimensions[dimension]
                    if state.state != "UNKNOWN":
                        lines.append(f"| {row['case_id']} | {resource.key.system_id} / {resource.key.resource_id} / {resource.key.replica or 'unspecified'} | {dimension} / {state.state} | {state.observed_at} | {', '.join(state.evidence_ids)} |")
        lines.append("")
    lines += ["## Interpretation and limitations", "", "- Latest compatible direct observations establish best-supported dimensions, not guaranteed continuous state until the cutoff. Earlier claims and readbacks remain in each timeline. Equal-time contradictory states remain CONFLICTED; source order never breaks a semantic contradiction.",
              "- ABSENT requires an explicit resource-scoped readback or an explicitly complete empty scope that names the resource and has independently established attribution. Empty supplied snapshots are not automatically complete or attributable.",
              "- Replica field differences compare common explicitly returned fields; missing fields are not coerced to null. Different observation times are labeled and are not proof of simultaneous drift. A primary table missing a replica's row does not automatically establish primary absence.",
              "- Treatment labels REDACTED/ANONYMIZED describe source labels only; raw fields, nulls, identifiers, text and timestamps remain in the supporting Stage 4 observations for Stage 6. No compliance treatment is certified here.",
              "- ACTIVE is a configuration/readback fact, not inferred from old execution. ENABLED restore access is a potential restore path fact, not a deletion failure or policy violation. Reappearance after an exact absence does not establish a sync/restore cause.",
              "- OCR spelling, URI and layout uncertainty is retained. Free screenshot/document prose is not automatically translated into a resource status; unsupported dimensions remain UNKNOWN. Native corroboration can establish a state independently without rewriting OCR.",
              "- Stage 4's three unsupported sample ownership gaps remain open. The marketing screenshot/contact relationship remains ambiguous; later evidence cannot fill an earlier cutoff. Non-deletion rows are skipped by the production gate.",
              "- Unknown or ambiguous identity produces no guessed resource ownership. Non-resource documents remain available as unscoped attributed observations. All source observations remain in the catalog, including unattributed items.",
              "- No official general tie-break, snapshot completeness convention or clock-error rule is supplied. Conservative reducer choices and timestamp assumptions are documented in docs/temporal_engine.md. No sample answers or organizer-only labels were used.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--cache-dir", type=Path, default=Path(".cache/evidence"))
    parser.add_argument("--report", type=Path, default=Path("code/evaluation/temporal_diagnostics.md"))
    parser.add_argument("--timelines-jsonl", type=Path, help="Optional internal full timelines, never output.csv")
    args = parser.parse_args()
    report = run(args.dataset, args.cache_dir)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(render_markdown(report), encoding="utf-8")
    if args.timelines_jsonl:
        args.timelines_jsonl.parent.mkdir(parents=True, exist_ok=True)
        with args.timelines_jsonl.open("w", encoding="utf-8") as stream:
            for name, rows in report["datasets"].items():
                for row in rows:
                    value = {"dataset": name, "case_id": row["case_id"], "intent": row["intent"], "reconstruction": asdict(row["result"])}
                    stream.write(json.dumps(value, ensure_ascii=False, default=lambda obj: obj.isoformat() if isinstance(obj, datetime) else str(obj)) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "datasets"}, indent=2))


if __name__ == "__main__":
    main()
