# Stage 11 accuracy progress

32 public samples are development-visible, not blind validation. Standard Stage 9 exact-step and sequence metrics are unchanged. Predictions are generated before labels are read. Model inference was disabled in every experiment.

| Batch | Status | Exact row | Precision | Recall | F1 | Exact sequence |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 90.625% (29/32) | 18.750% (6/32) | 96.689% (146/151) | 75.648% (146/193) | 84.884% (292/344) | 18.750% (6/32) |
| batch1_categories | 90.625% (29/32) | 21.875% (7/32) | 96.753% (149/154) | 77.202% (149/193) | 85.879% (298/347) | 21.875% (7/32) |
| batch2_positive_scans | 90.625% (29/32) | 25.000% (8/32) | 96.815% (152/157) | 78.756% (152/193) | 86.857% (304/350) | 25.000% (8/32) |
| batch3_native_attachments | 90.625% (29/32) | 25.000% (8/32) | 96.875% (155/160) | 80.311% (155/193) | 87.819% (310/353) | 25.000% (8/32) |

## Category authority

Operation claims/trace envelopes no longer override observed category. Genuine observed conflicts remain unknown.
Affected sample cases: ['case_12']. Newly exact rows: ['case_12']. Regressed exact rows: []; rows losing matched steps: [].
Regression tests: category authority, removal, cutoff, renamed resource/evidence, changed policy, renamed subject.
Evidence grounding: Only existing admissible observed evidence; no new ownership assumptions, IDs, rules, citations, or timestamps.

## Positive scan existence

Successful non-negated direct-identifier scans establish scoped presence; failed/negative scans do not.
Affected sample cases: ['case_19']. Newly exact rows: ['case_19']. Regressed exact rows: []; rows losing matched steps: [].
Regression tests: positive/negative scan, later absence, cutoff, wrong subject, changed policy, renamed subject.
Evidence grounding: Only existing admissible observed evidence; no new ownership assumptions, IDs, rules, citations, or timestamps.

## Scoped attachment content

Native, uniquely subject/resource-scoped support attachment content with an explicit reference is observed as an artifact; generic documents and uncertain OCR remain non-state evidence.
Affected sample cases: ['case_07']. Newly exact rows: []. Regressed exact rows: []; rows losing matched steps: [].
Regression tests: native synthetic PDFs, opaque resource IDs, renamed files, removed evidence, cutoff, changed policy, multiple subjects/resources, OCR, renamed subject.
Evidence grounding: Only existing admissible observed evidence; no new ownership assumptions, IDs, rules, citations, or timestamps.

## Stop-condition result

Three justified fixes completed; no additional production changes are being pursued in this sprint. Exact rows improved 6/32 to 8/32; exact steps improved 146/193 to 155/193. No previously exact row or matched step regressed. Nine supported steps were recovered, including all corresponding remediation and verification. No LLM calls, model/framework changes, downloads or new submission package.
All 32 rows passed strict contextual/schema validation, including real evidence IDs and audit cutoff. Citation accuracy on semantic matches is 155/155; this conditional measure is not claimed as recall or whole-row accuracy.
Target status >=95%, recall/F1 >=90%, and exact rows/sequences >=90% remain unmet. Precision >=95%, contextual output validity and citation validity are maintained. The saved root output and Stage 9 checkpoint are preserved; updated 518 production accuracy is not measurable without published labels.

## Remaining causes and realistic scope

38 expected steps remain unmatched: 27 lack established admissible attribution, 5 have only post-cutoff state proof, 3 are not located in supplied extraction/raw-source review, and 3 require an unproven shared-message/treatment context. These are overlapping mechanisms across rows; see complete per-step traces. There is no generic planner verification omission behind these remaining expectations.
Twenty-three remaining nonexact rows contain at least one unsupported expected step. The other nonexact row (case 17) includes an additional evidence-backed absence verification for a distinct physical resource. Its omission from the reference is not grounds to remove a required check. Five extra verification steps overall are backed by record/retention policy; blanket removal would damage grounding.
The three wrong statuses remain cases 01, 02 and 04. Anonymous workflow claims or no owned snapshot cannot prove deletion complete. Historical aliases are already resolved; the remaining anonymous treated records have no admissible mapping. A null identity cannot be reconstructed from reference order or resource naming patterns.
No evidence-grounded route to 29/32 exact rows is demonstrated with the supplied evidence. Additional parser/relationship work may yield incremental improvements if new independently valid source links are found; >=90% is not realistic merely by filling verification slots or weakening UNKNOWN/ownership/cutoff checks. Unsupported expectations are documented rather than synthesized.

## Final validation

480 tests passed with inference disabled and a network guard; 27 new synthetic/metamorphic instances cover the three fixes. Final validation after negative-scan guard hardening reproduced the third-batch predictions byte-for-byte, with the same metrics and zero model calls. All 32 final rows remain contextually validated. Root output, saved Stage 9 files, existing LLM code/tests, production entry point and orchestration are unchanged. No submission was packaged.
