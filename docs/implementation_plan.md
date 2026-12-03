# Modular Python implementation plan

## Design

Use deterministic parsing, joining, timeline reconstruction, policy evaluation, sorting, and serialization. Reserve an LLM only for measurable-value work: multilingual deletion-intent classification and OCR/visual extraction when a deterministic extractor cannot recover image/PDF facts. Cache model/OCR results by content hash and retain normalized extraction with provenance; never use an LLM to invent evidence or steps.

```text
loaders -> identity graph -> time-filtered evidence index -> resource state reducer
       -> policy evaluator -> step planner -> deterministic sorter/validator -> output.csv
```

## Suggested modules

| Module | Responsibility |
| --- | --- |
| `code/config.py` | Repository-relative paths, UTC parsing, operation/phase rank tables. |
| `code/loaders.py` | CSV, JSON, SQL, log, text, PDF/image extraction; manifest lookup; typed records. SQL is read-only via `sqlite3` in a temp/in-memory database or a safe parser. |
| `code/identity.py` | Build `user_id -> aliases`; resolve a request email to current/historical subject; retain match provenance (`audit_id` where applicable). |
| `code/evidence.py` | Index text and structured facts by normalized aliases, hash, user ID, system and resource ID; enforce `captured_at/event_time <= audit_at`. |
| `code/timeline.py` | Reduce evidence into resource states with timestamps and provenance, while keeping claims distinct from state proof. |
| `code/policy.py` | Map resource category/conditions to the supplied 15 rules; identify violations, required retained records, flows and restore risk. |
| `code/intent.py` | Deterministic multilingual phrase rules first; use a constrained classifier only for residual ambiguity, returning `authorized/not_authorized/uncertain` plus rationale. |
| `code/planner.py` | Turn evaluated facts into allowed finding/remediation/verification objects with correct evidence IDs. |
| `code/serialize.py` | Apply rank sort, number steps, JSON-serialize compactly, and CSV-write root `output.csv`. |
| `code/validate.py` | Enforce cardinality, exact columns, status/vocabulary, object keys, evidence rules, empty N/A, time safety, unique case IDs and JSON validity. |

## Processing algorithm

1. Load every participant-facing CSV and construct a `file_id -> manifest entry` map.
2. Parse structured evidence once; extract PDF/image facts into a normalized fact table containing source, capture time, observed timestamp, system, resource, aliases, category, state, and original location/provenance.
3. Build identity closure chronologically from `user_identities.csv` and `user_audit_log.csv`. Resolve request email to one subject; flag zero/multiple matches for a human review queue instead of guessing.
4. For each request, decide authorization from text. Return N/A immediately only if non-deletion is established.
5. Filter candidate evidence by both time and identity/resource grounding; reconstruct each relevant resource's state at `audit_at`, comparing replica snapshots separately.
6. Apply `deletion_rules.csv`, evaluate the complete condition, and build all necessary findings/actions/final checks. Do not schedule actual destructive operations.
7. Sort with the canonical ranks, number, validate, write. Run sample cases as regression tests before full processing.

## Tests and evaluation

- Golden regression: reproduce all 32 rows in `dataset/sample_output.csv`, including exact JSON-array sequence.
- Unit tests: historical alias resolution; evidence after cutoff exclusion; data-flow disable before delete; blocked retained backup; tombstone redaction; shared support message versus subject-only attachment; replica-only residual; non-deletion text.
- Property tests: no invalid operations/states, no duplicate/missing case, monotonic steps, phase/rank order, valid JSON, and correct evidence-id emptiness.
- Evaluation reports ultimately required at `code/evaluation/evaluation_report.md` and `code/evaluation/usage_report.md`; keep test cases/metrics in Markdown, not only data files.

## Review queue and metrics

Record deterministic counters for unresolved identity, unsupported category, uncertain request intent, failed extraction, contradictory contemporaneous evidence, and evidence-after-cutoff. Measure sample case/step/field/sequence accuracy before changing rules. Compare LLM/OCR use against deterministic baseline on these queues only, reporting calls, tokens, cost, and accuracy benefit. This keeps the engine generalizable and avoids case-specific hardcoding.
