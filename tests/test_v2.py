"""Synthetic V2 completeness and grounding tests; no canonical answers."""
from dataclasses import replace
from types import SimpleNamespace
import time
import pytest
from test_policy import resolver, policy, obs, evaluate, reconstructor
from code.v2.pipeline import compile_evaluation
from code.v2.validator import audit
from code.v2.investigator import investigate_once


def compile_case(policy, resolver, observations, **kwargs):
    evaluation = evaluate(policy, resolver, observations, **kwargs)
    return compile_evaluation(evaluation, {o.evidence_id for o in observations})


@pytest.mark.parametrize('category,fields,ops', [
    ('USER_PROFILE', {'result': 'FOUND'}, ['REPORT_REMAINING_RECORD', 'DELETE_RECORD', 'VERIFY_RECORD_ABSENT']),
    ('USER_PROFILE', {'result': 'NOT_FOUND'}, ['VERIFY_RECORD_ABSENT']),
    ('DATA_FLOW', {'enabled': True}, ['REPORT_ACTIVE_DATA_FLOW', 'DISABLE_DATA_FLOW', 'VERIFY_DATA_FLOW_DISABLED']),
    ('BACKUP_ARCHIVE', {'restore_allowed': True}, ['REPORT_RESTORE_RISK', 'BLOCK_RESTORE', 'VERIFY_RECORD_PRESENT', 'VERIFY_RESTORE_BLOCKED']),
    ('ACCOUNT_TOMBSTONE', {'email': 'new@example.com', 'treatment': 'REDACTED'}, ['REPORT_EXPOSED_PII', 'REDACT_RECORD', 'VERIFY_RECORD_REDACTED']),
])
def test_obligation_complete_actions(policy, resolver, category, fields, ops):
    result = compile_case(policy, resolver, [obs(record_type=category, **fields)])
    assert [s['operation'] for s in result.plan.steps] == ops
    assert result.audit['valid'] and not result.audit['missing_obligation_count']
    assert all(e.provenance and e.reason for e in result.graph.edges)
    assert all(e.timestamp for e in result.graph.edges if e.relationship == 'OWNS_OR_SHARES')


@pytest.mark.parametrize('mutation', ['missing_verification', 'missing_remediation', 'extra_verification', 'wrong_citation', 'lost_obligation', 'lost_phases'])
def test_independent_audit_detects_corruption(policy, resolver, mutation):
    result = compile_case(policy, resolver, [obs(result='FOUND')])
    steps = list(result.plan.steps)
    obligations = result.obligations
    if mutation == 'missing_verification': steps = steps[:-1]
    if mutation == 'missing_remediation': steps.pop(1)
    if mutation == 'extra_verification': steps.append({**steps[-1], 'resource_id': 'unproved'})
    if mutation == 'wrong_citation': steps[0] = {**steps[0], 'evidence_id': 'existing-but-unrelated'}
    if mutation == 'lost_obligation': obligations = ()
    if mutation == 'lost_phases': obligations = (replace(obligations[0], necessary_phases=()),)
    steps = tuple({**s, 'step_no': i} for i, s in enumerate(steps, 1))
    report = audit(result.evaluation, obligations, replace(result.plan, steps=steps), {'proof_1', 'existing-but-unrelated'})
    assert not report['valid']


def test_replica_divergence_preserved_after_output_dedup(policy, resolver):
    result = compile_case(policy, resolver, [obs(replica='west', result='NOT_FOUND'), obs(replica='east', result='FOUND'), obs(replica='reserve', result='FOUND')])
    assert len(result.obligations) == 3 and len(result.plan.steps) == 3
    assert len({o.instance for o in result.obligations}) == 3
    assert all(all(t['emitted'].values()) for t in result.audit['obligations'])
    reduced = replace(result.evaluation, findings=result.evaluation.findings[:-1])
    assert 'LOST_REPLICA_OBLIGATION' in str(audit(reduced, result.obligations[:-1], result.plan, {'proof_1'})['errors'])


@pytest.mark.parametrize('mode', ['deleted', 'future', 'conflicting_identity', 'claim', 'unknown'])
def test_no_invented_ownership_or_state(policy, resolver, mode):
    observations = [obs(result='FOUND')]
    if mode == 'deleted': observations = []
    if mode == 'future': observations = [obs(result='FOUND', captured='2099-01-01T00:00:00Z')]
    if mode == 'conflicting_identity': observations = [obs(result='FOUND', user_id='user_B', email='new@example.com')]
    if mode == 'claim': observations = [obs(kind='OPERATION_CLAIM', reported_result='SUCCESS')]
    if mode == 'unknown': observations = [obs(kind='DOCUMENT')]
    result = compile_case(policy, resolver, observations)
    assert not result.plan.steps and result.plan.deletion_status == 'INCOMPLETE'
    if mode in {'deleted', 'future', 'conflicting_identity'}:
        assert not any(e.relationship == 'OWNS_OR_SHARES' for e in result.graph.edges)


