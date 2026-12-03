"""Strong, exact, time-filtered attribution; relationships retain their proof."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from ..identity import IdentityResolution, IdentityResolver, RESOLVED, normalize_identifier
from .models import AttributedObservation, AttributionBasis, Observation


class AttributionIndex:
    def __init__(self, observations: tuple[Observation, ...]):
        self.observations = observations
        self.by_identifier: dict[tuple[str, str], set[int]] = defaultdict(set)
        self.by_resource: dict[tuple, set[int]] = defaultdict(set)
        self.by_trace: dict[tuple, set[int]] = defaultdict(set)
        self.by_system: dict[str | None, set[int]] = defaultdict(set)
        self.by_reference: dict[tuple, set[int]] = defaultdict(set)
        self.children_by_parent: dict[tuple, set[int]] = defaultdict(set)
        for index, observation in enumerate(observations):
            for identifier in observation.identifiers:
                if identifier.role == "mention":
                    continue
                value = normalize_identifier(identifier.kind, identifier.value)
                if value:
                    self.by_identifier[(identifier.kind, value)].add(index)
            if observation.resource_id and observation.source_system:
                self.by_resource[observation.resource_key].add(index)
            if observation.fields.get("trace_id"):
                self.by_trace[(observation.evidence_id, observation.source_system, observation.fields["trace_id"])].add(index)
            self.by_system[observation.source_system].add(index)
            # A filename/reference may be related only through an explicit catalog link.
            references = observation.fields.get("display_references", [])
            if observation.fields.get("display_reference"):
                references = [*references, observation.fields["display_reference"]]
            for reference in references:
                if isinstance(reference, str):
                    self.by_reference[(observation.source_system, reference)].add(index)
            for relation in observation.relationships:
                if relation.relation == "parent_resource_id" and relation.system_id:
                    self.children_by_parent[(relation.system_id, relation.resource_id, relation.replica)].add(index)

    def direct_attribution(self, index: int, resolver: IdentityResolver, cutoff: datetime) -> AttributedObservation:
        observation = self.observations[index]
        basis = []
        groups: list[set[str]] = []
        participant_groups: list[set[str]] = []
        for identifier in observation.identifiers:
            if identifier.role == "mention":
                continue
            aliases = resolver.lookup_identifier(identifier.kind, identifier.value, as_of=cutoff)
            users = {alias.user_id for alias in aliases}
            if users:
                (participant_groups if identifier.role == "participant" else groups).append(users)
                for user in sorted(users):
                    basis.append(AttributionBasis(user, "exact_" + identifier.kind, identifier.value, observation.observation_id, tuple(sorted({source.source_id for alias in aliases if alias.user_id == user for source in alias.sources}))))
        if participant_groups and not groups:
            users = set.union(*participant_groups)
            status = "SHARED" if len(users) > 1 and all(len(group) == 1 for group in participant_groups) else "AMBIGUOUS" if len(users) > 1 else "ATTRIBUTED"
        elif groups:
            # All exact subject identifiers must agree. A reused alias is not silently selected.
            users = set.union(*groups)
            status = "ATTRIBUTED" if len(users) == 1 else "AMBIGUOUS"
            stated_users = {item.value for item in observation.identifiers if item.kind == "user_id" and item.role in {"subject", "lookup"}}
            if stated_users and stated_users != users:
                status = "AMBIGUOUS"
        else:
            users, status = set(), "UNATTRIBUTED"
        return AttributedObservation(observation, status, tuple(sorted(users)), tuple(basis))

    def _support_indices(self, index: int) -> set[int]:
        observation = self.observations[index]
        support = set()
        if observation.source_system and observation.resource_id:
            support.update(self.by_resource.get(observation.resource_key, ()))
        if observation.fields.get("trace_id"):
            support.update(self.by_trace.get((observation.evidence_id, observation.source_system, observation.fields["trace_id"]), ()))
        references = observation.fields.get("display_references", [])
        if observation.fields.get("display_reference"):
            references = [*references, observation.fields["display_reference"]]
        for reference in references:
            linked = self.by_reference.get((observation.source_system, reference), ())
            # At least one endpoint must be an explicit resource-identity link.
            if observation.fact_kind == "IDENTITY_LINK":
                support.update(linked)
            else:
                support.update(i for i in linked if self.observations[i].fact_kind == "IDENTITY_LINK")
        for relation in observation.relationships:
            if relation.relation == "parent_resource_id" and relation.system_id:
                support.update(self.by_resource.get((relation.system_id, relation.resource_id, relation.replica), ()))
        support.discard(index)
        return support

    def attribute(self, index: int, resolver: IdentityResolver, cutoff: datetime, *, support_admissible=None) -> AttributedObservation:
        if not self.observations[index].admissible(cutoff):
            return AttributedObservation(self.observations[index], "EXCLUDED_AFTER_CUTOFF", (), ())
        direct = self.direct_attribution(index, resolver, cutoff)
        observation = direct.observation
        if direct.status != "UNATTRIBUTED":
            return direct
        # An unknown stable subject must not be overwritten by a different user's
        # resource/trace link. Missing directory coverage is not an identity merge.
        if observation.explicit_user_ids:
            return direct
        basis = []
        users = set()
        for support_index in sorted(self._support_indices(index)):
            support = self.observations[support_index]
            if not support.admissible(cutoff):
                continue
            if support_admissible is not None and not support_admissible(support):
                continue
            attributed = self.direct_attribution(support_index, resolver, cutoff)
            if attributed.status not in {"ATTRIBUTED", "SHARED"}:
                continue
            users.update(attributed.user_ids)
            for user_id in attributed.user_ids:
                basis.append(AttributionBasis(user_id, "explicit_resource_or_trace_relationship", support.resource_id or str(support.fields.get("trace_id")), support.observation_id))
        status = "ATTRIBUTED" if len(users) == 1 else "AMBIGUOUS" if users else "UNATTRIBUTED"
        unverified_subjects = [identifier for identifier in observation.identifiers if identifier.role in {"subject", "lookup"} and identifier.kind in {"email", "phone", "email_hash"} and not resolver.lookup_identifier(identifier.kind, identifier.value, as_of=cutoff)]
        uncertainties = ()
        if users and unverified_subjects:
            status = "AMBIGUOUS"
            uncertainties = ("A resource relationship identifies a candidate owner, but the record's explicit subject identifiers have no admissible identity mapping. Do not add them to that user's aliases.",)
            for identifier in unverified_subjects:
                basis.extend(AttributionBasis(user, "unverified_subject_identifier", identifier.value, observation.observation_id) for user in sorted(users))
        return AttributedObservation(observation, status, tuple(sorted(users)), tuple(basis), uncertainties)

    def candidate_indices(self, identity: IdentityResolution, resolver: IdentityResolver, cutoff: datetime) -> tuple[int, ...]:
        """Exact indexed candidates, including excluded/ambiguous items for review."""
        if identity.status != RESOLVED or identity.user_id is None:
            return ()
        candidates = set(self.by_identifier.get(("user_id", identity.user_id), ()))
        for alias in resolver.aliases_for_user(identity.user_id, as_of=cutoff):
            if alias.alias_type != "name":
                candidates.update(self.by_identifier.get((alias.alias_type, alias.normalized_value), ()))
        # One-hop only; no transitive user merging or ungrounded resource fragments.
        for index in tuple(candidates):
            candidates.update(self._support_indices(index))
        for index in tuple(candidates):
            candidates.update(self.children_by_parent.get(self.observations[index].resource_key, ()))
        return tuple(sorted(candidates))

    def for_identity(self, identity: IdentityResolution, resolver: IdentityResolver, cutoff: datetime) -> tuple[AttributedObservation, ...]:
        output = []
        for index in self.candidate_indices(identity, resolver, cutoff):
            observation = self.observations[index]
            if not observation.admissible(cutoff):
                continue
            match = self.attribute(index, resolver, cutoff)
            if identity.user_id in match.user_ids:
                output.append(match)
        return tuple(output)
