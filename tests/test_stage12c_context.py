from dataclasses import replace
import pytest
from test_policy import resolver, policy, CUTOFF
from code.evidence.models import EvidenceFile
from code.evidence.common import parse_time
from code.evidence.log_parser import parse_log
from code.evidence.catalog import EvidenceCatalog
from code.temporal import TemporalReconstructor
from code.intent import IntentClassifier
from code.planner.steps import build_plan
from code.experiments12c.context import apply_context


def fixture_catalog(tmp_path, resolver, *, qualifier='record_type=SECONDARY_IDENTIFIER', start_id='opaque-contact', end_id='opaque-contact'):
    path = tmp_path / 'unrelated-name.txt'
    path.write_text('2026-03-01T12:00:00Z service=support_replica trace_id=opaque-trace event=contact_query_started '
        f'resource_id={start_id} lookup_key=new@example.com {qualifier}\n'
        '2026-03-01T12:00:01Z service=support_replica trace_id=opaque-trace event=contact_query_completed '
        f'resource_id={end_id} user_id=user_A rows=1\n')
    source = EvidenceFile('synthetic-source', str(path), 'support_platform', parse_time('2026-03-01T12:00:02Z'))
    result = parse_log(path, source)
    return EvidenceCatalog([result], resolver)


def plan(catalog, policy):
    evaluation = policy.evaluate_request(dict(case_id='new-request', request_text='Delete my account.',
        email='new@example.com', audit_at=CUTOFF), TemporalReconstructor(catalog), classifier=IntentClassifier())
    return build_plan(evaluation)


def test_explicit_scoped_type_reaches_policy(tmp_path, resolver, policy):
    catalog = fixture_catalog(tmp_path, resolver)
    assert not plan(catalog, policy).steps  # Reproduces V1's dropped qualifier.
    updated, changes = apply_context(catalog, parse_time(CUTOFF), {r.data_category for r in policy.rules})
    assert [s['operation'] for s in plan(updated, policy).steps] == [
        'REPORT_REMAINING_RECORD', 'DELETE_RECORD', 'VERIFY_RECORD_ABSENT']
    assert len(changes) == 1 and changes[0]['source_observation_ids']
    assert catalog.observations[-1].category == 'SUPPORT_MESSAGE'


@pytest.mark.parametrize('mode', ['source_only', 'other_resource', 'other_file', 'other_trace', 'other_replica',
    'other_system', 'future_capture', 'later_context', 'conflicting_owner', 'ambiguous_type', 'explicit_result_type'])
def test_context_boundaries_do_not_manufacture_policy(tmp_path, resolver, policy, mode):
    catalog = fixture_catalog(tmp_path, resolver,
        qualifier='source=legacy_contact_index' if mode == 'source_only' else 'record_type=SECONDARY_IDENTIFIER',
        start_id='other-resource' if mode == 'other_resource' else 'opaque-contact')
    start, end = catalog.observations
    if mode == 'other_file': start = replace(start, evidence_id='other-source')
    if mode == 'other_trace': start = replace(start, fields={**start.fields, 'trace_id':'different'})
    if mode == 'other_replica': start = replace(start, replica='other-replica')
    if mode == 'other_system': start = replace(start, source_system='other-service')
    if mode == 'future_capture': start = replace(start, captured_at=parse_time('2099-01-01T00:00:00Z'))
    if mode == 'later_context': start = replace(start, observed_at=parse_time('2026-03-02T12:00:00Z'))
    if mode == 'conflicting_owner':
        from code.evidence.models import Identifier
        start = replace(start, identifiers=(Identifier('user_id','user_B','user_id'),))
    if mode == 'ambiguous_type': start = replace(start, fields={**start.fields,'data_category':'SUPPORT_MESSAGE'})
    if mode == 'explicit_result_type': end = replace(end, fields={**end.fields, 'record_type':'SUPPORT_MESSAGE'})
    catalog = EvidenceCatalog([replace(catalog.results[0], observations=[start,end])], resolver)
    updated, changes = apply_context(catalog, parse_time(CUTOFF), {r.data_category for r in policy.rules})
    assert changes == []
    assert plan(updated,policy).steps == plan(catalog,policy).steps


def test_context_is_not_ownership_or_state(tmp_path, resolver, policy):
    catalog = fixture_catalog(tmp_path,resolver)
    start,end = catalog.observations
    end = replace(end, identifiers=())
    catalog = EvidenceCatalog([replace(catalog.results[0], observations=[start,end])], resolver)
    updated,changes = apply_context(catalog,parse_time(CUTOFF),{r.data_category for r in policy.rules})
    assert not changes
