from dataclasses import replace
import pytest
from test_policy import resolver, policy, obs, evaluate, reconstructor, CUTOFF
from code.evidence.common import parse_time
from code.experiments12c.associations import associations
from code.planner.steps import build_plan


@pytest.mark.parametrize('target', ['opaque-alpha', 'renamed/UUID-b'])
def test_association_is_discoverable_without_transferring_owner_or_state(resolver, policy, target):
    carrier = obs(system='search_service', resource_id='new-search', result='FOUND',
        source_resource_id=target, source_system='account_service')
    unknown = obs(2, resource_id=target, user_id=None, kind='OPERATION_CLAIM', reported_result='SUCCESS')
    recon = reconstructor(resolver,[carrier,unknown])
    identity = resolver.resolve('new@example.com',as_of=CUTOFF)
    links = associations(recon.catalog,identity,parse_time(CUTOFF))
    assert len(links) == 1
    assert links[0]['target_resource_id'] == target
    assert links[0]['carrier_observation_id'] == carrier.observation_id
    assert links[0]['target_ownership'] == 'UNESTABLISHED'
    assert links[0]['target_state'] == 'UNKNOWN'
    before = build_plan(evaluate(policy,resolver,[carrier,unknown]))
    assert all(s['resource_id'] != target for s in before.steps)


@pytest.mark.parametrize('mode', ['other_owner','unknown_owner','ambiguous_system','late_carrier','late_target','removed_target'])
def test_no_cross_user_state_transfer(resolver, policy, mode):
    carrier = obs(system='search_service',resource_id='copy',source_resource_id='target',result='FOUND')
    target = obs(2,resource_id='target',user_id='user_B' if mode=='other_owner' else None,result='NOT_FOUND')
    if mode=='late_carrier': carrier=replace(carrier,captured_at=parse_time('2099-01-01T00:00:00Z'))
    if mode=='late_target': target=replace(target,captured_at=parse_time('2099-01-01T00:00:00Z'))
    observations=[carrier]+([] if mode=='removed_target' else [target])
    if mode=='ambiguous_system': observations.append(obs(3,system='other',resource_id='target',result='FOUND',user_id=None))
    recon=reconstructor(resolver,observations)
    identity=resolver.resolve('new@example.com',as_of=CUTOFF)
    links=associations(recon.catalog,identity,parse_time(CUTOFF))
    if mode=='late_carrier': assert not links
    else:
        assert links[0]['target_ownership'] != 'INDEPENDENT_MATCH'
        if mode=='other_owner': assert links[0]['target_ownership']=='CONFLICT_OR_OTHER_SUBJECT'
        if mode=='ambiguous_system': assert links[0]['endpoint_status']=='AMBIGUOUS_SYSTEM'
        if mode in {'late_target','removed_target'}: assert links[0]['target_state']=='UNKNOWN'
    assert all(s['resource_id']!='target' for s in build_plan(evaluate(policy,resolver,observations)).steps)


def test_independent_target_evidence_remains_independent(resolver,policy):
    carrier=obs(system='search_service',resource_id='copy',source_resource_id='target',source_system='account_service',result='FOUND')
    target=obs(2,resource_id='target',result='NOT_FOUND')
    recon=reconstructor(resolver,[carrier,target])
    links=associations(recon.catalog,resolver.resolve('new@example.com',as_of=CUTOFF),parse_time(CUTOFF))
    assert links[0]['target_ownership']=='INDEPENDENT_MATCH'
    assert links[0]['target_state']=='ABSENT'
    # Removing the association does not remove independently established ownership/state.
    result=build_plan(evaluate(policy,resolver,[target]))
    assert result.steps[0]['resource_id']=='target' and result.steps[0]['evidence_id']==target.evidence_id
