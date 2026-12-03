# Stage 2 intent diagnostics

Review date: 2026-10-24 (Asia/Calcutta context)

## Final-review findings

The four previously unresolved public samples all authorize deletion:

| Case | Meaning under the authoritative contract | Intent |
| --- | --- | --- |
| `case_06` | The account is already gone, but the user explicitly asks to remove a residual search result. | `DELETE` |
| `case_12` | The user says the account was deleted and asks for a historical-email residual-data check. | `DELETE` |
| `case_25` | A privacy request allegedly failed; the user asks for actual-system verification of account removal and analytics anonymization. | `DELETE` |
| `case_31` | The user requests removal of name/contact details while allowing the stable internal reference contemplated by the tombstone rule. | `DELETE` |

This interpretation is consistent with `problem_statement.md`: deletion authorization includes removing associated personal data and verifying an earlier deletion. It is also consistent with `dataset/sample_output.csv`, where each case has a `COMPLETE` or `INCOMPLETE` deletion audit rather than `NOT_APPLICABLE`.

The original imbalance arose because the 518-row evaluation file is highly templated: its 508 deletion requests use a small set of direct formulations, while its 10 non-deletion requests are explicit correction/access/marketing/negation cases. The public samples deliberately contain more natural residual-state and follow-up language. Consequently, full deterministic coverage of the evaluation file did not demonstrate equivalent semantic coverage.

## General changes

- Replaced the broad historical-state rule (`deleted/closed account` by itself) with a conjunction: grounded prior-deletion context **and** a current request to remove or verify residual data.
- Added general deletion targets for residual search results, copies, exports, records, direct identifiers, and tombstone cleanup.
- Narrowed passive “account deleted/erased” matching to volitional language such as “want” or “would like.”
- Added an explicit scoped-non-deletion guard for marketing-list removal and temporary account deactivation.
- Retained precedence for withdrawal, direct negation, hypothetical/procedural discussion, and quoted deletion language before positive authorization.
- Bumped `CLASSIFIER_VERSION` from `2.0.0` to `2.1.0`, invalidating stale model-cache keys.

No case IDs, emails, identities, or sample answers are present in the classifier rules.

## Test results

Command: `python -m pytest tests/test_intent.py -q`

Result: **55 passed, 0 failed**. New regression/adversarial coverage includes the four indirect sample meanings, marketing-only profile removal, temporary account suspension/deactivation, deactivation combined with a separate deletion command, historical/descriptive deletion language, and proof that configuration cannot select a mock production provider.

`python -m compileall -q code tests` completed successfully.

## Public sample dry run

Command: `python -m code.intent --dataset dataset/sample_deletion_requests.csv --json`

| Metric | Count |
| --- | ---: |
| Total | 32 |
| `DELETE` | 32 |
| `NOT_DELETE` | 0 |
| `UNCERTAIN` | 0 |
| Deterministic | 32 |
| Live LLM calls | 0 |
| Manual review | 0 |

Methods: 24 `deterministic_delete`, 8 `deterministic_deletion_followup`. Final observed elapsed time was approximately 11 ms.

## Evaluation dataset dry run

Command: `python -m code.intent --dataset dataset/deletion_requests.csv --json`

| Metric | Count |
| --- | ---: |
| Total | 518 |
| `DELETE` | 508 |
| `NOT_DELETE` | 10 |
| `UNCERTAIN` | 0 |
| Deterministic | 518 |
| Live LLM calls | 0 |
| Manual review | 0 |

Methods: 508 `deterministic_delete`, 7 `deterministic_negation`, 2 `deterministic_non_delete`, and 1 `deterministic_scoped_non_delete`. Final observed elapsed time was approximately 128 ms. The 10 non-deletion rows were manually inspected and correspond to correction, access/export, account access, marketing-only removal, or explicit preservation/negation language.

These distributions are diagnostics, not accuracy estimates: the 518 evaluation requests do not have independent participant-facing intent labels.

## Production-provider review

Production configuration can instantiate only `OpenAIIntentProvider` through `OpenAIIntentProvider.from_env()`. It requires `OPENAI_API_KEY`; model, endpoint, timeout, retry, and optional price assumptions come from the documented environment variables. There is no mock-provider implementation or configuration selector under `code/`. Test fakes exist only in `tests/test_intent.py` and require explicit dependency injection.

The production provider uses strict schema output, validates returned values, retries only bounded transient failures, and maps provider/schema failures to `UNCERTAIN`. No credential was configured during this review, so no live call, token usage, or cost occurred. The provider request/response shape, missing-credential behavior, malformed output, timeout behavior, caching, and usage aggregation are covered by offline tests.

## Remaining risks

- Deterministic rules cannot cover all paraphrases or languages; novel text still depends on the configured multilingual provider.
- Regex proximity rules are safer after this review but remain heuristic and require continued adversarial regression testing.
- No live credentialed provider call has been executed in this environment.
- The evaluation dry run's zero fallback count reflects repetitive input wording, not proof of universal language coverage.

