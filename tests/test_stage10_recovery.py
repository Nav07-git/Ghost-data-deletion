"""Failure injection tests use synthetic evidence, never benchmark labels."""
from types import SimpleNamespace
from dataclasses import replace
import pytest
from code.investigation import InvestigationAgent, ReadOnlyTools
from code.planner.pipeline import AuditPipeline
from code.planner.steps import build_plan
from code.temporal import TemporalReconstructor
from test_policy import resolver, policy, obs, evaluate
from code.evidence.catalog import EvidenceCatalog
from code.evidence.models import EvidenceFile, ParseResult
from code.evidence.common import parse_time


def harness(policy,resolver,observations):
    source=EvidenceFile('proof_1','synthetic.json','account_service',observations[0].captured_at)
    catalog=EvidenceCatalog([ParseResult(source,observations=observations)],resolver)
    pipeline=AuditPipeline.__new__(AuditPipeline)
    pipeline.catalog=catalog
    pipeline.reconstructor=TemporalReconstructor(catalog)
    pipeline.policy=policy
    pipeline.valid_evidence_ids={o.evidence_id for o in observations}
    pipeline.investigation_traces={}
    pipeline.investigation_outcomes={}
    pipeline.citation_choices={}
    return pipeline


@pytest.mark.parametrize('mode',['timeout','tool_error','malformed','unsupported','budget','loop','forged','after_cutoff'])
def test_failure_preserves_every_baseline_step(mode,policy,resolver,monkeypatch):
    observations=[obs(record_type='USER_PROFILE',result='FOUND')]
    ev=evaluate(policy,resolver,observations)
    base=build_plan(ev)
    assert {s['phase'] for s in base.steps}=={'FINDING','REMEDIATION','VERIFICATION'}
    p=harness(policy,resolver,observations)
    class Client:
        def chat(self,*args,**kwargs):
            if mode=='timeout': raise TimeoutError('injected timeout')
            if mode=='malformed': return dict(content='broken')
            if mode=='unsupported': name,args='finish',dict(observation_ids=['invented'],summary='unsupported')
            elif mode=='tool_error': name,args='evidence',{}
            else: name,args='identity',{}
            return dict(tool_calls=[dict(function=dict(name=name,arguments=args))])
    if mode in {'forged','after_cutoff'}:
        class Agent:
            def investigate(self,*args): return ('invented' if mode=='forged' else observations[0].observation_id,)
        p.agent=Agent()
        if mode=='after_cutoff':
            fact=p.reconstructor.fact_by_id[observations[0].observation_id]
            p.reconstructor.fact_by_id[observations[0].observation_id]=replace(fact,captured_at=parse_time('2099-01-01T00:00:00Z'))
    else:
        p.agent=InvestigationAgent(Client(),max_rounds=1 if mode=='budget' else 3)
    if mode=='tool_error':
        monkeypatch.setattr(ReadOnlyTools,'invoke',lambda *a,**k: (_ for _ in ()).throw(RuntimeError('injected tool failure')))
    elif mode in {'budget','loop'}:
        monkeypatch.setattr(ReadOnlyTools,'invoke',lambda *a,**k: {})
    result,plan=p.enhance(dict(case_id=ev.case_id),ev,base)
    assert result is ev and plan is base
    assert p.investigation_outcomes[ev.case_id]['outcome']=='baseline_fallback'
    assert p.investigation_outcomes[ev.case_id]['error']


def test_verified_selection_reruns_policy_and_cannot_mutate_baseline(policy,resolver,monkeypatch):
    observations=[obs(record_type='USER_PROFILE',result='FOUND')]
    ev=evaluate(policy,resolver,observations)
    p=harness(policy,resolver,observations)
    class Agent:
        def investigate(self,*a): return (observations[0].observation_id,)
    p.agent=Agent()
    calls=[]
    original=policy.evaluate
    def evaluate_again(*args):
        calls.append(args)
        return original(*args)
    monkeypatch.setattr(policy,'evaluate',evaluate_again)
    base=build_plan(ev)
    _,plan=p.enhance(dict(case_id=ev.case_id),ev,base)
    assert calls and plan==base
    assert p.investigation_outcomes[ev.case_id]['outcome']=='verified_reevaluation'


