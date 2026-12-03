"""Read-only source associations; never add ownership or state assertions."""
from dataclasses import asdict
from ..temporal import TemporalReconstructor
from ..temporal.timeline import exclusion_reasons


def associations(catalog, identity, cutoff):
    recon = TemporalReconstructor(catalog)
    records = []
    def admissible(observation):
        fact = recon.fact_by_id[observation.observation_id]
        return fact.reliable and not exclusion_reasons(fact, cutoff)
    for i, carrier in enumerate(catalog.observations):
        if not admissible(carrier) or carrier.fact_kind in {'OPERATION_CLAIM','TRACE_CONTEXT'}:
            continue
        source_owner = catalog.index.attribute(i,catalog.resolver,cutoff,support_admissible=admissible)
        if source_owner.status != 'ATTRIBUTED' or source_owner.user_ids != (identity.user_id,):
            continue
        for relation in carrier.relationships:
            if relation.relation != 'source_resource_id':
                continue
            targets = [(j,o) for j,o in enumerate(catalog.observations) if o.resource_id == relation.resource_id
                and (not relation.system_id or o.source_system == relation.system_id)
                and (not relation.replica or o.replica == relation.replica)
                and not exclusion_reasons(recon.fact_by_id[o.observation_id],cutoff)]
            systems = {o.source_system for _,o in targets}
            endpoint = 'RESOLVED' if len(systems)==1 else 'UNLOCATED' if not systems else 'AMBIGUOUS_SYSTEM'
            evidence, owners, states = [], set(), set()
            for j, observation in targets:
                # Direct target evidence only; no carrier-derived user merge.
                owner = catalog.index.direct_attribution(j,catalog.resolver,cutoff)
                owners.update(owner.user_ids)
                fact = recon.fact_by_id[observation.observation_id]
                assertions = [asdict(a) for a in fact.assertions] if admissible(observation) else []
                states.update(a['state'] for a in assertions if a['dimension']=='record')
                evidence.append(dict(observation_id=observation.observation_id,evidence_id=observation.evidence_id,
                    location=observation.location,key=asdict(fact.key) if fact.key else None,
                    direct_attribution=owner.status,users=owner.user_ids,assertions=assertions))
            ownership = ('UNESTABLISHED' if not owners else 'INDEPENDENT_MATCH'
                if owners == {identity.user_id} and all(e['direct_attribution'] in {'ATTRIBUTED','UNATTRIBUTED'} for e in evidence)
                else 'CONFLICT_OR_OTHER_SUBJECT')
            # An association isn't a state reducer. Conflicting/historical readbacks stay explicit.
            state = next(iter(states)) if len(states)==1 else 'UNKNOWN' if not states else 'MULTIPLE_OBSERVED_STATES'
            records.append(dict(carrier_observation_id=carrier.observation_id,evidence_id=carrier.evidence_id,
                provenance=carrier.source_path+'#'+carrier.location,captured_at=str(carrier.captured_at),
                observed_at=str(carrier.observed_at),carrier_resource_id=carrier.resource_id,
                relationship=relation.relation,target_resource_id=relation.resource_id,
                explicit_target_system=relation.system_id,endpoint_status=endpoint,target_systems=sorted(systems),
                target_ownership=ownership,target_state=state,target_observations=evidence,
                inference_permission='DISCOVERY_ONLY; owner and current state require independent evaluation'))
    return records
