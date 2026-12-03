# Stage 10 architecture and integration review

The existing repository is retained. `AuditPipeline` continues to use the Stage 2
intent gate, historical identity resolver, evidence catalog and attribution index,
temporal reconstruction, policy engine, planner and strict contextual validator.
The root 518-row output is preserved in `evaluation/stage10_baseline/output.csv`.
Its SHA-256 is `b3d36773489bdda6c74beb2ac3dde619eeac3beda0a30aa348a17988157c0d97`.

## Local inference boundary

Production uses only Ollama at a loopback HTTP endpoint, pinned to `qwen3-vl:2b`.
The transport bypasses HTTP proxies and rejects redirects, remote hosts, endpoint
paths and alternate models. No API key, download, cloud fallback or paid provider
is used. The legacy OpenAI adapter remains for historical adapter tests; production
pipeline and intent CLI do not select it. Library intent classification performs
no implicit network I/O; the production pipeline explicitly supplies Ollama.

The local API reports Ollama 0.40.13, model digest
`0635d9d857d497aeadba3d7d27485746c50554446f9f6ec01ef39788221adbe8`,
2.1B Q4_K_M, and tools capability. Its installed template is only `{{ .Prompt }}`.
A native chat probe exhausted 768 tokens without a usable answer. An explicit
Qwen message protocol and closed thinking prefix through `/api/generate` produced
both a short answer and a parsed function call. Final integration additionally
uses a JSON Schema grammar for function-call envelopes and arguments, preventing
free-form responses from consuming rounds without a call. This formatting is request-local;
the installed model is not changed. Tool calls are parsed as JSON data, never
executed as Python, SQL, shell commands, arbitrary file paths or network requests.

## Investigation and output authority

`InvestigationAgent` asks the model to select read-only tools and their arguments.
It receives tool results, chooses subsequent queries, proposes a grounded verdict
and selects admissible citations. This is a multi-turn investigation rather than
a single narrative appended to deterministic output. The host requires coverage
of all four tools, limits model rounds and tool calls, and records failures.

* `identity` resolves current/historical identifiers using this request's cutoff.
* `evidence` searches parsed raw observations with model-selected substrings and
  resource focus, filtered through ownership attribution and temporal admissibility.
* `temporal` exposes separate record/treatment/flow/restore states and conflicts.
* `policy` exposes rules, findings, required steps, gaps and admissible proof IDs.

Tools cannot change cutoff, subject, evidence, policy, source files or records.
Evidence excerpts have explicit truncation flags; empty searches never prove absence.
The model controls tool order and query focus. Basic coverage prevents repeated
discovery calls from starving necessary tools; additional focused checks are bounded.
The model's `finish` verdict must match deterministic policy. Alternate citations
must be supported by the same resource and operation's reliable, attributed,
cutoff-admissible proof events. Unknown tools, malformed arguments, unrelated
citations, future-work citations, unsupported verdicts and exhausted budgets cannot
produce an accepted result. The contextual validator independently rebuilds the
mandatory plan before accepting allowed citation choices.

This deliberately preserves a structural limitation: the model cannot repair
missing extraction, attribution, category resolution or policy semantics by merely
asserting new facts. Status or step-recall improvement requires a separately tested,
grounded change to those components. Citation selection and investigation by
themselves do not imply an accuracy improvement. Failed investigations are scored
as abstentions, with no row/status/sequence credit, rather than hidden fallback.

## Evaluation and resource accounting

Run the first five sample IDs, selected without labels, then all 32 public samples.
Labels are loaded only after predictions; production modules never read sample
answers. These samples were previously exposed in Stage 9 and are not a blind test.
The evaluator compares the current deterministic engine and hybrid on identical
requests using the existing Stage 9 multiset and sequence metrics. Historical
Stage 9 report numbers are retained separately from a current rerun.

Each call records actual prompt/output token counts, elapsed, load and generation
time when Ollama supplies them. Each case records latency, model calls, tool calls,
errors and traces. `psutil` samples Python and Ollama process RSS every 0.5 seconds;
Ollama `/api/ps` supplies model allocation and VRAM, separate from process RSS.
RSS may double count shared pages; these are sampled peaks, not exact physical
memory demand. Native model processes are not included in Python-only allocations.
Paid inference cost is zero; electricity/hardware costs are not estimated.

`python code/main.py` now refuses a full run without `--reviewed-full-run`.
No 518-case hybrid run is authorized before user review of the measured sample
results. Stage 10 sample runs write separate artifacts and verify the dataset and
root output hash are unchanged. Old Stage 9 commands run 518 cases and should not
be used for this sample evaluation.


## Observed integration limits

The fixed 32-case run exposes repeated confusion between identity provenance IDs,
evidence IDs and resource IDs, repeated invalid queries despite explicit feedback,
unsupported COMPLETE conclusions, and at least one incomplete structured response.
These are recorded as failures, not repaired by reference answers or counted as
successful deterministic fallback. Source hashes remain fixed during measurement.

A subsequent iteration could constrain resource arguments to scoped candidate IDs,
detect duplicate invalid calls earlier, and tighten completion budgets. None of
those prospective changes is credited as an observed improvement in this report.
More fundamentally, this integration adds active investigation and grounded citation
selection but does not expand semantic fact extraction. The final validator retains
the same mandatory policy plan. Fixing Stage 9's missing evidence/attribution/policy
coverage is necessary before this architecture can approach 90% exact-row accuracy;
query orchestration alone does not remove that ceiling.

The evaluation uses an already resident model following diagnostic probes, so these
are warm-model timings under normal laptop load. Two pipeline objects are resident
for paired evaluation; the Python RSS is evaluation-process memory, not a claim for
a minimal production deployment. Background tests overlapped the start of the run.
Existing generalization tests exercise all 518 requests deterministically in temporary
outputs. No 518-case Ollama investigation run is performed, and root output.csv is
not replaced by those tests.

Model summaries in traces are unvalidated investigation notes. They are never serialized as compliance output or accepted as evidence. Only the independently rebuilt and contextually validated plan reaches an accepted CSV.
