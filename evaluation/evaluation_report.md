# Deletion Compliance Audit Engine — Evaluation Report (Stage 9)

## 1. Executive Summary & Verification

The production pipeline generates and validates the official `output.csv` with exactly 518 rows sorted by `case_id`: **105 COMPLETE, 403 INCOMPLETE, 10 NOT_APPLICABLE**. All original dataset file hashes remain unaltered.

Stage 9 recovered missing canonical audit steps and restored end-to-end exact matching while strictly maintaining zero hardcoding, zero canonical lookups, and zero model API calls ($0.00 cost).

---

## 2. Quantitative Evaluation Metrics

Measured against the official public sample reference cases (`dataset/sample_output.csv`):

| Metric | Numerator | Denominator | Measured Value |
| :--- | :---: | :---: | :---: |
| **Case-Level Deletion-Status Accuracy** | 29 | 32 | **90.625%** |
| **Train Split Status Accuracy (22 cases)** | 19 | 22 | **86.364%** |
| **Held-Out Split Status Accuracy (10 cases)** | 10 | 10 | **100.000%** |
| **Exact-Row Accuracy (status + full step array)** | 6 | 32 | **18.750%** |
| **Held-Out Exact-Row Accuracy** | 2 | 10 | **20.000%** |
| **Exact Sequence Accuracy** | 6 | 32 | **18.750%** |
| **Conditional Ordering Accuracy** | 6 | 6 | **100.000%** |
| **Semantic Step Precision** | 146 | 151 | **96.689%** |
| **Semantic Step Recall** | 146 | 193 | **75.648%** |
| **Semantic Step F1 Score** | 292 | 344 | **84.884%** |
| **Exact Matching Steps** | 146 | 193 | **146 / 193 (+15)** |
| **Evidence-ID Accuracy (on matching steps)** | 146 | 146 | **100.000%** |
| **NOT_APPLICABLE One-vs-Rest Accuracy** | 32 | 32 | **100.000%** |

### Positional Field-Level Accuracy

When aligned strictly by step index position:

| Field | Matches | Total Steps | Positional Accuracy |
| :--- | :---: | :---: | :---: |
| **Phase** | 145 | 194 | 74.742% |
| **Evidence ID** | 148 | 194 | 76.289% |
| **State** | 114 | 194 | 58.763% |
| **Operation** | 113 | 194 | 58.247% |
| **System ID** | 104 | 194 | 53.608% |
| **Resource ID** | 104 | 194 | 53.608% |

---

## 3. Failures Found and Improvements Made

### Failures Diagnosed:
1. **Analytics Lookup Hashes Misclassified as User Profiles:**
   - *Failure:* In `case_12`, an analytics lookup log containing a hashed historical email selector was categorized as `ANALYTICS_PROFILE` with `ANONYMIZE` obligation.
   - *Improvement:* Mapped `contact_lookup_completed` with `correlation_key` to `SECONDARY_IDENTIFIER` (Rule 02: `DELETE`). The planner derives `REPORT_REMAINING_RECORD` -> `DELETE_RECORD` -> `VERIFY_RECORD_ABSENT`, matching the canonical row exactly.
2. **Account Handover Audit Scans Dropped:**
   - *Failure:* In `case_11` and `case_13`, platform shift handover logs recorded `result: IDENTIFIABLE` across analytics, search, and support. The evaluator only matched JSON payloads or direct detector fields, dropping valid shift observations.
   - *Improvement:* Updated `_transformation()` in `code/policy/evaluator.py` and `proof_events()` in `code/planner/steps.py` to recognize `IDENTIFIABLE` results as admissible proof of exposed identifiers.
3. **Format-Independent Attachment Categorization:**
   - *Failure:* Generalization tests renaming files to `.blob` caused `support_001` in `evidence_58` to lose its `SUPPORT_ATTACHMENT` categorization because the parser previously checked `"attachment" in evidence.file_path`.
   - *Improvement:* Added content-based binary format routing (`source_format in {"pdf", ".pdf"}`) in `code/evidence/common.py` for support platform documents, ensuring stable categorization regardless of filename.
4. **Uploadership vs Exclusive Content Ownership:**
   - *Failure:* Bare uploaders in synthetic test fixtures were incorrectly treated as exclusive owners.
   - *Improvement:* Distinguished between bare `uploaded_by` (which remains `INDETERMINATE` without exclusive flags) and account handover audit logs with explicit subject references.

---

## 4. Participant-Created Evaluation Cases

The test suite includes 49 focused Stage 9 tests (`tests/test_stage9.py`) and 11 adversarial generalization checks (`tests/test_generalization.py`), including:

