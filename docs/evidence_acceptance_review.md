# Stage 4 acceptance review — 2026-10-25

This review concerns extraction, ownership attribution, indexing and provenance only. It does not determine final resource states or policy outcomes. The authoritative sources are `problem_statement.md`, `AGENTS.md` sections 6.2/6.6, and the time-aware lookup contract in `docs/identity_engine.md`. Published sample answers were not used to establish ownership.

## Gap findings

The individual source paths, JSON locations, original requests, cutoffs and activity references are generated in `code/evaluation/evidence_diagnostics.md` under “Acceptance review: individual coverage gaps”. The review searches exact typed aliases (current and historical), stable IDs, extracted observations and raw source literals. Names are excluded from ownership matching. A negative search describes this supplied corpus, not proof that a person's data was deleted.

| Sample | Identity and cutoff | Root cause and disposition |
| --- | --- | --- |
| `case_01` | `user_01`, `2026-09-03T11:30:00Z` | `dataset/user_identities.csv` resolves the request, but no exact subject identifier occurs in the available evidence/activity observations or raw textual evidence. No identity change or explicit resource-ownership link supplies the missing anchor. This is a supplied subject/ownership evidence gap, not an established parser/index omission. Keep unattributed; do not infer `account_001` from its number. |
| `case_02` | `user_02`, `2026-09-04T15:00:00Z` | Same missing subject/ownership anchor after inspecting current/historical aliases and global activities. The name also occurs for another directory user (`user_262`); a similar name cannot connect records. No supported association with `account_002`. |
| `case_04` | `user_04`, `2026-09-07T10:20:00Z` | No exact subject or admissible ownership path. Anonymous analytics rows and empty snapshots cannot be assigned to this user without an independent link. Another directory user (`user_413`) has the same name. Do not infer analytics ownership or account ownership from numeric conventions. |

All nine original evaluation gaps (`case_534` through `case_542`) are **post-cutoff subject evidence only**. Each has two exact subject-bearing records in `dataset/evidence/records/security_audit_ledger_20261001.json` (`evidence_50`), captured and recorded at `2026-10-01T12:00:00Z`. Their cutoffs range from September 22 through September 30. The parser and index recovered these records; excluding them is required. Their exact resource IDs do not create an earlier ownership relationship, and the review found no eligible activity link for those resources. Stage 2 separately identifies these nine requests as non-deletion requests; that fact does not substitute for this source review.

## Changes and ownership safeguards

- `code/evidence/ocr.py` detects a uniquely bordered sidebar from pixels and separates it before grouping words into lines. Previously, words at the same height in unrelated panes could be coalesced. No fixed screenshot coordinates or resource names establish ownership.
- `code/evidence/image_parser.py` performs a second local Tesseract pass (PSM 6) on that detected detail pane. Raw primary and supplemental readings, confidence and original-image pixel boxes remain separate. A derived ownership record requires a resource heading and an explicit Owner/Account/Selector/customer_reference/subject label in the same bordered pane. The parser stops at history/activity sections. A query-history reference is not the selected record's subject.
- Conflicting panel OCR readings become mentions requiring review, rather than guessed identifiers. The source observations are never overwritten. Unlabeled nearby text and numeric suffixes do not create a join.
- `code/evidence/attribution.py` prevents an unknown explicit stable subject ID from inheriting someone else's resource ownership. A resource-only relationship with unrecognized explicit contact identifiers is an ambiguous candidate, not confirmed attribution or a new identity alias.
- `code/evidence/acceptance_review.py` reports each unresolved source gap dynamically. It never reads sample outputs and never promotes its diagnostic resource matches to ownership facts. Diagnostics distinguish confirmed file coverage from ambiguous candidate coverage.

Explicit panel ownership records were recovered for search (`evidence_09`), connector (`evidence_14`), export (`evidence_23`), backup (`evidence_32`) and security (`evidence_37`) images. Each retains the heading/owner boxes and extraction method. They improve provenance within already covered requests; they do not fill the three unsupported sample gaps.

## Before and after coverage

Coverage counts requests with at least one file observation, not all relevant resources or compliance accuracy. Activity-only matches are counted separately in diagnostics.

| Measure | Before acceptance review | After acceptance review |
| --- | ---: | ---: |
| Files accounted for | 94 | 94 |
| Parsed / limited / failed | 83 / 11 / 0 | 83 / 11 / 0 |
| Extracted observations | 8,604 | 8,880 |
| Attributed / ambiguous / unattributed observations | 4,240 / 0 / 4,364 | 4,264 / 2 / 4,614 |
| Sample requests with confirmed file evidence | 29 / 32 | 29 / 32 |
| Evaluation requests with candidate file evidence | 509 / 518 | 509 / 518 |
| Evaluation requests with confirmed file evidence | 509 / 518 | 508 / 518 |