def test_renames_new_policy_and_altered_evidence(policy, resolver):
    from code.policy import PolicyEngine
    original = obs(resource_id='unseen/opaque', result='FOUND')
    renamed = replace(original, source_path='unrelated/new-name.blob', evidence_id='novel-proof', observation_id='novel-observation')
    result = compile_case(policy, resolver, [renamed], case_id='arbitrary-renamed')
    assert result.plan.steps[0]['evidence_id'] == 'novel-proof'
    assert result.plan.steps[0]['resource_id'] == 'unseen/opaque'
    changed = PolicyEngine([replace(r, rule_id='new-rule', required_action='RETAIN') if r.data_category == 'USER_PROFILE' else r for r in policy.rules])
    retained = compile_case(changed, resolver, [renamed])
    assert [s['operation'] for s in retained.plan.steps] == ['VERIFY_RECORD_PRESENT']
    assert retained.obligations[0].finding.rule_ids == ('new-rule',)
    absent = compile_case(policy, resolver, [obs(resource_id='unseen/opaque', result='NOT_FOUND')])
    assert [s['operation'] for s in absent.plan.steps] == ['VERIFY_RECORD_ABSENT']


def test_unresolved_condition_cannot_certify_complete(policy, resolver):
    result = compile_case(policy, resolver, [obs(result='NOT_FOUND'), obs(2, resource_id='retained', record_type='SECURITY_AUDIT_LOG', result='FOUND')])
    assert result.plan.deletion_status == 'INCOMPLETE'
    assert result.audit['unresolved_count'] == 1
    assert len(result.plan.steps) == 2
    fake = replace(result.plan, deletion_status='COMPLETE', steps=tuple({**s, 'evidence_id': 'proof_1'} for s in result.plan.steps))
    assert 'UNSUPPORTED_COMPLETE' in audit(result.evaluation, result.obligations, fake, {'proof_1', 'proof_2'})['errors']


def test_non_deletion_empty(policy, resolver):
    result = compile_case(policy, resolver, [], text='Send me a copy of my data.')
    assert result.plan.deletion_status == 'NOT_APPLICABLE' and not result.obligations and not result.plan.steps


def malformed(context): return 'not an object'
def bad_tool(context): return {'tool': 'delete_record', 'arguments': {}}
def hallucinated(context): return {'observation_ids': ['invented-evidence-ID']}
def tool_error(context): raise RuntimeError('provider tool error')
def stalls(context): time.sleep(20)
def empty_proposal(context): return {'observation_ids': []}
def select_existing(context):
    import json
    return {'observation_ids': [json.loads(context)['candidates'][0]['observation_id']]}


@pytest.mark.parametrize('proposer', [malformed, bad_tool, hallucinated, tool_error, stalls])
def test_failed_investigation_preserves_entire_baseline(policy, resolver, proposer):
    observations = [obs(result='FOUND')]
    recon = reconstructor(resolver, observations)
    baseline = compile_case(policy, resolver, observations)
    pipeline = SimpleNamespace(catalog=recon.catalog, reconstructor=recon, policy=policy, valid_evidence_ids={'proof_1'})
    started = time.monotonic()
    result, usage = investigate_once(pipeline, baseline, question='Is this observed resource present?',
        candidate_ids=[observations[0].observation_id], proposer=proposer, timeout_seconds=.15 if proposer == stalls else 3)
    assert result is baseline and usage['outcome'] == 'baseline_fallback'
    assert usage['proposer_invocations'] == 1
    assert time.monotonic() - started < 5


@pytest.mark.parametrize('proposer', [empty_proposal, select_existing])
def test_verified_selection_uses_only_existing_proofs(policy, resolver, proposer):
    observations = [obs(result='FOUND')]
    recon = reconstructor(resolver, observations)
    baseline = compile_case(policy, resolver, observations)
    pipeline = SimpleNamespace(catalog=recon.catalog, reconstructor=recon, policy=policy, valid_evidence_ids={'proof_1'})
    result, usage = investigate_once(pipeline, baseline, question='Inspect observed resource',
        candidate_ids=[observations[0].observation_id], proposer=proposer, timeout_seconds=3)
    assert result.plan == baseline.plan
    assert usage['outcome'] in {'no_additions', 'verified_reevaluation'}


def test_exhausted_budget_does_not_call_proposer(policy, resolver):
    baseline = compile_case(policy, resolver, [obs(result='FOUND')])
    result, usage = investigate_once(None, baseline, question='inspect', candidate_ids=['anything'], proposer=stalls, call_budget=0)
    assert result is baseline and usage['proposer_invocations'] == 0


