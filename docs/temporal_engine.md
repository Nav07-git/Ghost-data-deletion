# Temporal resource-state reconstruction (Stage 5)

## Scope and integration

`problem_statement.md` and `AGENTS.md` sections 6.2, 6.5 and 6.6 govern cutoff and evidence handling. Stage 5 reconstructs internal resource facts only. It does not apply `dataset/deletion_rules.csv`, issue final deletion statuses, construct `steps_json`, or perform deletion. The rule file was inspected for category vocabulary, without importing its required actions into this component.

```python
from pathlib import Path
from code.identity import IdentityResolver
from code.evidence.catalog import EvidenceCatalog
from code.evidence.ocr import TesseractOCR
from code.temporal import TemporalReconstructor

dataset = Path("dataset")
resolver = IdentityResolver.from_csv(
    dataset / "user_identities.csv", dataset / "user_audit_log.csv"
)
catalog = EvidenceCatalog.from_manifest(
    dataset / "evidence_files.csv", dataset,
    identity_resolver=resolver, activity_path=dataset / "system_activity.csv",
    ocr=TesseractOCR(cache_dir=Path(".cache/evidence")),
)
reconstructor = TemporalReconstructor(catalog)
identity = resolver.resolve(request["email"], as_of=request["audit_at"])
facts = reconstructor.reconstruct(identity=identity, audit_at=request["audit_at"])

# Production integration includes the Stage 2 authorization gate:
gated = reconstructor.reconstruct_request(request)
```

`reconstruct_request()` uses the existing public Stage 2 classifier, including its configured real provider, cache and usage behavior. `NOT_DELETE` returns internal disposition `NOT_AUTHORIZED`, with no identity/resource work. `UNCERTAIN` returns `INTENT_REVIEW_REQUIRED`, never a competition output status. Tests inject the existing offline deterministic classifier explicitly; the temporal implementation contains no mock provider or new model calls.

`reconstruct()` is a lower-level, read-only evidence API. It requires a Stage 3 identity and re-resolves it when its cutoff differs. An unresolved or ambiguous identity produces no guessed ownership. Diagnostic runs deliberately inspect this low-level API for all requests, including the ten non-deletion evaluation rows, to review cutoff and coverage behavior. They do not authorize deletion or produce verification steps for those rows.

## Architecture and returned facts

| Module | Responsibility |
| --- | --- |
| `code/temporal/models.py` | Resource keys, timestamped facts, assertions, dimension results, conflicts, replica comparisons and request results. |
| `code/temporal/timeline.py` | One-time projection of Stage 4 observations into typed, scoped assertions and timestamp bounds. |
| `code/temporal/conflicts.py` | Dimension reduction, equal-time conflicts, native field disagreements, and separate replica comparisons. |
| `code/temporal/reconstructor.py` | Exact indexed candidate lookup, strict cutoff filtering, attribution, timelines, observed reappearance sequences and intent integration. |
| `code/temporal/diagnostics.py` | Reproducible sample/full-corpus measurements and source-backed diagnostics; optional internal JSONL timelines. |

Keys retain `(system_id, resource_id, replica, environment)`. The replica/table label supplied by Stage 4 is retained literally; an unqualified observation is not assumed to concern a particular primary or replica. A category conflict keeps all source categories and selects none. These are evidence-scoped instances, not a claim to have identified every physical copy.

Each `ResourceTimeline` retains stable subject, attribution status, exact attributed observations and ownership bases, events, extraction uncertainties, conflicts, unselected-evidence reasons and four independent dimensions:

| Dimension | Internal states and meaning |
| --- | --- |
| `record_state` | `PRESENT`, `ABSENT`, `UNKNOWN`, `CONFLICTED`: existence of this scoped resource. |
| `treatment_state` | `REDACTED`, `ANONYMIZED`, `UNKNOWN`, `CONFLICTED`: observed treatment labels, not certification of field removal. |
| `flow_state` | `ACTIVE`, `DISABLED`, `UNKNOWN`, `CONFLICTED`: configuration/readback of a data movement process. |
| `restore_state` | `ENABLED`, `BLOCKED`, `UNKNOWN`, `CONFLICTED`: restore-control configuration, independent of archive existence. |

Supporting observation hashes, participant-visible evidence IDs, field-level source data, raw content, exact identifiers/nulls, source path/location, source/event/capture/availability timestamps and basis remain accessible. No selected dimension discards the earlier source events. Documents with subject attribution but no grounded resource ID remain `unscoped_observations`. Indexed candidates that fail ownership remain separately identified; all original unattributed evidence remains in the catalog.

## Timestamp and admissibility contract

