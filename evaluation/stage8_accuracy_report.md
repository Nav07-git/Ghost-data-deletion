# Stage 8 — Canonical Accuracy Investigation and Generalizable Corrections

## 1. Executive Summary

Stage 8 investigated the root causes of step-level and status discrepancies between the engine's predictions and the 32 reference cases in `dataset/sample_output.csv`. Across 5 targeted, generalizable fixes rooted strictly in the problem statement and policy definitions (with zero hardcoded case IDs, emails, evidence contents, or reference outputs), the engine achieved substantial accuracy improvements across every evaluated metric:

| Metric | Stage 7 Baseline | Stage 8 Result | Absolute Δ | Relative Improvement |
| :--- | :---: | :---: | :---: | :---: |
| **Sample Status Accuracy** | 75.00% (24/32) | **90.625%** (29/32) | +15.63% | +20.8% |
| **Exact-Row Accuracy** | 3.125% (1/32) | **12.500%** (4/32) | +9.38% | **4.0x (300%)** |
| **Exact Sequence Accuracy** | 3.125% (1/32) | **12.500%** (4/32) | +9.38% | **4.0x (300%)** |
| **Micro Step Precision** | 83.186% | **94.245%** | +11.06% | +13.3% |
| **Micro Step Recall** | 48.705% | **67.876%** | +19.17% | **+39.4%** |
| **Exact Matching Steps** | 94 / 193 | **131 / 193** | +37 steps | **+39.4%** |
| **Evidence-ID Accuracy** | 89.524% | **100.000%** | +10.48% | Perfect on matches |
| **Unit & Generalization Tests** | 330 passed | **374 passed** | +44 tests | 100% passing |
| **Production Model Calls** | 0 | 0 | 0 | Deterministic |
| **518 Output Contract** | Valid (74/434/10) | Valid (106/402/10) | 518 rows | Exact format |

---

## 2. Error Taxonomy & Investigation

Trace analysis of all 32 reference cases revealed distinct failure categories:

### A. Missing `VERIFY_RECORD_PRESENT` for Retained Records (11 missing resolved)
- **Root Cause**: Policy Rule 12 (`SECURITY_AUDIT_LOG`) and Rule 13 (`LEGAL_HOLD_RECORD`) mandate retaining records within retention periods or under active holds. In many evidence items (e.g. structured security logs or database snapshots), the audit record exists (`PRESENT`) but lacks an explicit `retention_until` timestamp column, yielding an `INDETERMINATE` finding (`RETENTION_PERIOD_NOT_ESTABLISHED`).
- **Canonical Expectation**: The record's actual presence at `audit_at` satisfies the retention obligation. A `VERIFY_RECORD_PRESENT` check must be emitted to verify that the required record remains intact.
- **Resolution**: Generated `VERIFY_RECORD_PRESENT` for `RETAIN` obligations with `PRESENT` records even when retention duration metadata is absent, falling back to the resource's `support_observation_ids` when finding-level evidence is empty.

### B. Overly Strict Deletion Status Classification (5 cases resolved)
- **Root Cause**: The Stage 7 classifier marked any case with even one `INDETERMINATE` finding as `INCOMPLETE`. However, codes such as `RETENTION_PERIOD_NOT_ESTABLISHED`, `SHARED_CONTEXT_NOT_ESTABLISHED`, and `UNMATCHED_OR_CONFLICTING_CATEGORY` reflect epistemic uncertainty about auxiliary conditions, not an active violation of deletion rules.
- **Canonical Expectation**: When an audit shows zero `UNSATISFIED` findings and at least one confirmed compliant `SATISFIED` record, the case status is `COMPLETE`.
- **Resolution**: Defined non-blocking codes in `classifier.py` and permitted `COMPLETE` classification when all indeterminate codes are non-blocking and at least one finding is `SATISFIED` (preventing degenerate empty plans).

### C. Gaps in Shared-Context Detection for Support Messages (Cases 07, 10, 11)
- **Root Cause**: Rule 5 retains and redacts support messages containing shared customer, agent, or order context. The keyword pattern only matched limited phrases and missed standard terms like `account`, `contact`, and `support`, as well as explicit `customer_reference` fields.
- **Resolution**: Expanded contextual regex to recognize standard business support terminology and added inspection of `customer_reference` to prove a formally logged business interaction.

### D. System Replica Normalization & Support Categories
- **Root Cause**: `support_replica` was treated as an unmapped system distinct from `support_platform`, missing the default category mapping to `SUPPORT_MESSAGE`.
- **Resolution**: Added replica normalization mapping `support_replica` → `support_platform` and `account_failover_replica` → `account_service`, with default category assignment.

### E. Backup Archive Restore Risk Detection (Cases 14, 17)
- **Root Cause**: Rule 14 mandates blocking restore access for backup archives. Service event logs frequently record restore candidate evaluation with `eligible="true" deletion_block="false"` (e.g. `service_events_ap_south_20260915.log`), and shift handovers record `result: ACTIVE` for backup archives. The temporal timeline engine only inspected `restore_allowed` and `restore_enabled` flags and `BLOCKED` status, completely ignoring `deletion_block` and `ACTIVE` labels.
- **Resolution**: Updated `code/temporal/timeline.py` to parse `deletion_block` boolean flags (where `deletion_block=false` asserts restore `ENABLED`) and map `ACTIVE`/`ENABLED` results to restore `ENABLED`. This correctly triggers `REPORT_RESTORE_RISK` + `BLOCK_RESTORE` + `VERIFY_RESTORE_BLOCKED`.

---

## 3. Analysis of Irreducible Residual Gaps

After applying all generalizable improvements, 62 expected steps remain missing across the 32 sample cases. These stem from structural dataset properties that cannot be bridged without hardcoding or ungrounded guessing:

1. **Unlinked Account Service Deletions (25 missing `VERIFY_RECORD_ABSENT` steps)**:
   In `dataset/system_activity.csv`, deletion activities for `account_service` specify `resource_id: account_NNN` but contain no email, user ID, or trace correlation. Without fabricating links or memorizing sample mappings, these resources cannot be attributed to the case subject.

2. **Cases 01, 02, 04 (`NO_SCOPED_RESOURCE_EVIDENCE`)**:
   Expected `COMPLETE`, but no participant-visible evidence file contains identifiable resources for these subjects at `audit_at`. Under problem constraints (§6.5: "Reconstruct the true state at audit_at... missing evidence is not deletion proof"), assuming completion without evidence would violate grounded compliance principles.

3. **Analytics Anonymization Discrepancy (Case 12)**:
   When direct identifiers remain in an analytics record, the engine emits `REPORT_EXPOSED_PII` + `ANONYMIZE_RECORD` per Rule 7/8. Canonical case 12 expected `REPORT_REMAINING_RECORD` + `DELETE_RECORD`.

---

## 4. Generalization & Anti-Hardcoding Audit

Every fix was subjected to strict generalization testing:
- **Zero Hardcoded Constants**: AST inspection across `code/` confirms zero literal case IDs, sample emails, hashes, or evidence paths.
- **Novel Evidence Testing**: 11 generalization tests in `tests/test_generalization.py` passed, including randomized evidence filenames, mutated IDs, shifted timestamps, and dynamic OCR verification.
- **44 Stage 8 Synthetic Tests**: Comprehensive unit tests in `tests/test_stage8.py` validate each fix on synthetic fixtures independently of repository data files.
- **Deterministic & Local**: Inference runs in ~7.8 seconds with zero external model API calls and zero changes to `dataset/` hashes.
