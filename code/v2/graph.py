"""Small indexed evidence graph. Edges retain source and inference provenance."""
from collections import defaultdict
from dataclasses import dataclass, asdict
import json


@dataclass(frozen=True)
class Node:
    node_id: str
    kind: str
    attributes: dict


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    relationship: str
    provenance: str
    evidence_id: str | None
    timestamp: str | None
    attribution: str
    inferred: bool
    reason: str


class EvidenceGraph:
    def __init__(self):
        self.nodes = {}
        self.edges = []
        self.outgoing = defaultdict(list)
        self.incoming = defaultdict(list)

    def node(self, node_id, kind, **attributes):
        value = Node(node_id, kind, attributes)
        if node_id in self.nodes and self.nodes[node_id] != value:
            raise ValueError('Graph node identity collision')
        self.nodes[node_id] = value
        return node_id

    def link(self, source, target, relationship, *, provenance, evidence_id=None,
             timestamp=None, attribution='NOT_APPLICABLE', inferred=False, reason):
        if source not in self.nodes or target not in self.nodes or not provenance or not reason:
            raise ValueError('Graph edges require existing endpoints and provenance')
        edge = Edge(source, target, relationship, provenance, evidence_id,
                    str(timestamp) if timestamp else None, attribution, inferred, reason)
        if edge not in self.edges:
            self.edges.append(edge)
            self.outgoing[source].append(edge)
            self.incoming[target].append(edge)

    def serialize(self):
        return dict(nodes=[asdict(n) for n in self.nodes.values()], edges=[asdict(e) for e in self.edges])


def resource_id(key):
    return 'resource:' + json.dumps(asdict(key), sort_keys=True)


