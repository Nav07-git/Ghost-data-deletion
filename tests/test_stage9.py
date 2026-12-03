"""Fresh synthetic safety cases; no public-case labels are inference inputs."""
from pathlib import Path
import pytest

from code.evidence.common import make_observation, parse_time
from code.evidence.models import EvidenceFile, ParseResult
from code.evidence.log_parser import parse_log
from code.evidence.catalog import EvidenceCatalog
from code.identity import IdentityResolver, IdentitySnapshot
from code.intent import IntentClassifier
from code.policy import PolicyEngine
from code.temporal import TemporalReconstructor
from code.planner.steps import build_plan
from code.temporal.timeline import project

ROOT = Path(__file__).resolve().parents[1]
STAMP = '2026-04-01T10:00:00Z'

def source():
    return EvidenceFile('proof_novel', 'synthetic.log', 'account_service', parse_time(STAMP))

def evaluate(observations):
    resolver = IdentityResolver([IdentitySnapshot('person_Q', 'Example Q', 'q@example.test', '', '', parse_time(STAMP))], [])
    catalog = EvidenceCatalog([ParseResult(source(), observations=list(observations))], resolver)
    return PolicyEngine.from_csv(ROOT/'dataset/deletion_rules.csv').evaluate_request(
        dict(case_id='novel', email='q@example.test', audit_at=STAMP, request_text='Delete my account.'),
        TemporalReconstructor(catalog), classifier=IntentClassifier())

def observation(**fields):
    return make_observation(source(), 'json', {'resource_id':'opaque-Q', 'user_id':'person_Q', **fields}, 'row:1')

def test_unproven_retention_allows_completion_with_positive_verification():
    plan = build_plan(evaluate([
        observation(result='NOT_FOUND'),
        observation(resource_id='retained-Q', system='security_service', result='FOUND'),
    ]))
    assert plan.deletion_status == 'COMPLETE'
    assert any(s['operation'] == 'VERIFY_RECORD_PRESENT' for s in plan.steps)

def test_replica_name_retains_physical_scope():
    primary = observation(result='NOT_FOUND')
    replica = observation(system='account_failover_replica', result='FOUND')
    result = evaluate([primary, replica]).reconstruction
    assert len(result.resources) == 2
    assert {r.record_state.state for r in result.resources} == {'ABSENT', 'PRESENT'}

@pytest.mark.parametrize('fields', [dict(deletion_block=False), dict(deletion_block=False, eligible=False)])
def test_missing_block_alone_is_not_restore_eligibility(fields):
    fact = project(observation(system='backup_service', **fields))
    assert not any(a.dimension == 'restore' and a.state == 'ENABLED' for a in fact.assertions)

@pytest.mark.parametrize('content', [dict(message_text='Private note about my account'), dict(customer_reference='person_Q')])
def test_customer_reference_or_keyword_does_not_prove_shared_context(content):
    finding = evaluate([observation(system='support_platform', record_type='SUPPORT_MESSAGE', **content)]).findings[0]
    assert finding.outcome == 'INDETERMINATE'
    assert finding.reason_code == 'SHARED_CONTEXT_NOT_ESTABLISHED'

def test_native_readback_fields_are_observed_payload(tmp_path):
    path = tmp_path/'unseen.log'
    path.write_text(STAMP + ' level=INFO service=analytics_platform trace_id=z event=analytics_profile_read_completed resource_id=opaque-Q customer_reference=person_Q email=q@example.test audience_cohort=blue\n')
    parsed = parse_log(path, source())
    finding = evaluate(parsed.observations).findings[0]
    assert finding.outcome == 'UNSATISFIED'
    assert finding.required_operation == 'ANONYMIZE'
    assert finding.evidence[0].evidence_id == 'proof_novel'

