# Stage 7 planner diagnostics

## Stage 6 integration preflight

Before: evaluation SATISFIED=406, UNSATISFIED=625, INDETERMINATE=592; unmatched=56. These are recorded Stage 6 measurements, not target predictions.

All unresolved findings were grouped by reason and their available event fields inspected. Retention-period gaps contain no retention/retained-until fields; no default duration is justified. Most support rows have category/result labels but no shared-context fields or message payload. Uploadership does not prove exclusive attachment contents. Ambiguous export/marketing OCR ownership and unscoped document references retain the Stage 4 review restrictions. Unknown backup controls and flow configuration cannot be derived from activity successes. No missing dates, aliases or IDs were inserted.

A concrete schema omission was fixed: attachment_pii_scan, message_pii_scan and message_read explicitly identify the record kind, now carried as a category by the reusable log adapter. Generic ticket reads do not distinguish attachment versus message and remain unmatched. Policy actions now come from the loaded CSV instead of being constrained to a baked-in category/action pair; recognized conditions (including Always) remain validated. Typed opaque IDs and labeled document IDs no longer require known numeric prefixes. These changes have no case/file-specific branches.

A second preflight defect affected handover rows: generic pipe parsing left the category in trace_id and the state in event. This created unsupported category-wide ownership joins and could misclassify ANONYMIZED as an operation claim. The six-column handover adapter now removes these nonexistent fields. Anonymous rows cannot inherit a user through a category. A synthetic same-category/different-resource regression explicitly verifies that the anonymous row remains unattributed. No canonical resource association replaces the removed join.

## Evaluation

```json
{
  "rows": 518,
  "statuses": {
    "COMPLETE": 106,
    "INCOMPLETE": 402,
    "NOT_APPLICABLE": 10
  },
  "policy_outcomes": {
    "INDETERMINATE": 513,
    "SATISFIED": 420,
    "UNSATISFIED": 690
  },
  "policy_operations": {
    "ANONYMIZE": 90,
    "BLOCK_RESTORE": 72,
    "DELETE": 534,
    "DISABLE_DATA_FLOW": 175,
    "REDACT": 222,
    "RETAIN": 523,
    "UNMATCHED": 7
  },
  "indeterminate_reasons": {
    "ATTRIBUTION_UNRESOLVED": 3,
    "EXCLUSIVE_OWNERSHIP_NOT_ESTABLISHED": 15,
    "FIELD_EVIDENCE_MISSING": 11,
    "FLOW_UNKNOWN": 1,
    "RECORD_STATE_UNRESOLVED": 19,
    "RECORD_UNKNOWN": 29,
    "RESTORE_CONTROL_CAPABILITY_UNKNOWN": 2,
    "RESTORE_UNKNOWN": 2,
    "RETENTION_PERIOD_NOT_ESTABLISHED": 344,
    "SHARED_CONTEXT_NOT_ESTABLISHED": 80,
    "UNMATCHED_OR_CONFLICTING_CATEGORY": 7
  },
  "unmatched": 7,
  "step_phases": {
    "FINDING": 566,
    "REMEDIATION": 566,
    "VERIFICATION": 1127
  },
  "step_operations": {
    "ANONYMIZE_RECORD": 44,
    "BLOCK_RESTORE": 25,
    "DELETE_RECORD": 321,
    "DISABLE_DATA_FLOW": 112,
    "REDACT_RECORD": 64,
    "REPORT_ACTIVE_DATA_FLOW": 112,
    "REPORT_EXPOSED_PII": 108,
    "REPORT_REMAINING_RECORD": 321,
    "REPORT_RESTORE_RISK": 25,
    "VERIFY_DATA_FLOW_DISABLED": 145,
    "VERIFY_RECORD_ABSENT": 434,
    "VERIFY_RECORD_ANONYMIZED": 44,
    "VERIFY_RECORD_PRESENT": 343,
    "VERIFY_RECORD_REDACTED": 104,
    "VERIFY_RESTORE_BLOCKED": 57
  },
  "review_cases": 238,
  "incomplete_without_proven_violation": 80,
  "validated_cases": 518,
  "supported_citations": 769
}
```