def build_graph(evaluation, obligations):
    graph = EvidenceGraph()
    reconstruction = evaluation.reconstruction
    request = graph.node('request', 'Request', case_id=evaluation.case_id,
        intent=evaluation.intent.intent, audit_at=str(reconstruction.audit_at) if reconstruction else None)
    identity = None
    if reconstruction:
        resolved = reconstruction.identity
        identity = graph.node('identity', 'Identity', user_id=resolved.user_id, status=resolved.status)
        graph.link(request, identity, 'RESOLVES_TO', provenance='IdentityResolver',
            timestamp=reconstruction.audit_at, attribution=resolved.status, inferred=True, reason=resolved.reason)
        for alias in resolved.aliases:
            aid = graph.node('alias:' + alias.alias_type + ':' + alias.normalized_value, 'Alias',
                alias_type=alias.alias_type, value=alias.normalized_value,
                valid_from=str(alias.valid_from), valid_to=str(alias.valid_to))
            for source in alias.sources:
                if source.observed_at <= reconstruction.audit_at:
                    graph.link(identity, aid, 'HAS_ALIAS', provenance=source.source_kind,
                        evidence_id=source.source_id, timestamp=source.observed_at,
                        attribution=resolved.status, inferred=False, reason=source.role)
        for resource in reconstruction.resources:
            rid = graph.node(resource_id(resource.key), 'ResourceInstance', **asdict(resource.key), category=resource.category)
            replica = graph.node('instance:' + resource_id(resource.key), 'ReplicaEnvironment',
                replica=resource.key.replica, environment=resource.key.environment)
            graph.link(rid, replica, 'IN_INSTANCE', provenance='TemporalFact.key',
                timestamp=reconstruction.audit_at, inferred=True, reason='Physical scope retained from parser/temporal key')
            for event in resource.events:
                observation = event.attributed.observation
                oid = graph.node('observation:' + observation.observation_id,
                    'ActivityEvent' if event.fact.evidence_type == 'OPERATION_CLAIM' else 'Observation',
                    observation_id=observation.observation_id, evidence_type=event.fact.evidence_type,
                    fields=observation.fields, raw_content=observation.raw_content, reliable=event.fact.reliable)
                source_id = graph.node('evidence:' + observation.evidence_id, 'EvidenceSource', evidence_id=observation.evidence_id)
                common = dict(provenance=observation.source_path + '#' + observation.location,
                    evidence_id=observation.evidence_id, timestamp=event.fact.order_at,
                    attribution=event.attributed.status)
                graph.link(oid, source_id, 'EXTRACTED_FROM', **common, reason=observation.extraction_method)
                graph.link(oid, rid, 'OBSERVES', **common, reason='Exact parsed resource key; claims remain claims')
                # Attribution is checked upstream against admissible identity/relationship proof.
                # Ambiguous candidates remain observations, never ownership edges.
                if (resolved.user_id in event.attributed.user_ids
                        and event.attributed.status in {'ATTRIBUTED', 'SHARED'} and event.attributed.basis):
                    graph.link(identity, rid, 'OWNS_OR_SHARES', **common, inferred=True,
                        reason=json.dumps([asdict(b) for b in event.attributed.basis], sort_keys=True))
            for dimension, state in resource.dimensions.items():
                sid = graph.node(rid + ':state:' + dimension, 'TemporalState', dimension=dimension, **asdict(state))
                graph.link(rid, sid, 'HAS_STATE', provenance='TemporalReconstructor',
                    timestamp=state.observed_at, attribution=resource.attribution_status, inferred=True, reason=state.basis)
                for oid in state.support_observation_ids:
                    graph.link('observation:' + oid, sid, 'SUPPORTS_STATE', provenance='TemporalReconstructor',
                        timestamp=state.observed_at, attribution=resource.attribution_status,
                        inferred=True, reason=state.basis)
        # Only existing, uniquely scoped instances can be dependency endpoints.
        for resource in reconstruction.resources:
            for event in resource.events:
                if not event.fact.reliable or event.attributed.status not in {'ATTRIBUTED', 'SHARED'}:
                    continue
                for relation in event.attributed.observation.relationships:
                    targets = [r for r in reconstruction.resources if r.key.resource_id == relation.resource_id
                        and (not relation.system_id or r.key.system_id == relation.system_id)
                        and (not relation.replica or r.key.replica == relation.replica)]
                    if len(targets) == 1:
                        graph.link(resource_id(resource.key), resource_id(targets[0].key), 'SOURCE_RELATION:' + relation.relation,
                            provenance=event.attributed.observation.source_path + '#' + event.attributed.observation.location,
                            evidence_id=event.evidence_id, timestamp=event.fact.order_at,
                            attribution=event.attributed.status, reason='Explicit parsed relationship; no causal inference from adjacency')
    for obligation in obligations:
        finding = obligation.finding
        oid = graph.node(obligation.obligation_id, 'Obligation', user_id=finding.user_id,
            operation=finding.required_operation, outcome=finding.outcome, unresolved=obligation.unresolved_requirement)
        graph.link(request, oid, 'REQUIRES', provenance=finding.rule_source,
            timestamp=reconstruction.audit_at if reconstruction else None, inferred=True, reason=finding.explanation)
        if obligation.instance:
            graph.link(resource_id(obligation.instance), oid, 'HAS_OBLIGATION', provenance=finding.rule_source,
                timestamp=reconstruction.audit_at, attribution=finding.attribution_status, inferred=True, reason=finding.reason_code)
        for rule in finding.rules:
            policy_id = graph.node('policy:' + rule.rule_id, 'Policy', **asdict(rule))
            graph.link(policy_id, oid, 'DERIVES', provenance=finding.rule_source,
                timestamp=reconstruction.audit_at if reconstruction else None, inferred=True, reason=finding.reason_code)
        for observation_id, evidence_id in zip(obligation.proof_observation_ids, obligation.proof_evidence_ids):
            graph.link('observation:' + observation_id, oid, 'PROVES', provenance='policy proof selection',
                evidence_id=evidence_id, timestamp=reconstruction.audit_at,
                attribution=finding.attribution_status, inferred=True, reason=finding.reason_code)
    return graph
