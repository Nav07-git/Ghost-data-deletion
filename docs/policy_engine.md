# Stage 6 policy engine

Stage 7 integration update: supported actions now come from loaded policy rows independently of category; the loader still validates recognized condition semantics and accepts `Always`. The historical Stage 6 measurements below are retained as a baseline. Current preflight counts and fixes, including removal of unsupported handover trace joins, are in `code/evaluation/planner_diagnostics.md` and `docs/planner.md`.

## Scope and API

The engine compares Stage 5 facts with `dataset/deletion_rules.csv` and the supplied specification. It produces only **SATISFIED**, **UNSATISFIED**, or **INDETERMINATE** findings. These are resource-obligation outcomes, not case classifications. No `output.csv`, final deletion status, remediation sequence or `steps_json` is generated. The official output schema is unchanged.

```python
from code.policy import PolicyEngine

policy = PolicyEngine.from_csv("dataset/deletion_rules.csv")
# Reuse one already initialized Stage 5 reconstructor and its Stage 3/4 indexes.
evaluation = policy.evaluate_request(request, reconstructor)
for finding in evaluation.findings:
    print(finding.required_operation, finding.outcome, finding.evidence_ids)

# If Stage 2–5 have already run, do not run them a second time:
evaluation = policy.evaluate(case_id, staged_request_reconstruction)
```

`evaluate_request()` delegates authorization to Stage 5's existing `reconstruct_request()` API. Production uses the existing Stage 2 classifier/provider configuration. Non-deletion and uncertain intent produce no substantive policy findings; their original `IntentResult` remains available. Unknown identity instead produces an `INDETERMINATE` review finding without guessed user/resource IDs.

## Minimal architecture

| File | Purpose |
| --- | --- |
| `code/policy/models.py` | Four-field `PolicyRule`, evidence-backed `PolicyFinding`, and a request `PolicyEvaluation`. No second resource-state model. |
| `code/policy/loader.py` | Validate the actual CSV schema and supported official condition/action semantics. |
| `code/policy/evaluator.py` | Category matching, one per-resource field inspection reused by condition/treatment checks, and finding construction. |
| `code/policy/diagnostics.py` | Production-gated coverage, measurements and source-backed examples. |

Matching and finding construction are kept inside the evaluator rather than separate `matcher.py`/`findings.py` layers. Findings reference the existing `ResourceTimeline` and selected `TimelineEvent` objects, retaining exact fields, replica/environment, attribution bases, source locations and timestamps. They do not copy or recompute Stage 5 states.

`PolicyFinding` retains case ID, stable user, resource, matched original rule rows, policy source, required operation, outcome, reasoning code, explanation, evidence, exposed field paths and uncertainties. `rule_ids`, `evidence_ids`, `system_id`, `resource_id` and `attribution_status` are derived properties. Replica/environment and actual states remain on `finding.resource`; evidence observation/capture/availability times and source paths remain on `finding.evidence`. Unknown findings may have no supporting proof; no evidence IDs are invented.

Finding order is deterministic by system/resource/replica/environment, operation and rule. Final phase/operation step ordering remains a later-stage responsibility.

## Actual rule schema and validation

The file contains exactly:

```text
rule_id,data_category,condition,required_action
```

All 15 original rules and their exact conditions appear in `code/evaluation/policy_diagnostics.md`. Category is the only supplied selector. There are **no system selectors, exception fields or precedence fields** to validate or invent.

The loader rejects malformed headers/rows, missing values, duplicate identifiers, unknown categories, unsupported actions, unimplemented conditions and overlapping category rules. Supported conditions are the published semantics, compared with whitespace/case normalization; their original text is retained. A new condition must be implemented explicitly. There is no default DELETE treatment. A missing category rule or conflicting Stage 5 category produces `INDETERMINATE`.

The specification defines no rule-priority scheme. Overlapping or contradictory configured rules therefore fail loading, including identical duplicate category rules with different IDs. Generic retention metadata does not override an unconditional category DELETE rule. The engine never chooses an arbitrary first match.

## Treatment semantics

| Obligation | SATISFIED | UNSATISFIED | INDETERMINATE examples |
| --- | --- | --- | --- |
| DELETE | Supported absence of this exact scoped instance. | Supported presence. | Claim-only, unknown/conflicted state, unavailable proof or ambiguous ownership. |
| REDACT | Required modeled fields removed with adequate current payload coverage; required record retained. | Subject identifiers remain, or the required preserving treatment's record is absent. | Label-only, missing coverage, contradictory fields or unsupported condition. |
| ANONYMIZE | Modeled identity fields and stable user linkage removed from the actual payload, with historical ownership independently grounded. | A user reference/direct identifier remains, or an actual exact contact lookup still returns the resource. | Label-only, missing identifier coverage, unclear ownership or conflicting current fields. |
| RETAIN | Required record is present and the supplied retention condition is established. | Required retained record is explicitly absent. | Missing/invalid/expired retention evidence, unknown presence or unsupported legal-hold condition. |

