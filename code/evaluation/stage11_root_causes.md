# Stage 11 root causes and pre-change ranking

Fresh deterministic baseline: 6/32 exact rows, 29/32 correct statuses, 146/193 exact steps; zero model calls. Full ledger completed before implementation.

| First missing prerequisite | Missing steps | Affected whole rows |
|---|---:|---:|
| NO_GROUNDED_ATTRIBUTION | 27 | 22 |
| POST_CUTOFF_ONLY | 5 | 5 |
| NOT_LOCATED_IN_EXTRACTION | 3 | 3 |
| POLICY_OR_STATE_UNRESOLVED | 9 | 3 |
| POLICY_CATEGORY_UNRESOLVED | 3 | 1 |

Counts overlap across rows. Stage9 metrics retain exact six-field multiset and exact ordered-row definitions; diagnostic partial matches receive no exact credit.

## Planner audit before changes

Every satisfied policy finding with a proof already generates a verification. Every supported violation generates a finding, remediation and future verification. Flow and restore dimensions have separate operation mappings. Retained records have explicit verification handling, including uncertain retention metadata. Physical replicas remain separate timelines; the official output cannot carry a replica field, so equivalent system/resource operations collapse. No missing-step funnel item has a satisfied finding omitted by planning. No order-only mismatch is present. Five extra verification steps and two partial field mismatches require source-specific review; they are not automatically deleted to match labels.

## Status audit

Cases 01, 02 and 04 are false INCOMPLETE against the reference. Account 001/002 have only anonymous worker claims in the extracted evidence; account 004 is absent from parsed sources. The analytics record for case 04 has null identity fields and no admissible ownership link. Reported completion is not absence proof. Removing the UNKNOWN gate would falsely certify unverified deletion and is rejected.

## Ranked implementation candidates (three bounded batches)

1. **Category authority:** case 12 (three missing steps; potentially one newly exact row). A source-observed secondary identifier conflicts with a generic analytics category inferred from an operation claim. Claims must not override observed resource type. Preserve real conflicting observed categories. Trace class C: temporal resource-category aggregation.
2. **Positive scan existence:** case 19 (three missing steps; potentially one newly exact row). An attributed positive direct-identifier scan records an actual matched value, but no existence assertion is projected, so transformation policy cannot report the supported exposure. Infer presence only for positive, non-negated, successful detector observations; retain cutoff/ownership/conflict rules. Trace class C: temporal assertion projection.
3. **Actual attachment content:** case 07 (three missing steps; row also blocked by an unsupported account verification). The supplied native PDF contains the attributed attachment itself, yet DOCUMENT observations cannot establish attachment existence. Recognize actual content of scoped native attachment artifacts without treating arbitrary prose as database state. Exclude OCR uncertainty, unscoped documents, absent/removed evidence and generic documents. Trace class A/C: document adapter and temporal projection. Test independent synthetic PDF and renames.

The first two candidates can make whole rows correct. The third improves a genuinely supported residual finding and its plan even though the reference row has an additional unsupported step. The larger ownership cluster cannot be fixed by globally joining anonymous records, file ordering, shared category, or reference IDs.

## Evidence limitations requiring further verification

Initial NO_GROUNDED_ATTRIBUTION and NOT_LOCATED labels are investigative leads, not proof of absent source information. Review the raw corpus and explicit relationships before assigning final category F. Preserve anonymous/null-identity observations as unattached; never reconstruct erased identities from canonical expected rows. Post-cutoff observations remain excluded even when they match expected steps.

## Final trace classifications and raw review

All three implemented losses are A/C defects, not a planner E defect. Final remaining mismatches are category F: no sufficiently admissible ownership, temporal state, or conditional-policy support was established. Generic prose, anonymous/null identity, workflow success, future evidence, and missing resources cannot authorize canonical steps. Raw reference coverage was checked across the 95 catalog sources using native text/SQL/JSON/log content, PDF extraction and retained OCR readings; OCR remains probabilistic, so this is not a proof of absence from every image pixel. Complete per-step observations, parser provenance, attribution basis, temporal exclusions and policy findings are in evaluation/stage11/batch3_native_attachments/traces.json. Raw source coverage is in evaluation/stage11/raw_coverage_review.json.

The legacy Stage 9 partial-pair heuristic pairs a security audit verification with a backup-presence check in case 09 because four fields match. These are distinct resources, not two field errors. The Stage 11 ledger preserves them as a genuinely missing expected audit step and an independent additional backup check. Exact metric definitions are unchanged; no partial pairing receives exact credit. No legitimate citation-only, order-only or serialization-only mismatch was found.

## Additional-step evidence review

- case_09: VERIFY_RECORD_PRESENT on backup_service/backup_4978. Independently evaluated policy findings: [{"outcome": "UNSATISFIED", "action": "BLOCK_RESTORE", "reason": "RESTORE_ENABLED", "rule_ids": ["rule_14"], "evidence_ids": ["evidence_93"]}, {"outcome": "SATISFIED", "action": "RETAIN", "reason": "RECORD_PRESENT", "rule_ids": ["rule_14"], "evidence_ids": ["evidence_93"]}].
- case_17: VERIFY_RECORD_ABSENT on account_service/account_6523. Independently evaluated policy findings: [{"outcome": "SATISFIED", "action": "DELETE", "reason": "RECORD_ABSENT", "rule_ids": ["rule_01"], "evidence_ids": ["evidence_67"]}].
- case_26: VERIFY_RECORD_PRESENT on backup_service/backup_3120. Independently evaluated policy findings: [{"outcome": "SATISFIED", "action": "BLOCK_RESTORE", "reason": "RESTORE_BLOCKED", "rule_ids": ["rule_14"], "evidence_ids": ["evidence_92"]}, {"outcome": "SATISFIED", "action": "RETAIN", "reason": "RECORD_PRESENT", "rule_ids": ["rule_14"], "evidence_ids": ["evidence_92"]}].
- case_27: VERIFY_RECORD_PRESENT on backup_service/backup_5970. Independently evaluated policy findings: [{"outcome": "SATISFIED", "action": "BLOCK_RESTORE", "reason": "RESTORE_BLOCKED", "rule_ids": ["rule_14"], "evidence_ids": ["evidence_92"]}, {"outcome": "SATISFIED", "action": "RETAIN", "reason": "RECORD_PRESENT", "rule_ids": ["rule_14"], "evidence_ids": ["evidence_92"]}].
- case_28: VERIFY_RECORD_PRESENT on backup_service/backup_838. Independently evaluated policy findings: [{"outcome": "SATISFIED", "action": "BLOCK_RESTORE", "reason": "RESTORE_BLOCKED", "rule_ids": ["rule_14"], "evidence_ids": ["evidence_92"]}, {"outcome": "SATISFIED", "action": "RETAIN", "reason": "RECORD_PRESENT", "rule_ids": ["rule_14"], "evidence_ids": ["evidence_92"]}].

Full raw/parser/attribution/temporal/policy traces for these five additional steps are saved in evaluation/stage11/batch3_native_attachments/extra_step_traces.json. They are not mislabeled as field substitutions for unrelated reference resources.
