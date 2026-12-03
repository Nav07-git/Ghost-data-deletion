"""Carry explicit trace-local type declarations, never inferred index semantics."""
from dataclasses import replace
from ..evidence.catalog import EvidenceCatalog
from ..temporal import TemporalReconstructor
from ..temporal.timeline import exclusion_reasons


def apply_context(catalog, cutoff, allowed_categories):
    recon = TemporalReconstructor(catalog)
    replacements, changes = {}, []
    def admissible(observation):
        fact = recon.fact_by_id[observation.observation_id]
        return fact.reliable and not exclusion_reasons(fact, cutoff)
    for i, observation in enumerate(catalog.observations):
        fact = recon.fact_by_id[observation.observation_id]
        trace = observation.fields.get('trace_id')
        if (not trace or not observation.resource_id or not admissible(observation)
                or not fact.assertions or fact.evidence_type in {'OPERATION_CLAIM', 'TRACE_CONTEXT', 'INFERRED_RELATIONSHIP'}
                or observation.fields.get('record_type') or observation.fields.get('data_category')):
            continue
        owner = catalog.index.direct_attribution(i, catalog.resolver, cutoff)
        if owner.status != 'ATTRIBUTED':
            continue  # Do not bootstrap ownership from the metadata being inherited.
        candidates = []
        for j in catalog.index.by_trace[(observation.evidence_id, observation.source_system, trace)]:
            context = catalog.observations[j]
            if (context.fact_kind != 'TRACE_CONTEXT' or context.resource_key != observation.resource_key
                    or not admissible(context) or recon.fact_by_id[context.observation_id].order_at > fact.order_at):
                continue
            declared = {context.fields[k] for k in ('record_type', 'data_category') if context.fields.get(k)}
            if not declared:
                continue
            context_owner = catalog.index.direct_attribution(j, catalog.resolver, cutoff)
            # Conflicting or unverified declarations invalidate the join, not just that entry.
            if context_owner.status != 'ATTRIBUTED' or context_owner.user_ids != owner.user_ids:
                candidates.append((None, context))
            else:
                candidates.extend((category, context) for category in declared)
        types = {category for category, _ in candidates}
        if len(types) != 1 or not types <= allowed_categories:
            continue
        category = next(iter(types))
        if category == observation.category:
            continue
        provenance = [dict(observation_id=context.observation_id, evidence_id=context.evidence_id,
            location=context.location, observed_at=str(context.observed_at), captured_at=str(context.captured_at))
            for _, context in sorted(candidates, key=lambda item: item[1].observation_id)]
        replacements[observation.observation_id] = replace(observation, category=category,
            fields={**observation.fields, 'trace_type_provenance': provenance})
        changes.append(dict(observation_id=observation.observation_id, from_category=observation.category,
            to_category=category, source_observation_ids=[p['observation_id'] for p in provenance]))
    if not replacements:
        return catalog, changes
    results = [replace(result, observations=[replacements.get(o.observation_id, o) for o in result.observations])
               for result in catalog.results]
    return EvidenceCatalog(results, catalog.resolver), changes