@pytest.mark.parametrize('suffix', ['lookup_key=q@example.test', 'reported_result=SUCCESS email=q@example.test'])
def test_selector_and_worker_success_are_not_readback_payload(tmp_path, suffix):
    path = tmp_path/'other.log'
    path.write_text(STAMP+' level=INFO service=analytics_platform event=analytics_profile_read_completed resource_id=opaque-Q '+suffix+'\n')
    parsed = parse_log(path, source())
    assert not any(a.dimension=='record' and a.state=='PRESENT' for o in parsed.observations for a in project(o).assertions)

INTENT_CASES = [
    ('Please erase my personal data.', 'DELETE'),
    ('Export my data, then delete my account.', 'DELETE'),
    ('Delete my profile, but retain legally required transaction records.', 'DELETE'),
    ('How do I delete my account? Please delete my account now.', 'DELETE'),
    ('I want to stop emails, but please keep my account.', 'NOT_DELETE'),
    ('Do not delete my account.', 'NOT_DELETE'),
    ('I previously asked for deletion, but now I only want a copy of my data.', 'NOT_DELETE'),
    ('Please deactivate my account temporarily.', 'NOT_DELETE'),
    ('Remove my account from the mailing list only.', 'NOT_DELETE'),
    ('Show me my personal data.', 'NOT_DELETE'),
    ('Correct my email address.', 'NOT_DELETE'),
    ('How do I delete my account?', 'NOT_DELETE'),
    ('Translate "delete my account" into French.', 'NOT_DELETE'),
    ('If the refund fails, delete my account.', 'UNCERTAIN'),
    ('Delete my account. Do not delete my account.', 'UNCERTAIN'),
    ('My colleague said "delete my account".', 'UNCERTAIN'),
    ('I did not ask you to delete my account.', 'NOT_DELETE'),
    ('Delete my account? I am only asking what that means.', 'NOT_DELETE'),
    ('Please delete my account unless I renew next week.', 'UNCERTAIN'),
    ('Please delete the account belonging to my colleague.', 'UNCERTAIN'),
    ('Delete my account. Never mind, keep my account.', 'NOT_DELETE'),
    ('Delete my account after my export is delivered.', 'DELETE'),
    ('Supprimez mon compte, s’il vous plaît.', 'DELETE'),
    ('Bitte löschen Sie mein Konto.', 'DELETE'),
    ('このアカウントを削除してください。', 'DELETE'),
    ('계정을 영구 삭제해 주세요.', 'DELETE'),
    ('मेरे खाते का क्या होगा?', 'UNCERTAIN'),
    ('', 'UNCERTAIN'),
]

@pytest.mark.parametrize('text,expected', INTENT_CASES)
def test_fresh_intent_semantics(text, expected):
    assert IntentClassifier().classify(text).intent == expected

def test_support_worker_does_not_invent_category_or_conflict_with_attachment():
    from dataclasses import replace
    attachment = observation(system='support_platform', record_type='SUPPORT_ATTACHMENT', result='FOUND', subject_owned_only=True)
    claim = observation(system='support_platform', operation='DELETE_RECORD', reported_result='SUCCESS')
    result = evaluate([attachment, replace(claim, observation_id='separate-claim')])
    assert result.reconstruction.resources[0].category == 'SUPPORT_ATTACHMENT'
    assert result.findings[0].outcome == 'UNSATISFIED'

@pytest.mark.parametrize('change', [dict(supporting_quote='invented quote'), dict(withdrawn=True), dict(third_party=True), dict(confidence=2), dict(deletion_requested='true')])
def test_model_interpreter_rejects_ungrounded_or_conflicting_responses(change):
    from code.evaluation.intent_experiment import validate_grounded
    payload = dict(intent='DELETE', language='en', rationale='Explicit request', confidence=.98,
        deletion_requested=True, withdrawn=False, inquiry_only=False, third_party=False,
        supporting_quote='Erase my personal information')
    with pytest.raises(ValueError):
        validate_grounded({**payload, **change}, 'Erase my personal information.')