| Case | Status | Steps | Review reasons |
| --- | --- | ---: | --- |
| case_100 | INCOMPLETE | 6 | none |
| case_101 | INCOMPLETE | 6 | none |
| case_102 | INCOMPLETE | 6 | none |
| case_103 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_104 | INCOMPLETE | 11 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_105 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_106 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_107 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_108 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_109 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_110 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_111 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_112 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_113 | COMPLETE | 2 | none |
| case_114 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_115 | INCOMPLETE | 6 | none |
| case_116 | INCOMPLETE | 6 | none |
| case_117 | COMPLETE | 2 | none |
| case_118 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_119 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_120 | INCOMPLETE | 3 | RECORD_UNKNOWN |
| case_121 | COMPLETE | 2 | none |
| case_122 | INCOMPLETE | 6 | none |
| case_123 | INCOMPLETE | 4 | none |
| case_124 | INCOMPLETE | 3 | none |
| case_125 | INCOMPLETE | 6 | none |
| case_126 | COMPLETE | 1 | none |
| case_127 | COMPLETE | 1 | none |
| case_128 | INCOMPLETE | 3 | none |
| case_129 | INCOMPLETE | 6 | none |
| case_130 | INCOMPLETE | 6 | none |
| case_131 | INCOMPLETE | 12 | none |
| case_132 | INCOMPLETE | 6 | none |
| case_133 | INCOMPLETE | 8 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_134 | INCOMPLETE | 8 | FIELD_EVIDENCE_MISSING, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_135 | COMPLETE | 2 | none |
| case_136 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_137 | COMPLETE | 2 | none |
| case_138 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_139 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_140 | INCOMPLETE | 8 | FIELD_EVIDENCE_MISSING, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_141 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_142 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_143 | INCOMPLETE | 6 | none |
| case_144 | INCOMPLETE | 3 | none |
| case_145 | INCOMPLETE | 6 | none |
| case_146 | INCOMPLETE | 6 | none |
| case_147 | INCOMPLETE | 4 | none |
| case_148 | INCOMPLETE | 6 | none |
| case_149 | INCOMPLETE | 6 | none |
| case_150 | COMPLETE | 1 | none |
| case_151 | COMPLETE | 5 | none |
| case_152 | COMPLETE | 1 | none |
| case_153 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_154 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_155 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_156 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_157 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_158 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_159 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_160 | COMPLETE | 2 | none |
| case_161 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_162 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_163 | INCOMPLETE | 6 | none |
| case_164 | COMPLETE | 2 | none |
| case_165 | INCOMPLETE | 6 | RECORD_STATE_UNRESOLVED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_166 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_167 | COMPLETE | 2 | none |
| case_168 | INCOMPLETE | 0 | RECORD_UNKNOWN |
| case_169 | INCOMPLETE | 6 | none |
| case_170 | COMPLETE | 2 | none |
| case_171 | INCOMPLETE | 3 | RECORD_UNKNOWN |
| case_172 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_173 | INCOMPLETE | 6 | none |
| case_174 | INCOMPLETE | 6 | none |
| case_175 | COMPLETE | 5 | none |
| case_176 | INCOMPLETE | 6 | none |
| case_177 | INCOMPLETE | 6 | none |
| case_178 | COMPLETE | 1 | none |
| case_179 | INCOMPLETE | 3 | none |
| case_180 | INCOMPLETE | 12 | none |
| case_181 | INCOMPLETE | 6 | none |
| case_182 | INCOMPLETE | 12 | none |
| case_183 | COMPLETE | 1 | none |
| case_184 | INCOMPLETE | 6 | none |
| case_185 | INCOMPLETE | 6 | none |
| case_186 | INCOMPLETE | 6 | none |
| case_187 | INCOMPLETE | 6 | none |
| case_188 | INCOMPLETE | 6 | none |
| case_189 | INCOMPLETE | 12 | none |
| case_190 | COMPLETE | 1 | none |
| case_191 | COMPLETE | 5 | none |
| case_192 | INCOMPLETE | 12 | none |
| case_193 | COMPLETE | 2 | none |
| case_194 | INCOMPLETE | 6 | none |
| case_195 | COMPLETE | 2 | none |
| case_196 | COMPLETE | 2 | none |
| case_197 | INCOMPLETE | 3 | RECORD_STATE_UNRESOLVED |
| case_198 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_199 | INCOMPLETE | 6 | none |
| case_200 | INCOMPLETE | 6 | none |
| case_201 | INCOMPLETE | 9 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_202 | COMPLETE | 2 | none |
| case_203 | INCOMPLETE | 4 | EXCLUSIVE_OWNERSHIP_NOT_ESTABLISHED, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_204 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_205 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_206 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_207 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_208 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_209 | INCOMPLETE | 11 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_210 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_211 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_212 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_213 | COMPLETE | 5 | none |
| case_214 | INCOMPLETE | 6 | none |
| case_215 | COMPLETE | 1 | none |
| case_216 | INCOMPLETE | 12 | none |
| case_217 | INCOMPLETE | 6 | none |
| case_218 | COMPLETE | 1 | none |
| case_219 | COMPLETE | 1 | none |
| case_220 | INCOMPLETE | 6 | none |
| case_221 | COMPLETE | 1 | none |
| case_222 | INCOMPLETE | 6 | none |
| case_223 | INCOMPLETE | 6 | none |
| case_224 | INCOMPLETE | 3 | none |
| case_225 | COMPLETE | 1 | none |
| case_226 | COMPLETE | 1 | none |
| case_227 | INCOMPLETE | 6 | none |
| case_228 | INCOMPLETE | 6 | none |
| case_229 | INCOMPLETE | 6 | none |
| case_230 | INCOMPLETE | 6 | none |
| case_231 | COMPLETE | 5 | none |
| case_232 | INCOMPLETE | 3 | none |
| case_233 | INCOMPLETE | 4 | RECORD_UNKNOWN, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_234 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_235 | INCOMPLETE | 4 | RECORD_UNKNOWN, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_236 | INCOMPLETE | 6 | none |
| case_237 | INCOMPLETE | 6 | none |
| case_238 | COMPLETE | 2 | none |
| case_239 | COMPLETE | 2 | none |
| case_240 | INCOMPLETE | 3 | RECORD_UNKNOWN |
| case_241 | INCOMPLETE | 6 | none |
| case_242 | INCOMPLETE | 6 | none |
| case_243 | COMPLETE | 1 | none |
| case_244 | COMPLETE | 1 | none |
| case_245 | INCOMPLETE | 3 | none |
| case_246 | INCOMPLETE | 6 | none |
| case_247 | INCOMPLETE | 6 | none |
| case_248 | INCOMPLETE | 3 | none |
| case_249 | INCOMPLETE | 12 | none |
| case_250 | INCOMPLETE | 3 | none |
| case_251 | INCOMPLETE | 6 | none |
| case_252 | INCOMPLETE | 6 | none |
| case_253 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_254 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_255 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_256 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_257 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_258 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_259 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_260 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_261 | INCOMPLETE | 8 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_262 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_263 | INCOMPLETE | 5 | RECORD_STATE_UNRESOLVED, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED, UNMATCHED_OR_CONFLICTING_CATEGORY |
| case_264 | INCOMPLETE | 3 | RESTORE_CONTROL_CAPABILITY_UNKNOWN, RESTORE_UNKNOWN, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_265 | COMPLETE | 2 | none |
| case_266 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_267 | COMPLETE | 2 | none |
| case_268 | INCOMPLETE | 2 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_269 | INCOMPLETE | 8 | RECORD_STATE_UNRESOLVED, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_270 | INCOMPLETE | 2 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_271 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_272 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_273 | INCOMPLETE | 6 | none |
| case_274 | COMPLETE | 1 | none |
| case_275 | INCOMPLETE | 6 | none |
| case_276 | COMPLETE | 1 | none |
| case_277 | COMPLETE | 5 | none |
| case_278 | INCOMPLETE | 12 | none |
| case_279 | INCOMPLETE | 4 | none |
| case_280 | INCOMPLETE | 3 | none |
| case_281 | INCOMPLETE | 12 | none |
| case_282 | INCOMPLETE | 3 | none |
| case_283 | COMPLETE | 2 | none |
| case_284 | INCOMPLETE | 3 | none |
| case_285 | INCOMPLETE | 6 | none |
| case_286 | COMPLETE | 2 | none |
| case_287 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_288 | INCOMPLETE | 0 | RECORD_UNKNOWN |
| case_289 | INCOMPLETE | 6 | none |
| case_290 | INCOMPLETE | 6 | none |
| case_291 | INCOMPLETE | 3 | RECORD_UNKNOWN |
| case_292 | INCOMPLETE | 4 | RECORD_UNKNOWN, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_293 | INCOMPLETE | 3 | none |
| case_294 | COMPLETE | 1 | none |
| case_295 | COMPLETE | 1 | none |
| case_296 | INCOMPLETE | 6 | none |
| case_297 | COMPLETE | 5 | none |
| case_298 | INCOMPLETE | 6 | none |
| case_299 | COMPLETE | 1 | none |
| case_300 | INCOMPLETE | 6 | none |
| case_301 | INCOMPLETE | 6 | none |
| case_302 | INCOMPLETE | 12 | none |
| case_303 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_304 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_305 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_306 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_307 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_308 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_309 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_310 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_311 | INCOMPLETE | 4 | EXCLUSIVE_OWNERSHIP_NOT_ESTABLISHED, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_312 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_313 | COMPLETE | 1 | none |
| case_314 | COMPLETE | 1 | none |
| case_315 | INCOMPLETE | 4 | none |
| case_316 | INCOMPLETE | 6 | none |
| case_317 | INCOMPLETE | 12 | none |
| case_318 | INCOMPLETE | 6 | none |
| case_319 | COMPLETE | 1 | none |
| case_320 | INCOMPLETE | 6 | none |
| case_321 | INCOMPLETE | 6 | none |
| case_322 | COMPLETE | 1 | none |
| case_323 | COMPLETE | 2 | none |
| case_324 | INCOMPLETE | 4 | RECORD_UNKNOWN, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_325 | INCOMPLETE | 6 | none |
| case_326 | INCOMPLETE | 4 | RECORD_UNKNOWN, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_327 | COMPLETE | 2 | none |
| case_328 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_329 | INCOMPLETE | 3 | RECORD_STATE_UNRESOLVED |
| case_33 | INCOMPLETE | 0 | ATTRIBUTION_UNRESOLVED, RECORD_UNKNOWN, UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_330 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_331 | INCOMPLETE | 4 | RECORD_UNKNOWN, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_332 | INCOMPLETE | 6 | none |
| case_333 | INCOMPLETE | 6 | none |
| case_334 | INCOMPLETE | 6 | none |
| case_335 | COMPLETE | 5 | none |
| case_336 | COMPLETE | 1 | none |
| case_337 | INCOMPLETE | 6 | none |
| case_338 | INCOMPLETE | 6 | none |
| case_339 | COMPLETE | 1 | none |
| case_34 | INCOMPLETE | 2 | RETENTION_PERIOD_NOT_ESTABLISHED, UNMATCHED_OR_CONFLICTING_CATEGORY, UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_340 | INCOMPLETE | 6 | none |
| case_341 | INCOMPLETE | 6 | none |
| case_342 | INCOMPLETE | 3 | none |
| case_343 | COMPLETE | 1 | none |
| case_344 | INCOMPLETE | 6 | none |
| case_345 | COMPLETE | 1 | none |
| case_346 | COMPLETE | 1 | none |
| case_347 | INCOMPLETE | 6 | none |
| case_348 | INCOMPLETE | 12 | none |
| case_349 | INCOMPLETE | 6 | none |
| case_35 | INCOMPLETE | 0 | RECORD_UNKNOWN, UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_350 | INCOMPLETE | 3 | none |
| case_351 | COMPLETE | 5 | none |
| case_352 | INCOMPLETE | 6 | none |
| case_353 | INCOMPLETE | 11 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_354 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_355 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_356 | INCOMPLETE | 11 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_357 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_358 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_359 | INCOMPLETE | 4 | EXCLUSIVE_OWNERSHIP_NOT_ESTABLISHED, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_36 | INCOMPLETE | 8 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_360 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_361 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_362 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_363 | INCOMPLETE | 5 | RECORD_UNKNOWN, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_364 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_365 | INCOMPLETE | 5 | RECORD_STATE_UNRESOLVED, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_366 | INCOMPLETE | 5 | RECORD_STATE_UNRESOLVED, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_367 | INCOMPLETE | 4 | RECORD_STATE_UNRESOLVED, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_368 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_369 | COMPLETE | 2 | none |
| case_37 | INCOMPLETE | 8 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_370 | INCOMPLETE | 5 | RECORD_STATE_UNRESOLVED, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_371 | INCOMPLETE | 2 | RETENTION_PERIOD_NOT_ESTABLISHED, UNMATCHED_OR_CONFLICTING_CATEGORY |
| case_372 | INCOMPLETE | 2 | RECORD_UNKNOWN, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_373 | INCOMPLETE | 6 | none |
| case_374 | COMPLETE | 2 | none |
| case_375 | COMPLETE | 2 | none |
| case_376 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_377 | INCOMPLETE | 0 | RECORD_STATE_UNRESOLVED |
| case_378 | COMPLETE | 2 | none |
| case_379 | INCOMPLETE | 6 | none |
| case_38 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_380 | COMPLETE | 2 | none |
| case_381 | INCOMPLETE | 3 | none |
| case_382 | INCOMPLETE | 6 | RECORD_STATE_UNRESOLVED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_383 | COMPLETE | 2 | none |
| case_384 | INCOMPLETE | 8 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_385 | INCOMPLETE | 8 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_386 | INCOMPLETE | 8 | FIELD_EVIDENCE_MISSING, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_387 | INCOMPLETE | 6 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_388 | INCOMPLETE | 8 | FIELD_EVIDENCE_MISSING, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_389 | INCOMPLETE | 5 | FIELD_EVIDENCE_MISSING, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_39 | INCOMPLETE | 0 | FLOW_UNKNOWN, UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_390 | INCOMPLETE | 6 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_391 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_392 | COMPLETE | 2 | none |
| case_393 | COMPLETE | 1 | none |
| case_394 | INCOMPLETE | 3 | none |
| case_395 | COMPLETE | 1 | none |
| case_396 | INCOMPLETE | 6 | none |
| case_397 | INCOMPLETE | 6 | none |
| case_398 | COMPLETE | 1 | none |
| case_399 | INCOMPLETE | 4 | none |
| case_40 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_400 | INCOMPLETE | 6 | none |
| case_401 | INCOMPLETE | 3 | none |
| case_402 | INCOMPLETE | 12 | none |
| case_403 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_404 | INCOMPLETE | 11 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_405 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_406 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_407 | INCOMPLETE | 8 | EXCLUSIVE_OWNERSHIP_NOT_ESTABLISHED, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_408 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_409 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_41 | INCOMPLETE | 4 | RECORD_UNKNOWN, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_410 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_411 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_412 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_413 | INCOMPLETE | 2 | RECORD_STATE_UNRESOLVED, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_414 | INCOMPLETE | 2 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_415 | INCOMPLETE | 7 | RECORD_STATE_UNRESOLVED, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_416 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_417 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_418 | INCOMPLETE | 2 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_419 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED, UNMATCHED_OR_CONFLICTING_CATEGORY |
| case_42 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_420 | INCOMPLETE | 2 | RECORD_UNKNOWN, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_421 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_422 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_423 | COMPLETE | 1 | none |
| case_424 | COMPLETE | 1 | none |
| case_425 | INCOMPLETE | 12 | none |
| case_426 | INCOMPLETE | 6 | none |
| case_427 | COMPLETE | 1 | none |
| case_428 | INCOMPLETE | 6 | none |
| case_429 | INCOMPLETE | 6 | none |
| case_43 | INCOMPLETE | 3 | none |
| case_430 | COMPLETE | 1 | none |
| case_431 | INCOMPLETE | 6 | none |
| case_432 | INCOMPLETE | 6 | none |
| case_433 | INCOMPLETE | 8 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_434 | INCOMPLETE | 8 | FIELD_EVIDENCE_MISSING, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_435 | INCOMPLETE | 5 | RECORD_UNKNOWN, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_436 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_437 | INCOMPLETE | 2 | FIELD_EVIDENCE_MISSING, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_438 | INCOMPLETE | 8 | FIELD_EVIDENCE_MISSING, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_439 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_44 | INCOMPLETE | 4 | RECORD_UNKNOWN, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_440 | INCOMPLETE | 8 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_441 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_442 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_443 | INCOMPLETE | 6 | none |
| case_444 | INCOMPLETE | 6 | none |
| case_445 | INCOMPLETE | 6 | none |
| case_446 | INCOMPLETE | 12 | none |
| case_447 | INCOMPLETE | 4 | none |
| case_448 | COMPLETE | 1 | none |
| case_449 | INCOMPLETE | 6 | none |
| case_45 | INCOMPLETE | 0 | RETENTION_PERIOD_NOT_ESTABLISHED, UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_450 | INCOMPLETE | 12 | none |
| case_451 | INCOMPLETE | 6 | none |
| case_452 | COMPLETE | 1 | none |
| case_453 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_454 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_455 | INCOMPLETE | 4 | EXCLUSIVE_OWNERSHIP_NOT_ESTABLISHED, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_456 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_457 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_458 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_459 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_46 | INCOMPLETE | 1 | RECORD_STATE_UNRESOLVED, UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_460 | COMPLETE | 3 | none |
| case_461 | INCOMPLETE | 11 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_462 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_463 | COMPLETE | 5 | none |
| case_464 | COMPLETE | 5 | none |
| case_465 | INCOMPLETE | 6 | none |
| case_466 | INCOMPLETE | 3 | none |
| case_467 | COMPLETE | 1 | none |
| case_468 | INCOMPLETE | 6 | none |
| case_469 | INCOMPLETE | 6 | none |
| case_47 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_470 | COMPLETE | 1 | none |
| case_471 | INCOMPLETE | 4 | none |
| case_472 | INCOMPLETE | 6 | none |
| case_473 | INCOMPLETE | 8 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_474 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_475 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_476 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_477 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_478 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_479 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED, UNMATCHED_OR_CONFLICTING_CATEGORY |
| case_48 | INCOMPLETE | 6 | none |
| case_480 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_481 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_482 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_483 | INCOMPLETE | 9 | RECORD_UNKNOWN, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_484 | INCOMPLETE | 0 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_485 | INCOMPLETE | 3 | RECORD_STATE_UNRESOLVED |
| case_486 | COMPLETE | 2 | none |
| case_487 | INCOMPLETE | 6 | RECORD_STATE_UNRESOLVED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_488 | INCOMPLETE | 6 | none |
| case_489 | INCOMPLETE | 6 | none |
| case_49 | INCOMPLETE | 6 | none |
| case_490 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_491 | COMPLETE | 2 | none |
| case_492 | INCOMPLETE | 3 | RECORD_STATE_UNRESOLVED, RECORD_UNKNOWN, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_493 | COMPLETE | 1 | none |
| case_494 | COMPLETE | 1 | none |
| case_495 | INCOMPLETE | 4 | none |
| case_496 | INCOMPLETE | 6 | none |
| case_497 | COMPLETE | 1 | none |
| case_498 | INCOMPLETE | 6 | none |
| case_499 | INCOMPLETE | 3 | none |
| case_50 | INCOMPLETE | 0 | RECORD_STATE_UNRESOLVED |
| case_500 | INCOMPLETE | 6 | none |
| case_501 | INCOMPLETE | 6 | none |
| case_502 | COMPLETE | 1 | none |
| case_503 | INCOMPLETE | 1 | EXCLUSIVE_OWNERSHIP_NOT_ESTABLISHED, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_504 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_505 | INCOMPLETE | 8 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_506 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_507 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_508 | COMPLETE | 2 | none |
| case_509 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_51 | INCOMPLETE | 4 | RECORD_UNKNOWN, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_510 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_511 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_512 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_513 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_514 | INCOMPLETE | 5 | RECORD_STATE_UNRESOLVED, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_515 | INCOMPLETE | 2 | RETENTION_PERIOD_NOT_ESTABLISHED, UNMATCHED_OR_CONFLICTING_CATEGORY |
| case_516 | COMPLETE | 2 | none |
| case_517 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_518 | INCOMPLETE | 8 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_519 | INCOMPLETE | 5 | RECORD_UNKNOWN, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_52 | INCOMPLETE | 0 | ATTRIBUTION_UNRESOLVED, UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_520 | INCOMPLETE | 2 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_521 | COMPLETE | 2 | none |
| case_522 | INCOMPLETE | 2 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_523 | INCOMPLETE | 6 | none |
| case_524 | COMPLETE | 1 | none |
| case_525 | INCOMPLETE | 3 | none |
| case_526 | INCOMPLETE | 12 | none |
| case_527 | INCOMPLETE | 12 | none |
| case_528 | INCOMPLETE | 12 | none |
| case_529 | INCOMPLETE | 6 | none |
| case_53 | INCOMPLETE | 0 | SHARED_CONTEXT_NOT_ESTABLISHED, UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_530 | COMPLETE | 1 | none |
| case_531 | INCOMPLETE | 4 | none |
| case_532 | COMPLETE | 5 | none |
| case_533 | NOT_APPLICABLE | 0 | none |
| case_534 | NOT_APPLICABLE | 0 | none |
| case_535 | NOT_APPLICABLE | 0 | none |
| case_536 | NOT_APPLICABLE | 0 | none |
| case_537 | NOT_APPLICABLE | 0 | none |
| case_538 | NOT_APPLICABLE | 0 | none |
| case_539 | NOT_APPLICABLE | 0 | none |
| case_54 | INCOMPLETE | 11 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_540 | NOT_APPLICABLE | 0 | none |
| case_541 | NOT_APPLICABLE | 0 | none |
| case_542 | NOT_APPLICABLE | 0 | none |
| case_543 | COMPLETE | 2 | none |
| case_544 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_545 | COMPLETE | 2 | none |
| case_546 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_547 | COMPLETE | 2 | none |
| case_548 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_549 | COMPLETE | 2 | none |
| case_55 | INCOMPLETE | 0 | RESTORE_CONTROL_CAPABILITY_UNKNOWN, RESTORE_UNKNOWN, UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_550 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_56 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_57 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_58 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_59 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_60 | INCOMPLETE | 1 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_61 | INCOMPLETE | 0 | UNMATCHED_OR_CONFLICTING_CATEGORY, UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_62 | INCOMPLETE | 11 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_63 | INCOMPLETE | 0 | ATTRIBUTION_UNRESOLVED |
| case_64 | COMPLETE | 5 | none |
| case_65 | INCOMPLETE | 6 | none |
| case_66 | INCOMPLETE | 3 | none |
| case_67 | INCOMPLETE | 3 | none |
| case_68 | INCOMPLETE | 6 | none |
| case_69 | COMPLETE | 1 | none |
| case_70 | COMPLETE | 1 | none |
| case_71 | INCOMPLETE | 6 | none |
| case_72 | INCOMPLETE | 3 | none |
| case_73 | COMPLETE | 2 | none |
| case_74 | INCOMPLETE | 3 | none |
| case_75 | INCOMPLETE | 3 | RECORD_UNKNOWN |
| case_76 | INCOMPLETE | 0 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_77 | INCOMPLETE | 4 | RECORD_UNKNOWN, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_78 | INCOMPLETE | 3 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_79 | COMPLETE | 2 | none |
| case_80 | COMPLETE | 2 | none |
| case_81 | INCOMPLETE | 4 | RECORD_UNKNOWN, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_82 | INCOMPLETE | 4 | RECORD_UNKNOWN, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_83 | COMPLETE | 2 | none |
| case_84 | COMPLETE | 2 | none |
| case_85 | INCOMPLETE | 8 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_86 | COMPLETE | 2 | none |
| case_87 | INCOMPLETE | 5 | RECORD_UNKNOWN, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_88 | INCOMPLETE | 2 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_89 | INCOMPLETE | 5 | FIELD_EVIDENCE_MISSING, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_90 | INCOMPLETE | 8 | FIELD_EVIDENCE_MISSING, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_91 | INCOMPLETE | 7 | FIELD_EVIDENCE_MISSING, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_92 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_93 | INCOMPLETE | 12 | none |
| case_94 | INCOMPLETE | 6 | none |
| case_95 | INCOMPLETE | 12 | none |
| case_96 | INCOMPLETE | 6 | none |
| case_97 | COMPLETE | 1 | none |
| case_98 | INCOMPLETE | 3 | none |
| case_99 | INCOMPLETE | 4 | none |

