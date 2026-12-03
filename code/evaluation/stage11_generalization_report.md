# Stage 11 generalization and grounding validation

480 tests passed; 27 new Stage 11 synthetic/metamorphic instances. Existing LLM implementation and tests are preserved.

Reproduction (read-only deterministic validation, no inference):

```text
python -m pytest tests/test_stage11.py -q
python -c "import code.planner.pipeline as p; p.OllamaIntentProvider=lambda:None; import pytest; from unittest.mock import patch; guard=patch('socket.create_connection',side_effect=AssertionError('Stage 11 network disabled')); guard.start(); raise SystemExit(pytest.main(['tests','-q']))"
```

The full suite includes existing 518+32 deterministic metamorphic fixtures; Stage 11 authorizes lightweight deterministic validation. The pipeline intent provider was disabled before pytest and real network connections were blocked. No full 518-case LLM investigation was performed. The full deterministic fixture checks validity and invariance, not unpublished production accuracy. No root output was regenerated.

| Safeguard | Result |
|---|---|
| Renamed all evidence files / removed sample reference from copied dataset | PASS existing A/I check |
| Renamed subjects, emails, resource IDs and evidence IDs | PASS existing checks and all three new mechanisms |
| Modified policies | PASS: actions follow supplied policy in each new mechanism |
| Removed supporting evidence | PASS: unsupported steps disappear; no absence invented |
| Post-cutoff evidence | PASS: excluded; never cited |
| Unseen resources / new native PDFs | PASS: no filename or literal resource dependency |
| Shared/multiple subjects/resources; uncertain OCR | PASS: no invented ownership or attachment state |
| Negative/failed scans and later absence | PASS: no positive scan override |
| Genuine observed category conflicts | PASS: remain unresolved |
| Production literal/answer-read isolation scan | PASS existing AST safeguard |
| LLM timeout/tool/malformed/budget fallback tests | PASS preserved Stage 10 tests |

Protected root output and saved Stage 9 hashes: {"output.csv": true, "evaluation\\stage10_baseline\\output.csv": true, "evaluation\\stage10_baseline\\stage9_accuracy_report.md": true, "evaluation\\stage10_baseline\\stage9_metrics.json": true}. Dataset unchanged: True.
No ground-truth lookup, case family branch, per-resource rule, manual screenshot transcript, new output operation, or reference citation override was added. Native attachment presence describes the supplied artifact, not a deletion verdict stated in document text. No full production accuracy or blind generalization accuracy is claimed.

Final validation also checks HTTP-error, explicit failure and zero-match scan results; these guards refine the positive-scan fix without adding a fourth mechanism. The final deterministic predictions are byte-identical to the third-batch predictions. Final source hashes and test XML are retained under evaluation/stage11.
