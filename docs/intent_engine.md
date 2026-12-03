# Multilingual deletion intent engine

## Scope

Stage 2 decides only whether `request_text` authorizes deletion. It does not read `reported_status`, resolve identities, inspect evidence, apply deletion policy, or produce `COMPLETE`/`INCOMPLETE` outcomes. The public integration point is:

```python
from code.intent import classify_deletion_intent

result = classify_deletion_intent(request_text)
```

`IntentResult` exposes `intent`, `method`, `language`, `rationale`, `confidence`, `original_text`, `normalized_text`, and `request_hash`. Internal intents are `DELETE`, `NOT_DELETE`, and `UNCERTAIN`; callers must never silently map uncertainty to `NOT_APPLICABLE`.

## Architecture

1. `code/intent.py` performs NFKC Unicode normalization, whitespace normalization, and case-folding while preserving punctuation, script characters, identifiers, and the original text.
2. A compact deterministic layer handles only clear instructions, negation/withdrawal, non-deletion requests, procedural/hypothetical discussion, mixed deletion-plus-access, and direct contradiction. Its multilingual examples are not a language allowlist.
3. Anything inconclusive goes to the configured `IntentModelProvider`. With no provider, it remains `UNCERTAIN` using method `llm_unavailable`.
4. Stage 10 production uses `OllamaIntentProvider` in `code/ollama.py`, pinned to local `qwen3-vl:2b`, with JSON Schema output and safe failure to uncertainty. The old OpenAI adapter is retained for historical adapter tests and is not selected by production. Tests inject fakes; production code contains no mock selector.
5. `code/intent_cache.py` stores schema-validated results in SQLite. The SHA-256 key covers normalized text, classifier version, prompt version, provider, model, and model settings.
6. `code/intent_usage.py` records calls/cache hits, timestamps, request hashes, token fields, latency, status, errors, estimated cost, and any configured pricing assumptions/effective date. Unknown usage/cost remains `None`; it is never estimated from invented values.

The production provider is local `qwen3-vl:2b`. The request uses Ollama `/api/generate` with explicit Qwen message formatting and a JSON Schema grammar. See [Stage 10 integration review](stage10_architecture.md) for the installed model template issue and the read-only investigation agent.

## Configuration and reproduction

Copy `.env.example` values into the process environment; the program intentionally does not load or commit a `.env` file. `OLLAMA_BASE_URL` defaults to `http://localhost:11434` and remote hosts are rejected. Cloud credentials do not enable inference. Local provider charges are zero; hardware and electricity costs are not estimated. Library callers must explicitly inject a provider to enable inference; the production pipeline and CLI supply Ollama.

```powershell
python -m pytest tests/test_intent.py -q
python -m code.intent --dataset dataset/sample_deletion_requests.csv --json
python -m code.intent --dataset dataset/deletion_requests.csv --json
```

Cache/usage artifacts belong under `.cache/intent/`, outside `dataset/`. Dataset files are read-only. A final inference run must use deterministic decisions and/or the real configured provider, never test fixtures.

## Decision semantics

- A current, unnegated instruction to delete the account or personal data is `DELETE`, including when combined with export/access or permission to retain legally required records.
- Access, export, correction, marketing/notification opt-out, account-access help, procedure questions, or explicit rejection/withdrawal of deletion is `NOT_DELETE` when no current deletion instruction remains.
- Independent current instructions both to delete and not delete are `UNCERTAIN`.
- Empty, malformed, unfamiliar, ambiguous, provider-failed, or schema-invalid inputs are `UNCERTAIN`.
- Confidence is supplied only by a valid provider response. Deterministic rules use `None` instead of fabricating a score.

## Limitations

- “Language-agnostic” means unfamiliar languages are sent to a multilingual model, not that every language is guaranteed accurate. Provider capability is uneven and uncertainty is preserved.
- The deterministic rules are intentionally not a comprehensive language dictionary. Novel paraphrases may require the provider.
- Automatic language hints from deterministic matches/scripts are audit metadata, not authoritative language identification.
- Provider behavior was exercised through the interface and failure/schema tests, but no live API request was made in this environment because no credential was configured.
- Natural-language intent has no independent labels for the 518 evaluation rows, so the dry-run distribution is diagnostic, not a dataset-wide accuracy claim.