### Uncertainty provenance examples

- ATTRIBUTION_UNRESOLVED: 3 obligations. Example `case_33` `export_service/export_1260`: Required DELETE; supported record dimension is UNKNOWN.
  - `evidence_23`, `evidence/images/customer_export_console_20260618.png`, `panel:sidebar/tesseract_ocr/ownership:4`, observed=2026-06-18 12:00:00+00:00, captured=2026-06-18 12:00:00+00:00; available field names: heading_bbox, layout_basis, owner_bbox, owner_label, owner_value, resource_id.
  - `evidence_23`, `evidence/images/customer_export_console_20260618.png`, `panel:sidebar/tesseract_ocr_psm6_sidebar/ownership:3`, observed=2026-06-18 12:00:00+00:00, captured=2026-06-18 12:00:00+00:00; available field names: heading_bbox, layout_basis, owner_bbox, owner_label, owner_value, resource_id.
- EXCLUSIVE_OWNERSHIP_NOT_ESTABLISHED: 15 obligations. Example `case_203` `support_platform/support_8903`: Rule condition is unsupported or does not apply; no alternative treatment is defined.
  - `evidence_20`, `evidence/databases/customer_data_read_replica_20260708.sql`, `table:customer_data_primary/row:29`, observed=2026-07-08 09:00:00+00:00, captured=2026-07-08 09:00:00+00:00; available field names: collection_name, origin_system, record, record_json, resource_id, updated_at.
