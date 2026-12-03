"""Dimension reduction and conflicts with explicit, narrow evidence semantics."""
from __future__ import annotations

from collections import defaultdict

from .models import DimensionState, EvidenceConflict, ReplicaDifference, ReplicaFieldDifference


def payload_fields(event):
    """Comparable source fields; missing fields are never silently made null."""
    fields = event.attributed.observation.fields
    payload = fields.get("record", fields)
    ignored = {"record_json", "updated_at", "observed_at", "recorded_at", "captured_at", "exported_at", "origin_system", "collection_name"}
    result = {}

    def flatten(value, prefix=""):
        if isinstance(value, dict):
            for key, child in value.items():
                if key not in ignored:
                    flatten(child, prefix + "." + key if prefix else key)
        else:
            result[prefix] = value
    flatten(payload)
    return result


def snapshot_events(resource_or_events):
    events = getattr(resource_or_events, "events", resource_or_events)
    return [event for event in events if event.fact.evidence_type == "DIRECT_SNAPSHOT" and event.fact.reliable
            and event.attributed.status in {"ATTRIBUTED", "SHARED"} and any(a.dimension == "record" and a.state == "PRESENT" for a in event.fact.assertions)]


def field_conflicts(events):
    buckets = defaultdict(list)
    for event in snapshot_events(events):
        buckets[event.fact.order_at].append(event)
    conflicts = []
    for timestamp, bucket in sorted(buckets.items()):
        fields = defaultdict(list)
        for event in bucket:
            for path, value in payload_fields(event).items():
                fields[path].append((value, event.observation_id))
        for path, readings in sorted(fields.items()):
            if any(value != readings[0][0] for value, _ in readings):
                conflicts.append(EvidenceConflict("FIELD_CONTRADICTION", None, tuple(sorted({oid for _, oid in readings})),
                    f"Simultaneous native snapshots disagree on {path} at {timestamp.isoformat()}; both exact field readings retained."))
    return tuple(conflicts)


def reduce_dimension(events, dimension):
    candidates = [(event, assertion) for event in events for assertion in event.fact.assertions
                  if assertion.dimension == dimension and event.attributed.status in {"ATTRIBUTED", "SHARED"}]
    reliable = [(event, assertion) for event, assertion in candidates if event.fact.reliable]
    if not reliable:
        return DimensionState("UNKNOWN", None, (), (), "No reliable, admissible, attributed observation establishes this dimension.",
                              tuple(sorted({issue for event, _ in candidates for issue in event.fact.uncertainties}))), ()
    latest = max(event.fact.order_at for event, _ in reliable)
    selected = [(event, assertion) for event, assertion in reliable if event.fact.order_at == latest]
    states = {assertion.state for _, assertion in selected}
    conflicts = []
    issues = []
    uncertain_competitors = [(event, assertion) for event, assertion in candidates
                            if not event.fact.reliable and event.fact.order_at >= latest and assertion.state not in states]
    if len(states) > 1 or uncertain_competitors:
        selected += uncertain_competitors
        conflicts.append(EvidenceConflict("STATE_CONTRADICTION", dimension,
            tuple(sorted({event.observation_id for event, _ in selected})),
            "Contradictory simultaneous observations or a later unresolved observation; capture order alone cannot resolve this."))
        state = "CONFLICTED"
    else:
        state = next(iter(states))
    issues.extend(issue for event, _ in selected for issue in event.fact.uncertainties)
    return DimensionState(state, latest, tuple(sorted({event.observation_id for event, _ in selected})),
                          tuple(sorted({event.evidence_id for event, _ in selected})),
                          "; ".join(sorted({assertion.basis for _, assertion in selected})), tuple(dict.fromkeys(issues))), tuple(conflicts)


def replica_differences(resources):
    groups = defaultdict(list)
    for resource in resources:
        groups[(resource.key.system_id, resource.key.resource_id)].append(resource)
    result = []
    for (system, resource_id), instances in sorted(groups.items()):
        for dimension in ("record", "flow", "restore", "treatment"):
            observed = [(resource.key, resource.dimensions[dimension].state, resource.dimensions[dimension].observed_at,
                         resource.dimensions[dimension].evidence_ids) for resource in instances
                        if resource.dimensions[dimension].state not in {"UNKNOWN", "CONFLICTED"}]
            if len({item[1] for item in observed}) > 1:
                result.append(ReplicaDifference(system, resource_id, dimension, tuple(observed),
                    "CONTEMPORANEOUS_DIVERGENCE" if len({item[2] for item in observed}) == 1 else "DIFFERENT_OBSERVATION_TIMES"))
    return tuple(result)


def replica_field_differences(resources):
    groups = defaultdict(list)
    for resource in resources:
        if resource.record_state.state != "PRESENT":
            continue
        events = snapshot_events(resource)
        if not events:
            continue
        latest = max(event.fact.order_at for event in events)
        selected = [event for event in events if event.fact.order_at == latest]
        # Never arbitrarily choose one of contradictory same-time field readings.
        if field_conflicts(selected):
            continue
        groups[(resource.key.system_id, resource.key.resource_id)].append((resource, selected[0]))
    differences = []
    for (system, resource_id), items in sorted(groups.items()):
        baseline, baseline_event = items[0]
        first = payload_fields(baseline_event)
        for resource, event in items[1:]:
            second = payload_fields(event)
            paths = tuple(sorted(path for path in first.keys() & second.keys() if first[path] != second[path]))
            if paths:
                times = (baseline_event.fact.order_at, event.fact.order_at)
                differences.append(ReplicaFieldDifference(system, resource_id, (baseline.key, resource.key), paths,
                    (baseline_event.observation_id, event.observation_id), times,
                    "CONTEMPORANEOUS_FIELD_DIFFERENCE" if times[0] == times[1] else "DIFFERENT_OBSERVATION_TIMES"))
    return tuple(differences)
