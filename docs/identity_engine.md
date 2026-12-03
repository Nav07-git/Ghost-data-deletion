# Historical identity resolution engine

## Scope and API

Stage 3 resolves an exact request email to a stable `user_id` and returns admissible current/historical aliases. It does not inspect resource evidence, reconstruct resource state, apply deletion rules, or emit compliance output.

```python
from code.identity import IdentityResolver

resolver = IdentityResolver.from_csv(
    "dataset/user_identities.csv",
    "dataset/user_audit_log.csv",
)
result = resolver.resolve(request_email, as_of=audit_at)
```

Resolution states are `RESOLVED`, `AMBIGUOUS`, and `UNRESOLVED`. They are internal states and are not mapped to competition deletion statuses.

## Data model

- `IdentitySnapshot`: the supplied current row and its `updated_at` observation time.
- `AuditChange`: a typed field transition with stable `user_id`, `audit_id`, and `event_time`.
- `IdentityAlias`: an email, phone, email hash, or name with original and normalized values, provenance, and supported interval bounds.
- `AliasSource`: the snapshot or audit record that supports an alias. Audit sources retain whether the value was the old or new side of a transition.
- `IdentityConflict`: transition-chain, snapshot, duplicate, or cross-user conflicts without automatic merging.
- `IdentityResolution`: candidates, stable identity, match kind, aliases, temporal cutoff, conflicts, and post-cutoff candidates.

## Index and matching rules

The resolver parses and sorts audit events once, builds typed indexes once, and reuses them for every request. Request resolution uses only exact normalized email matches supported by a snapshot or audit event observed at or before `as_of`.

Email normalization applies NFKC, surrounding-whitespace trimming, and case folding. It does not remove plus tags, collapse local-part dots, infer provider aliases, or perform partial matching. Phone normalization trims and collapses whitespace but preserves punctuation and country codes. Hash matching is exact after case folding. Names are indexed for later discovery but never resolve a request email or merge users.

If exactly one stable user has admissible evidence, the result is `RESOLVED`. Multiple supported stable users produce `AMBIGUOUS`; none produces `UNRESOLVED`. Candidate ordering is deterministic, and the resolver never selects the first match from a conflict.

## Temporal semantics

Two concepts remain separate:

1. Ownership history: an audit event establishes that `old_value` ceased at `event_time` and `new_value` began at `event_time`. A chain can therefore establish two-sided intervals. Missing boundaries remain `None`; snapshot `updated_at` is treated as an observation time, not an invented effective-from date.
2. Evidence admissibility: a source is usable only when its observation/event time is no later than `as_of`. Later audit events and later snapshot observations are excluded from matching and returned aliases. A result records candidates supported only after the cutoff for diagnostics.

An expired historical email remains discoverable after its change event because residual data may still contain it. The interval describes ownership history; it is not used to discard historical aliases from an authorized deletion audit.

`current_identity` contains the supplied current snapshot for a resolved stable user, while `snapshot_admissible` explicitly states whether that snapshot itself was available by the cutoff. Downstream time-sensitive logic must use the returned admissible `aliases` and must not treat a false `snapshot_admissible` as earlier evidence.

## Conflict handling

The constructor detects:

- duplicate stable-user snapshots;
- audit rows for unknown users or unsupported fields;
- different same-time transitions;
- broken transition chains;
- mismatch between the final audited value and current snapshot; and
- exact typed aliases associated with multiple stable users.

Weak similarity never creates a link: shared names, domains, phone substrings, hash prefixes, partial emails, and unverified resource IDs are ignored for resolution. Cross-user alias evidence remains a conflict rather than a transitive merge.

## Stage 2 integration

```python
intent = classify_deletion_intent(request_text)
if intent.intent == "DELETE":
    identity = resolver.resolve(request_email, as_of=audit_at)
```

Conclusive `NOT_DELETE` requests can skip resolution. `AMBIGUOUS` and `UNRESOLVED` must trigger controlled review and must never become `NOT_APPLICABLE` automatically.

## Reproduction

```powershell
python -m pytest tests/test_identity.py -q
python -m pytest -q
python -m code.identity --requests dataset/sample_deletion_requests.csv
python -m code.identity --requests dataset/deletion_requests.csv
```

## Limitations and unresolved interpretation

- An audit event is assumed to describe an effective transition at `event_time`; the official data supplies no separate effective-time field.
- A snapshot observation does not prove when a value first became active unless an audit transition supplies that boundary.
- If one email is historically supported for multiple stable users, request email plus audit cutoff alone may not identify which person submitted the request, so the resolver returns `AMBIGUOUS` even if ownership intervals do not overlap.
- The current participant dataset has no ambiguous or unresolved request matches, so synthetic fixtures provide conflict and failure-path coverage.
- Identity provenance is participant-visible evidence, but Stage 3 does not decide how it will be cited in final compliance steps.