- FIELD_EVIDENCE_MISSING: 11 obligations. Example `case_134` `analytics_platform/analytics_7772`: A status label or lookup alone cannot verify field-level treatment.
  - `evidence_13`, `evidence/records/connector_configurations_20260812.json`, `$.records[11]`, observed=2026-08-12 09:00:00+00:00, captured=2026-08-12 09:00:00+00:00; available field names: record_type, recorded_at, resource_id, result, subject_reference, system.
- FLOW_UNKNOWN: 1 obligations. Example `case_39` `integration_service/data_flow_1121`: Required DISABLE_DATA_FLOW; supported flow dimension is UNKNOWN.
  - `evidence_14`, `evidence/images/connector_management_console_20260807.png`, `panel:sidebar/tesseract_ocr/ownership:8`, observed=2026-08-07 08:00:00+00:00, captured=2026-08-07 08:00:00+00:00; available field names: heading_bbox, layout_basis, owner_bbox, owner_label, owner_value, resource_id.
  - `evidence_14`, `evidence/images/connector_management_console_20260807.png`, `panel:sidebar/tesseract_ocr_psm6_sidebar/ownership:4`, observed=2026-08-07 08:00:00+00:00, captured=2026-08-07 08:00:00+00:00; available field names: heading_bbox, layout_basis, owner_bbox, owner_label, owner_value, resource_id.
