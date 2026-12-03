# Stage 7 classification and ordered planning

Run `python code/main.py` (or `python3 code/main.py`) from the repository root. It dynamically loads the request, identity, history, activity, policy and manifest inputs, runs Stages 2–6 once through their existing interfaces, validates the derived plans, and atomically replaces root `output.csv`. It does not load public sample answers or execute remediation operations.

`code/planner/models.py` holds only the official vocabulary and an output plan with separate review reasons. `classifier.py` decides the case status; `steps.py` derives actions from policy findings; `validator.py` checks the exact contract and the originating policy evaluation. `pipeline.py` supplies the reusable production orchestration. There is no second policy calculator or resource-state model. Public usage:

```python
from code.planner import build_plan, validate_plan
plan = build_plan(policy_evaluation)
validate_plan(plan, valid_evidence_ids=official_ids, evaluation=policy_evaluation)
```

## Classification and uncertainty

- `NOT_DELETE` produces `NOT_APPLICABLE` and `[]`, without identity or evidence work.
- `UNCERTAIN` intent raises an actionable review error and withholds new output. It is never mapped to `NOT_APPLICABLE` or authorized deletion.
- Any proven unsatisfied obligation produces `INCOMPLETE`.
- `COMPLETE` requires a nonempty set of satisfied obligations, no indeterminate obligation, no unresolved candidate attribution or unscoped subject document, and actual evidence-backed checks.
- If deletion is authorized but completion is unestablished and no violation is proven, the export uses `INCOMPLETE` with explicit review reasons outside the official CSV. This is a **documented export assumption**, not an official fourth status and not an assertion that unknown data exists. Unknown obligations produce no invented findings/remediation. The official contract supplies no clean representation for this situation. Currently 124 evaluation rows use this convention without an independently proven violation, and 327 rows have review reasons. This materially limits semantic completeness and canonical accuracy.

An unread, unsupported or empty admissible manifest source prevents completion certification through an explicit `EXTRACTION_COVERAGE_LIMITED` obligation. The missing source's subject scope is unknown; it supplies no fabricated user-specific finding. Limited OCR remains reviewable text, not confirmed state. The usage report exposes extraction failures, and absent Tesseract is never silently ignored.

## Steps and evidence

Each step contains exactly `step_no,phase,system_id,resource_id,operation,state,evidence_id`. Numbering follows sorting by the official phase rank, operation rank, system and resource. Operation names are never sorted alphabetically. The planner cannot change that authoritative order to satisfy a contradictory dependency order; such a specification conflict needs review before real execution. No execution exists here.

For each established DELETE/REDACT/ANONYMIZE/flow/restore violation, derive the corresponding finding, remediation and final check. Required retained records get verify-present checks; no DELETE or invented RETAIN remediation is substituted. Missing required retained/redacted/anonymized records stay violations, with a future check and `REQUIRED_RECORD_MISSING_NO_ALLOWED_RESTORATION_OPERATION`: the vocabulary has no recovery operation to express their repair. Unknown conditions never become delete permission.

For `COMPLETE`, all checks cite admissible proof. For `INCOMPLETE`, findings cite proof and every remediation/future check has an empty citation. Future checks cover established compliant obligations as well as remediated obligations. Exact system/resource/operation duplicates collapse across replicas because the output schema has no replica field; the original instance-specific findings remain in memory. A present replica still produces the required violation even if the primary is absent.

Citation candidates must belong to the finding's selected state or actual field proof, be time-admissible and reliable, and have confirmed/shared attribution. Claims, trace context, inferred links, uncertain OCR and later evidence cannot establish a step. Select newest relevant observation first, then direct snapshot precision, confirmed versus shared attribution, evidence ID and stable source location. If equivalent replica steps collapse, the lexical smallest supporting evidence ID is retained; each candidate independently proves the operation. This is deterministic but does not promise the grader's preferred citation.

`validate_plan(..., evaluation=...)` also regenerates the minimal expected plan from its policy context and rejects substituted citations, resources or operations. ID membership alone is insufficient. `validate_output()` enforces exact columns, expected case coverage, unique sorted cases, JSON arrays, allowed operation/state pairs, exact step keys, consecutive integer numbering, order, deduplication and citation placement. Official CLI execution requires exactly 518 requests; reusable APIs accept synthetic populations.

## Generalization changes

The evidence manifest drives discovery. Binary magic and recognizable textual content drive parser routing, so file names/extensions do not supply meaning. Typed stable IDs and explicitly labeled document IDs support opaque identifiers, including IDs without `user_`/`account_` prefixes. Unlabeled arbitrary prose is not guessed into ownership. Policy `required_action` comes exclusively from loaded rows; supported actions can change independently of category. Recognized natural-language conditions remain explicit adapters; unsupported new conditions fail validation rather than being guessed.

The pipe-log adapter no longer mistakes the handover schema's category/state columns for trace/event columns. That formerly created an unsupported category-wide relationship for anonymous rows. Tests now prohibit that join. Message/attachment scan event names supply their explicit category, without guessing ownership or exclusivity.

PDF and PNG extraction remains dynamic. No transcribed screenshot text, bounding boxes, expected states, case IDs or evidence-file names were added to production. The existing layout heuristic derives borders from pixels and relative geometry; it is not a stored per-image crop. All raw readings and provenance survive.

## Results and reproduction

```powershell
python -m pip install -r requirements-evidence.txt
python -m pip install pytest
python -m pytest -q
python code/main.py
python -m code.evaluation.stage7
```

The latest suite passes 330 tests: intent 55, identity 20, evidence 47, temporal 68, policy 85, planner 44, generalization 11. All ten A–J experiments pass. See `code/evaluation/generalization_audit.md`, `planner_diagnostics.md`, `sample_accuracy_report.md` and `usage_report.md` for measured results and limitations.

The production run generates 74 COMPLETE, 434 INCOMPLETE and 10 NOT_APPLICABLE rows. It takes about 9.045 seconds with a warm OCR cache and peaks at 98,911,011 Python-traced bytes (native library/process memory excluded). All 518 requests use deterministic intent; zero model calls, tokens and cost. Twenty-two OCR cache hits avoid repeating the original image passes. No test mock is selectable in production. API configuration remains environment-only via `.env.example`; the file is documentation, not an automatic environment loader.

Sample status accuracy is 75%; exact row and sequence accuracy are 3.125%. Exact-step precision is 83.186% and recall 48.705%. Evidence-ID accuracy on matched semantic steps is 89.524%, which excludes missing steps and must not be presented as overall citation recall. These measurements show that passing engineering checks does not establish competition accuracy. Missing ownership, retention and shared/exclusive context; incomplete field proof; uncertain document state; and canonical citation differences remain material. Stage 8 has not begun.
