"""Raw evidence facts. No compliance verdicts or reconstructed final states."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class EvidenceFile:
    file_id: str
    file_path: str
    origin: str
    captured_at: datetime


@dataclass(frozen=True)
class Identifier:
    kind: str
    value: str
    field: str
    role: str = "subject"


@dataclass(frozen=True)
class Relationship:
    relation: str
    resource_id: str
    system_id: str | None = None
    replica: str | None = None


@dataclass(frozen=True)
class Observation:
    observation_id: str
    evidence_id: str
    source_path: str
    source_format: str
    source_system: str | None
    resource_id: str | None
    category: str | None
    identifiers: tuple[Identifier, ...]
    fields: dict[str, Any]
    raw_content: str
    observed_state: str | None
    observed_at: datetime | None
    captured_at: datetime
    replica: str | None
    relationships: tuple[Relationship, ...]
    location: str
    extraction_method: str
    fact_kind: str = "OBSERVATION"
    uncertainties: tuple[str, ...] = ()
    # Exact JSON ancestor timestamp fields and their source paths, when present.
    time_context: tuple[tuple[str, str, Any], ...] = ()

    @property
    def resource_key(self) -> tuple[str | None, str | None, str | None]:
        return self.source_system, self.resource_id, self.replica

    @property
    def explicit_user_ids(self) -> tuple[str, ...]:
        return tuple(sorted({item.value for item in self.identifiers if item.kind == "user_id" and item.role != "mention"}))

    def admissible(self, cutoff: datetime) -> bool:
        return self.captured_at <= cutoff and (
            self.observed_at is None or self.observed_at <= cutoff
        )


@dataclass(frozen=True)
class AttributionBasis:
    user_id: str
    kind: str
    value: str
    source_observation_id: str
    identity_source_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class AttributedObservation:
    observation: Observation
    status: str
    user_ids: tuple[str, ...]
    basis: tuple[AttributionBasis, ...]
    uncertainties: tuple[str, ...] = ()


@dataclass
class ParseResult:
    evidence: EvidenceFile
    status: str = "PARSED"
    observations: list[Observation] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    content_hash: str | None = None
    duration_ms: float = 0


@dataclass(frozen=True)
class TextRegion:
    text: str
    bbox: tuple[float, float, float, float] | None = None
    confidence: float | None = None


@dataclass
class PageExtraction:
    page_number: int
    text: str
    methods: list[str]
    blocks: list[TextRegion]
    tables: list[dict[str, Any]]
    limitations: list[str]