- RECORD_STATE_UNRESOLVED: 19 obligations. Example `case_165` `analytics_platform/analytics_2713`: The required field treatment does not authorize deleting the required record.
  - `activity_2857`, `dataset\system_activity.csv`, `line:2858`, observed=2026-07-17 07:49:10+00:00, captured=2026-07-17 07:49:10+00:00; available field names: activity_id, details, event_time, event_type, reported_result, resource_id, source_system, target_system.
  - `evidence_85`, `evidence/logs/resource_lookup_trace_20260728_054417.log`, `line:20`, observed=2026-07-28 03:52:52+00:00, captured=2026-07-28 05:44:17+00:00; available field names: event, level, lookup_key, raw_line, resource_id, service, trace_id.
- RECORD_UNKNOWN: 29 obligations. Example `case_120` `export_service/export_4289`: Required DELETE; supported record dimension is UNKNOWN.
  - `activity_2980`, `dataset\system_activity.csv`, `line:2981`, observed=2026-07-27 11:59:15+00:00, captured=2026-07-27 11:59:15+00:00; available field names: activity_id, details, event_time, event_type, reported_result, resource_id, source_system, target_system.
  - `evidence_88`, `evidence/logs/resource_lookup_trace_20260822_103910.log`, `line:24`, observed=2026-08-22 09:25:21+00:00, captured=2026-08-22 10:39:10+00:00; available field names: event, level, lookup_key, raw_line, resource_id, service, trace_id.
