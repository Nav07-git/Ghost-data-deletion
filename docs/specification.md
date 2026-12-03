# Authoritative specification

## Scope and decision

`problem_statement.md` is authoritative. For each row in `dataset/deletion_requests.csv`, decide at the row's `audit_at`, using only evidence available no later than that instant:

1. Whether `request_text` authorizes deletion. Access, correction, export, marketing opt-out, and other non-deletion requests are `NOT_APPLICABLE`.
2. The subject's current and historical identifiers.
3. The actual state of every relevant copy, retention record, data flow, and restore path.
4. Whether policy is fully satisfied: all required treatments applied, required retained records still available, and no prohibited data can be recreated.

`reported_status`, `reported_at`, `system_activity.reported_result`, workflow messages, and activity logs are claims, not proof. A later-captured item cannot alter an earlier audit. Sources: `problem_statement.md` sections “Input”, “Rules”, “Evidence Rules”; `AGENTS.md` sections 6.2, 6.5, 6.6.

## Output contract

Write root-level `output.csv`, exactly 518 data rows, sorted by `case_id`, with exactly:

```text
case_id,deletion_status,steps_json
```

`deletion_status` is one of `COMPLETE`, `INCOMPLETE`, `NOT_APPLICABLE`. `steps_json` is a valid JSON array; every object has exactly `step_no`, `phase`, `system_id`, `resource_id`, `operation`, `state`, and `evidence_id`. `step_no` begins at 1 and is consecutive. Object key order/whitespace is immaterial; array order is material. `NOT_APPLICABLE` always has `[]`.

For `COMPLETE`, emit only evidence-backed verification steps. For `INCOMPLETE`, emit evidence-backed findings, then all future remediation and future verification steps; the latter two use `evidence_id: ""`. Findings and complete-case verifications cite a participant-visible `file_id`, `activity_id`, or `audit_id`. See `dataset/sample_output.csv`, for example `case_09` (backup risk) and `case_32` (tombstone PII).

## Status conditions

| Status | Condition |
| --- | --- |
| `NOT_APPLICABLE` | The text does not authorize deletion; do no deletion/verification work. |
| `COMPLETE` | Every relevant copy has its rule-mandated treatment, retained records remain, and no active sync/import/restore can recreate prohibited data. |
| `INCOMPLETE` | An authorized request has any evidenced policy violation or recreation risk at `audit_at`. |

The supplied `reported_status` must never be treated as the actual outcome.

## Policy mapping

`dataset/deletion_rules.csv` defines 15 rules. DELETE: `USER_PROFILE`, `SECONDARY_IDENTIFIER`, `SEARCH_INDEX_ENTRY`, `CACHE_ENTRY`, `SUPPORT_ATTACHMENT` when solely subject-owned, `USER_EXPORT`, `MARKETING_PROFILE`. REDACT: a shared-context `SUPPORT_MESSAGE`, an email-containing `EMAIL_DELIVERY_LOG`, and an `ACCOUNT_TOMBSTONE` that needs the stable `user_id`. ANONYMIZE: attributable `ANALYTICS_PROFILE` and `PRODUCT_TELEMETRY`. RETAIN: in-period `SECURITY_AUDIT_LOG`, active `LEGAL_HOLD_RECORD`, and `BACKUP_ARCHIVE` when restore access can be blocked.

For a tombstone, retain only its stable subject reference; remove name, email, phone, email hash, and other direct identifiers. “Retain” does not mean a backup is harmless: restore access must be blocked where rule 14 applies.

## Identity linkage

The request email may be current or historical. Match it to `dataset/user_identities.csv` (`user_id`, name, email, phone, email_hash, updated_at), then expand that stable `user_id` through `dataset/user_audit_log.csv`, whose change rows carry `audit_id`, `event_time`, `field_name`, `old_value`, and `new_value`. Relevant aliases include the current and historical email, phone, and email hash, together with `user_id`, name where present, and grounded resource IDs. Email comparison should normalize case for matching; the specification does not prescribe a normalization algorithm, so preserve original evidence strings and document any implementation choice.

Evidence may instead identify the person by `customer_reference`, `subject_reference`, `user_id`, an alias, a hash, or an already-linked `resource_id`. The manifest alone does not establish identity or case membership. Sources: `AGENTS.md` 6.1/6.5/6.6; SQL example `dataset/evidence/databases/customer_data_inventory_20260524.sql`.

## Explicitly unresolved by the official contract

- It does not specify an exhaustive natural-language classifier, email canonicalization beyond identity resolution, conflict-resolution precedence for equally timely contradictory evidence, or a closed list of direct-identifier column names other than the tombstone examples.
- It does not define whether an evidence capture proves only its stated resource or global absence; treat absence narrowly and only as supported.
- It says operation order applies before system/resource sorting, but separately requires safe dependency ordering (disable/block before dependent records, downstream before source where required). This is an implementation ordering constraint, not a license to invent dependencies.
- It does not supply a general rule that all activity records create output steps; only relevant policy violations/final required states do.
