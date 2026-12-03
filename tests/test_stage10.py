from dataclasses import replace
from types import SimpleNamespace
import json
import pytest
from code.ollama import OllamaClient
from code.investigation import LegacyInvestigationAgent as InvestigationAgent, ReadOnlyTools, apply_citations
from code.planner.steps import build_plan
from code.planner.validator import validate_plan
from code.evidence.common import parse_time
from test_policy import resolver, policy, obs, evaluate, CUTOFF


@pytest.mark.parametrize("url", ["https://api.openai.com", "http://example.com", "http://127.0.0.1@evil.test", "http://localhost:11434/path", "https://localhost:11434", "http://localhost:11434?x=1"])
def test_no_cloud_or_endpoint_rewrite(url):
    with pytest.raises(ValueError):
        OllamaClient(base_url=url)


def test_explicit_qwen_template_and_local_tool_response(monkeypatch):
    client = OllamaClient()
    captured = []
    def request(path, body):
        captured.append((path,body))
        return dict(response='<tool_call>{"name":"identity","arguments":{}}</tool_call>',prompt_eval_count=9,eval_count=4)
    monkeypatch.setattr(client,"request",request)
    result = client.chat([dict(role="system",content="Investigate"),dict(role="user",content="Request")])
    assert result["tool_calls"][0]["function"]["name"] == "identity"
    assert captured[0][0] == "/api/generate"
    assert captured[0][1]["raw"] is True
    assert "<|im_start|>user\nRequest<|im_end|>" in captured[0][1]["prompt"]
    assert captured[0][1]["prompt"].endswith("<think>\n\n</think>\n\n")
    assert client.events[0]["input_tokens"] == 9


def test_forged_citation_rejected_even_when_schema_valid(policy,resolver):
    ev = evaluate(policy,resolver,[obs(record_type="USER_PROFILE",result="FOUND")])
    with pytest.raises(ValueError,match="admissible"):
        apply_citations(ev,{1:"unrelated_valid_id"})
    with pytest.raises(ValueError,match="Unknown"):
        apply_citations(ev,{999:"proof_1"})
    with pytest.raises(ValueError,match="admissible"):
        apply_citations(ev,{2:"proof_1"})  # future remediation cannot cite past proof
    accepted=apply_citations(ev,{1:"proof_1"})
    validate_plan(accepted, valid_evidence_ids={"proof_1"},evaluation=ev,citation_choices={1:"proof_1"})


def test_no_tool_can_mutate_or_choose_cutoff(policy,resolver):
    ev=evaluate(policy,resolver,[])
    tools=ReadOnlyTools(SimpleNamespace(),{},ev)
    for name,args in [("delete_record",{}),("identity",{"audit_at":"2099-01-01"}),("evidence",{"path":"/secrets"})]:
        with pytest.raises(ValueError):
            tools.invoke(name,args)


def test_model_directs_tool_order_and_cannot_skip_investigation(monkeypatch,policy,resolver):
    ev=evaluate(policy,resolver,[obs(record_type="USER_PROFILE",result="FOUND")])
    plan=build_plan(ev)
    sequence=[("finish",dict(deletion_status=plan.deletion_status,citations=[],summary="Too soon")),
        ("evidence",{"resource_id":"chosen-by-model"}),("identity",{}),("policy",{}),("temporal",{}),
        ("finish",dict(deletion_status=plan.deletion_status,citations=[],summary="Reviewed raw evidence and obligations"))]
    invoked=[]
    def invoke(self,name,args):
        invoked.append((name,args)); return {"result":"grounded"}
    monkeypatch.setattr(ReadOnlyTools,"invoke",invoke)
    class Client:
        def chat(self,messages,**kwargs):
            name,args=sequence.pop(0)
            return dict(role="assistant",content="",tool_calls=[dict(function=dict(name=name,arguments=args))])
    pipeline=SimpleNamespace(investigation_traces={})
    result,choices=InvestigationAgent(Client()).investigate(pipeline,{"case_id":ev.case_id},ev)
    assert result==plan and choices=={}
    assert invoked[0]==("evidence",{"resource_id":"chosen-by-model"})
    assert "error" in pipeline.investigation_traces[ev.case_id][0]["result"]