- RESTORE_CONTROL_CAPABILITY_UNKNOWN: 2 obligations. Example `case_264` `backup_service/backup_3250`: Rule condition is unsupported or does not apply; no alternative treatment is defined.
  - `evidence_25`, `evidence/logs/cloud_runtime_export_us_west_20260608.log`, `line:83`, observed=2026-06-08 09:55:17+00:00, captured=2026-06-08 09:58:28+00:00; available field names: decision, event, function, instance, level, message, pod, policy, raw_line, region, requestId, resource_id, trace_id.
- RESTORE_UNKNOWN: 2 obligations. Example `case_264` `backup_service/backup_3250`: Required BLOCK_RESTORE; supported restore dimension is UNKNOWN.
  - `evidence_25`, `evidence/logs/cloud_runtime_export_us_west_20260608.log`, `line:83`, observed=2026-06-08 09:55:17+00:00, captured=2026-06-08 09:58:28+00:00; available field names: decision, event, function, instance, level, message, pod, policy, raw_line, region, requestId, resource_id, trace_id.
- RETENTION_PERIOD_NOT_ESTABLISHED: 344 obligations. Example `case_103` `security_service/audit_record_9522`: Rule condition is unsupported or does not apply; no alternative treatment is defined.
  - `evidence_10`, `evidence/databases/customer_data_read_replica_20260827.sql`, `table:customer_data_primary/row:16`, observed=2026-08-27 12:00:00+00:00, captured=2026-08-27 12:00:00+00:00; available field names: collection_name, origin_system, record, record_json, resource_id, updated_at.
