# Stage 3 identity diagnostics

Run date: 2026-10-24 (Asia/Calcutta context)

## Corpus inventory

| Item | Count |
| --- | ---: |
| Current identity snapshots | 850 |
| Audit changes | 306 |
| Email changes | 107 |
| Email-hash changes | 107 |
| Phone changes | 92 |
| Indexed email aliases | 957 |
| Indexed email-hash aliases | 957 |
| Indexed phone aliases | 942 |
| Indexed name aliases | 850 |

Audit rows are sorted by `(event_time, audit_id)` inside the resolver; input order is not trusted.

## Sample requests

Command: `python -m code.identity --requests dataset/sample_deletion_requests.csv`

| Metric | Count |
| --- | ---: |
| Total | 32 |
| `RESOLVED` | 32 |
| `AMBIGUOUS` | 0 |
| `UNRESOLVED` | 0 |
| Current-email matches | 28 |
| Historical-email matches | 3 |
| Current-and-historical matches | 1 |
| Requests affected by post-cutoff identity evidence | 0 |

Final observed request-resolution runtime was approximately 1.7 ms after a roughly 51.7 ms cold index build.

## Evaluation requests

Command: `python -m code.identity --requests dataset/deletion_requests.csv`

| Metric | Count |
| --- | ---: |
| Total | 518 |
| `RESOLVED` | 518 |
| `AMBIGUOUS` | 0 |
| `UNRESOLVED` | 0 |
| Current-email matches | 417 |
| Historical-email matches | 100 |
| Current-and-historical matches | 1 |
| Requests affected by post-cutoff identity evidence | 0 |

Final observed request-resolution runtime was approximately 20.2 ms after a roughly 49.9 ms cold index build. No independent identity labels are supplied for the evaluation rows, so complete resolution is not an accuracy claim.

## Conflicts discovered

There are three exact cross-user **name** collisions:

- `Gabriel Costa`: `user_08`, `user_143`
- `Mateo Ríos`: `user_02`, `user_262`
- `Thandiwe Ndlovu`: `user_04`, `user_413`

Names do not participate in request-email resolution, so these conflicts cause no request ambiguity and do not merge users. No duplicate current emails, cross-user email reuse, broken audit chains, snapshot/audit mismatches, unknown audit users, or unsupported audit fields were found in the supplied corpus.

## Tests

`tests/test_identity.py` contains 20 focused tests covering current/historical email resolution, multiple and out-of-order changes, interval bounds, phone/hash history, conservative normalization, malformed/unknown identifiers, current and historical alias collisions, conflicting transitions, post-cutoff evidence, name collisions, false substring/hash joins, stable IDs, determinism, timezone enforcement, and Stage 2 integration.

The final combined command `python -m pytest -q` passed all **75 tests** across Stages 2 and 3. `python -m compileall -q code tests` also completed successfully.

## Exceptions

Neither diagnostic run produced an ambiguous or unresolved request. The resolver nevertheless preserves these states and lists candidates/reasons rather than forcing a match.

