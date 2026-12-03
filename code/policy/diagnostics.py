"""Production-gated Stage 6 diagnostics, with no final classification or steps."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
import tracemalloc
from collections import Counter, defaultdict
from pathlib import Path

from ..evidence.catalog import EvidenceCatalog
from ..evidence.ocr import TesseractOCR
from ..identity import IdentityResolver
from ..intent import IntentClassifier
from ..temporal import TemporalReconstructor
from .evaluator import PolicyEngine


def counts(values):
    return dict(sorted(Counter(values).items()))


def summarize(rows, rules):
    evaluations = [row["evaluation"] for row in rows]
    findings = [finding for result in evaluations for finding in result.findings]
    resources = [resource for result in evaluations if result.reconstruction for resource in result.reconstruction.resources]
    rule_coverage = {}
    for rule in rules:
        selected = [finding for finding in findings if rule.rule_id in finding.rule_ids]
        rule_coverage[rule.rule_id] = {
            "category": rule.data_category, "action": rule.required_action,
            "matched_resource_instances": len({(f.case_id, f.resource.key) for f in selected if f.resource}),
            "findings_by_operation": counts(f.required_operation for f in selected),
            "outcomes": counts(f.outcome for f in selected),
        }
    return {
        "requests_seen": len(rows),
        "intent_counts": counts(result.intent.intent for result in evaluations),
        "authorized_requests_evaluated": sum(result.intent.intent == "DELETE" for result in evaluations),
        "skipped_case_ids": [result.case_id for result in evaluations if result.intent.intent != "DELETE"],
        "resource_instances": len(resources), "findings": len(findings),
        "outcomes": counts(f.outcome for f in findings),
        "operations": counts(f.required_operation or "UNRESOLVED" for f in findings),
        "outcomes_by_operation": {op: counts(f.outcome for f in findings if (f.required_operation or "UNRESOLVED") == op) for op in sorted({f.required_operation or "UNRESOLVED" for f in findings})},
        "rule_coverage": rule_coverage,
        "resource_categories": counts(r.category or "UNKNOWN" for r in resources),
        "unmatched_resource_instances": sum(f.reason_code == "UNMATCHED_OR_CONFLICTING_CATEGORY" for f in findings),
        "multiply_matched_resources": 0,
        "conflicting_policy_applications": 0,
        "rule_overlap_handling": "Rejected at load time; no official precedence is defined.",
        "reasons": counts(f.reason_code for f in findings),
        "retention_findings": counts(f.outcome for f in findings if f.required_operation == "RETAIN"),
        "retention_conditions_unresolved_or_expired": counts(f.reason_code for f in findings if f.required_operation == "RETAIN" and f.outcome == "INDETERMINATE"),
        "active_flow_findings": counts(f.outcome for f in findings if f.required_operation == "DISABLE_DATA_FLOW"),
        "restore_findings": counts(f.outcome for f in findings if f.required_operation == "BLOCK_RESTORE"),
        "indeterminate_requests": [result.case_id for result in evaluations if any(f.outcome == "INDETERMINATE" for f in result.findings)],
        "ambiguous_resource_instances": sum(r.attribution_status == "AMBIGUOUS" for r in resources),
        "unscoped_attributed_observations": sum(len(result.reconstruction.unscoped_observations) for result in evaluations if result.reconstruction),
        "excluded_post_cutoff_candidate_pairs": sum(len(result.reconstruction.excluded_evidence) for result in evaluations if result.reconstruction),
        "policy_evaluation_ms": sum(row["policy_ms"] for row in rows),
        "average_authorized_policy_ms": sum(row["policy_ms"] for row in rows if row["evaluation"].intent.intent == "DELETE") / max(1, sum(result.intent.intent == "DELETE" for result in evaluations)),
        "worst_policy_ms": max((row["policy_ms"] for row in rows), default=0),
        "intent_identity_temporal_and_policy_ms": sum(row["pipeline_ms"] for row in rows),
    }


def dataset_hashes(dataset):
    return {str(path.relative_to(dataset)): hashlib.sha256(path.read_bytes()).hexdigest() for path in dataset.rglob("*") if path.is_file()}


def run(dataset, cache_dir):
    dataset = Path(dataset)
    before = dataset_hashes(dataset)
    tracemalloc.start()
    start = time.perf_counter()
    policy = PolicyEngine.from_csv(dataset / "deletion_rules.csv")
    loading_ms = (time.perf_counter() - start) * 1000
    resolver = IdentityResolver.from_csv(dataset / "user_identities.csv", dataset / "user_audit_log.csv")
    ocr = TesseractOCR(cache_dir=cache_dir)
    catalog = EvidenceCatalog.from_manifest(dataset / "evidence_files.csv", dataset, identity_resolver=resolver,
        activity_path=dataset / "system_activity.csv", ocr=ocr)
    reconstructor = TemporalReconstructor(catalog)
    initialization_ms = (time.perf_counter() - start) * 1000
    base, initialization_peak = tracemalloc.get_traced_memory()
    tracemalloc.reset_peak()
    classifier = IntentClassifier()  # Offline diagnostic, no mock or live model.
    datasets = {}
    for name, filename in (("sample", "sample_deletion_requests.csv"), ("evaluation", "deletion_requests.csv")):
        rows = []
        with (dataset / filename).open(encoding="utf-8-sig", newline="") as stream:
            for request in csv.DictReader(stream):
                tick = time.perf_counter()
                staged = reconstructor.reconstruct_request(request, classifier=classifier)
                policy_tick = time.perf_counter()
                evaluation = policy.evaluate(request["case_id"], staged)
                rows.append({"evaluation": evaluation, "policy_ms": (time.perf_counter() - policy_tick) * 1000,
                             "pipeline_ms": (time.perf_counter() - tick) * 1000})
        datasets[name] = rows
    _, evaluation_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    # Read public answers ONLY after all findings have been independently computed.
    # No answer resource IDs, evidence IDs or ownership links enter the engine.
    with (dataset / "sample_output.csv").open(encoding="utf-8-sig", newline="") as stream:
        sample_answers = list(csv.DictReader(stream))
    reference = {"rows": len(sample_answers), "published_status_counts": counts(row["deletion_status"] for row in sample_answers),
                 "published_operation_counts": counts(step["operation"] for row in sample_answers for step in json.loads(row["steps_json"]))}
    return {"rules": policy.rules, "datasets": datasets,
            "summaries": {name: summarize(rows, policy.rules) for name, rows in datasets.items()},
            "published_sample_reference_evaluation_only": reference,
            "policy_loading_ms": loading_ms, "initialization_ms": initialization_ms,
            "peak_python_bytes": max(initialization_peak, evaluation_peak),
            "additional_reconstruction_and_policy_peak_bytes": max(0, evaluation_peak - base),
            "observations_projected_once": len(reconstructor.facts), "ocr_calls": ocr.calls, "ocr_cache_hits": ocr.cache_hits,
            "model_calls": 0, "model_tokens": None, "model_cost_usd": None,
            "all_dataset_hashes_unchanged": before == dataset_hashes(dataset)}


def render_markdown(report):
    lines = ["# Stage 6 policy diagnostics", "", "Generated by `python -m code.policy.diagnostics`. Only SATISFIED, UNSATISFIED and INDETERMINATE finding outcomes are produced. No final competition statuses or steps_json are generated.", "",
             "## Authoritative schema and rules", "", "Source: `dataset/deletion_rules.csv`. Exact schema: `rule_id,data_category,condition,required_action`. Category is the only supplied selector. No system selectors, exceptions or precedence columns exist. Duplicate/overlapping categories and unsupported conditions/actions fail loading; unmatched resources have no default DELETE rule.", "",
             "| Rule | Category | Condition | Action |", "| --- | --- | --- | --- |"]
    for rule in report["rules"]:
        lines.append(f"| {rule.rule_id} | {rule.data_category} | {rule.condition} | {rule.required_action} |")
    lines += ["", "## Diagnostic population", "", "This diagnostic uses the production authorization gate. The ten non-deletion evaluation requests receive no identity/temporal reconstruction or substantive policy findings. No ambiguous intent is silently authorized. Unlike Stage 5's intentionally ungated structural diagnostic, Stage 6 evaluates only DELETE requests. Counts are request-resource instances, not unique physical records or canonical accuracy. A backup can have two distinct obligations (retain its record and block restoration); they are not duplicate evaluations of one requirement.", ""]
    for name, summary in report["summaries"].items():
        lines += [f"## {name.title()} results", "", "```json", json.dumps(summary, indent=2), "```", "",
                  "| Rule | Matched instances | SATISFIED | UNSATISFIED | INDETERMINATE |", "| --- | ---: | ---: | ---: | ---: |"]
        for rule_id, coverage in summary["rule_coverage"].items():
            out = coverage["outcomes"]
            lines.append(f"| {rule_id} | {coverage['matched_resource_instances']} | {out.get('SATISFIED', 0)} | {out.get('UNSATISFIED', 0)} | {out.get('INDETERMINATE', 0)} |")
        lines += ["", "Flow controls are specification-level obligations and have no fabricated CSV rule ID. Restore-control findings cite rule 14 together with the specification's recreation restriction.", "",
                  "| Case | Intent | Resources | SATISFIED | UNSATISFIED | INDETERMINATE | Indeterminate reasons |", "| --- | --- | ---: | ---: | ---: | ---: | --- |"]
        for row in report["datasets"][name]:
            evaluation = row["evaluation"]
            out = Counter(f.outcome for f in evaluation.findings)
            reasons = ", ".join(sorted({f.reason_code for f in evaluation.findings if f.outcome == "INDETERMINATE"})) or "none"
            lines.append(f"| {evaluation.case_id} | {evaluation.intent.intent} | {len(evaluation.reconstruction.resources) if evaluation.reconstruction else 0} | {out['SATISFIED']} | {out['UNSATISFIED']} | {out['INDETERMINATE']} | {reasons} |")
        examples = {}
        for row in report["datasets"][name]:
            for f in row["evaluation"].findings:
                examples.setdefault((f.required_operation or "UNRESOLVED", f.outcome, f.reason_code), f)
        lines += ["", "### Source-backed examples (first occurrence of each operation/outcome/reason)", ""]
        for _, f in sorted(examples.items()):
            key = str(f.resource.key) if f.resource else "no supported resource"
            lines.append(f"- `{f.case_id}` / `{key}` / `{f.required_operation}` / **{f.outcome}** / `{f.reason_code}`: {f.explanation} Policy: `{f.rule_source}` {f.rule_ids}. Exposed paths: {f.exposed_fields or 'none'}.")
            for event in f.evidence:
                observation = event.attributed.observation
                lines.append(f"  - `{event.evidence_id}` `{observation.source_path}` `{observation.location}`; observed `{event.fact.observed_at}`, captured `{event.fact.captured_at}`, available `{event.fact.available_at}`; attribution `{event.attributed.status}`.")
        lines.append("")
    lines += ["## Timing, memory and integrity", "", "```json", json.dumps({key: value for key, value in report.items() if key not in {"rules", "datasets", "summaries"}}, indent=2), "```", "",
              "Policy evaluation timing excludes intent, identity, evidence extraction and temporal reconstruction. Pipeline timing includes intent/identity/temporal/policy, with one shared initialized catalog. Python allocation tracing excludes native libraries and Tesseract process memory. Additional peak includes retained reconstruction and finding objects, not policy alone.", "",
              "## Limitations and specification gaps", "",
              "- No canonical accuracy is claimed. Public sample outputs are summarized for evaluation only after independent findings are computed. They do not provide evidence, resource ownership, missing retention dates or training shortcuts.",
              "- Unknown/ambiguous ownership, unscoped image evidence, unknown states, conflicting fields and unavailable conditions remain INDETERMINATE. Empty evidence is not SATISFIED and uncertainty is not a proven violation.",
              "- Retention requires supplied dates; legal-hold retention also needs the supplied hold reason. Expired or unsupported retention has no invented DELETE alternative. The policy defines no exception/precedence system.",
              "- An uploader is not proof an attachment's contents belong exclusively to the subject. Shared support context must be evidenced. Missing exclusivity/context facts remain unresolved.",
              "- Redaction/anonymization examines actual payload fields, not lookup selectors or success labels. Tombstones preserve stable IDs while analytics must be unlinked. Shared support redacts subject identifiers without erasing other participants' context. Missing required field coverage is not silently null.",
              "- A known restore-control state establishes that restore controls exist. Retained backup existence and restore blocking are evaluated separately. A missing restore flag never implies safety. Flow controls follow the specification, not an invented CSV rule.",
              "- All policy citations come from accepted Stage 5 events. Post-cutoff events in a supplied reconstruction are rejected. Excluded events and unscoped evidence remain on the reconstruction for review, not substantive rule proof.",
              "- The official source does not provide an exhaustive identifier-field taxonomy, general conflict precedence or a treatment for an expired retention condition. Detector scope and conservative assumptions are documented in docs/policy_engine.md.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--cache-dir", type=Path, default=Path(".cache/evidence"))
    parser.add_argument("--report", type=Path, default=Path("code/evaluation/policy_diagnostics.md"))
    args = parser.parse_args()
    report = run(args.dataset, args.cache_dir)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(render_markdown(report), encoding="utf-8")
    compact = {key: value for key, value in report.items() if key not in {"rules", "datasets", "summaries"}}
    compact["summaries"] = {name: {key: value for key, value in summary.items() if key not in {"rule_coverage", "indeterminate_requests"}} for name, summary in report["summaries"].items()}
    print(json.dumps(compact, indent=2))


if __name__ == "__main__":
    main()