def test_model_interpreter_preserves_usage_on_invalid_quote(monkeypatch):
    from code.evaluation.intent_experiment import GroundedIntentProvider
    from code.intent_provider import OpenAIIntentProvider, ProviderResponse
    payload = dict(intent='DELETE', language='en', rationale='Explicit request', confidence=.98,
        deletion_requested=True, withdrawn=False, inquiry_only=False, third_party=False,
        supporting_quote='not present')
    monkeypatch.setattr(OpenAIIntentProvider, 'classify', lambda *args: ProviderResponse(payload, 12, 8, 20))
    classifier = IntentClassifier(provider=GroundedIntentProvider(api_key='test-only'))
    result = classifier.classify('Something ambiguous')
    assert result.intent == 'UNCERTAIN'
    assert classifier.usage.summary()['total_tokens'] == 20
    assert classifier.usage.events[0].status == 'failure'

def test_model_interpreter_schema_transport_and_cached_reuse(monkeypatch, tmp_path):
    import json
    from code.evaluation.intent_experiment import GroundedIntentProvider
    from code.intent_cache import IntentCache
    from code import intent_provider
    text = 'Please deal with my abandoned profile.'
    payload = dict(intent='UNCERTAIN', language='en', rationale='Dealing with it does not specify erasure.', confidence=None,
        deletion_requested=None, withdrawn=False, inquiry_only=False, third_party=False, supporting_quote=text)
    calls = []
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self): return json.dumps(dict(output=[dict(type='message', content=[dict(type='output_text', text=json.dumps(payload))])], usage=dict(input_tokens=10, output_tokens=20, total_tokens=30))).encode()
    def send(request, timeout):
        calls.append(json.loads(request.data))
        return Response()
    monkeypatch.setattr(intent_provider.urllib.request, 'urlopen', send)
    classifier = IntentClassifier(provider=GroundedIntentProvider(api_key='test-only'), cache=IntentCache(tmp_path/'cache.sqlite3'))
    assert classifier.classify(text).intent == 'UNCERTAIN'
    assert classifier.classify(text).method == 'llm_cache'
    assert len(calls) == 1
    assert 'supporting_quote' in calls[0]['text']['format']['schema']['required']
    assert classifier.usage.summary()['total_tokens'] == 30

@pytest.mark.parametrize('mutation', ['missing', 'duplicate', 'reorder', 'citation'])
def test_semantic_comparator_counts_multiplicity_and_partial_errors(mutation):
    import json
    from types import SimpleNamespace
    from code.evaluation.stage9 import metrics
    steps = [dict(step_no=i+1, phase='VERIFICATION', operation='VERIFY_RECORD_ABSENT', system_id='example', resource_id=r, state='ABSENT', evidence_id='proof') for i,r in enumerate(['alpha', 'beta'])]
    actual = [dict(s) for s in steps]
    if mutation == 'missing': actual.pop()
    elif mutation == 'duplicate': actual.append(dict(actual[-1], step_no=3))
    elif mutation == 'reorder': actual = [dict(s,step_no=i+1) for i,s in enumerate(reversed(actual))]
    else: actual[0]['evidence_id'] = 'different'
    p = SimpleNamespace(case_id='synthetic', deletion_status='COMPLETE', steps=actual, review_reasons=())
    summary, rows = metrics([(None,p,0)], [dict(case_id='synthetic',deletion_status='COMPLETE',steps_json=json.dumps(steps))])
    assert summary['exact_row_accuracy']['numerator'] == 0
    if mutation == 'reorder':
        assert summary['step_precision']['value'] == 1
        assert summary['conditional_order_accuracy'] == dict(numerator=0,denominator=1,value=0)
    else:
        assert summary['conditional_order_accuracy']['denominator'] == 0
    if mutation == 'duplicate': assert summary['duplicate_steps'] == 1
    if mutation == 'citation':
        assert summary['evidence_accuracy_on_semantic_matches']['value'] == .5
        assert rows[0]['partial_pairs'][0]['wrong_fields'] == ['evidence_id']
