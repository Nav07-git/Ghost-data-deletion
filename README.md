# Ghost Data Still Exists — AI Deletion-Compliance Audit Agent

**HackerRank Orchestrate (October 2026)**

An evidence-grounded, local-first AI agent that audits whether a user's personal data was actually deleted across databases, replicas, logs, support attachments, exports, archives, and backups. A deletion workflow may report **Complete** while personal data remains or active sync/restore paths can recreate it.

---

## Pipeline Architecture

The system combines deterministic, cutoff-enforced data processing with bounded local LLM assistance (`ChatOllama` + `qwen3-vl:2b`):

1. **Intent Gating (`code/intent.py`)** — Classifies whether `request_text` authorizes deletion (`DELETE`, `NOT_DELETE`, or `UNCERTAIN`). Deterministic multilingual/negation/withdrawal patterns run first; only inconclusive requests invoke `LangChainIntentProvider` with SQLite caching (`IntentCache`) and usage tracking (`IntentUsageTracker`).
2. **Historical Identity Resolution (`code/identity.py`)** — Resolves current and historical user identifiers (`user_id`, email, phone, email hash) from `user_identities.csv` and `user_audit_log.csv` at or before `audit_at`.
3. **Multi-Format Evidence Extraction & Attribution (`code/evidence/`)** — One-pass manifest ingestion across SQLite-compatible `.sql` snapshots (primary and replicas), JSON, logs, PDFs (PyMuPDF native text → `pdfplumber` tables → Tesseract OCR), and PNG screenshots (Tesseract OCR). An optional `VisualFallback` (`LangChainVisualProvider`) can transcribe low-confidence/unreadable images when enabled.
4. **Temporal Resource-State Reconstruction (`code/temporal/`)** — Reconstructs per-resource timelines at `audit_at`, separating workflow claims from direct observations, preserving replica drift, detecting deletion-recreation sequences, and excluding post-cutoff evidence.
5. **Policy Evaluation (`code/policy/`)** — Evaluates reconstructed states against `dataset/deletion_rules.csv` (`DELETE`, `REDACT`, `ANONYMIZE`, `RETAIN`, `ACCOUNT_TOMBSTONE`), producing explainable `SATISFIED`, `UNSATISFIED`, and `INDETERMINATE` findings.
6. **Deterministic Step Planning, Validation & Bounded Investigation (`code/planner/`, `code/investigation.py`)** — Generates strictly ordered `FINDING → REMEDIATION → VERIFICATION` steps, enforces schema/citation/phase invariants (`validate_plan`, `validate_output`), and optionally runs a bounded `InvestigationAgent` using `LangChainOllamaClient` and `ReadOnlyTools` (`build_langchain_tools`) without allowing the model to mutate policy or invent citations.

---

## Measured Benchmark Results

Evaluated against the **32 public sample requests** (`dataset/sample_deletion_requests.csv`) using the deterministic Stage 11 runner (`python -m code.evaluation.stage11 <run_name>`):

| Metric | Measured Result |
| --- | --- |
| **Deletion-status accuracy** | **90.625%** (`29 / 32`) |
| **Step precision** | **96.875%** (`155 / 160`) |
| **Step recall** | **80.311%** (`155 / 193`) |
| **Step F1** | **87.819%** (`310 / 353`) |
| **Exact-row sequence match** | **25.000%** (`8 / 32`) |
| **Automated test suite** | **554 passed** (`python -m pytest -q`) |

### Why Exact-Row Match Is Strict & Why Uncertainty Is Preserved

- **Strict exact-row scoring:** An exact-row match requires identical `deletion_status`, identical step count, and an exact positional match across every field (`phase`, `operation`, `system_id`, `resource_id`, `state`, and `evidence_id`) in `steps_json`. Missing a single downstream verification check or choosing a different valid citation lowers exact-row match even when `deletion_status` and findings are correct.
- **Conservative handling of uncertainty:** When evidence scope is incomplete (e.g., unreadable OCR regions, partial exports, or ambiguous ownership), the engine records `UNKNOWN` / `INDETERMINATE` rather than guessing absence or fabricating violations. A case is never certified `COMPLETE` unless every required treatment and non-recreation condition is established at `audit_at`.