The preserving interpretation of REDACT/ANONYMIZE follows `AGENTS.md` §6.5: “Do not delete data that policy requires to be retained, redacted, anonymized, or preserved as a tombstone.” There is no invented DELETE alternative when retention expires or another condition is unsupported.

Operation successes/failures remain claims. The evaluator consumes Stage 5 dimension support rather than using activity outcomes as actual treatment proof. A selected state without supporting observations cannot become SATISFIED or UNSATISFIED.

### Field evidence and identifiers

Stored payloads come from native record/document/profile containers or actual SQL/JSON record fields. Lookup selectors, catalog identity links and result-envelope subject references are not mistaken for identifiers stored in an anonymized row. An `ANONYMIZED` or `REDACTED` label alone cannot certify treatment. A newer label without current fields yields `INDETERMINATE`, rather than treating old fields as certainly unchanged or certainly removed.

The detector checks the source's modeled name, email, phone and email-hash fields; exact current/historical email/phone/hash/name aliases; and stable user references where anonymization requires unlinking. Recognized identifiers embedded in text or nested payloads are included. `[REDACTED]`, empty strings and null are treated as removed values; missing required fields are not silently turned into null. Unsupported identifier field types cannot certify removal. No fuzzy spelling repair or alias merging occurs.

For shared support context, matching is subject-specific so other customers' and agents' information is not automatically erased. An explicit stable subject can bind a new contact value in a subject-designated field without adding it to Stage 3 aliases. Actual direct-identifier scan hits and successful exact contact lookups remain positive identification evidence, separate from status labels.

Minimum modeled coverage for a clean tombstone includes name, email, phone and email hash, plus the correct stable subject reference. An explicit non-DELETED account status leaves the tombstone condition unresolved. Anonymization checks email/phone/hash coverage and the supplied stable reference field, together with all recognized exposed identifiers; a surviving stable user ID is not anonymization. Historical audit attribution can locate the treated resource without being treated as a live stored identifier.

This is a scoped assessment of supplied fields, not a proof against every possible quasi-identifier or undisclosed column. The official policy does not provide an exhaustive identifier taxonomy or a formal irreversibility test. Unknown formats and insufficient coverage remain unresolved; no speculative privacy requirements or real-world legal exceptions are introduced.

## Conditional rules and controls

- **Shared support messages (rule 05):** require evidenced participants/shared context, an explicit agent/order field, or recognized explicit order-context text. A generic private note or ticket ID alone does not establish the retention condition. Historical admissible shared-context proof is retained with the actual treatment proof.
- **Sole-subject attachments (rule 06):** require explicit exclusive-ownership evidence and no shared attribution. `uploaded_by` proves uploadership, not exclusive content ownership. The current corpus lacks sufficient exclusivity facts for its attributed attachments; these are not forced into DELETE violations.
- **Analytics/telemetry (rules 07–08) and email delivery logs (rule 11):** identifier-treatment conditions are evaluated over the category and grounded history, including already-treated records. A clean record is not excluded merely because its prohibited fields have already been cleared.
- **Security retention (rule 12):** use supplied `retention_until`/`retained_until`, including the endpoint. No one-year/seven-year retention default is invented. Missing, ambiguous or conflicting dates remain unresolved; expired periods have no specified replacement action.
- **Legal holds (rule 13):** require a supplied legal-hold record with a retention reason and an in-period retained-until value. Explicit inactive/conflicting hold flags block satisfaction. A tax/dispute label on an arbitrary profile does not create a legal exemption.
- **Backups (rule 14):** an observed ENABLED/BLOCKED restore control establishes that a restore-control mechanism exists. Evaluate RETAIN against archive existence separately from the required BLOCK_RESTORE control. A retained backup is not automatically a violation; an enabled restore path is an UNSATISFIED control obligation. Missing controls do not imply safety or permission to delete the archive.
- **Tombstones (rule 15):** preserve the stable subject reference while removing prohibited direct identifiers. The source-declared tombstone category is not inferred from case IDs or numeric resource suffixes.
- **Flows:** DISABLE_DATA_FLOW comes from `problem_statement.md` rules and `AGENTS.md` §6.5, not an invented sixteenth CSV rule. ACTIVE configuration is UNSATISFIED; DISABLED is SATISFIED; old sync/import executions alone are INDETERMINATE.

RETAIN and the control operations are internal obligations. They are not serialized directly as competition steps. In particular, no unsupported RETAIN remediation operation is added to the official schema.

