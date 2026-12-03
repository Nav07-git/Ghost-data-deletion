# Stage 4 evidence extraction and attribution

Stage 4 exposes source observations and their identity links. It does not reconstruct final resource state, classify deletion compliance, plan remediation, or generate competition output. No RAG, embeddings, or vector database is used.

## Integration

```python
from code.identity import IdentityResolver
from code.evidence import EvidenceCatalog
from code.evidence.ocr import TesseractOCR

resolver = IdentityResolver.from_csv(
    "dataset/user_identities.csv", "dataset/user_audit_log.csv"
)
catalog = EvidenceCatalog.from_manifest(
    "dataset/evidence_files.csv",
    "dataset",  # manifest file_path values are relative to dataset/
    identity_resolver=resolver,
    activity_path="dataset/system_activity.csv",
    ocr=TesseractOCR(".cache/evidence"),
)
identity = resolver.resolve(request_email, as_of=audit_at)
matches = catalog.observations_for_identity(identity, audit_at)
```

The catalog parses each file once, retaining a `ParseResult` for every manifest row, including missing, corrupt, unsupported, and partially interpreted sources. `PARSED` means extraction completed, not that the source proves compliance. `LIMITED` retains usable facts and explicit limitations. `FAILED` and `UNSUPPORTED` require action; they never mean no relevant data exists.

## Observation and provenance

`Observation` retains a deterministic observation hash, participant-visible evidence ID, original source path/format, source system, resource ID, supported category, exact typed identifiers and their roles, full record fields, original content, source state wording, observation time, capture time, replica/table identity, explicit resource relationships, extraction method, source location, and uncertainty messages.

Attribution is a separate `AttributedObservation` containing supported stable user IDs, status, and `AttributionBasis` proof locations. Raw observations are never overwritten by inferred ownership. Unknown fields/categories/states remain unknown. Exact original identifiers and nulls are preserved. Source system/category mappings describe documented schema conventions and contain no case-specific values.

## Format-specific behavior

| Parser | Behavior and provenance |
| --- | --- |
| SQL | Executes the snapshot in an isolated in-memory SQLite database with extension loading disabled, an execution budget, and an authorizer rejecting external attachment, dangerous pragmas, and external file functions. Reads tables/schema and every row; retains embedded JSON and nulls. Table/row locations and distinct primary/replica tables are preserved. Rejected snapshots produce a failure diagnostic; partial execution is not exposed as a complete snapshot. |
| JSON | Traverses objects, arrays, nested records, service exports, and snapshot bundles. Retains exact JSON paths, inherited source/capture context, nested fields, selectors, and explicit resource IDs. Empty collections are scope observations, not user-level absence proof. |
| LOG/TXT | Handles key/value, pipe, bracketed application, syslog, escaped runtime, structured JSON, and shift-handover formats. Retains original multiline entries and first line numbers. Distinguishes operation claims, trace context, and readback observations. A reported delete success never becomes an absent state. |
| PDF | PyMuPDF native text and blocks first; pdfplumber tables and additional native text second; Tesseract only when a page is image-based or native extraction is insufficient. Retains every page, word/block coordinates, table cells, methods, and failures. |
| PNG | Uses local Tesseract with word confidence and pixel boxes. Pillow preprocessing applies grayscale, autocontrast, and 2× upscaling. Coordinates are mapped back to original pixels. Spatial lines retain context; low-confidence regions are flagged. |
| Activity CSV | Retains all `activity_id` values, source/target systems, resource IDs, event type/time, details, and reported result. Operation claims remain distinct from snapshots. Explicit catalog identity links can ground ownership; ordinary prose mentions alone cannot. |

## PDF inspection and OCR

All four supplied PDFs were inspected as rendered pages and extracted structurally. They contain seven pages total and native text with tables; **none is a scanned-only PDF**. Synthetic raster-only PDF fixtures exercise the scanned-page path through actual Tesseract. Native-page tests prove that OCR is not called unnecessarily. A native extractor failure is tested against pdfplumber recovery; corrupt PDFs and missing OCR produce explicit failures/limitations.

The source PDFs include split date/time cells. Their exact text and table cells are preserved without adding missing punctuation or inventing a canonical timestamp. Raw text is retained alongside all structured extraction. A page with no usable native/OCR text remains unresolved and cannot prove absence.

All eleven supplied PNGs were visually inspected and processed with actual Tesseract. OCR recovered useful identifiers but also produced spelling/layout errors, such as a mistaken letter in an email address and split rows. These are retained exactly, not repaired from the identity directory or fuzzy matching. Every screenshot remains `LIMITED` pending review of OCR and spatial associations. See the generated file/page accounting in `code/evaluation/evidence_diagnostics.md`.

Tesseract 5.4.0 is extracted under `.tools/tesseract/` in this checkout. The project-local setup does not install a Windows application, change the registry, or change system PATH. The executable is discovered relative to the repository or configured through `TESSERACT_CMD`. `pytesseract` is only the Python bridge. Missing executable/language data is an explicit extraction limitation. README documents setup, a checksum-pinned portable extraction script, and optional `.venv` isolation in VS Code.