The confirmed decrease is intentional. For `case_63`, `activity_4008` explicitly links `marketing_001` to `user_09` and the request's email. However, the screenshot `dataset/evidence/images/marketing_profile_console.png` (`evidence_60`, `region:7`) identifies `marketing_001` with `sj.park@naver.com` and a Korean phone number. Neither is an admissible alias of `user_09`. The activity supports a candidate relationship but does not establish that these screenshot contacts belong to that person. The screenshot is now `AMBIGUOUS`; the activity itself remains attributable. Resolving this requires additional identity/resource evidence, not fuzzy matching. No competing user's alias was silently added.

A second ambiguous observation is the export table OCR reading `ingrid.dahi@outlook.com` in `evidence_23`. The selected detail pane independently reads `ingrid.dahl@outlook.com`; both readings remain available. The table's spelling is not silently corrected. This does not remove that request's other confirmed evidence.

## Review of all eleven limited PNGs

Paths below are relative to `dataset/evidence/images/`. All eleven originals and their extracted text were reviewed. Important displayed system/resource/state/time fields were visually legible. Machine extraction is still limited: an exact storage URI and a conflicting table email remain unsafe to use automatically. Not every critical token is covered by the automatic confidence heuristic, and a high OCR confidence is not proof of correctness.

| PNG | Important source content and review result |
| --- | --- |
| `account_admin_console_20260926.png` | Account/resource IDs, email, phone and JST timestamps readable. Detail/history text recovered by supplemental OCR; no unlabeled ownership join added. |
| `search_index_inspector_20260901.png` | Selected resource, email, `customer_reference` and timestamp recovered with panel provenance. The different `user_9842` in query history is not selected-record ownership. The email retains its low primary OCR confidence. |
| `connector_management_console_20260807.png` | Flow ID, selector, destination, continuous-sync state and checkpoint/event details readable. Explicit selector relationship retained; neighboring decoy flow kept separate. |
| `analytics_profile_view_20260713.png` | User/profile IDs, contact identifier, metrics and dates readable. Supplemental pass improves active-session detail without interpreting policy treatment. |
| `customer_export_console_20260618.png` | Export ID, detail-pane owner, created/expiry timestamps and Ready/download state readable. Conflicting table email (`dahi` versus detail `dahl`) retained, not repaired. Low-confidence owner readings remain flagged. |
| `support_ticket_console_20260524.png` | Ticket/email/order/tracking references and delivery timeline readable. Staff names and message context are not new subject aliases. |
| `backup_restore_console_20260429.png` | Archive ID, explicit Account email, creation/retention timestamps and region readable. Native image displays an `s3://` archive URI, while OCR reads `$3://` and wraps its path: exact URI remains unresolved in machine text. Historical restore entries refer to other archives. No per-user `restore_allowed` field is displayed; its absence is missing evidence, not a readable “blocked” state. |
| `security_audit_explorer_20260905.png` | Audit-record ID, stable subject, recorded timestamp, event and signature label readable. Primary structured panel joins preserve low-confidence subject text; supplemental OCR also retains its independent reading. |
| `deleted_account_reference_20260310.png` | Stable user reference and related ticket/order/finance references readable. A tombstone resource ID is not literally displayed; only an independently explicit catalog relationship can supply that ID. No numeric ID invention. |
| `object_storage_browser_20260213.png` | Exact displayed filename, version, size and modified/capture dates readable. An internal object ID is not printed; catalog filename relationships remain necessary. |
| `marketing_profile_console.png` | Marketing ID, displayed contact details, Live state and refresh timestamp readable. The unresolved issue is conflicting ownership evidence, not illegible OCR. |

Every PNG stays `LIMITED`. Empty or failed extraction never proves absence; an unread or unmatched field never becomes a deletion fact. The four supplied PDFs still have seven native-text pages and no scanned-only pages. The real local Tesseract synthetic scanned-PDF test remains part of the suite.

## Validation and remaining limits

`python -m pytest -q`: **122 passed**, including **47 Stage 4 tests** and 75 intent/identity tests. New regression coverage exercises unknown stable IDs, unsupported numeric IDs, cross-pane separation, explicit owner labels and pixel provenance, activity/history boundaries, unrecognized contact identifiers, post-cutoff gap diagnosis and exclusion of ambiguous candidates from confirmed coverage. Existing tests cover the actual supplied PNGs/PDFs, synthetic scanned PDFs, OCR unavailability, parser failures, replicas, historical aliases and provider schema/cache/usage behavior.

`python -m code.evidence.diagnostics` completes over sample and full evaluation inputs. Its generated report contains current runtimes, file hashes, source counts, gap locations and OCR confidence measurements. Warm-cache verification uses 22 cached OCR passes (11 primary and 11 pane crops), zero external model calls, and no fabricated token/cost figures. Original evidence hashes remain unchanged. Syntax compilation and Git whitespace checks also pass.

Remaining limits are incomplete supplied ownership evidence, post-cutoff-only evidence, ambiguous resource/contact relationships, OCR spelling and layout uncertainty, and fields absent from the artifacts themselves. The implementation is suitable for Stage 5 integration only if consumers retain attribution status, provenance and uncertainties and do not equate candidate coverage with confirmed ownership or absence. The root `log.txt` records this acceptance-review turn. Stage 5 has not been started.