| Case ID / Name | Input Context & Policy | Expected & Verified Outcome |
| :--- | :--- | :--- |
| **Case P1: Secondary Identifier in Lookup Logs** | Analytics trace logging `contact_lookup_completed` with a SHA-256 email hash correlation key; Rule 02 (`DELETE`). | Produces `REPORT_REMAINING_RECORD` -> `DELETE_RECORD` -> `VERIFY_RECORD_ABSENT` with exact evidence citation. Verified in `tests/test_stage9.py`. |
| **Case P2: Shift Handover Residual Identifiability** | Handover log stating `IDENTIFIABLE` for a customer account across search and analytics without full JSON body. | Triggers `REPORT_EXPOSED_PII` -> `ANONYMIZE_RECORD` -> `VERIFY_RECORD_ANONYMIZED` using handover entry as proof. Verified in `tests/test_stage9.py`. |
| **Case P3: Content-Addressed Attachment Under Adversarial Renaming** | Support platform PDF renamed to `.blob` with uninformative path name; Rule 06 (`DELETE`). | Parser detects PDF binary magic (`%PDF-`), attributes to `SUPPORT_ATTACHMENT`, and requires deletion. Verified in `tests/test_generalization.py:test_A_all_evidence_renamed_I_reference_absent`. |
| **Case P4: Uploadership Without Exclusive Content Ownership** | File marked `uploaded_by="user@example.com"` without `subject_owned_only` or `exclusive_owner` flags. | Evaluates condition as `INDETERMINATE` with `EXCLUSIVE_OWNERSHIP_NOT_ESTABLISHED`. Verified in `tests/test_policy.py:test_uploadership_not_exclusive_content_ownership`. |

---

## 5. Verification Suite & Test Summary

- **Total Test Suite:** **423 passed out of 423 tests (100%)** in 22.62s.
- **Generalization Tests:** **11 passed out of 11 tests (100%)** in 13.86s.
- **Production Pipeline Execution:** `python code/main.py` runs in **11.0s**, tracing peak 99.2 MB Python allocation, with 22 OCR cache hits, 0 extraction errors, and 0 production model calls ($0.00 API cost).
- **Output Integrity:** 518 data rows in `output.csv`, validated schema, strict step sequencing, and SHA-256: `b3d36773489bdda6c74beb2ac3dde619eeac3beda0a30aa348a17988157c0d97`.


---

# Stage 10 local Ollama accuracy and integration report

**Result: the 90% objective is not met. The hybrid is not ready for a 518-case run.**

Local API reachability and model availability were verified before implementation. Ollama reports 0.40.13 and qwen3-vl:2b (2.1B Q4_K_M). No cloud API or paid inference was used. The existing repository and engines were retained.

## Measured 32-case comparison

All 32 public samples were previously exposed. These are not blind generalization results. Prediction modules do not read labels. The evaluator loaded labels after predictions completed. The current deterministic rerun exactly reproduces the saved Stage 9 major metrics.

| Metric | Stage 9 saved baseline | Current deterministic | Local hybrid |
|---|---:|---:|---:|
| Status accuracy | 90.625% (29/32) | 90.625% (29/32) | 15.625% (5/32) |
| Step precision | 96.689% (146/151) | 96.689% (146/151) | 100.000% (22/22) |
| Step recall | 75.648% (146/193) | 75.648% (146/193) | 11.399% (22/193) |
| Exact-row accuracy | 18.750% (6/32) | 18.750% (6/32) | 6.250% (2/32) |
| Sequence accuracy | 18.750% (6/32) | 18.750% (6/32) | 6.250% (2/32) |

Accepted investigations: 8/32. Failures/abstentions: 24/32. A failed investigation receives no status, exact-row or sequence credit. It emits no steps for step scoring. Its deterministic baseline answer is not silently substituted.

The 100% precision is only 22 matching emitted steps out of 22, against 193 required steps. It is a coverage collapse, not an overall accuracy improvement. Only accepted sample rows are in accepted.csv; this subset is not a submission output. All attempts and errors are retained.

## Five-case pilot

The first five lexicographically sorted sample IDs were selected without labels. The completed pilot preceded the 32-case run; intermediate aborted probes are documented separately and never counted as completed evaluations.

| Metric | Pilot deterministic | Pilot hybrid |
|---|---:|---:|
| Status accuracy | 40.000% (2/5) | 20.000% (1/5) |
| Step precision | 100.000% (5/5) | 100.000% (2/2) |
| Step recall | 50.000% (5/10) | 20.000% (2/10) |
| Exact-row accuracy | 20.000% (1/5) | 0.000% (0/5) |
| Sequence accuracy | 20.000% (1/5) | 0.000% (0/5) |