OCR cache keys include original image bytes, extractor version, Tesseract version, language, preprocessing scale, and segmentation settings. Cached word text, boxes, and confidence remain auditable. The default English OCR configuration fits these screenshots; other scripts require appropriate language data and an explicit configuration change.

## Exact attribution and temporal filtering

The Stage 3 public `lookup_identifier()` extension supports exact time-aware lookup by stable ID, email, phone, and email hash. Historical aliases are retained, and ambiguous aliases remain ambiguous. Names, domains, substrings, and hash prefixes never establish ownership.

Attribution uses typed subject/lookup/participant fields. Emails appearing only in incidental message text are retained as mentions and do not establish ownership. Explicit multi-participant records remain shared. Conflicting subject fields are ambiguous. Scope/document rows without sufficient ownership proof remain unattributed.

Relationships can use an exact `(system, resource, replica)` key, a file-local/system-local trace ID, an explicit parent-resource relationship with a named system, or an exact artifact filename connected by an explicit catalog link. Relationship proofs must themselves be admissible. No arbitrary cross-user alias merging or resource-ID fragment matching occurs. Different replicas are not collapsed or assumed synchronized.

Screenshot line grouping separates a detected bordered detail pane from the main table. An additional PSM 6 Tesseract pass retains independent pane readings and original-image pixel coordinates. A panel ownership observation requires both an exact resource heading and an explicit ownership label; activity/history sections terminate that relationship scope. Conflicting readings stay reviewable mentions. Unknown stable subjects cannot inherit another user's ownership, and unmapped explicit contact identifiers make resource-derived ownership ambiguous. These checks never expand Stage 3 aliases.

`audit_at` filters both the evidence capture time and its observation/event time. Later relationship evidence cannot backfill an earlier audit. This exposes admissible source facts; ordering and reducing those facts into a final state belongs to Stage 5.

## Optional visual-model fallback

`VisualFallback` accepts an explicitly injected production `VisualModelProvider` adapter. It runs only after insufficient/low-confidence deterministic extraction or OCR. It validates JSON region text/geometry/confidence, retains provenance and review limitations, caches by image/prompt/provider/model/settings, and records actual returned tokens, latency, pricing assumptions, cost, failures, and cache hits through the shared usage tracker.

No external visual provider is bundled or selected automatically, and no model was invoked for this corpus. Unknown costs/tokens remain unavailable. Test providers exist only in test code. A model interpretation never overwrites native/OCR text; conflicting readings remain reviewable rather than being promoted to certainty.

## Diagnostics and limitations

Run `python -m code.evidence.diagnostics` to regenerate inventory, per-file statuses, source/category counts, attribution counts, all-request coverage, PDF page methods, replica/restore facts, activity correlations, runtime, and Python allocation peak. Hash comparisons verify that input evidence stayed unchanged during ingestion. Python allocation measurements exclude native-library and external-process memory.

Confirmed file coverage means at least one file observation with `ATTRIBUTED` or `SHARED` ownership; candidate coverage also includes `AMBIGUOUS` relationships. Neither guarantees every relevant resource has been discovered. Some supplied absent or anonymized snapshots contain no identifier and have no admissible explicit ownership link. Those gaps are reported rather than filled using a user-number/resource-number convention or canonical answers. Unattributed observations remain in the catalog for review and later explicitly grounded relationships.

Resource state, final policy treatment, and missing-resource inference are deliberately deferred. Stage 5 must not interpret `PARSED`, source operation success, an empty collection, or an unattributed record as deletion completeness.

## Verification on 2026-10-25

The acceptance-review suite passed **122 tests**, including **47 Stage 4 tests**. It covers all supplied PDFs and screenshots, a synthetic scanned PDF using the real local Tesseract executable, native tables and coordinates, native-parser recovery, missing OCR/corrupt files, unsafe SQL, replica collisions, exact historical aliases, shared/conflicting ownership, unknown stable subjects, unmapped contact identifiers, panel boundaries and labeled ownership provenance, successful and failed activity/trace/artifact relationships, post-cutoff exclusion and gap diagnosis, confirmed versus ambiguous coverage, deterministic provenance, and visual-adapter schema/cache/usage behavior.

All 94 files are accounted for: 83 parsed without recorded limitations and 11 screenshots parsed with explicit OCR limitations. The warm acceptance run uses 22 cached OCR passes and zero model calls. Sample confirmed file coverage remains 29/32. Evaluation candidate coverage remains 509/518; confirmed coverage is 508/518 after exposing an unresolved marketing resource/contact relationship. The nine original evaluation gaps contain only post-cutoff subject evidence. See [evidence_acceptance_review.md](evidence_acceptance_review.md) and the generated `code/evaluation/evidence_diagnostics.md` for individual source locations, before/after counts and all eleven image reviews. These observations do not establish completeness or classification accuracy. Stage 5 has not been implemented.
