"""Indexed, deterministic reconstruction of resource facts at an audit cutoff."""
from __future__ import annotations

from collections import defaultdict
from bisect import bisect_left, bisect_right
from datetime import datetime

from ..evidence.common import parse_time
from ..identity import RESOLVED
from ..intent import DELETE, NOT_DELETE, classify_deletion_intent
from .conflicts import reduce_dimension, replica_differences, replica_field_differences, field_conflicts
from .models import (EvidenceConflict, ExcludedEvidence, ReconstructionResult,
                     RecreationSequence, RequestReconstruction, ResourceTimeline, TimelineEvent)
from .timeline import exclusion_reasons, project, timeline_order


class TemporalReconstructor:
    def __init__(self, evidence_catalog, *, additional_observation_ids=()):
        if evidence_catalog.resolver is None:
            raise ValueError("Evidence catalog must contain its Stage 3 identity resolver")
        self.catalog = evidence_catalog
        self.additional_observation_ids = frozenset(additional_observation_ids)
        limitations = {result.evidence.file_id: tuple(result.limitations) for result in evidence_catalog.results}
        self.facts = tuple(project(observation, file_limitations=limitations.get(observation.evidence_id, ()))
                           for observation in evidence_catalog.observations)
        self.fact_by_id = {observation.observation_id: fact for observation, fact in zip(evidence_catalog.observations, self.facts)}

    def _candidates(self, identity, cutoff):
        # Reuse Stage 4's exact indexes and bounded relationships. Future
        # candidates are retained ONLY for exclusion diagnostics, not attribution.
        indices = self.catalog.index.candidate_indices(identity, self.catalog.resolver, cutoff)
        if not self.additional_observation_ids:
            return indices
        extra = {i for i,o in enumerate(self.catalog.observations) if o.observation_id in self.additional_observation_ids}
        return sorted(set(indices) | extra)

    def reconstruct(self, *, identity, audit_at):
        cutoff = parse_time(audit_at) if isinstance(audit_at, str) else audit_at
        if not isinstance(cutoff, datetime) or cutoff.tzinfo is None:
            raise ValueError("audit_at must be a timezone-aware timestamp")
        if identity.as_of != cutoff:
            identity = self.catalog.resolver.resolve(identity.request_email, as_of=cutoff)
        if identity.status != RESOLVED or identity.user_id is None:
            return ReconstructionResult(identity, cutoff, (), (), (), (), (), ("Identity unresolved or ambiguous; no resource ownership guessed.",))
        groups, unscoped, excluded, unattributed = defaultdict(list), [], [], []
        for number in self._candidates(identity, cutoff):
            fact = self.facts[number]
            observation = self.catalog.observations[number]
            reasons = exclusion_reasons(fact, cutoff)
            if reasons:
                bounds = tuple((name, value) for name, value in (("event_at", fact.event_at), ("observed_at", fact.observed_at), ("captured_at", fact.captured_at), ("available_at", fact.available_at), *fact.source_timestamps) if value is not None)
                excluded.append(ExcludedEvidence(observation.observation_id, observation.evidence_id, reasons,
                    observation.source_path, observation.location, bounds))
                continue
            def support_admissible(support):
                supporting_fact = self.fact_by_id[support.observation_id]
                return not exclusion_reasons(supporting_fact, cutoff) and not any(issue.startswith(("Invalid or timezone-ambiguous", "Missing observation/event", "Observation/event time follows")) for issue in supporting_fact.uncertainties)
            attributed = self.catalog.index.attribute(number, self.catalog.resolver, cutoff, support_admissible=support_admissible)
            if identity.user_id not in attributed.user_ids:
                unattributed.append(observation.observation_id)
                continue
            if fact.key is None:
                unscoped.append(attributed)
                continue
            groups[fact.key].append(TimelineEvent(fact, attributed))
        resources = tuple(self._resource(key, events, identity.user_id) for key, events in sorted(groups.items()))
        issues = []
        if not resources:
            issues.append("No admissible attributed resource evidence; this is UNKNOWN coverage, never proof of absence.")
        if identity.conflicts:
            issues.append("Stage 3 identity conflict metadata remains available on result.identity.")
        return ReconstructionResult(identity, cutoff, resources, tuple(unscoped), tuple(unattributed), tuple(excluded),
                                    replica_differences(resources), tuple(issues), replica_field_differences(resources))

    def reconstruct_request(self, request, *, classifier=None):
        """Production gate: no resource reconstruction for non-deletion/unclear intent."""
        intent = classifier.classify(request["request_text"]) if classifier is not None else classify_deletion_intent(request["request_text"])
        if intent.intent != DELETE:
            return RequestReconstruction(intent, None, None, "NOT_AUTHORIZED" if intent.intent == NOT_DELETE else "INTENT_REVIEW_REQUIRED")
        identity = self.catalog.resolver.resolve(request["email"], as_of=request["audit_at"])
        reconstruction = self.reconstruct(identity=identity, audit_at=request["audit_at"])
        return RequestReconstruction(intent, reconstruction.identity, reconstruction, "RECONSTRUCTED" if identity.status == RESOLVED else "IDENTITY_REVIEW_REQUIRED")

    def _resource(self, key, events, user_id):
        events = tuple(sorted(events, key=timeline_order))
        states, conflicts = {}, []
        for dimension in ("record", "treatment", "flow", "restore"):
            states[dimension], found = reduce_dimension(events, dimension)
            conflicts.extend(found)
        conflicts.extend(field_conflicts(events))
        historical = defaultdict(list)
        for event in events:
            historical[event.fact.order_at].append(event)
        for bucket in historical.values():
            for dimension in ("record", "treatment", "flow", "restore"):
                _, found = reduce_dimension(bucket, dimension)
                for conflict in found:
                    if not any(c.dimension == conflict.dimension and c.observation_ids == conflict.observation_ids for c in conflicts):
                        conflicts.append(EvidenceConflict("HISTORICAL_STATE_CONTRADICTION", dimension, conflict.observation_ids,
                            "Earlier contradictory readbacks remain in the timeline; later direct evidence may establish the current dimension."))
        ambiguous = [event for event in events if event.attributed.status == "AMBIGUOUS"]
        statuses = {event.attributed.status for event in events}
        status = "AMBIGUOUS" if ambiguous else "SHARED" if "SHARED" in statuses else "ATTRIBUTED"
        if ambiguous:
            conflicts.append(EvidenceConflict("ATTRIBUTION_UNRESOLVED", None, tuple(event.observation_id for event in ambiguous),
                "Candidate observations retain competing or unmapped subject identifiers. They cannot establish this user's state."))
        # Workflow claims and trace/identity envelopes cannot determine the
        # stored resource's kind. Keep genuine observed category conflicts.
        categories = tuple(sorted({event.attributed.observation.category for event in events
            if event.attributed.observation.category and event.fact.evidence_type not in
            {"OPERATION_CLAIM", "TRACE_CONTEXT", "INFERRED_RELATIONSHIP"}}))
        if len(categories) > 1:
            conflicts.append(EvidenceConflict("CATEGORY_CONFLICT", None, tuple(event.observation_id for event in events), "Multiple source category labels retained; no policy category selected."))
        selected = {oid for state in states.values() for oid in state.support_observation_ids}
        not_selected = []
        for event in events:
            if event.observation_id in selected:
                continue
            reason = ("Attribution remains ambiguous; candidate facts only." if event.attributed.status == "AMBIGUOUS"
                      else "Operation/activity claim or relationship; no resulting state established." if event.fact.evidence_type in {"OPERATION_CLAIM", "INFERRED_RELATIONSHIP"}
                      else "No scoped state assertion from this document/scope/context; original fields retained." if not event.fact.assertions
                      else "Extraction/timestamp uncertainty; not sufficient to establish this dimension." if not event.fact.reliable
                      else "Earlier scoped observation retained in timeline; later direct observation selected.")
            not_selected.append((event.observation_id, reason))
        issues = tuple(dict.fromkeys(issue for event in events for issue in event.fact.uncertainties + event.attributed.uncertainties))
        return ResourceTimeline(key, user_id, status, categories[0] if len(categories) == 1 else None, categories,
            states["record"], states["treatment"], states["flow"], states["restore"], events, tuple(conflicts),
            self._recreations(events), tuple(not_selected), issues)

    @staticmethod
    def _recreations(events):
        # State transitions require reliable, confirmed observations of the SAME
        # instance. Equal-time contradictions or unknown observations break proof.
        buckets = defaultdict(list)
        for event in events:
            if any(assertion.dimension == "record" for assertion in event.fact.assertions):
                buckets[event.fact.order_at].append(event)
        prior_present, absence, sequences = (), None, []
        claims = [event for event in events if event.fact.evidence_type == "OPERATION_CLAIM"]
        claim_times = [event.fact.order_at for event in claims]
        for timestamp, bucket in sorted(buckets.items()):
            state, conflicts = reduce_dimension(tuple(bucket), "record")
            if state.state in {"UNKNOWN", "CONFLICTED"}:
                absence, prior_present = None, ()
            elif state.state == "ABSENT":
                absence = (timestamp, state.support_observation_ids, prior_present)
            elif state.state == "PRESENT":
                if absence and absence[0] < timestamp:
                    intervening = tuple(event.observation_id for event in claims[bisect_right(claim_times, absence[0]):bisect_left(claim_times, timestamp)])
                    sequences.append(RecreationSequence(absence[1], state.support_observation_ids, absence[0], timestamp, absence[2], intervening))
                prior_present, absence = state.support_observation_ids, None
        return tuple(sequences)