- SHARED_CONTEXT_NOT_ESTABLISHED: 80 obligations. Example `case_112` `support_platform/support_2859`: Rule condition is unsupported or does not apply; no alternative treatment is defined.
  - `evidence_10`, `evidence/databases/customer_data_read_replica_20260827.sql`, `table:customer_data_primary/row:28`, observed=2026-08-27 12:00:00+00:00, captured=2026-08-27 12:00:00+00:00; available field names: collection_name, origin_system, record, record_json, resource_id, updated_at.
- UNMATCHED_OR_CONFLICTING_CATEGORY: 7 obligations. Example `case_263` `support_platform/support_5234`: No unique applicable category rule; no default DELETE policy.
  - `activity_2119`, `dataset\system_activity.csv`, `line:2120`, observed=2026-05-29 10:48:28+00:00, captured=2026-05-29 10:48:28+00:00; available field names: activity_id, details, event_time, event_type, reported_result, resource_id, source_system, target_system.
  - `evidence_25`, `evidence/logs/cloud_runtime_export_us_west_20260608.log`, `line:75`, observed=2026-06-08 09:54:59+00:00, captured=2026-06-08 09:58:28+00:00; available field names: detector, event, file, function, instance, level, matched_value, message, pod, raw_line, record_type, region, requestId, resource_id, trace_id.
## Sample

```json
{
  "rows": 32,
  "statuses": {
    "COMPLETE": 7,
    "INCOMPLETE": 25
  },
  "policy_outcomes": {
    "INDETERMINATE": 28,
    "SATISFIED": 29,
    "UNSATISFIED": 36
  },
  "policy_operations": {
    "ANONYMIZE": 7,
    "BLOCK_RESTORE": 6,
    "DELETE": 28,
    "DISABLE_DATA_FLOW": 9,
    "REDACT": 13,
    "RETAIN": 25,
    "UNMATCHED": 5
  },
  "indeterminate_reasons": {
    "FIELD_EVIDENCE_MISSING": 1,
    "NO_SCOPED_RESOURCE_EVIDENCE": 3,
    "RECORD_STATE_UNRESOLVED": 2,
    "RECORD_UNKNOWN": 2,
    "RETENTION_PERIOD_NOT_ESTABLISHED": 13,
    "SHARED_CONTEXT_NOT_ESTABLISHED": 5,
    "UNMATCHED_OR_CONFLICTING_CATEGORY": 2
  },
  "unmatched": 5,
  "step_phases": {
    "FINDING": 33,
    "REMEDIATION": 33,
    "VERIFICATION": 73
  },
  "step_operations": {
    "ANONYMIZE_RECORD": 4,
    "BLOCK_RESTORE": 3,
    "DELETE_RECORD": 17,
    "DISABLE_DATA_FLOW": 6,
    "REDACT_RECORD": 3,
    "REPORT_ACTIVE_DATA_FLOW": 6,
    "REPORT_EXPOSED_PII": 7,
    "REPORT_REMAINING_RECORD": 17,
    "REPORT_RESTORE_RISK": 3,
    "VERIFY_DATA_FLOW_DISABLED": 9,
    "VERIFY_RECORD_ABSENT": 26,
    "VERIFY_RECORD_ANONYMIZED": 4,
    "VERIFY_RECORD_PRESENT": 21,
    "VERIFY_RECORD_REDACTED": 7,
    "VERIFY_RESTORE_BLOCKED": 6
  },
  "review_cases": 19,
  "incomplete_without_proven_violation": 5,
  "validated_cases": 32,
  "supported_citations": 54
}
```

| Case | Status | Steps | Review reasons |
| --- | --- | ---: | --- |
| case_01 | INCOMPLETE | 0 | NO_SCOPED_RESOURCE_EVIDENCE |
| case_02 | INCOMPLETE | 0 | NO_SCOPED_RESOURCE_EVIDENCE |
| case_03 | COMPLETE | 2 | none |
| case_04 | INCOMPLETE | 0 | NO_SCOPED_RESOURCE_EVIDENCE |
| case_05 | INCOMPLETE | 3 | none |
| case_06 | INCOMPLETE | 3 | none |
| case_07 | INCOMPLETE | 0 | SHARED_CONTEXT_NOT_ESTABLISHED, UNMATCHED_OR_CONFLICTING_CATEGORY, UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_08 | INCOMPLETE | 3 | UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_09 | INCOMPLETE | 4 | none |
| case_10 | INCOMPLETE | 0 | SHARED_CONTEXT_NOT_ESTABLISHED |
| case_11 | INCOMPLETE | 8 | FIELD_EVIDENCE_MISSING, RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_12 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED, UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_13 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED, UNMATCHED_OR_CONFLICTING_CATEGORY |
| case_14 | INCOMPLETE | 5 | RECORD_UNKNOWN, RETENTION_PERIOD_NOT_ESTABLISHED |
| case_15 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_16 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_17 | INCOMPLETE | 6 | RECORD_STATE_UNRESOLVED, RECORD_UNKNOWN, RETENTION_PERIOD_NOT_ESTABLISHED, UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_18 | INCOMPLETE | 6 | RECORD_STATE_UNRESOLVED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_19 | INCOMPLETE | 5 | RETENTION_PERIOD_NOT_ESTABLISHED, SHARED_CONTEXT_NOT_ESTABLISHED |
| case_20 | INCOMPLETE | 6 | none |
| case_21 | COMPLETE | 1 | none |
| case_22 | INCOMPLETE | 7 | RETENTION_PERIOD_NOT_ESTABLISHED |
| case_23 | INCOMPLETE | 6 | none |
| case_24 | INCOMPLETE | 6 | UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_25 | COMPLETE | 1 | none |
| case_26 | COMPLETE | 5 | none |
| case_27 | COMPLETE | 5 | none |
| case_28 | COMPLETE | 5 | none |
| case_29 | INCOMPLETE | 12 | UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW |
| case_30 | INCOMPLETE | 12 | none |
| case_31 | COMPLETE | 2 | none |
| case_32 | INCOMPLETE | 4 | RETENTION_PERIOD_NOT_ESTABLISHED |