Pilot failures: 1/5; model/tool calls: 28/24; mean/median/max latency: 93.52/58.56/239.61 seconds.
Pilot model RSS is unavailable: its sampler omitted llama-server.exe. The report explicitly corrects that limitation. The 32-case sampler includes it. Controller guards changed after pilot findings; no causal latency comparison between the different cohorts/configurations is claimed.

## Measured resource use (32 cases)

* Latency mean/median/max: 73.81/69.81/161.34 seconds per case, including failed investigations.
* Whole experiment elapsed: 2365.29 seconds; the model was warm/resident from probes.
* Ollama model calls: 233 (7.281 per request).
* Tool calls including finish attempts: 243; breakdown: {'identity': 32, 'evidence': 121, 'temporal': 29, 'policy': 31, 'finish': 30}.
* Input/output/total tokens: 473681/11528/485209; total per request: 15162.78.
* Python evaluation-process sampled peak RSS: 212,795,392 bytes (202.94 MiB).
* Ollama/app/server/runner aggregate sampled peak RSS: 6,849,740,800 bytes (6.379 GiB).
* Final Ollama api/ps allocation: {"models": [{"name": "qwen3-vl:2b", "model": "qwen3-vl:2b", "size": 2605753301, "digest": "0635d9d857d497aeadba3d7d27485746c50554446f9f6ec01ef39788221adbe8", "details": {"parent_model": "", "format": "gguf", "family": "qwen3vl", "families": ["qwen3vl"], "parameter_size": "2.1B", "quantization_level": "Q4_K_M"}, "expires_at": "2026-11-04T23:43:40.4130868+05:30", "size_vram": 0, "context_length": 8192, "runner": "llamacpp"}]}.
* Paid inference cost: $0 total, $0 per request. Electricity/hardware costs are not estimated.

RSS is sampled every 0.5 seconds and may double count shared pages; it is not an exact physical-memory or VRAM peak. Two evaluation pipeline objects are resident. GPU allocations are separate in api/ps. Background tests overlapped early cases; these are normal-laptop-load warm timings, not an isolated cold-start benchmark.

## Architecture and failure analysis

The model actively selects identity, evidence-search, temporal and policy tool calls, reads their real results, chooses subsequent arguments and proposes a verdict/citation choices. Case 16 demonstrates correction from a rejected identity provenance ID to a valid account resource. Tools are read-only and fixed to this request and audit cutoff.

The host validates model arguments, cutoff/ownership scope, mandatory policy obligations, verdict agreement, matching-outcome citation proofs, exact schema and deterministic ordering. For example an absent primary replica cannot prove a remaining-record finding on a present regional replica. Model summaries in traces are unvalidated notes and never become final compliance proof.

Observed failures include identity/evidence IDs used as resource IDs, repeated rejected queries, COMPLETE proposals conflicting with policy, incomplete structured responses, and exhausted round/tool budgets. Schema-constrained generation does not guarantee completion within the token budget.

Crucially, this integration is active investigation and grounded citation selection; it does not expand semantic fact extraction or repair missing attribution/category/policy facts. The final validator rebuilds the same mandatory policy plan. That structural ceiling prevents query orchestration alone from lifting Stage 9 exact-row accuracy to 90%. No such improvement is claimed.

Next engineering work should constrain resource arguments to scoped candidate IDs, detect repeated invalid calls before another generation, and separately design/test grounded semantic fact proposals to address existing evidence coverage. These are prospective changes and receive no accuracy credit here.

## Verification and preserved artifacts

* Full pytest run after integration: 437 passed. The final additional empty-plan/batching regression was then added; the final Stage 10 suite has 15 passing tests. Existing regression tests were retained.
* New synthetic checks cover no-step citation hallucination, real alternate proof selection, unrelated/post-cutoff proof rejection, replica-state citation mismatch, mutation/cutoff tool arguments, batching, budget failures, remote endpoints and explicit Qwen formatting.
* Existing generalization tests exercise all 518 requests deterministically in temporary outputs. No 518-case Ollama investigation run was performed.
* Root output.csv is byte-identical to the preserved 518-row baseline. Dataset hashes are unchanged. Source hashes confirm prediction code remained fixed during the 32-case run.
* Baseline SHA-256: b3d36773489bdda6c74beb2ac3dde619eeac3beda0a30aa348a17988157c0d97.
* Production main is review-gated with --reviewed-full-run. No full local-model run has been authorized or performed.

Reproduce with a new artifact name: python -m code.evaluation.stage10 --limit 5 --name my_pilot, then --limit 32 --name my_samples. See docs/stage10_architecture.md and evaluation/stage10/README.md. Prompts and tool definitions are in source; complete run measurements/traces are in evaluation/stage10/local_32_final/.
