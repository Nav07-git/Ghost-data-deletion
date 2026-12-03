from dataclasses import replace
import pytest
from test_policy import resolver, policy, obs, evaluate, reconstructor
from code.experiments12c.absence import absence_report
from code.planner.steps import build_plan


def test_local_negative_proof_is_not_global_coverage(policy,resolver):
    evaluation=evaluate(policy,resolver,[obs(replica='primary',result='NOT_FOUND')])
    report=absence_report(evaluation)
    assert len(report['resources'])==1
    resource=report['resources'][0]
    assert resource['instances'][0]['owned_local_absence_proved'] is True
    assert resource['all_known_instances_absent'] is True
    assert resource['all_applicable_replicas_absent'] is None
    assert resource['coverage_requirement']=='NO_AUTHORITATIVE_REPLICA_UNIVERSE'


@pytest.mark.parametrize('other', ['PRESENT','UNKNOWN','CONFLICTED'])
def test_partial_replica_coverage_cannot_close_deletion(policy,resolver,other):
    primary=obs(replica='primary',result='NOT_FOUND')
    if other=='PRESENT': observations=[primary,obs(2,replica='secondary',result='FOUND')]
    elif other=='UNKNOWN': observations=[primary,obs(2,replica='secondary',kind='OPERATION_CLAIM',reported_result='SUCCESS')]
    else: observations=[primary,obs(2,replica='secondary',result='FOUND'),obs(2,replica='secondary',result='NOT_FOUND')]
    evaluation=evaluate(policy,resolver,observations)
    row=absence_report(evaluation)['resources'][0]
    assert row['all_known_instances_absent'] is False
    assert row['all_applicable_replicas_absent'] is None
    assert build_plan(evaluation).deletion_status=='INCOMPLETE'


def test_later_presence_supersedes_local_absence(policy,resolver):
    evaluation=evaluate(policy,resolver,[obs(result='NOT_FOUND'),obs(2,result='FOUND')])
    report=absence_report(evaluation)
    assert not report['resources'][0]['instances'][0]['owned_local_absence_proved']
    assert not report['resources'][0]['instances'][0]['negative_proofs']


def test_post_audit_negative_cannot_remove_present_record(policy,resolver):
    evaluation=evaluate(policy,resolver,[obs(result='FOUND'),obs(2,result='NOT_FOUND',captured='2099-01-01T00:00:00Z')])
    report=absence_report(evaluation)
    assert not report['resources'][0]['all_known_instances_absent']
    assert report['excluded_evidence']
    assert build_plan(evaluation).steps[0]['operation']=='REPORT_REMAINING_RECORD'


def test_anonymous_negative_and_empty_scope_do_not_create_ownership(policy,resolver):
    anonymous=obs(result='NOT_FOUND',user_id=None)
    scope=obs(2,kind='SCOPE',resource_id=None,user_id=None,collection='customer_profiles',records=[])
    reconstruction=reconstructor(resolver,[anonymous,scope])
    report=absence_report(evaluate(policy,resolver,[anonymous,scope]),reconstruction.catalog)
    assert report['resources']==[]
    assert len(report['unbound_empty_scopes'])==1
    assert report['unbound_empty_scopes'][0]['owner_binding'] is None
    assert not report['unbound_empty_scopes'][0]['supports_global_absence']


def test_complete_known_negatives_still_need_replica_universe(policy,resolver):
    evaluation=evaluate(policy,resolver,[obs(replica='renamed-primary',result='NOT_FOUND'),obs(2,replica='new-secondary',result='NOT_FOUND')])
    report=absence_report(evaluation)
    assert report['resources'][0]['all_known_instances_absent']
    assert report['resources'][0]['all_applicable_replicas_absent'] is None