Every known event, observation, manifest capture, declared capture/export and availability bound must be no later than `audit_at`, inclusively. Later-captured evidence never backfills an earlier cutoff, even if it describes an old event. Exclusions retain observation/evidence IDs and reasons, separately from accepted facts. Invalid explicit timestamps do not silently become valid capture-time observations.

| Evidence type | Observation ordering time | Other constraints and preserved distinctions |
| --- | --- | --- |
| SQL | Snapshot observation/capture time from Stage 4, not business `updated_at`. | Manifest capture and explicit capture fields must be eligible. `updated_at` remains a field; it does not move a captured row back in time. |
| JSON | Explicit/inherited observation, recorded or snapshot time supplied by Stage 4. Capture bound if none exists. | Original ancestor timestamp fields and their JSON paths are retained in `Observation.time_context`. All declared availability/capture/export bounds are checked, even if a child has an older timestamp. |
| LOG/TXT readbacks | Explicit observation/event timestamp. | File capture must also be eligible. Missing or timezone-ambiguous times retain the text but cannot establish a selected current state. |
| Activity CSV | Activity `event_time`; Stage 4 uses this as the only supplied availability/capture bound. | No separate activity ingestion timestamp is provided. A later explicit availability value, if supplied by another adapter, is checked. All operation outcomes remain claims. |
| Native PDFs | Capture-bound document observation when no structured observation timestamp exists. | Historical/business dates and split date/time cells remain exact source text. No timestamp is invented from loose prose. |
| PNG/OCR | Capture-bound observation unless a structured time was extracted. | OCR text, confidence, coordinates and limitations remain. It cannot independently establish a selected dimension in this conservative reducer. |

`event_at`, `observed_at`, `captured_at`, `available_at` and all exact declared timestamp bounds are distinct fields on a `TemporalFact`. If an event/observation follows the evidence's capture, the inconsistency is recorded and its assertions are not treated as reliable state proof. The official specification supplies no clock-error repair rule. Business future dates such as retention expiry remain fields; they are not evidence availability timestamps.

An optional Stage 4 support-admissibility hook prevents a future-available or invalidly timed ownership relationship from establishing ownership of an otherwise earlier observation. Its default preserves Stage 4 behavior. Stage 4 now also exposes its existing bounded exact candidate lookup as `candidate_indices()`; no new identity matching rule was introduced.

## Claims, observations and reduction

Projection distinguishes direct native snapshots, explicit state readbacks, operation claims, relationship facts, trace context, scope observations, documents and OCR observations. Configuration assertions are typed flow/restore assertions with the exact flag's field path in their basis.

- Native SQL/JSON resource rows establish existence when they are actual resource observations, rather than operation claims or empty scopes. Explicit resource-scoped `NOT_FOUND`/404/zero-row readbacks establish absence only for that scope. Positive result/hit counts establish scoped presence.
- A reported operation success or failure cannot assert presence, absence, completed treatment or process state. For example, a later `DELETE_RECORD/SUCCESS` does not override a prior explicit present snapshot; a failure does not override an absent readback.
- `account_status` describes a logical account, not physical record existence. The supplied `dataset/evidence/records/customer_data_snapshot_bundle_20260915.json` includes actual tombstone rows whose `account_status` is `DELETED`. Those tombstones are `PRESENT`, and their direct identifier fields remain available for Stage 6.
- Explicit treatment labels remain labels. A `REDACTED` record containing an email stays present with that exact email field; Stage 5 makes no compliance determination. Removing an identifier from one response does not certify irreversible anonymization.
- The latest reliable, attributed, scoped observation selects each dimension. No universal format ranking is imposed. Equally timed incompatible assertions remain `CONFLICTED`; a later capture or source-line number is not a semantic tie-break. A later unresolved competing assertion also prevents false certainty.
- A later direct readback may establish the current dimension after earlier contradictions, but earlier conflicts and all events remain available. Field disagreements at the same observation time are retained even when both sources agree the row exists.
- Natural numeric source ordering preserves `line:2` before `line:10`; deterministic ordering uses observation time, capture time and source location. Array indices/source order never resolve contradictory meaning.

The latest observation is the **best-supported observation at the cutoff**, not proof of continuous unchanged state until that cutoff. No staleness TTL or missing-event assumption is supplied by the competition.

## Absence, replicas and recreation

No absence is inferred from missing search results across the corpus, an incomplete export, an anonymous row or an empty table without established coverage and subject ownership. A generic upstream `SCOPE` fact may prove absence only when it explicitly supplies `complete=True`, includes this exact resource in `scope_resource_ids`, has `records=[]`, and is independently attributed. This is a documented adapter contract, not a claim that the supplied `snapshot_scope` tables promise exhaustive coverage. Their origin/time rows do not satisfy it automatically.

