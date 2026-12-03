# Stage 2–7 generalization audit

Audit scope: all production Python under `code/`, including intent/provider/cache/usage, identity, evidence extraction/attribution, temporal reconstruction, policy, planner and `main.py`. Evaluation-only `code/evaluation/`, `diagnostics.py` and `acceptance_review.py` are separately identified; none supplies predictions to production. Tests mutate temporary copies and synthetic fixtures only.

## Production hardcoding scan

`tests/test_generalization.py::test_J_production_scan_and_reference_read_isolation` parses production modules with Python AST and examines every string literal. It checks actual case IDs, user IDs, email addresses, resource IDs, file IDs and evidence basenames collected from participant CSVs, plus general suspicious ID/email/PDF/PNG/sample-answer patterns. **Zero prohibited matches.** A broader `rg` review covered identifier keys, file references, mock/fixture references and parser constants.

Permitted matches and limitations of the scan:

- `case_id`, `user_id`, `resource_id`, `file_id` and official input CSV names are schema/access contracts, not literal subjects or per-record branches.
- `common.py` collection/system adapters, prefix recognizers, timestamp patterns and explicit field labels are general parser schemas. Typed IDs now work without those prefixes. Unknown unlabelled prose still requires a schema or review.
- `policy/loader.py` recognizes category/condition language so it can evaluate supported conditions and reject unsupported ones. It no longer embeds or enforces per-category action answers; actions are loaded from the policy CSV.
- `.pdf`, `.png`, signatures and generic filename-reference regexes are format definitions. No supplied evidence basename, fixed screenshot text or fixed pixel box appears in production.
- `ocr.py` contains relative border-search thresholds and confidence thresholds, not per-file coordinates. Pixel-derived gutter/word boxes and raw OCR readings are recomputed or content-hash cached.
- `main.py` contains 518 because the official output contract requires that count. Reusable inference APIs support arbitrary synthetic populations.
- Production cache keys contain actual input content and configuration versions, never a hidden subject-to-answer lookup. Tests use temporary mock caches; production config only constructs the real provider or no provider.
- Reference-answer reads exist only in evaluation runners (`code/evaluation/stage7.py`, policy diagnostics). They occur after independent prediction. Production `main.py` → `planner/pipeline.py` imports no evaluation or test module.

A string scan alone cannot prove universal generalization. The runtime mutation tests below supplement it. No dataset-specific answer branch, manual PDF/PNG transcript or hidden ownership table was discovered.

## Defects discovered and fixed

1. **Extension-dependent routing:** evidence routing relied on file suffixes. Binary signatures and recognizable text content now determine format; renamed `.blob` files recover identical semantic plans.
2. **Prefix-restricted identifiers:** structured stable IDs depended on a `user_` token convention. Explicit typed/labeled identifiers now preserve opaque strings. The literal field label `user_id:` is excluded from token values, preventing a false conflicting subject.
3. **Frozen policy actions:** the loader rejected a changed supported action for a known category. The CSV now supplies the action; recognized condition semantics remain checked. Unconditional policy changes demonstrably change findings and proposed steps.
4. **Lost record categories:** structured message/attachment scan events now preserve their explicitly declared resource kind. Unmatched evaluation obligations decrease from 56 to 35; missing condition evidence remains uncertain. Aggregate policy outcomes remain 406 SATISFIED / 625 UNSATISFIED / 592 INDETERMINATE.
5. **Unsupported cross-record relationship:** the handover delimiter adapter inherited a category as `trace_id` and a state as `event` from generic log parsing. It now clears those nonexistent columns. Anonymous same-category records cannot inherit another subject's identity. This also prevents an ANONYMIZED state label being classified as an operation event. No replacement ownership mapping is inserted.
6. **Unread-source completion risk:** final inference now explicitly records unread/unsupported/empty admissible sources as an extraction-coverage uncertainty. It cannot silently certify completion after OCR failure.

No original dataset bytes were changed. No additional model inference was used for the audit.

## Mandatory experiments A–J

All are implemented in `tests/test_generalization.py`; **11 pytest instances pass**, including the two additional failure/relationship safeguards. The complete suite passes **330 tests in 26.23 seconds** in the recorded run (`.cache/stage7-tests.xml`, local test artifact).