---

## Local Ollama & LangChain Integration (`qwen3-vl:2b`)

Local inference is pinned to **`qwen3-vl:2b`** on a validated loopback endpoint (`http://localhost:11434`) via `langchain-ollama` (`ChatOllama`) in [`code/langchain_llm.py`](code/langchain_llm.py). No cloud API keys, proxies, or redirects are permitted.

- **Deterministic-first execution:** Database queries, evidence matching, `audit_at` cutoff filtering, policy evaluation, and `output.csv` serialization remain 100% deterministic.
- **Three targeted LLM hooks:**
  1. `LangChainIntentProvider` — Fallback for ambiguous/multilingual intent requests (`format=INTENT_JSON_SCHEMA`).
  2. `LangChainVisualProvider` — Multimodal `VisualFallback` (`enable_visual_fallback=True`) for screenshots and scanned PDF pages when native/OCR extraction is insufficient (`format=VISUAL_JSON_SCHEMA`).
  3. `LangChainOllamaClient` & `build_langchain_tools` — Dynamic tool calling (`identity`, `evidence`, `temporal`, `policy`) for `InvestigationAgent` (`investigate=True`), with host-enforced ownership, cutoff, and baseline-preservation checks.
- **Full-run review gate:** Running the full 518-case hybrid pipeline via `code/main.py` requires `--reviewed-full-run` so sample latency, memory, and tool behavior are reviewed before a full run.

---

## Quick Start

### 1. Environment & Dependencies

```powershell
python -m pip install -r requirements-stage10.txt
```

Windows/VS Code users can install Tesseract OCR locally inside `.tools/` without modifying the registry or system `PATH`:

```powershell
powershell -File scripts/setup_local_ocr.ps1
```

Ensure local Ollama is running with `qwen3-vl:2b`:

```powershell
ollama list
```

### 2. Run Tests

```powershell
python -m pytest -q
python -m compileall -q code tests
```

### 3. Run Evaluations & Pipeline

```powershell
# Deterministic 32-sample evaluation (no model calls)
python -m code.evaluation.stage11 my_sample_eval

# Local Ollama + LangChain sample pilot (5 or 32 cases)
python -m code.evaluation.stage10 --limit 5 --name my_pilot
python -m code.evaluation.stage10 --limit 32 --name my_sample_run

# Production 518-case run (review-gated)
python code/main.py --reviewed-full-run
```

Each evaluation name must be unique; results are written under `evaluation/stage11/<name>/` or `evaluation/stage10/<name>/` while preserving root `output.csv`.

---

## Dataset & Output Contract

Participant-facing inputs live under `dataset/`:

| File | Contents |
| --- | --- |
| `deletion_requests.csv` | 518 evaluation requests |
| `sample_deletion_requests.csv` | 32 public sample requests |
| `sample_output.csv` | Canonical sample outputs (evaluation only) |
| `user_identities.csv` | Current user identity snapshots |
| `user_audit_log.csv` | Historical identity changes |
| `system_activity.csv` | Global deletion, sync, backup, restore, and indexing events |
| `deletion_rules.csv` | Policy rules by data category and condition |
| `evidence_files.csv` | Manifest of files under `dataset/evidence/` |

Root [`output.csv`](output.csv) must contain 518 data rows sorted by `case_id` with exact columns:

```text
case_id,deletion_status,steps_json
```

---

## Packaging & Submission

Required submission artifacts:

| Item | Description |
| --- | --- |
| `code.zip` | Runnable code, `README.md`, `requirements-*.txt`, `scripts/`, and `code/evaluation/` reports |
| `output.csv` | Completed 518-row prediction file at repository root |
| `log.txt` | Root session/turn log following `AGENTS.md` |
| `agent-trace.zip` | Tool-organized session traces per `agent_trace_instructions.md` |

Package `code.zip` without `dataset/`, `.venv/`, `__pycache__/`, `*.pyc`, `.env`, or nested archives:

```bash
zip -r code.zip README.md pytest.ini code requirements-evidence.txt requirements-stage10.txt scripts -x "*/__pycache__/*" "*.pyc" "*/.venv/*" "*/.git/*"
```