Replica observations stay separate. Comparisons group exact logical `(system, resource)` only after attribution, with different replica/environment keys. State differences and common explicitly returned field differences have source IDs and observation times. Different-time comparisons are labeled `DIFFERENT_OBSERVATION_TIMES`; missing fields are not silently set to null. Missing primary rows do not become primary `ABSENT`, and resource suffixes never create a relationship.

Reappearance detection requires reliable confirmed `ABSENT → PRESENT` observations at strictly increasing times for the **same instance**. A prior present observation and intervening operation claims are included when available. Repeated presence, an old sync event, different replicas or unresolved equal-time contradictions do not form a sequence. The causal process remains `NOT_ESTABLISHED`; temporal coincidence with a sync/restore claim is not causal proof. An active configuration can describe a possible future data path without an observed recreation.

## Stage 4 limitations retained

The three sample ownership gaps (`case_01`, `case_02`, `case_04`) remain without resources; the nine post-cutoff-only evaluation identities (`case_534`–`case_542`) receive no eligible resource timeline. No sample answers, numeric case/resource convention or similar name supplies a missing link.

For `case_63`, `activity_4008` and `evidence_60` retain the unresolved marketing resource/contact relationship documented in `docs/evidence_acceptance_review.md`. The screenshot is a candidate observation, not a confirmed ownership assertion or new identity alias. The export email reading in `evidence_23` likewise retains ambiguity, affecting `case_33` and `case_52`. OCR's `$3://` archive URI is not rewritten as `s3://`.

Stage 4 confirmed file coverage was 508/518. The Stage 5 resource-scoped confirmed-file measure is 507/518 because `case_61` has only attributed image regions without a grounded resource ID (`evidence_46`, `region:17`, `region:28`, `supplemental_region:1`). Those observations remain available as **unscoped** evidence; they were not lost or assigned an invented object ID. This measure differs from request coverage by any resource, which is 509/518 and can include activity-only/candidate facts.

## Reproduction and measurements

Use the existing Stage 4 dependencies and project-local Tesseract setup in `README.md`. No new dependency or model is needed.

```powershell
python -m pytest -q
python -m code.temporal.diagnostics
python -m code.temporal.diagnostics --timelines-jsonl .cache/temporal/timelines.jsonl
```

The optional JSONL is an internal full-provenance artifact, not competition output. Do not include caches or dataset material in the submission archive.

The validated suite has **190 passing tests**, including **68 temporal tests**. It covers explicit snapshots, claims versus observations, deletion/reappearance, replicas and field differences, equal-time/out-of-order events, missing/invalid times, future capture/event/availability and inherited JSON bounds, complete versus partial scopes, historical/shared/conflicting identity, flow/restore configuration, source treatment labels retaining identifiers, deleted-account tombstones, historical event versus snapshot/report times, OCR preservation, deterministic ordering and actual Stage 4 integration.

The measured run projected **8,880 observations once**. Across 518 evaluation rows, it produced **1,553 request-resource instances** (1,552 distinct keys): **1,267 PRESENT, 113 ABSENT, 173 UNKNOWN**, with three attribution-conflict records and zero selected `CONFLICTED` dimensions. It observed 135 active/39 disabled flow configurations and 27 enabled/38 blocked restore controls; one flow and seven backup restore dimensions remain unknown among their applicable categories. A single `REDACTED` treatment label was selected without certifying its fields.

The 32 samples produced 86 instances: 63 PRESENT, nine ABSENT and 14 UNKNOWN, across 29 covered requests. The evaluation run excluded 985 post-cutoff candidate observations; samples excluded 41. These counts concern request-candidate pairs, and individual exclusions can have several timestamp reasons.

No eligible observed recreation sequence, replica-state divergence or comparable replica-field difference was established in this run. There were 248 evaluation logical resource groups with multiple attributed scope/instance keys, but differing times, missing ownership/coverage or agreeing comparable fields do not establish drift. Synthetic adversarial tests verify the detection logic; zero observed findings does not prove global synchronization or absence of recreation risk.

Measured evaluation resolution/reconstruction took **1.069 seconds**, average **2.065 ms**, worst **10.351 ms** per request, after **10.587 seconds** of one-time initialization under Python allocation tracing. The measured Python peak was **96,261,839 bytes** (about 91.8 MiB), excluding native/external-process allocations. The warm run used 22 OCR cache hits and zero model calls. All dataset-file hashes matched before and after. Exact generated measurements, category counts, per-case coverage/conflicts and citations are in `code/evaluation/temporal_diagnostics.md`; runtimes vary by machine and cache.

Stage 5 is complete within these conservative evidence limits. No Stage 6 policy engine, final statuses, remediation or canonical step generation was implemented. `log.txt` records this turn.
