from types import SimpleNamespace
import json
import pytest
from langchain_core.messages import AIMessage, HumanMessage

from code.evidence.visual_fallback import VisualFallback
from code.intent import IntentClassifier
from code.intent_cache import IntentCache
from code.intent_usage import IntentUsageTracker
from code.investigation import InvestigationAgent, ReadOnlyTools, build_langchain_tools
from code.langchain_llm import (
    DEFAULT_OLLAMA_MODEL,
    LangChainIntentProvider,
    LangChainOllamaClient,
    LangChainVisualProvider,
    build_chat_ollama,
)
from test_policy import evaluate, obs, policy, resolver


@pytest.mark.parametrize(
    "url",
    [
        "https://api.openai.com",
        "http://example.com",
        "http://127.0.0.1@evil.test",
        "http://localhost:11434/path",
        "https://localhost:11434",
    ],
)
def test_langchain_rejects_non_loopback_urls(url):
    with pytest.raises(ValueError):
        build_chat_ollama(base_url=url)


def test_langchain_pins_qwen3_vl_2b():
    llm = build_chat_ollama()
    assert llm.model == DEFAULT_OLLAMA_MODEL
    with pytest.raises(ValueError):
        build_chat_ollama(model="llama3:8b")


def test_langchain_intent_provider_integrates_with_classifier(tmp_path):
    provider = LangChainIntentProvider()

    class FakeLLM:
        def invoke(self, messages):
            return AIMessage(
                content=json.dumps(
                    {
                        "intent": "DELETE",
                        "language": "fr",
                        "rationale": "Explicit deletion request in French.",
                        "confidence": 0.94,
                    }
                ),
                usage_metadata={"input_tokens": 25, "output_tokens": 18, "total_tokens": 43},
            )

    provider.llm = FakeLLM()
    tracker = IntentUsageTracker()
    classifier = IntentClassifier(
        provider=provider,
        cache=IntentCache(tmp_path / "intent.sqlite3"),
        usage_tracker=tracker,
    )
    # Representative/ambiguous phrase that falls through deterministic rules to the LLM
    result = classifier.classify("Please process this on behalf of my colleague's account.")
    assert result.intent == "DELETE"
    assert result.method == "llm"


def test_langchain_intent_provider_direct_classify():
    provider = LangChainIntentProvider()

    class FakeLLM:
        def invoke(self, messages):
            assert len(messages) == 2
            return AIMessage(
                content=json.dumps(
                    {
                        "intent": "NOT_DELETE",
                        "language": "en",
                        "rationale": "Only asking a question.",
                        "confidence": 0.9,
                    }
                ),
                usage_metadata={"input_tokens": 12, "output_tokens": 10, "total_tokens": 22},
            )

    provider.llm = FakeLLM()
    resp = provider.classify("What happens if I close my account?", "Classify intent")
    assert resp.payload["intent"] == "NOT_DELETE"
    assert resp.input_tokens == 12
    assert resp.output_tokens == 10
    assert resp.total_tokens == 22


def test_langchain_visual_provider_with_visual_fallback(tmp_path):
    provider = LangChainVisualProvider()
    captured = []

    class FakeLLM:
        def invoke(self, messages):
            captured.append(messages)
            return AIMessage(
                content=json.dumps(
                    {
                        "regions": [{"text": "user_001", "bbox": [10, 20, 100, 40], "confidence": 0.95}],
                        "limitations": [],
                    }
                ),
                usage_metadata={"input_tokens": 100, "output_tokens": 20, "total_tokens": 120},
            )

    provider.llm = FakeLLM()
    tracker = IntentUsageTracker()
    fallback = VisualFallback(provider, cache=IntentCache(tmp_path / "visual.sqlite3"), usage=tracker)
    regions, limitations = fallback.extract(b"\x89PNG\r\n\x1a\nfake-png-bytes")
    assert len(regions) == 1
    assert regions[0].text == "user_001"
    assert limitations == []
    assert isinstance(captured[0][0], HumanMessage)
    assert any(part.get("type") == "image_url" for part in captured[0][0].content)


def test_langchain_ollama_client_tool_calling_with_investigation_agent(policy, resolver, monkeypatch):
    ev = evaluate(policy, resolver, [obs(record_type="USER_PROFILE", result="FOUND")])
    client = LangChainOllamaClient()

    responses = [
        AIMessage(
            content="",
            tool_calls=[{"name": "evidence", "args": {"resource_id": "res_1"}, "id": "call_1", "type": "tool_call"}],
            usage_metadata={"input_tokens": 30, "output_tokens": 10, "total_tokens": 40},
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "finish",
                    "args": {"observation_ids": [], "summary": "Verified baseline findings."},
                    "id": "call_2",
                    "type": "tool_call",
                }
            ],
            usage_metadata={"input_tokens": 40, "output_tokens": 12, "total_tokens": 52},
        ),
    ]

    class FakeBoundLLM:
        def invoke(self, messages):
            return responses.pop(0)

    class FakeToolLLM:
        def bind_tools(self, tools):
            return FakeBoundLLM()

    client.llm = FakeToolLLM()
    monkeypatch.setattr(ReadOnlyTools, "invoke", lambda self, name, args: {"items": []})

    pipeline = SimpleNamespace(investigation_traces={})
    agent = InvestigationAgent(client, max_rounds=3, max_tool_calls=4)
    selected = agent.investigate(pipeline, {"case_id": ev.case_id}, ev)
    assert selected == ()
    assert len(client.events) == 2
    assert client.events[0]["input_tokens"] == 30


def test_build_langchain_tools_wraps_readonly_tools(policy, resolver):
    ev = evaluate(policy, resolver, [obs(record_type="USER_PROFILE", result="FOUND")])
    ro = ReadOnlyTools(SimpleNamespace(policy=policy), {}, ev)
    lc_tools = build_langchain_tools(ro)
    names = [t.name for t in lc_tools]
    assert names == ["identity", "evidence", "temporal", "policy"]
    policy_tool = next(t for t in lc_tools if t.name == "policy")
    out = policy_tool.invoke({})
    assert "status" in out and "findings" in out
