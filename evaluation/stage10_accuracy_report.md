# Stage 10 local Ollama accuracy and integration report

**Result: the 90% objective is not met. The hybrid is not ready for a 518-case run.**

Local API reachability and model availability were verified before implementation. Ollama reports 0.40.13 and qwen3-vl:2b (2.1B Q4_K_M). No cloud API or paid inference was used. The existing repository and engines were retained.

## Measured 32-case comparison

All 32 public samples were previously exposed. These are not blind generalization results. Prediction modules do not read labels. The evaluator loaded labels after predictions completed. The current deterministic rerun exactly reproduces the saved Stage 9 major metrics.

| Metric | Stage 9 saved baseline | Current deterministic | Local hybrid |
|---|---:|---:|---:|
| Status accuracy | 90.625% (29/32) | 90.625% (29/32) | 15.625% (5/32) |
| Step precision | 96.689% (146/151) | 96.689% (146/151) | 100.000% (22/22) |
| Step recall | 75.648% (146/193) | 75.648% (146/193) | 11.399% (22/193) |
| Exact-row accuracy | 18.750% (6/32) | 18.750% (6/32) | 6.250% (2/32) |
| Sequence accuracy | 18.750% (6/32) | 18.750% (6/32) | 6.250% (2/32) |

Accepted investigations: 8/32. Failures/abstentions: 24/32. A failed investigation receives no status, exact-row or sequence credit. It emits no steps for step scoring. Its deterministic baseline answer is not silently substituted.

The 100% precision is only 22 matching emitted steps out of 22, against 193 required steps. It is a coverage collapse, not an overall accuracy improvement. Only accepted sample rows are in accepted.csv; this subset is not a submission output. All attempts and errors are retained.

## Five-case pilot

The first five lexicographically sorted sample IDs were selected without labels. The completed pilot preceded the 32-case run; intermediate aborted probes are documented separately and never counted as completed evaluations.

| Metric | Pilot deterministic | Pilot hybrid |
|---|---:|---:|
| Status accuracy | 40.000% (2/5) | 20.000% (1/5) |
| Step precision | 100.000% (5/5) | 100.000% (2/2) |
| Step recall | 50.000% (5/10) | 20.000% (2/10) |
| Exact-row accuracy | 20.000% (1/5) | 0.000% (0/5) |
| Sequence accuracy | 20.000% (1/5) | 0.000% (0/5) |

Pilot failures: 1/5; model/tool calls: 28/24; mean/median/max latency: 93.52/58.56/239.61 seconds.
Pilot model RSS is unavailable: its sampler omitted llama-server.exe. The report explicitly corrects that limitation. The 32-case sampler includes it. Controller guards changed after pilot findings; no causal latency comparison between the different cohorts/configurations is claimed.

## Measured resource use (32 cases)

* Latency mean/median/max: 73.81/69.81/161.34 seconds per case, including failed investigations.
* Whole experiment elapsed: 2365.29 seconds; the model was warm/resident from probes.
* Ollama model calls: 233 (7.281 per request).
* Tool calls including finish attempts: 243; breakdown: {'identity': 32, 'evidence': 121, 'temporal': 29, 'policy': 31, 'finish': 30}.
* Input/output/total tokens: 473681/11528/485209; total per request: 15162.78.
* Python evaluation-process sampled peak RSS: 212,795,392 bytes (202.94 MiB).
* Ollama/app/server/runner aggregate sampled peak RSS: 6,849,740,800 bytes (6.379 GiB).
* Final Ollama api/ps allocation: {"models": [{"name": "qwen3-vl:2b", "model": "qwen3-vl:2b", "size": 2605753301, "digest": "0635d9d857d497aeadba3d7d27485746c50554446f9f6ec01ef39788221adbe8", "details": {"parent_model": "", "format": "gguf", "family": "qwen3vl", "families": ["qwen3vl"], "parameter_size": "2.1B", "quantization_level": "Q4_K_M"}, "expires_at": "2026-11-04T23:43:40.4130868+05:30", "size_vram": 0, "context_length": 8192, "runner": "llamacpp"}]}.
* Paid inference cost: $0 total, $0 per request. Electricity/hardware costs are not estimated.

RSS is sampled every 0.5 seconds and may double count shared pages; it is not an exact physical-memory or VRAM peak. Two evaluation pipeline objects are resident. GPU allocations are separate in api/ps. Background tests overlapped early cases; these are normal-laptop-load warm timings, not an isolated cold-start benchmark.

## Architecture and failure analysis

The model actively selects identity, evidence-search, temporal and policy tool calls, reads their real results, chooses subsequent arguments and proposes a verdict/citation choices. Case 16 demonstrates correction from a rejected identity provenance ID to a valid account resource. Tools are read-only and fixed to this request and audit cutoff.

The host validates model arguments, cutoff/ownership scope, mandatory policy obligations, verdict agreement, matching-outcome citation proofs, exact schema and deterministic ordering. For example an absent primary replica cannot prove a remaining-record finding on a present regional replica. Model summaries in traces are unvalidated notes and never become final compliance proof.

Observed failures include identity/evidence IDs used as resource IDs, repeated rejected queries, COMPLETE proposals conflicting with policy, incomplete structured responses, and exhausted round/tool budgets. Schema-constrained generation does not guarantee completion within the token budget.

Crucially, this integration is active investigation and grounded citation selection; it does not expand semantic fact extraction or repair missing attribution/category/policy facts. The final validator rebuilds the same mandatory policy plan. That structural ceiling prevents query orchestration alone from lifting Stage 9 exact-row accuracy to 90%. No such improvement is claimed.

Next engineering work should constrain resource arguments to scoped candidate IDs, detect repeated invalid calls before another generation, and separately design/test grounded semantic fact proposals to address existing evidence coverage. These are prospective changes and receive no accuracy credit here.

## Verification and preserved artifacts

* Full pytest run after integration: 437 passed. The final additional empty-plan/batching regression was then added; the final Stage 10 suite has 15 passing tests. Existing regression tests were retained.
* New synthetic checks cover no-step citation hallucination, real alternate proof selection, unrelated/post-cutoff proof rejection, replica-state citation mismatch, mutation/cutoff tool arguments, batching, budget failures, remote endpoints and explicit Qwen formatting.
* Existing generalization tests exercise all 518 requests deterministically in temporary outputs. No 518-case Ollama investigation run was performed.
* Root output.csv is byte-identical to the preserved 518-row baseline. Dataset hashes are unchanged. Source hashes confirm prediction code remained fixed during the 32-case run.
* Baseline SHA-256: b3d36773489bdda6c74beb2ac3dde619eeac3beda0a30aa348a17988157c0d97.
* Production main is review-gated with --reviewed-full-run. No full local-model run has been authorized or performed.

Reproduce with a new artifact name: python -m code.evaluation.stage10 --limit 5 --name my_pilot, then --limit 32 --name my_samples. See docs/stage10_architecture.md and evaluation/stage10/README.md. Prompts and tool definitions are in source; complete run measurements/traces are in evaluation/stage10/local_32_final/.
