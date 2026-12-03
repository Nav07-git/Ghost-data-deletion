# Dataset inventory

All participant-facing inputs are under `dataset/`; no organizer-only files may be used. Counts below are observed in this checkout.

| Path | Rows/items | Purpose |
| --- | ---: | --- |
| `dataset/deletion_requests.csv` | 518 | Evaluation cases; only required prediction input. |
| `dataset/sample_deletion_requests.csv` | 32 | Public sample requests. |
| `dataset/sample_output.csv` | 32 | Canonical sample serialization/outcomes (10 complete, 22 incomplete). |
| `dataset/user_identities.csv` | 850 | Current identity snapshot. |
| `dataset/user_audit_log.csv` | 306 | Historical email/phone/hash changes. |
| `dataset/system_activity.csv` | 4,011 | Global operational claims/events, including unrelated decoys. |
| `dataset/deletion_rules.csv` | 15 | Required policy treatment. |
| `dataset/evidence_files.csv` | 94 | File manifest (`file_id`, path, origin, capture time). |
| `dataset/output.csv` | 0 | Blank template, not an answer source. |

## Evidence corpus

`dataset/evidence/` contains 94 manifest-backed files: 24 SQL, 28 JSON, 26 logs, 11 PNG screenshots, 4 PDFs, and 1 text handover. The manifest identifies path, origin, and capture time, for example `evidence_05 -> evidence/databases/customer_data_read_replica_20260921.sql` captured `2026-09-21T10:00:00Z`; it does **not** identify a case or subject.

| Format/path family | Count | What it can establish and attribution anchors |
| --- | ---: | --- |
| `evidence/databases/*.sql` | 24 | SQLite-compatible snapshots. Tables expose `resource_id`, user/customer/subject reference, email/phone/hash, `updated_at`, flow enabled, and restore allowed. Compare primary, read/reporting/regional/failover tables at snapshot time for drift. Example: `customer_data_inventory_20260524.sql`. |
| `evidence/records/customer_data_snapshot_bundle_*.json` | 13 | Timestamped snapshot bundles; use nested snapshot values and IDs/identifiers. |
| `evidence/records/service_resource_export_*.json` | 11 | Service exports with timestamp, region and service-specific resources. |
| Other JSON records | 4 | Connector configuration, analytics report, export jobs, and audit ledger/manifest records, each with resource and subject or identifier fields. |
| `evidence/logs/*.log` | 26 | Timestamped service traces/events; correlate `resource_id`, subject/customer reference, email/hash, correlation key, system and outcome. Example: `operations_stream_me_central_20260203.log`. |
| `evidence/images/*.png` | 11 | UI screenshots requiring visual extraction of resource ID, identity/alias, displayed state, and visible time/context. E.g. `account_admin_console_20260926.png` shows account `account_5762`, `user_11`, direct identifiers; `backup_restore_console_20260429.png` shows archive `backup_9287` and email; `support_ticket_console_20260524.png` shows `support_1034`, customer and email. |
| `evidence/documents/*.pdf` | 4 | Business artifacts whose text and layout supply IDs and direct identifiers: account/order statement, support attachment, legal-retention register, and security-retention extract. |
| `evidence/records/customer_account_handover_20261001.txt` | 1 | Time-stamped compact records with system, resource ID, category/state, and identity/reference. |

The four PDFs were structurally read. Examples: `account_history_report_20260718.pdf` ties `user_18`, email, statement and order; `delivery_correction_attachment.pdf` ties `support_001`, email/phone/order and capture time; `legal_retention_register_20260529.pdf` ties retained orders to `user_08`, `user_12`, etc.; `security_retention_extract.pdf` ties `audit_record_003` to `user_03` and a retain-until time.

## Observed operational vocabulary

`system_activity.csv.event_type` contains `ANONYMIZE_RECORD`, `BLOCK_RESTORE`, `CHECK_DATA_FLOW`, `CHECK_RESTORE_ACCESS`, `CLASSIFY_REQUEST`, `CREATE_EXPORT`, `DELETE_RECORD`, `DISABLE_DATA_FLOW`, `INDEX_RECORD`, `LINK_RESOURCE_IDENTITY`, `REDACT_RECORD`, `REFRESH_CACHE`, `RESTORE_BACKUP`, `RETAIN_RECORD`, `SEND_EMAIL`, `SYNC_RECORD`, `UPDATE_RECORD`; `reported_result` is `SUCCESS`, `PARTIAL`, or `FAILED`. These are observed activity vocabulary, not a replacement for the permitted output-operation list.

## Evidence selection protocol

1. Discard manifest entries and activity/events after the case `audit_at`.
2. Resolve the subject alias set first; search all evidence formats with aliases, stable ID, hashes, and grounded resource IDs.
3. Parse the content; use the manifest only to map a proof back to its `file_id` and validate capture time.
4. Keep unrelated results as decoys. Cite the actual proof (`file_id`, `activity_id`, or `audit_id`) in emitted steps.