### Uncertainty provenance examples

- FIELD_EVIDENCE_MISSING: 1 obligations. Example `case_11` `analytics_platform/analytics_2034`: A status label or lookup alone cannot verify field-level treatment.
  - `evidence_03`, `evidence/records/customer_account_handover_20261001.txt`, `line:16`, observed=2026-10-01 12:00:00+00:00, captured=2026-10-01 12:00:00+00:00; available field names: raw_line, record_type, resource_id, result, subject_reference.
- NO_SCOPED_RESOURCE_EVIDENCE: 3 obligations. Example `case_01` `None/None`: No admissible owned resource state; missing evidence is not deletion proof.
- RECORD_STATE_UNRESOLVED: 2 obligations. Example `case_17` `identity_service/tombstone_17`: The required field treatment does not authorize deleting the required record.
  - `activity_4011`, `dataset\system_activity.csv`, `line:4012`, observed=2026-03-10 06:07:01+00:00, captured=2026-03-10 06:07:01+00:00; available field names: activity_id, details, display_reference, event_time, event_type, reported_result, resource_id, source_system, target_system.
- RECORD_UNKNOWN: 2 obligations. Example `case_14` `backup_service/backup_3870`: Required RETAIN; supported record dimension is UNKNOWN.
  - `evidence_03`, `evidence/records/customer_account_handover_20261001.txt`, `line:19`, observed=2026-10-01 12:00:00+00:00, captured=2026-10-01 12:00:00+00:00; available field names: raw_line, record_type, resource_id, result, subject_reference.
- RETENTION_PERIOD_NOT_ESTABLISHED: 13 obligations. Example `case_11` `security_service/audit_record_9394`: Rule condition is unsupported or does not apply; no alternative treatment is defined.
  - `evidence_03`, `evidence/records/customer_account_handover_20261001.txt`, `line:40`, observed=2026-10-01 12:00:00+00:00, captured=2026-10-01 12:00:00+00:00; available field names: raw_line, record_type, resource_id, result, subject_reference.
- SHARED_CONTEXT_NOT_ESTABLISHED: 5 obligations. Example `case_07` `support_platform/support_001`: Rule condition is unsupported or does not apply; no alternative treatment is defined.
  - `evidence_58`, `evidence/documents/delivery_correction_attachment.pdf`, `page:1`, observed=2026-09-12 07:30:00+00:00, captured=2026-09-12 07:30:00+00:00; available field names: blocks, resource_id, tables, text.
- UNMATCHED_OR_CONFLICTING_CATEGORY: 2 obligations. Example `case_07` `object_storage/object_19`: No unique applicable category rule; no default DELETE policy.
  - `activity_4007`, `dataset\system_activity.csv`, `line:4008`, observed=2026-02-13 08:07:01+00:00, captured=2026-02-13 08:07:01+00:00; available field names: activity_id, details, display_reference, event_time, event_type, reported_result, resource_id, source_system, target_system.

## Validation, performance and limitations

```json
{
  "elapsed_seconds": 7.77010270000028,
  "peak_python_bytes": 98817251,
  "model_usage": {
    "model_calls": 0,
    "cache_hits": 0,
    "cache_hit_rate": 0.0,
    "input_tokens": null,
    "output_tokens": null,
    "total_tokens": null,
    "estimated_cost_usd": null,
    "deterministic_requests": 550,
    "llm_fallback_requests": 0,
    "uncertain_requests": 0
  },
  "ocr_calls": 0,
  "ocr_cache_hits": 22,
  "dataset_hashes_unchanged": true,
  "extraction_statuses": {
    "LIMITED": 11,
    "PARSED": 84
  }
}
```

Every plan passes exact schema, allowed state/operation, numbering, operation precedence, duplicate, official ID membership and policy-context validation. Root output is generated separately by python code/main.py. No actual deletion occurs.

INCOMPLETE with review reasons and no proven violation means completion is unestablished under the documented export convention; it does not manufacture remaining records. Unknown obligations get no invented action. Missing required retained records have a verify-present check but no invented restore operation: the official vocabulary cannot express that repair. Uncertain intent blocks output. Same system/resource replica operations are deduplicated because the schema has no replica column. The exact mandatory operation/system/resource ordering is preserved; contradictory dependency orders require review rather than schema changes.

All 11 PNGs remain LIMITED: source text/boxes/confidence are dynamic, but OCR is not promoted to confirmed temporal state. PDFs and screenshots with ungrounded resource/state semantics remain unresolved. Known difficult cases remain in diagnostics only. The supplied sample ownership gaps (01/02/04), ambiguous export/marketing evidence (33/52/63), unscoped object evidence (61), and non-deletion/post-cutoff rows (534–542) have no special production branches.

## Recorded regression tests

Source: `.cache/stage7-tests.xml`, generated by `python -m pytest -q --junitxml=.cache/stage7-tests.xml`.

```json
{
  "tests": 330,
  "failures": 0,
  "modules": {
    "tests.test_evidence": 47,
    "tests.test_generalization": 11,
    "tests.test_identity": 20,
    "tests.test_intent": 55,
    "tests.test_planner": 44,
    "tests.test_policy": 85,
    "tests.test_temporal": 68
  }
}
```
