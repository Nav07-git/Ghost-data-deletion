# Operation ordering and step construction

## Mandatory primary order

1. Phase: `FINDING`, then `REMEDIATION`, then `VERIFICATION`.
2. Within each phase, operation order follows the tables in `problem_statement.md`:
   - Findings: remaining record, exposed PII, active data flow, restore risk.
   - Remediation: disable data flow, block restore, delete, redact, anonymize.
   - Verification: record absent, record present, record redacted, record anonymized, data flow disabled, restore blocked.
3. Tie-break by ascending `system_id`, then ascending `resource_id`.
4. Assign consecutive `step_no` only after the full ordered list is formed.

This is corroborated by `dataset/sample_output.csv`: for `case_29`, flow disable precedes delete/redact/anonymize and final checks progress absent/present/redacted/anonymized/flow-disabled. For `case_26`, final verification has the same ordered category sequence including restore-blocked.

## Safe-remediation dependency rule

The specification separately requires disabling flows and blocking unsafe restores before changing dependent records, and downstream copies before their source where the dependency requires it. Build a dependency graph only from evidenced relationships (for example, a connector to a target or a backup restore path). The official text does not define a universal graph or a rule to override the prescribed operation ordering; record conflicts for review instead of fabricating dependencies.

## Template by decision

| Decision | Steps |
| --- | --- |
| `NOT_APPLICABLE` | `[]`. |
| `COMPLETE` | Only the required final-state verification steps, all evidence-backed. Retained records use `VERIFY_RECORD_PRESENT`; compliant redacted/anonymized/absent records use the corresponding verifier; blocked flows/restores use their verifier. |
| `INCOMPLETE` | One finding for each evidenced violation/risk, followed by its policy action, then verifications for every remediated process/record and policy-required final retained record. Findings cite proof; remediation and future verifications cite `""`. |

Use `REPORT_REMAINING_RECORD` for data that policy requires deleted but is present. Use `REPORT_EXPOSED_PII` where a record is permitted to remain but is still identifiable contrary to a redact/anonymize rule. Use `REPORT_ACTIVE_DATA_FLOW` and `REPORT_RESTORE_RISK` for recreation risk. Sample examples: `case_09` uses restore-risk/block/verify; `case_32` uses exposed-PII/redact/verify.

## Deterministic ordering key

Implement a map from phase and operation to their table position and sort `(phase_rank, operation_rank, system_id, resource_id)`. Apply a stable sort. Do not derive an ordering from evidence timestamps, case IDs, text order, or reported workflow status.
