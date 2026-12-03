"""Optional one-question proposal boundary; disabled in the public pilot.

No tools, state assertions or new relationships are accepted. A caller-supplied
local proposer can only select pre-scoped source observations. A separate process
makes the wall-clock limit enforceable even when a provider blocks indefinitely.
"""
import json
import multiprocessing
from collections import Counter
from dataclasses import replace
from ..temporal import TemporalReconstructor
from ..temporal.models import RequestReconstruction
from ..temporal.timeline import exclusion_reasons
from .pipeline import compile_evaluation


def _worker(proposer, context, connection):
    try:
        value = json.dumps(proposer(context))
        if len(value) > 2048:
            raise ValueError('Response exceeds budget')
        connection.send(('ok', value))
    except Exception as exc:
        connection.send(('error', type(exc).__name__ + ': ' + str(exc)))
    finally:
        connection.close()


def investigate_once(pipeline, baseline, *, question, candidate_ids, proposer=None, timeout_seconds=5, call_budget=1):
    usage = dict(proposer_invocations=0, outcome='skipped', rejected_proposals=0,
        model_calls=None, token_counts=None)  # Callback invocations are not claimed model inference.
    if proposer is None or not question or not candidate_ids or call_budget < 1:
        return baseline, usage
    process = None
    parent = child = None
    try:
        if len(question) > 400 or len(candidate_ids) > 3 or not 0 < timeout_seconds <= 10:
            raise ValueError('Investigation budget exceeded')
        reconstruction = baseline.evaluation.reconstruction
        if reconstruction is None:
            raise ValueError('No resolved investigation subject')
        candidates = {}
        for oid in candidate_ids:
            matches = [(i, o) for i, o in enumerate(pipeline.catalog.observations) if o.observation_id == oid]
            if len(matches) != 1:
                raise ValueError('Unknown observation')
            i, observation = matches[0]
            fact = pipeline.reconstructor.fact_by_id[oid]
            attributed = pipeline.catalog.index.attribute(i, pipeline.catalog.resolver, reconstruction.audit_at,
                support_admissible=lambda s: not exclusion_reasons(pipeline.reconstructor.fact_by_id[s.observation_id], reconstruction.audit_at))
            if (not fact.reliable or exclusion_reasons(fact, reconstruction.audit_at)
                    or reconstruction.identity.user_id not in attributed.user_ids or attributed.status not in {'ATTRIBUTED', 'SHARED'}):
                raise ValueError('Candidate lacks independent admissibility/ownership proof')
            candidates[oid] = observation
        context = json.dumps(dict(question=question, audit_at=str(reconstruction.audit_at),
            candidates=[dict(observation_id=o.observation_id, evidence_id=o.evidence_id, excerpt=o.raw_content[:450]) for o in candidates.values()],
            response_schema={'observation_ids': ['existing candidate observation ID']}))
        if len(context) > 4096:
            raise ValueError('Context budget exceeded')
        ctx = multiprocessing.get_context('spawn')
        parent, child = ctx.Pipe(duplex=False)
        process = ctx.Process(target=_worker, args=(proposer, context, child), daemon=True)
        process.start()
        child.close()
        usage['proposer_invocations'] = 1
        if not parent.poll(timeout_seconds):
            raise TimeoutError('Investigation wall-clock budget exhausted')
        status, payload = parent.recv()
        if status != 'ok':
            raise ValueError(payload)
        answer = json.loads(payload)
        if not isinstance(answer, dict) or set(answer) != {'observation_ids'} or not isinstance(answer['observation_ids'], list):
            raise ValueError('Invalid structured response or unsupported tool proposal')
        ids = answer['observation_ids']
        if len(ids) > 3 or any(not isinstance(oid, str) or oid not in candidates for oid in ids) or len(set(ids)) != len(ids):
            raise ValueError('Unsupported observation proposal')
        if not ids:
            usage['outcome'] = 'no_additions'
            return baseline, usage
        reconstructor = TemporalReconstructor(pipeline.catalog, additional_observation_ids=ids)
        rebuilt = reconstructor.reconstruct(identity=reconstruction.identity, audit_at=reconstruction.audit_at)
        evaluation = pipeline.policy.evaluate(baseline.evaluation.case_id,
            RequestReconstruction(baseline.evaluation.intent, rebuilt.identity, rebuilt, 'RECONSTRUCTED'))
        gaps = tuple(f for f in baseline.evaluation.findings if f.reason_code == 'EXTRACTION_COVERAGE_LIMITED')
        evaluation = replace(evaluation, findings=evaluation.findings + gaps)
        candidate = compile_evaluation(evaluation, pipeline.valid_evidence_ids)
        signatures = lambda p: Counter(tuple(sorted((k, v) for k, v in s.items() if k != 'step_no')) for s in p.steps)
        if candidate.plan.deletion_status != baseline.plan.deletion_status or signatures(baseline.plan) - signatures(candidate.plan):
            raise ValueError('Proposal would erase deterministic findings/steps or change status')
        usage['outcome'] = 'verified_reevaluation'
        return candidate, usage
    except Exception as exc:
        usage.update(outcome='baseline_fallback', rejected_proposals=1, error=type(exc).__name__ + ': ' + str(exc))
        return baseline, usage
    finally:
        if process is not None and process.pid is not None:
            if process.is_alive():
                process.terminate()
            process.join(timeout=1)
            process.close()
        if parent is not None:
            parent.close()
        if child is not None:
            child.close()