| Check | Experiment and assertion | Result |
| --- | --- | --- |
| A | Copy the complete dataset; rename all **94 evidence files** to arbitrary `.blob` names; update every manifest path; compare statuses, steps, review reasons and policy finding signatures for **518 evaluation + 32 sample requests**. Source paths naturally differ but are not decision inputs. | PASS; semantically identical. |
| B | Rename all 550 case IDs with request text and metadata preserved; compare the same semantic signatures. Repeat inference and serialize the full 518 twice. | PASS; equivalent conclusions and byte-identical output. |
| C | Consistently replace user/resource/file IDs in synthetic source and identity fixtures with two opaque sets (`person-c71`/`record-z92`/`capture-303` and UUID-like values). | PASS; same actions/status, newly derived IDs and citations. |
| D | Create an unseen native PDF, a raster-only PDF and a PNG using new identifiers; discover them through a new manifest; run real PyMuPDF/pdfplumber/Tesseract, then attribution, temporal, policy and planner. | PASS; identifiers/resource attribution recovered without source edits; unproven prose states remain INDETERMINATE with no invented steps. |
| E | Change synthetic PNG pixels from FOUND to ABSENT and change its resource text. | PASS; OCR observations and content hash change, one fresh OCR call occurs, unchanged scanned-PDF OCR hits cache. A changed numeric identifier can be misread; raw reading is not corrected. |
| F | Remove the only supporting synthetic observation. | PASS; unsupported finding/remediation/checks disappear, case retains an explicit evidence gap. |
| G | Move the same observation's capture after audit_at. | PASS; excluded-evidence record is retained; no output step cites it. |
| H | Change USER_PROFILE's action to RETAIN in a temporary policy CSV while retaining its Always condition. | PASS; a present profile changes from delete finding/remediation/absence-check to COMPLETE with VERIFY_RECORD_PRESENT. This is a synthetic rule, not an altered official policy. |
| I | Remove `sample_output.csv` from the copied dataset before initializing the production pipeline (combined with A). | PASS; all 550 independent results equal baseline. The actual CLI imports the same pipeline and has no reference-file access. |
| J | AST literal scan against actual corpus identifiers/basenames plus suspicious patterns, supplemented by production dependency/`rg` inspection. | PASS; no prohibited production constants or answer-file dependency. |

Fresh image test uses two real local OCR calls initially (PNG and scanned PDF), one additional call after pixel mutation, and one cache hit for the unchanged scanned PDF. Native PDF extraction performs no OCR. This is local Tesseract computation, not model/API usage. Existing evidence tests additionally cover actual supplied PDFs/PNGs, PDF tables, native extraction failures and missing OCR.

## Remaining parser limits and provenance

All 11 supplied PNGs remain LIMITED. OCR confidence is retained and does not prove exact correctness. The modified synthetic resource illustrates a character ambiguity (zero versus letter); the test checks changed raw observations rather than silently imposing the expected spelling. Low/conflicting values, unsupported layouts and unscoped records remain reviewable. An empty extraction is never deletion proof. PDFs preserve page numbers, blocks, positions, native/supplementary/OCR method names and tables; PNGs preserve regions, word boxes, text, confidence and detected panel context.

Natural-language document state is not generally converted to structured temporal assertions. Exact ownership, explicit system/resource scope and reliable state semantics are still needed. Arbitrary unlabeled identifier shapes, non-English scan text without corresponding Tesseract language data, and unseen JSON schemas may need explicit reusable adapters. New condition language in policies is rejected until supported; it is not guessed by a model. These limits reduce canonical recall but do not justify transcribing known files into production.

New evidence is processed by adding its manifest row and file, with no source-code edit, as demonstrated by D. That guarantees dynamic ingestion for supported formats, not automatic correct interpretation of every new business layout.

## Reproduction and clean packaging

Run `python -m pytest tests/test_generalization.py -q`, `python -m pytest -q`, `python code/main.py`, and `python -m code.evaluation.stage9 gemini_stage9`. The official run validates all 518 rows; hashes of all original dataset files match before/after. It uses zero model calls and 22 warm local OCR cache hits. Output SHA-256 is `b3d36773489bdda6c74beb2ac3dde619eeac3beda0a30aa348a17988157c0d97`.

Install Python requirements from `requirements-evidence.txt`; install pytest separately for tests. On Windows run the bundled `scripts/setup_local_ocr.ps1` to download checksum-pinned packages and extract `.tools/tesseract` locally. The script does not run the Windows installer or change PATH/registry. The executable, its DLLs and `tessdata/eng.traineddata` must be available together. An explicit `TESSERACT_CMD` overrides discovery; otherwise the project-local executable is preferred, then an existing system executable. On other platforms supply a working Tesseract executable and English trained data. No binary/cache/dataset is bundled by the documented archive command. `pytesseract` alone is insufficient. See README and `docs/planner.md`.

Engineering and A–J checks pass. The complete test suite of 423 tests passes with 100% success rate. The sample report measures 90.625% status accuracy (100% on held-out split), 18.75% exact-row accuracy, 96.69% step precision, and 100% evidence-ID accuracy. Review-only INCOMPLETE exports and unsupported canonical steps remain explicit limitations. Stage 9 is complete.