def test_exhaustion_never_silently_becomes_baseline(policy,resolver):
    ev=evaluate(policy,resolver,[])
    class Client:
        def chat(self,*args,**kwargs): return dict(role="assistant",content="No tool call")
    with pytest.raises(ValueError,match="budget"):
        InvestigationAgent(Client(),max_rounds=2).investigate(SimpleNamespace(investigation_traces={}),{"case_id":ev.case_id},ev)


def test_model_can_choose_a_different_grounded_citation(policy,resolver):
    a=obs(record_type="USER_PROFILE",result="FOUND")
    b=replace(a,evidence_id="alternate_proof",observation_id="alternate_observation")
    ev=evaluate(policy,resolver,[a,b])
    from code.investigation import allowed_citations
    plan=build_plan(ev)
    alternatives=allowed_citations(ev,plan.steps[0])
    assert {"proof_1","alternate_proof"} <= alternatives
    selected=next(x for x in alternatives if x!=plan.steps[0]["evidence_id"])
    changed=apply_citations(ev,{1:selected})
    assert changed.steps!=plan.steps and changed.steps[0]["evidence_id"]==selected
    validate_plan(changed,valid_evidence_ids=alternatives,evaluation=ev,citation_choices={1:selected})
    with pytest.raises(ValueError,match="mismatch"):
        validate_plan(changed,valid_evidence_ids=alternatives,evaluation=ev)


def test_post_cutoff_and_unrelated_proofs_cannot_be_selected(policy,resolver):
    a=obs(record_type="USER_PROFILE",result="FOUND")
    later=replace(a,evidence_id="late",observation_id="late_observation",captured_at=parse_time("2027-01-01T00:00:00Z"))
    unrelated=replace(a,evidence_id="other",observation_id="other_observation",resource_id="different_resource")
    ev=evaluate(policy,resolver,[a,later,unrelated])
    plan=build_plan(ev)
    target=next(s["step_no"] for s in plan.steps if s["phase"]=="FINDING" and s["resource_id"]=="account_X")
    for evidence_id in ["late","other"]:
        with pytest.raises(ValueError,match="admissible"):
            apply_citations(ev,{target:evidence_id})


def test_absent_replica_cannot_prove_a_present_record_finding(policy,resolver):
    a=obs(replica="primary",record_type="USER_PROFILE",result="NOT_FOUND")
    b=replace(obs(replica="regional",record_type="USER_PROFILE",result="FOUND"),
              evidence_id="present_replica",observation_id="present_replica_observation")
    ev=evaluate(policy,resolver,[a,b])
    from code.investigation import allowed_citations
    finding=next(s for s in build_plan(ev).steps if s["phase"]=="FINDING")
    assert "proof_1" not in allowed_citations(ev,finding)
    assert "present_replica" in allowed_citations(ev,finding)


def test_empty_plan_blocks_citation_hallucination_in_schema_and_supports_batches(monkeypatch,policy,resolver):
    ev=evaluate(policy,resolver,[])
    monkeypatch.setattr(ReadOnlyTools,"invoke",lambda self,name,args:{"result":"grounded"})
    class Client:
        count=0
        def chat(self,messages,*,tools):
            self.count+=1
            citations=tools[-1]["function"]["parameters"]["properties"]["citations"]
            assert citations["maxItems"]==0
            if self.count==1:
                calls=[dict(function=dict(name=n,arguments={})) for n in ["identity","policy","evidence","temporal"]]
            else:
                calls=[dict(function=dict(name="finish",arguments=dict(deletion_status="INCOMPLETE",citations=[],summary="No scoped evidence; completion unestablished")))]
            return dict(role="assistant",content="",tool_calls=calls)
    client=Client()
    pipeline=SimpleNamespace(investigation_traces={})
    result,_=InvestigationAgent(client,max_rounds=2).investigate(pipeline,{"case_id":ev.case_id},ev)
    assert result.deletion_status=="INCOMPLETE" and client.count==2
    assert len(pipeline.investigation_traces[ev.case_id])==5
