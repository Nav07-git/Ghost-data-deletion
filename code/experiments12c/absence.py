"""Separate local negative state, independent ownership and replica coverage.

This does not invent a closed replica universe or modify V1's status convention.
"""
from collections import defaultdict
from dataclasses import asdict
from ..temporal import TemporalReconstructor
from ..temporal.timeline import exclusion_reasons


def absence_report(evaluation, catalog=None):
    reconstruction = evaluation.reconstruction
    if reconstruction is None:
        return dict(resources=[], unbound_empty_scopes=[], excluded_evidence=[])
    grouped = defaultdict(list)
    for resource in reconstruction.resources:
        state = resource.record_state
        ids = set(state.support_observation_ids)
        proofs = [e for e in resource.events if e.observation_id in ids and e.fact.reliable
            and e.attributed.status in {'ATTRIBUTED','SHARED'}
            and reconstruction.identity.user_id in e.attributed.user_ids
            and not exclusion_reasons(e.fact,reconstruction.audit_at)
            and any(a.dimension=='record' and a.state=='ABSENT' for a in e.fact.assertions)]
        owned = resource.attribution_status in {'ATTRIBUTED','SHARED'} and resource.subject_user_id == reconstruction.identity.user_id
        grouped[(resource.key.system_id,resource.key.resource_id)].append(dict(instance=asdict(resource.key),
            state=state.state, owner_established=owned,
            owned_local_absence_proved=owned and state.state=='ABSENT' and bool(proofs),
            negative_proofs=[dict(observation_id=e.observation_id,evidence_id=e.evidence_id,
                observed_at=str(e.fact.order_at),captured_at=str(e.fact.captured_at),
                state_basis=[asdict(a) for a in e.fact.assertions if a.dimension=='record'],
                ownership_basis=[asdict(b) for b in e.attributed.basis],
                coverage='EXACT_RESOURCE_AND_INSTANCE_ONLY') for e in proofs],
            conflicts=[asdict(c) for c in resource.conflicts]))
    resources=[]
    for (system,resource),instances in sorted(grouped.items()):
        resources.append(dict(system_id=system,resource_id=resource,instances=instances,
            all_known_instances_absent=all(i['owned_local_absence_proved'] for i in instances),
            all_applicable_replicas_absent=None,coverage_requirement='NO_AUTHORITATIVE_REPLICA_UNIVERSE'))
    scopes=[]
    if catalog is not None:
        recon=TemporalReconstructor(catalog)
        for observation in catalog.observations:
            if observation.fact_kind!='SCOPE' or exclusion_reasons(recon.fact_by_id[observation.observation_id],reconstruction.audit_at):
                continue
            if observation.fields.get('records')==[] or observation.fields.get('row_count')==0:
                scopes.append(dict(observation_id=observation.observation_id,evidence_id=observation.evidence_id,
                    source_path=observation.source_path,location=observation.location,
                    collection=observation.fields.get('collection') or observation.fields.get('table'),
                    source_system=observation.source_system,replica=observation.replica,
                    resource_binding=None,owner_binding=None,coverage='UNSPECIFIED_QUERY_OR_EXPORT_SCOPE',
                    supports_global_absence=False))
    return dict(resources=resources,unbound_empty_scopes=scopes,
        excluded_evidence=[asdict(e) for e in reconstruction.excluded_evidence])
