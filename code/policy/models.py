"""Three policy outcomes over existing temporal facts; no duplicate state model."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ..intent import IntentResult
from ..temporal.models import ReconstructionResult, ResourceTimeline, TimelineEvent

Outcome = Literal["SATISFIED", "UNSATISFIED", "INDETERMINATE"]


@dataclass(frozen=True)
class PolicyRule:
    rule_id: str
    data_category: str
    condition: str
    required_action: str


@dataclass(frozen=True)
class PolicyFinding:
    case_id: str
    user_id: str | None
    resource: ResourceTimeline | None
    rules: tuple[PolicyRule, ...]
    rule_source: str
    required_operation: str | None
    outcome: Outcome
    reason_code: str
    explanation: str
    evidence: tuple[TimelineEvent, ...] = ()
    exposed_fields: tuple[str, ...] = ()
    uncertainties: tuple[str, ...] = ()

    @property
    def evidence_ids(self):
        return tuple(sorted({event.evidence_id for event in self.evidence}))

    @property
    def rule_ids(self):
        return tuple(rule.rule_id for rule in self.rules)

    @property
    def system_id(self):
        return self.resource.key.system_id if self.resource else None

    @property
    def resource_id(self):
        return self.resource.key.resource_id if self.resource else None

    @property
    def attribution_status(self):
        return self.resource.attribution_status if self.resource else None


@dataclass(frozen=True)
class PolicyEvaluation:
    case_id: str
    intent: IntentResult
    reconstruction: ReconstructionResult | None
    findings: tuple[PolicyFinding, ...]
