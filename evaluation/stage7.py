"""Evaluation-only runner. Predict first; load public reference answers last."""
import argparse
import json
import time
import tracemalloc
from collections import Counter, defaultdict
from pathlib import Path
from ..planner.pipeline import AuditPipeline, read_csv, hashes


def count(values):
    return dict(sorted(Counter(values).items()))


def step_tuple(step, *, evidence=True):
    return tuple(step[k] for k in ("phase", "system_id", "resource_id", "operation", "state") + (("evidence_id",) if evidence else ()))


def compare(predictions, references):
    actual = {p.case_id: p for _, p, _ in predictions}
    per_case, field_counts = [], Counter()
    total_expected = total_actual = total_match = semantic_match = evidence_match = 0
    exact = statuses = sequences = operation_sequences = 0
    mismatch_categories = Counter()
    for row in references:
        plan = actual[row["case_id"]]
        expected, steps = json.loads(row["steps_json"]), list(plan.steps)
        a, b = Counter(map(step_tuple, steps)), Counter(map(step_tuple, expected))
        matched = sum((a & b).values())
        total_match += matched
        total_expected += len(expected)
        total_actual += len(steps)
        statuses += plan.deletion_status == row["deletion_status"]
        exact += plan.deletion_status == row["deletion_status"] and steps == expected
        seq = [step_tuple(s) for s in steps] == [step_tuple(s) for s in expected]
        sequences += seq
        operation_sequences += [s["operation"] for s in steps] == [s["operation"] for s in expected]
        emap = {step_tuple(s, evidence=False): s for s in expected}
        for s in steps:
            key = step_tuple(s, evidence=False)
            if key in emap:
                semantic_match += 1
                evidence_match += s["evidence_id"] == emap[key]["evidence_id"]
        differences = []
        for index in range(max(len(steps), len(expected))):
            x = steps[index] if index < len(steps) else {}
            y = expected[index] if index < len(expected) else {}
            wrong = {}
            for field in ("step_no", "phase", "system_id", "resource_id", "operation", "state", "evidence_id"):
                if field in x and field in y and x[field] == y[field]:
                    field_counts[field] += 1
                elif x.get(field) != y.get(field):
                    wrong[field] = {"expected": y.get(field), "actual": x.get(field)}
                    mismatch_categories["positional_wrong_" + field] += 1
            if wrong:
                differences.append({"position": index + 1, "differences": wrong})
        missing = [dict(zip(("phase", "system_id", "resource_id", "operation", "state", "evidence_id"), key)) for key, n in (b - a).items() for _ in range(n)]
        extra = [dict(zip(("phase", "system_id", "resource_id", "operation", "state", "evidence_id"), key)) for key, n in (a - b).items() for _ in range(n)]
        mismatch_categories["missing_exact_steps"] += len(missing)
        mismatch_categories["extra_exact_steps"] += len(extra)
        if row["deletion_status"] != plan.deletion_status:
            mismatch_categories["wrong_status"] += 1
        per_case.append(dict(case_id=plan.case_id, expected_status=row["deletion_status"], actual_status=plan.deletion_status,
            exact_steps=steps == expected, precision=matched / len(steps) if steps else (1.0 if not expected else 0.0),
            recall=matched / len(expected) if expected else (1.0 if not steps else 0.0),
            missing_steps=missing, extra_steps=extra, positional_differences=differences,
            wrong_order=not seq, review_reasons=plan.review_reasons))
    denominator = sum(max(len(json.loads(r["steps_json"])), len(actual[r["case_id"]].steps)) for r in references)
    metrics = dict(rows=len(references), correct_statuses=statuses, status_accuracy=statuses / len(references), exact_rows=exact,
        exact_row_accuracy=exact / len(references), exact_step_arrays=sum(r["exact_steps"] for r in per_case),
        expected_steps=total_expected, predicted_steps=total_actual, exact_matching_steps=total_match,
        micro_step_precision=total_match / total_actual if total_actual else 0,
        micro_step_recall=total_match / total_expected if total_expected else 0,
        field_accuracy={k: field_counts[k] / denominator for k in ("step_no", "phase", "system_id", "resource_id", "operation", "state", "evidence_id")},
        matched_semantic_steps=semantic_match, correct_evidence_ids_on_semantic_matches=evidence_match,
        evidence_id_accuracy_on_semantic_matches=evidence_match / semantic_match if semantic_match else None,
        sequence_accuracy=sequences / len(references), operation_sequence_accuracy=operation_sequences / len(references),
        expected_status_counts=count(r["deletion_status"] for r in references), actual_status_counts=count(p.deletion_status for _, p, _ in predictions),
        mismatch_categories=dict(mismatch_categories.most_common()))
    return metrics, per_case