## Integration limits retained

`case_01`, `case_02` and `case_04` retain resource-free `INDETERMINATE` findings. `case_33`, `case_52` and `case_63` retain the established export/marketing ownership ambiguities. `case_61` retains unscoped image evidence without a fabricated resource ID; its remaining activity-only resource has an unmatched category. These are diagnostic observations, not case-specific rules.

All ten non-deletion evaluation rows (`case_533`–`case_542`) are skipped by the production gate. The nine later-evidence gaps remain visible in the earlier Stage 4/5 review, but Stage 6 does not reconstruct those identities just to manufacture policy coverage. Stage 6 excludes 967 request-candidate pairs for post-cutoff evidence; Stage 5's ungated structural diagnostic excluded 985 because it also inspected the non-deletion population.

The evaluator rejects post-cutoff events in a supplied reconstruction before producing findings. Selected citations come only from admissible Stage 5 events. Unknown ownership, unscoped documents, excluded observations, OCR limitations and raw claim history remain available for review, never substitute proof.

## Rule coverage and measured results

All 15 rules load and have synthetic operation/condition coverage. Actual evaluation category matches are:

| Rule | Category | Matched resource instances |
| --- | --- | ---: |
| 01 | USER_PROFILE | 166 |
| 02 | SECONDARY_IDENTIFIER | 0 |
| 03 | SEARCH_INDEX_ENTRY | 314 |
| 04 | CACHE_ENTRY | 0 |
| 05 | SUPPORT_MESSAGE | 155 |
| 06 | SUPPORT_ATTACHMENT | 16 |
| 07 | ANALYTICS_PROFILE | 90 |
| 08 | PRODUCT_TELEMETRY | 0 |
| 09 | USER_EXPORT | 38 |
| 10 | MARKETING_PROFILE | 1 |
| 11 | EMAIL_DELIVERY_LOG | 0 |
| 12 | SECURITY_AUDIT_LOG | 441 |
| 13 | LEGAL_HOLD_RECORD | 10 |
| 14 | BACKUP_ARCHIVE | 72 |
| 15 | ACCOUNT_TOMBSTONE | 17 |

Matched means the category selects the rule; it does not mean its condition is established or its treatment satisfied. Zero matches reflect attributed Stage 5 coverage, not proof those categories contain no data. No ownership/category was invented to fill the matrix. There are 56 unmatched resource instances, with zero overlapping/conflicting configured rules. There is no general retention-exception system in the policy.

| Population | Authorized requests | Resource instances | Findings | SATISFIED | UNSATISFIED | INDETERMINATE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Samples | 32 | 86 | 95 | 26 | 32 | 37 |
| Evaluation | 508 of 518 | 1,551 | 1,623 | 406 | 625 | 592 |

Evaluation obligation counts: DELETE 535; REDACT 172; ANONYMIZE 90; RETAIN 523; DISABLE_DATA_FLOW 175; BLOCK_RESTORE 72; unmatched operation 56. RETAIN has 156 SATISFIED and 367 INDETERMINATE findings. Restore controls have 38 SATISFIED, 27 UNSATISFIED and seven INDETERMINATE findings; flows have 39, 135 and one respectively. Counts concern obligations, including distinct archive/restore obligations, not final case outcomes.

The measured diagnostic loaded policy in 2.385 ms and evaluated policy for the full evaluation population in 239.500 ms (0.471 ms per authorized request; worst 4.996 ms), after 10.362 seconds of shared initialization under allocation tracing. Peak Python allocation was 97,659,329 bytes, excluding native library/Tesseract process memory. Exact timings, additional reconstruction/finding allocations, rule/outcome matrices, per-case reasons and source-backed examples are in `code/evaluation/policy_diagnostics.md`. Timings vary with machine and cache.

## Verification and reproduction

```powershell
python -m pytest -q
python -m code.policy.diagnostics
```

The full suite passed **275 tests**, including **85 policy tests**. These cover all real rules, malformed/overlapping policies, all operations, actual fields versus labels, supported and missing retention, exclusive/shared context, replica application, flow/restore controls, unknown/conflicted ownership/state, post-cutoff rejection, missing proof, deterministic order, and all 518 evaluation requests through the production gate.

No new dependencies, model providers, mock classifiers or LLM calls were added. The diagnostic uses the existing deterministic intent classifier explicitly; unresolved intent would be skipped, never mocked. Public `sample_output.csv` is read only after independent findings have been computed, for aggregate evaluation-reference reporting. No canonical accuracy is claimed before final classifications and steps exist.

All dataset-file hashes matched before and after the diagnostic. `log.txt` records this turn with validated harness/model metadata. Stage 6 stops here; Stage 7 was not implemented.
