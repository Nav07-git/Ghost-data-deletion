# Stage 10 recovery

This document supersedes the orchestration behavior described in the preserved Stage 10 pilot architecture report.

`AuditPipeline.predict` computes and strictly validates the complete deterministic plan first. The local assistant may query read-only subject evidence, identity, temporal state and policy. It submits observation IDs, never status, steps, facts, rules or alternate citations. Only short references returned by an evidence tool can be submitted; the host maps these to exact catalog observation IDs before verification. No reference labels are loaded by production inference.

Before reevaluation, the host resolves every selected ID to exactly one existing catalog observation and verifies reliable temporal projection, cutoff admissibility and confirmed subject attribution with admissible supporting evidence. A fresh deterministic reconstructor receives only the verified additional observation IDs alongside its ordinary candidates. Policy evaluation and step planning run again, retaining extraction coverage warnings. Contextual output validation remains mandatory.

A preservation guard rejects any candidate that changes baseline status or removes/changes any existing step, including its evidence citation. Step numbers may shift when supported additions sort into canonical order. An investigation, transport, tool, parsing, verification, budget, or validation error returns the original evaluation and original complete plan. Failures are separately recorded in `investigation_outcomes`; fallback output is scored as emitted rather than replaced with an empty abstention.

The assistant has at most three rounds and four calls, including finish. Completed discovery tools are removed from later schemas. Resource filters are constrained to known subject resources. The last round permits only finish, and observation suggestions are constrained to IDs actually offered. Duplicate calls stop the investigation. Evidence retrieval returns at most four 360-character excerpts, with truncation metadata; policy retrieval uses compact findings. The transport has a 30-second request timeout and rejects oversized prompts before inference. No retries or mandatory four-tool ceremony is required.

The prior citation-investigation implementation remains as `LegacyInvestigationAgent` for historical regression coverage. It is not selected by production inference.

Run only sample evaluations:

```text
python -m pytest tests --ignore=tests/test_generalization.py -k "not full_518" -q
python -m code.evaluation.stage10 --limit 5 --name UNIQUE_5
python -m code.evaluation.stage10 --limit 32 --name UNIQUE_32
```

The existing full test suite contains 518-request fixtures; do not invoke it when a sample-only evaluation is authorized. Evaluations create new directories and preserve the saved Stage 9 output and historical reports. Actual investigation failures, output quality and model usage must all be reviewed; model calls alone are not success. These public samples have been exposed previously and are not a blind generalization benchmark.

The current interface can recover overlooked existing observations. It cannot invent missing resource identities, infer ownership from a reference answer, repair unresolved policy semantics by assertion, or use post-cutoff evidence. Approaching 90% exact-row accuracy requires independently supported semantic improvements beyond reliable fallback. Benchmarking a larger model is deferred until useful investigation is reliable on the smaller model.

## Static review of remaining semantic gaps

The retained Stage 9 funnel was checked against participant-visible logs. A successful `contact_lookup_completed` row with `rows=1` and a hash correlation key coexists with an earlier deletion-operation claim for the same resource. Category selection currently aggregates all resource events, including claims; a future general fix should distinguish explicit observed categories from generic categories inferred from claims, while retaining genuine direct-evidence category conflicts. A `message_pii_scan` direct-identifier hit establishes identifiability, but the current temporal projection can leave record presence unresolved. Any additional presence inference must be tested against stale, absent, negated, post-cutoff, and shared-context evidence before it can change policy outcomes. Neither candidate warrants inventing ownership or overriding a supported baseline finding. No accuracy improvement is credited for this static review.

## Measured runtime limits

The socket timeout setting must not be presented as a demonstrated hard wall-clock deadline. During the 32-case run, one case recorded 892.923 seconds, including an 863.034-second failed request, despite the 30-second HTTP timeout. Its cause is unresolved in retained telemetry. The observation remains in all reported latency statistics. Model calls and tool counts are bounded; the long elapsed interval requires further runtime investigation.

The live hardware probe found only qwen3-vl:2b installed, zero VRAM allocated to it, and 1.87 GB available system RAM. The 4b comparison is deferred rather than extrapolated.
