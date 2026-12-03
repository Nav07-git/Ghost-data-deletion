"""Strict official schema plus contextual evidence/authorization validation."""
import csv
import json
from collections import Counter
from .models import FIELDS, OPERATIONS, OUTPUT_COLUMNS, step_key


def validate_plan(plan, *, valid_evidence_ids, evaluation=None, citation_choices=None):
    prefix = f"{plan.case_id}: "
    def require(condition, message):
        if not condition:
            raise ValueError(prefix + message)
    require(plan.deletion_status in {"COMPLETE", "INCOMPLETE", "NOT_APPLICABLE"}, "invalid status")
    require(isinstance(plan.steps, (list, tuple)), "steps must be an array")
    if plan.deletion_status == "NOT_APPLICABLE":
        require(not plan.steps, "NOT_APPLICABLE requires []")
    if plan.deletion_status == "COMPLETE":
        require(bool(plan.steps), "COMPLETE requires positive verification proof")
    seen, keys = set(), []
    for number, step in enumerate(plan.steps, 1):
        require(isinstance(step, dict) and set(step) == set(FIELDS), f"step {number}: exact seven fields required")
        require(type(step["step_no"]) is int and step["step_no"] == number, "step_no must be consecutive integers")
        require(all(isinstance(step[k], str) for k in FIELDS if k != "step_no"), "step fields must be strings")
        phase, operation = step["phase"], step["operation"]
        require(phase in OPERATIONS and (operation, step["state"]) in OPERATIONS[phase], "invalid phase/operation/state")
        require(bool(step["system_id"]) and bool(step["resource_id"]), "missing system/resource ID")
        cited = phase == "FINDING" or plan.deletion_status == "COMPLETE"
        require(step["evidence_id"] in valid_evidence_ids if cited else step["evidence_id"] == "", "invalid evidence ID or future-work citation")
        if plan.deletion_status == "COMPLETE":
            require(phase == "VERIFICATION", "COMPLETE permits only verification")
        key = step_key(step)
        require(key not in seen, "duplicate equivalent operation")
        seen.add(key)
        keys.append(key)
    require(keys == sorted(keys), "incorrect phase/operation/system/resource ordering")
    if evaluation is not None:
        from .steps import build_plan
        expected = build_plan(evaluation)
        if citation_choices:
            from ..investigation import apply_citations
            expected = apply_citations(evaluation, citation_choices)
        require(plan.deletion_status == expected.deletion_status and plan.steps == expected.steps,
                "steps/status differ from independently grounded policy plan (citation or obligation mismatch)")


def validate_output(path, expected_case_ids, *, valid_evidence_ids, evaluations=None, citation_choices=None):
    from .models import CasePlan
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(OUTPUT_COLUMNS):
            raise ValueError("Output requires exactly case_id,deletion_status,steps_json")
        rows = list(reader)
    ids = [row["case_id"] for row in rows]
    if len(set(ids)) != len(ids) or Counter(ids) != Counter(expected_case_ids) or ids != sorted(ids):
        raise ValueError("Missing, duplicate, unexpected or unsorted case IDs")
    for row in rows:
        if None in row or any(v is None for v in row.values()):
            raise ValueError("Malformed output row")
        steps = json.loads(row["steps_json"])
        if not isinstance(steps, list):
            raise ValueError("steps_json must be an array")
        plan = CasePlan(row["case_id"], row["deletion_status"], tuple(steps))
        validate_plan(plan, valid_evidence_ids=valid_evidence_ids,
                      evaluation=evaluations[row["case_id"]] if evaluations is not None else None,
                      citation_choices=(citation_choices or {}).get(row["case_id"]))
    return len(rows)
