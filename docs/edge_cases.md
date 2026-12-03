# Edge cases and specification gaps

## Confirmed edge cases

| Area | Required handling | Supporting example/path |
| --- | --- | --- |
| Historical identity | A request email can be historical; resolve from current identity plus audit changes before searching evidence. | `dataset/user_audit_log.csv`; `problem_statement.md` rules. |
| Time travel | Exclude any evidence captured/occurred after the individual `audit_at`, even when it depicts a later correct state. | `AGENTS.md` 6.2; manifest `captured_at`. |
| Claimed success | Treat `reported_status` and `system_activity.reported_result` as claims; proof must establish state. | `deletion_requests.csv`; `system_activity.csv`. |
| Replica drift | Primary success is insufficient if regional/read/reporting/failover copies remain. | paired tables in `evidence/databases/customer_data_read_replica_20260921.sql` and `customer_data_failover_replica_20260920.sql`. |
| Active recreation | A sync/import/connector that can repopulate prohibited data makes an otherwise deleted profile incomplete. | `connector_subscriptions.enabled` in inventory SQL; sample `case_20`. |
| Restore risk | Retained backup with restore access is a violation; block restore before dependent deletion. | `backup_restore_entries.restore_allowed`; sample `case_09`. |
| Required retention | Security records within supplied retention and active legal holds must remain; include present verification in the final state. | rules 12–13; `security_retention_extract.pdf`; `legal_retention_register_20260529.pdf`. |
| Tombstones | Keep stable user reference where needed, remove direct identifiers; PII left in a tombstone is exposed PII, not a whole-record delete. | rule 15; sample `case_31`/`case_32`; `deleted_account_reference_20260310.png`. |
| Shared support context | Shared support messages are redacted; a solely subject-owned support attachment is deleted. | rules 05–06; `support_ticket_console_20260524.png`, `delivery_correction_attachment.pdf`. |
| Analytics/telemetry | If attributable, anonymize rather than delete. Presence alone is not necessarily bad once irreversibly unlinkable. | rules 07–08; `customer_analytics_report_20260907.json`; sample `case_22`. |
| Negative evidence | A `NOT_FOUND`/404 or absent row can prove that specified resource, at that time; it does not prove all copies globally. | `customer_account_handover_20261001.txt`; log lookup traces. |
| Non-English request text | Request text may be multilingual; authorization must be determined from meaning, not English keywords alone. | `deletion_requests.csv` includes Korean, Japanese, Portuguese, Spanish, French. |

## Ambiguities to preserve, not invent

- The official documentation does not enumerate every data category that an arbitrary evidence record might represent, a precise PII-field taxonomy beyond named examples, or rules for contacts/addresses/payment details in documents.
- It does not prescribe a canonical treatment for contradictory evidence at the same time, timezone parsing beyond ISO UTC inputs, email plus-address normalization, or what constitutes an exhaustive search.
- It does not state what to emit when policy condition facts are unknown (for example, whether a support attachment is exclusively subject-owned) or when a retention date is missing.
- It does not specify whether direct identifiers embedded in a retained legal record are to be redacted; rule 13 only says retain when an active legal hold is supplied.

Escalate these as explicit “insufficient evidence/specification” internal states; do not fabricate output operations. A production policy owner must choose any fallback before a submission system converts uncertainty into a result.