def test_unknown_candidate_rejected_before_call(policy, resolver):
    observations = [obs(result='FOUND')]
    recon = reconstructor(resolver, observations)
    baseline = compile_case(policy, resolver, observations)
    result, usage = investigate_once(SimpleNamespace(catalog=recon.catalog), baseline,
        question='inspect', candidate_ids=['hallucinated'], proposer=stalls)
    assert result is baseline and usage['proposer_invocations'] == 0


def test_source_dependencies_and_historical_alias_provenance(policy, resolver):
    from code.evidence.models import Relationship
    flow = obs(resource_id='new-flow', record_type='DATA_FLOW', enabled=True)
    flow = replace(flow, relationships=(Relationship('replicates_to', 'new-copy', 'account_service'),
        Relationship('replicates_to', 'nonexistent', 'account_service')))
    result = compile_case(policy, resolver, [flow, obs(2, resource_id='new-copy', result='FOUND')])
    relations = [e for e in result.graph.edges if e.relationship.startswith('SOURCE_RELATION:')]
    assert len(relations) == 1 and relations[0].evidence_id == 'proof_1'
    assert not relations[0].inferred
    assert any(e.relationship == 'HAS_ALIAS' and e.evidence_id == 'audit_old' for e in result.graph.edges)


@pytest.mark.parametrize('control', ['DATA_FLOW', 'BACKUP_ARCHIVE'])
def test_lost_control_detected_even_if_finding_list_is_corrupted(policy, resolver, control):
    fields = dict(enabled=True) if control == 'DATA_FLOW' else dict(restore_allowed=True)
    result = compile_case(policy, resolver, [obs(record_type=control, **fields)])
    findings = tuple(f for f in result.evaluation.findings if f.required_operation not in {'BLOCK_RESTORE', 'DISABLE_DATA_FLOW'})
    obligations = tuple(o for o in result.obligations if o.finding in findings)
    report = audit(replace(result.evaluation, findings=findings), obligations, result.plan, {'proof_1'})
    assert ('MISSING_FLOW_CONTROL' if control == 'DATA_FLOW' else 'MISSING_RESTORE_CONTROL') in report['errors']


def test_native_integration_without_reference_and_renamed_files(tmp_path):
    import csv
    import json
    from code.v2.pipeline import V2Pipeline
    root = tmp_path / 'inputs'
    root.mkdir()
    def write_csv(name, columns, rows):
        with (root / name).open('w', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, fieldnames=columns.split(','))
            writer.writeheader()
            writer.writerows(rows)
    write_csv('user_identities.csv', 'user_id,name,email,phone,email_hash,updated_at', [dict(
        user_id='synthetic-person', name='Test Person', email='fresh@example.test', phone='', email_hash='', updated_at='2026-01-01T00:00:00Z')])
    write_csv('user_audit_log.csv', 'audit_id,user_id,event_time,field_name,old_value,new_value', [])
    write_csv('system_activity.csv', 'activity_id,event_time,event_type,source_system,target_system,resource_id,reported_result,details', [])
    write_csv('deletion_rules.csv', 'rule_id,data_category,condition,required_action', [dict(
        rule_id='synthetic-rule', data_category='USER_PROFILE', condition='Always', required_action='DELETE')])
    body = dict(resource_id='opaque-new-copy', user_id='synthetic-person', email='fresh@example.test',
        observed_at='2026-03-01T00:00:00Z', record_type='USER_PROFILE', result='FOUND')
    (root / 'blob.data').write_text(json.dumps(body))
    write_csv('evidence_files.csv', 'file_id,file_path,origin,captured_at', [dict(
        file_id='native-proof', file_path='blob.data', origin='account_service', captured_at='2026-03-01T00:00:00Z')])
    request = dict(case_id='new-request', email='fresh@example.test', request_text='Delete my account.', audit_at='2026-06-01T00:00:00Z')
    assert not (root / 'sample_output.csv').exists()
    engine = V2Pipeline(root, tmp_path / 'cache')
    first = engine.predict([request])[0]
    assert len(first.plan.steps) == 3 and first.audit['valid']
    (root / 'blob.data').rename(root / 'renamed.bin')
    write_csv('evidence_files.csv', 'file_id,file_path,origin,captured_at', [dict(
        file_id='native-proof', file_path='renamed.bin', origin='account_service', captured_at='2026-03-01T00:00:00Z')])
    renamed = V2Pipeline(root, tmp_path / 'cache').predict([{**request, 'case_id': 'another-request'}])[0]
    assert renamed.plan.steps == first.plan.steps
    engine.write_output(tmp_path / 'separate_predictions.csv', [first])
    with pytest.raises(ValueError, match='overwrite'):
        engine.write_output(root / 'output.csv', [first])
    (root / 'renamed.bin').unlink()  # Only this synthetic temporary fixture.
    missing = V2Pipeline(root, tmp_path / 'cache').predict([request])[0]
    assert not missing.plan.steps and missing.plan.deletion_status == 'INCOMPLETE'
    assert 'EXTRACTION_COVERAGE_LIMITED' in missing.plan.review_reasons
