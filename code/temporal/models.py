"""Internal temporal facts; no policy verdicts or competition output steps."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from ..evidence.models import AttributedObservation
from ..identity import IdentityResolution
from ..intent import IntentResult


@dataclass(frozen=True, order=True)
class ResourceKey:
    system_id: str
    resource_id: str
    replica: str = ""
    environment: str = ""


@dataclass(frozen=True)
class StateAssertion:
    dimension: str
    state: str
    basis: str


@dataclass(frozen=True)
class TemporalFact:
    key: ResourceKey | None
    event_at: datetime | None
    observed_at: datetime | None
    captured_at: datetime
    available_at: datetime | None
    order_at: datetime
    source_order: tuple
    evidence_type: str
    assertions: tuple[StateAssertion, ...]
    time_basis: str
    uncertainties: tuple[str, ...]
    reliable: bool
    source_timestamps: tuple[tuple[str, datetime], ...] = ()


@dataclass(frozen=True)
class TimelineEvent:
    fact: TemporalFact
    attributed: AttributedObservation

    @property
    def observation_id(self):
        return self.attributed.observation.observation_id

    @property
    def evidence_id(self):
        return self.attributed.observation.evidence_id


@dataclass(frozen=True)
class EvidenceConflict:
    kind: str
    dimension: str | None
    observation_ids: tuple[str, ...]
    explanation: str


@dataclass(frozen=True)
class DimensionState:
    state: str
    observed_at: datetime | None
    support_observation_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    basis: str
    uncertainties: tuple[str, ...] = ()


@dataclass(frozen=True)
class RecreationSequence:
    absent_observation_ids: tuple[str, ...]
    present_observation_ids: tuple[str, ...]
    absent_at: datetime
    present_at: datetime
    prior_present_observation_ids: tuple[str, ...]
    intervening_claim_ids: tuple[str, ...]
    causal_relation: str = "NOT_ESTABLISHED"


@dataclass(frozen=True)
class ResourceTimeline:
    key: ResourceKey
    subject_user_id: str
    attribution_status: str
    category: str | None
    categories: tuple[str, ...]
    record_state: DimensionState
    treatment_state: DimensionState
    flow_state: DimensionState
    restore_state: DimensionState
    events: tuple[TimelineEvent, ...]
    conflicts: tuple[EvidenceConflict, ...]
    recreations: tuple[RecreationSequence, ...]
    not_selected: tuple[tuple[str, str], ...]
    uncertainties: tuple[str, ...]

    @property
    def dimensions(self):
        return {"record": self.record_state, "treatment": self.treatment_state,
                "flow": self.flow_state, "restore": self.restore_state}


@dataclass(frozen=True)
class ExcludedEvidence:
    observation_id: str
    evidence_id: str
    reasons: tuple[str, ...]
    source_path: str = ""
    location: str = ""
    timestamp_bounds: tuple[tuple[str, datetime], ...] = ()


@dataclass(frozen=True)
class ReplicaDifference:
    system_id: str
    resource_id: str
    dimension: str
    instances: tuple[tuple[ResourceKey, str, datetime | None, tuple[str, ...]], ...]
    comparison: str


@dataclass(frozen=True)
class ReplicaFieldDifference:
    system_id: str
    resource_id: str
    instances: tuple[ResourceKey, ResourceKey]
    field_paths: tuple[str, ...]
    observation_ids: tuple[str, str]
    observed_at: tuple[datetime, datetime]
    comparison: str


@dataclass(frozen=True)
class ReconstructionResult:
    identity: IdentityResolution
    audit_at: datetime
    resources: tuple[ResourceTimeline, ...]
    unscoped_observations: tuple[AttributedObservation, ...]
    unattributed_candidate_ids: tuple[str, ...]
    excluded_evidence: tuple[ExcludedEvidence, ...]
    replica_differences: tuple[ReplicaDifference, ...]
    uncertainties: tuple[str, ...]
    replica_field_differences: tuple[ReplicaFieldDifference, ...] = ()


@dataclass(frozen=True)
class RequestReconstruction:
    intent: IntentResult
    identity: IdentityResolution | None
    reconstruction: ReconstructionResult | None
    disposition: str
