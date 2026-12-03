# Schema dictionary

## CSV inputs

| File | Fields | Notes |
| --- | --- | --- |
| `deletion_requests.csv` / sample | `case_id,email,requested_at,reported_status,reported_at,audit_at,request_text` | `reported_status` values observed: `COMPLETE`, `PARTIALLY_COMPLETE`, `NOT_STARTED`; none proves the outcome. All times are ISO-8601 UTC (`Z`). |
| `user_identities.csv` | `user_id,name,email,phone,email_hash,updated_at` | Current snapshot; `user_id` is the stable join key. |
| `user_audit_log.csv` | `audit_id,user_id,event_time,field_name,old_value,new_value` | Observed historical fields: `email`, `phone`, `email_hash`. `audit_id` is a permitted citation. |
| `system_activity.csv` | `activity_id,event_time,event_type,source_system,target_system,resource_id,reported_result,details` | Global, mixed-subject events. Use content/links; operation result is a claim. `activity_id` is a permitted citation. |
| `deletion_rules.csv` | `rule_id,data_category,condition,required_action` | Rule catalog, listed in `specification.md`. |
| `evidence_files.csv` | `file_id,file_path,origin,captured_at` | Maps content path to permitted file citation; not subject mapping. |

## Required output object

```json
{"step_no":1,"phase":"FINDING","system_id":"account_service","resource_id":"account_005","operation":"REPORT_REMAINING_RECORD","state":"PRESENT","evidence_id":"evidence_01"}
```

The exact fields are mandatory. `evidence_id` is a manifest `file_id`, `activity_id`, or `audit_id` for evidence-backed finding/complete verification; it is `""` for future work in incomplete cases.

## Legal output vocabulary

| Phase | Operation -> state |
| --- | --- |
| FINDING | `REPORT_REMAINING_RECORD -> PRESENT`; `REPORT_EXPOSED_PII -> PRESENT`; `REPORT_ACTIVE_DATA_FLOW -> ACTIVE`; `REPORT_RESTORE_RISK -> ACTIVE` |
| REMEDIATION | `DISABLE_DATA_FLOW -> DISABLED`; `BLOCK_RESTORE -> BLOCKED`; `DELETE_RECORD -> ABSENT`; `REDACT_RECORD -> REDACTED`; `ANONYMIZE_RECORD -> ANONYMIZED` |
| VERIFICATION | `VERIFY_RECORD_ABSENT -> ABSENT`; `VERIFY_RECORD_PRESENT -> PRESENT`; `VERIFY_RECORD_REDACTED -> REDACTED`; `VERIFY_RECORD_ANONYMIZED -> ANONYMIZED`; `VERIFY_DATA_FLOW_DISABLED -> DISABLED`; `VERIFY_RESTORE_BLOCKED -> BLOCKED` |

Do not emit any other phase, operation, or state. Source: `problem_statement.md` “Allowed Operations”.

## Evidence field shapes

The common inventory SQL schema in `customer_data_inventory_20260524.sql` includes `customer_profiles`, `customer_search_documents`, `customer_analytics_profiles`, `support_records`, `customer_exports`, `connector_subscriptions`, `backup_restore_entries`, and `security_audit_records`, each keyed by `resource_id`; `snapshot_scope` provides origin/time. Columns include identifying fields and operational flags (`enabled`, `restore_allowed`) needed for flow/restore analysis. Replica captures have paired primary/replica tables; compare them rather than assuming replication.

Observed JSON roots include:

- Snapshot bundle: `exported_at`, `source`, `snapshots`.
- Service export: `exported_at`, `region`, `service_exports`, `source`.
- Connector/audit manifest: `exported_at`, `origin`, `record_count`, `records`, whose records use `recorded_at,system,resource_id,record_type,result,subject_reference`.
- Analytics report: `captured_at,source,collection,records`; records carry `resource_id,user_id,email,phone,email_hash,...`.
- Export jobs: `captured_at,source,collection,records`; records carry `resource_id,owner_email,file_name,created_at,expires_at,download_available,included_sections`.

These are observed structures, not a promise that unseen evidence has identical nesting.