def run(dataset, cache, report_dir):
    before = hashes(dataset)
    started = time.perf_counter()
    tracemalloc.start()
    pipeline = AuditPipeline(dataset, cache)
    evaluation = pipeline.predict(read_csv(dataset / "deletion_requests.csv"))
    samples = pipeline.predict(read_csv(dataset / "sample_deletion_requests.csv"))
    elapsed = time.perf_counter() - started
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    # Reference answers cannot influence inference: both populations are now final.
    metrics, discrepancies = compare(samples, read_csv(dataset / "sample_output.csv"))
    report_dir.mkdir(parents=True, exist_ok=True)
    sample_lines = ["# Canonical sample evaluation", "", "Independent predictions were completed before loading the public reference. No reference IDs enter attribution or planning.", "",
        "Exact step precision/recall compare multisets of (phase, system, resource, operation, state, evidence), excluding numbering. Exact rows also require status and the full numbered array. Sequence accuracy requires the complete ordered step sequence, not just sortedness. Field accuracy aligns ordinal positions and divides by the sum of max(expected, actual) lengths. Evidence accuracy on semantic matches excludes unmatched steps; it must be read alongside recall. No hidden-label evaluation accuracy is claimed.", "", "```json", json.dumps(metrics, indent=2), "```", ""]
    for case in discrepancies:
        sample_lines.extend(["## " + case["case_id"], "", "```json", json.dumps(case, indent=2), "```", ""])
    (report_dir / "sample_accuracy_report.md").write_text("\n".join(sample_lines), encoding="utf-8")
    lines = ["# Stage 7 planner diagnostics", "", "## Stage 6 integration preflight", "",
        "Before: evaluation SATISFIED=406, UNSATISFIED=625, INDETERMINATE=592; unmatched=56. These are recorded Stage 6 measurements, not target predictions.", "",
        "All unresolved findings were grouped by reason and their available event fields inspected. Retention-period gaps contain no retention/retained-until fields; no default duration is justified. Most support rows have category/result labels but no shared-context fields or message payload. Uploadership does not prove exclusive attachment contents. Ambiguous export/marketing OCR ownership and unscoped document references retain the Stage 4 review restrictions. Unknown backup controls and flow configuration cannot be derived from activity successes. No missing dates, aliases or IDs were inserted.", "",
        "A concrete schema omission was fixed: attachment_pii_scan, message_pii_scan and message_read explicitly identify the record kind, now carried as a category by the reusable log adapter. Generic ticket reads do not distinguish attachment versus message and remain unmatched. Policy actions now come from the loaded CSV instead of being constrained to a baked-in category/action pair; recognized conditions (including Always) remain validated. Typed opaque IDs and labeled document IDs no longer require known numeric prefixes. These changes have no case/file-specific branches.", "",
        "A second preflight defect affected handover rows: generic pipe parsing left the category in trace_id and the state in event. This created unsupported category-wide ownership joins and could misclassify ANONYMIZED as an operation claim. The six-column handover adapter now removes these nonexistent fields. Anonymous rows cannot inherit a user through a category. A synthetic same-category/different-resource regression explicitly verifies that the anonymous row remains unattributed. No canonical resource association replaces the removed join.", ""]
    for name, rows in (("evaluation", evaluation), ("sample", samples)):
        findings = [f for e, _, _ in rows for f in e.findings]
        steps = [s for _, p, _ in rows for s in p.steps]
        summary = dict(rows=len(rows), statuses=count(p.deletion_status for _, p, _ in rows),
            policy_outcomes=count(f.outcome for f in findings), policy_operations=count(f.required_operation or "UNMATCHED" for f in findings),
            indeterminate_reasons=count(f.reason_code for f in findings if f.outcome == "INDETERMINATE"),
            unmatched=sum(f.required_operation is None for f in findings), step_phases=count(s["phase"] for s in steps),
            step_operations=count(s["operation"] for s in steps),
            review_cases=sum(bool(p.review_reasons) for _, p, _ in rows),
            incomplete_without_proven_violation=sum(p.deletion_status == "INCOMPLETE" and not any(f.outcome == "UNSATISFIED" for f in e.findings) for e, p, _ in rows),
            validated_cases=len(rows), supported_citations=sum(bool(s["evidence_id"]) for s in steps))
        lines.extend([f"## {name.title()}", "", "```json", json.dumps(summary, indent=2), "```", "",
            "| Case | Status | Steps | Review reasons |", "| --- | --- | ---: | --- |"])
        for _, p, _ in rows:
            lines.append(f"| {p.case_id} | {p.deletion_status} | {len(p.steps)} | {', '.join(p.review_reasons) or 'none'} |")
        by_reason = defaultdict(list)
        for f in findings:
            if f.outcome == "INDETERMINATE": by_reason[f.reason_code].append(f)
        lines.extend(["", "### Uncertainty provenance examples", ""])
        for reason, group in sorted(by_reason.items()):
            f = group[0]
            events = f.evidence or (f.resource.events if f.resource else ())
            lines.append(f"- {reason}: {len(group)} obligations. Example `{f.case_id}` `{f.system_id}/{f.resource_id}`: {f.explanation}")
            for event in events[:2]:
                o = event.attributed.observation
                lines.append(f"  - `{o.evidence_id}`, `{o.source_path}`, `{o.location}`, observed={event.fact.observed_at}, captured={event.fact.captured_at}; available field names: {', '.join(sorted(o.fields))}.")
    integrity = before == hashes(dataset)
    lines.extend(["", "## Validation, performance and limitations", "", "```json", json.dumps(dict(elapsed_seconds=elapsed, peak_python_bytes=peak,
        model_usage=pipeline.usage.summary(), ocr_calls=pipeline.ocr.calls, ocr_cache_hits=pipeline.ocr.cache_hits,
        dataset_hashes_unchanged=integrity, extraction_statuses=count(r.status for r in pipeline.catalog.results)), indent=2), "```", "",
        "Every plan passes exact schema, allowed state/operation, numbering, operation precedence, duplicate, official ID membership and policy-context validation. Root output is generated separately by python code/main.py. No actual deletion occurs.", "",
        "INCOMPLETE with review reasons and no proven violation means completion is unestablished under the documented export convention; it does not manufacture remaining records. Unknown obligations get no invented action. Missing required retained records have a verify-present check but no invented restore operation: the official vocabulary cannot express that repair. Uncertain intent blocks output. Same system/resource replica operations are deduplicated because the schema has no replica column. The exact mandatory operation/system/resource ordering is preserved; contradictory dependency orders require review rather than schema changes.", "",
        "All 11 PNGs remain LIMITED: source text/boxes/confidence are dynamic, but OCR is not promoted to confirmed temporal state. PDFs and screenshots with ungrounded resource/state semantics remain unresolved. Known difficult cases remain in diagnostics only. The supplied sample ownership gaps (01/02/04), ambiguous export/marketing evidence (33/52/63), unscoped object evidence (61), and non-deletion/post-cutoff rows (534–542) have no special production branches.", ""])
    (report_dir / "planner_diagnostics.md").write_text("\n".join(lines), encoding="utf-8")
    test_report = Path(cache) / "stage7-tests.xml"
    if test_report.is_file():
        import xml.etree.ElementTree as ET
        root = ET.parse(test_report)
        tests = list(root.iter("testcase"))
        failures = sum(t.find("failure") is not None or t.find("error") is not None for t in tests)
        with (report_dir / "planner_diagnostics.md").open("a", encoding="utf-8") as stream:
            stream.write("\n## Recorded regression tests\n\nSource: `.cache/stage7-tests.xml`, generated by `python -m pytest -q --junitxml=.cache/stage7-tests.xml`.\n\n```json\n"
                         + json.dumps(dict(tests=len(tests), failures=failures, modules=count(t.attrib.get("classname", "") for t in tests)), indent=2) + "\n```\n")
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--cache-dir", type=Path, default=Path(".cache"))
    parser.add_argument("--report-dir", type=Path, default=Path("code/evaluation"))
    args = parser.parse_args()
    print(json.dumps(run(args.dataset, args.cache_dir, args.report_dir), indent=2))


if __name__ == "__main__":
    main()