@pytest.mark.parametrize('mode',['unrelated','removes_baseline','changes_status'])
def test_untrusted_or_destructive_enhancement_is_rejected(mode,policy,resolver,monkeypatch):
    a=obs(record_type='USER_PROFILE',result='FOUND')
    b=obs(2,record_type='USER_PROFILE',result='FOUND',user_id='user_B',resource_id='other')
    ev=evaluate(policy,resolver,[a])
    p=harness(policy,resolver,[a,b])
    class Agent:
        def investigate(self,*args): return ((b if mode=='unrelated' else a).observation_id,)
    p.agent=Agent()
    if mode=='removes_baseline':
        monkeypatch.setattr(policy,'evaluate',lambda *args: replace(ev,findings=()))
    elif mode=='changes_status':
        # Validator accepts the independently built candidate, preservation guard still rejects it.
        monkeypatch.setattr(policy,'evaluate',lambda *args: evaluate_original)
        evaluate_original=evaluate(policy.__class__(policy.rules),resolver,[obs(record_type='USER_PROFILE',result='NOT_FOUND')])
    base=build_plan(ev)
    result,plan=p.enhance(dict(case_id=ev.case_id),ev,base)
    assert result is ev and plan is base
    assert p.investigation_outcomes[ev.case_id]['error']


def test_verified_additional_observation_can_add_grounded_steps(policy,resolver):
    a=obs(record_type='USER_PROFILE',result='FOUND')
    b=obs(2,record_type='USER_PROFILE',result='FOUND',resource_id='novel_copy')
    ev=evaluate(policy,resolver,[a])
    p=harness(policy,resolver,[a,b])
    class Agent:
        def investigate(self,*args): return (b.observation_id,)
    p.agent=Agent()
    base=build_plan(ev)
    result,plan=p.enhance(dict(case_id=ev.case_id),ev,base)
    assert p.investigation_outcomes[ev.case_id]['outcome']=='verified_reevaluation'
    assert len(plan.steps)==len(base.steps)+3
    assert any(s['resource_id']=='novel_copy' and s['phase']=='FINDING' and s['evidence_id']==b.evidence_id for s in plan.steps)



def test_short_references_map_to_real_observations(policy,resolver,monkeypatch):
    ev=evaluate(policy,resolver,[obs(record_type='USER_PROFILE',result='FOUND')])
    real_id='opaque-real-observation-id'
    monkeypatch.setattr(ReadOnlyTools,'invoke',lambda *a,**k: dict(items=[dict(observation_id=real_id,raw='Evidence')]))
    class Client:
        calls=0
        def chat(self,messages,*,tools):
            self.calls+=1
            if self.calls==1:
                assert [t['function']['name'] for t in tools]==['evidence']
                name,args='evidence',{}
            else:
                assert tools[0]['function']['parameters']['properties']['observation_ids']['items']['enum']==['O1']
                assert 'opaque-real-observation-id' not in messages[-2]['content']
                name,args='finish',dict(observation_ids=['O1'],summary='Review this readback.')
            return dict(tool_calls=[dict(function=dict(name=name,arguments=args))])
    p=SimpleNamespace(investigation_traces={})
    assert InvestigationAgent(Client(),max_rounds=2).investigate(p,dict(case_id=ev.case_id),ev)==(real_id,)


def test_predict_contains_timeout_and_writes_full_baseline(tmp_path,policy,resolver,monkeypatch):
    from code.intent import IntentClassifier
    observations=[obs(record_type='USER_PROFILE',result='FOUND')]
    p=harness(policy,resolver,observations)
    p.classifier=IntentClassifier()
    class Agent:
        def investigate(self,*args): raise TimeoutError('injected live timeout')
    p.agent=Agent()
    request=dict(case_id='synthetic',email='new@example.com',audit_at='2026-06-01T00:00:00Z',request_text='Delete my account.')
    ev=policy.evaluate_request(request,p.reconstructor,classifier=p.classifier)
    result=p.predict([request])
    assert result[0][1]==build_plan(ev)
    assert len(result[0][1].steps)==3
    p.write_output(tmp_path/'predictions.csv',result)
    assert p.investigation_outcomes['synthetic']['outcome']=='baseline_fallback'
