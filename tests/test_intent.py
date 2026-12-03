from __future__ import annotations

import json
from pathlib import Path

import pytest

from code.intent import (
    CLASSIFIER_VERSION,
    DELETE,
    NOT_DELETE,
    PROMPT_VERSION,
    UNCERTAIN,
    IntentClassifier,
    classify_deletion_intent,
    normalize_request_text,
)
from code.intent_cache import IntentCache, stable_cache_key
from code.intent_provider import (
    IntentProviderError,
    OpenAIIntentProvider,
    ProviderResponse,
)
from code.intent_usage import IntentUsageTracker


@pytest.mark.parametrize(
    "text",
    [
        "Delete my account permanently.",
        "मेरा खाता स्थायी रूप से हटा दें।",
        "எனது கணக்கை நிரந்தரமாக நீக்கவும்.",
        "이 계정을 영구 삭제해 주세요.",
        "このアカウントの完全な削除を依頼します。",
        "永久删除我的账户。",
        "احذف حسابي نهائيا.",
        "Elimina mi cuenta permanentemente.",
        "Solicito a exclusão permanente da minha conta.",
        "Je demande la suppression définitive de mon compte.",
        "Löschen Sie mein Konto dauerhaft.",
        "Please मेरा खाता delete कर दें permanently.",
    ],
)
def test_explicit_deletion_across_languages(text: str) -> None:
    result = classify_deletion_intent(text)
    assert result.intent == DELETE
    assert result.method == "deterministic_delete"
    assert result.original_text == text


@pytest.mark.parametrize(
    "text",
    [
        "Show me the personal data you hold about me.",
        "Export my account information in a portable format.",
        "Correct the email address on my account.",
        "Please stop promotional emails.",
        "Turn off notifications for my account.",
        "How do I delete my account?",
        "Do not delete my account.",
        "I want to deactivate notifications, not delete my account.",
        'The phrase "delete my account" appears in your policy; what does it mean?',
        "If I delete my account, what will happen?",
        "I previously asked for deletion, but now I only want a copy of my data.",
    ],
)
def test_clear_non_deletion_intents(text: str) -> None:
    assert classify_deletion_intent(text).intent == NOT_DELETE


def test_mixed_access_and_deletion_is_delete() -> None:
    result = classify_deletion_intent(
        "Send me my data, then permanently delete my account."
    )
    assert result.intent == DELETE


def test_deletion_with_legal_retention_is_delete() -> None:
    result = classify_deletion_intent(
        "Delete my profile, but retain the legally required transaction records."
    )
    assert result.intent == DELETE


def test_genuine_contradiction_is_uncertain() -> None:
    result = classify_deletion_intent(
        "Delete my account now, but do not delete my account."
    )
    assert result.intent == UNCERTAIN
    assert result.method == "deterministic_contradiction"


@pytest.mark.parametrize("text", ["", " \t\n", None])
def test_empty_or_non_text_is_uncertain(text) -> None:
    assert classify_deletion_intent(text).intent == UNCERTAIN


def test_unicode_and_whitespace_normalization_is_repeatable() -> None:
    first = classify_deletion_intent("  Ｄｅｌｅｔｅ   my account！ ")
    second = classify_deletion_intent("Ｄｅｌｅｔｅ my account!")
    assert first.intent == second.intent == DELETE
    assert first.normalized_text == second.normalized_text
    assert first.request_hash == second.request_hash


def test_unrecognized_language_without_provider_is_uncertain(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    result = classify_deletion_intent("Nire kontuarekin zer egin dezaket?")
    assert result.intent == UNCERTAIN
    assert result.method == "llm_unavailable"


class FakeProvider:
    provider_id = "test-provider"

    def __init__(self, payload=None, *, model_id="test-model", failure=None):
        self.model_id = model_id
        self.payload = payload or {
            "intent": "DELETE",
            "language": "eu",
            "rationale": "Explicit deletion request.",
            "confidence": 0.9,
        }
        self.failure = failure
        self.calls = 0

    def settings_for_cache(self):
        return {"temperature": 0, "schema": "v1"}

    def classify(self, request_text, prompt):
        self.calls += 1
        if self.failure:
            raise self.failure
        return ProviderResponse(self.payload, 10, 5, 15, 0.001)


def test_llm_fallback_validates_and_records_usage() -> None:
    provider = FakeProvider()
    tracker = IntentUsageTracker()
    result = IntentClassifier(provider=provider, usage_tracker=tracker).classify(
        "Nire kontua behin betiko ezabatu nahi dut."
    )
    assert result.intent == DELETE
    assert result.method == "llm"
    assert provider.calls == 1
    summary = tracker.summary()
    assert summary["model_calls"] == 1
    assert summary["total_tokens"] == 15
    assert summary["estimated_cost_usd"] == pytest.approx(0.001)


@pytest.mark.parametrize(
    "payload",
    [
        {"intent": "MAYBE", "language": "en", "rationale": "x", "confidence": 0.5},
        {"intent": "DELETE", "language": "en", "rationale": "x"},
        {"intent": "DELETE", "language": "en", "rationale": "x", "confidence": 2},
        "not-an-object",
    ],
)
def test_malformed_provider_response_fails_safe(payload) -> None:
    result = IntentClassifier(provider=FakeProvider(payload=payload)).classify(
        "Ambiguous provider-bound text xyz."
    )
    assert result.intent == UNCERTAIN
    assert result.method == "llm_error"


def test_provider_timeout_fails_safe() -> None:
    provider = FakeProvider(failure=TimeoutError("timed out"))
    result = IntentClassifier(provider=provider).classify("Unclear text xyz.")
    assert result.intent == UNCERTAIN
    assert result.method == "llm_error"


def test_missing_api_credentials_fail_safe() -> None:
    provider = OpenAIIntentProvider(api_key=None, max_retries=0)
    result = IntentClassifier(provider=provider).classify("Unclear text xyz.")
    assert result.intent == UNCERTAIN
    assert result.method == "llm_error"


def test_production_provider_parses_responses_api_payload(monkeypatch) -> None:
    captured = {}

    class HttpResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(
                {
                    "output": [
                        {
                            "type": "message",
                            "content": [
                                {
                                    "type": "output_text",
                                    "text": json.dumps(
                                        {
                                            "intent": "DELETE",
                                            "language": "eu",
                                            "rationale": "Explicit erasure request.",
                                            "confidence": 0.91,
                                        }
                                    ),
                                }
                            ],
                        }
                    ],
                    "usage": {"input_tokens": 12, "output_tokens": 8, "total_tokens": 20},
                }
            ).encode()

    def fake_urlopen(request, timeout):
        captured["body"] = json.loads(request.data.decode())
        captured["timeout"] = timeout
        return HttpResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = OpenAIIntentProvider(api_key="test-only", model="test-model")
    response = provider.classify("provider-bound text", "system prompt")
    assert response.payload["intent"] == DELETE
    assert response.total_tokens == 20
    assert captured["body"]["text"]["format"]["strict"] is True
    assert captured["body"]["model"] == "test-model"


def test_cache_reuse_avoids_second_provider_call(tmp_path: Path) -> None:
    provider = FakeProvider()
    cache = IntentCache(tmp_path / "intent.sqlite3")
    tracker = IntentUsageTracker()
    classifier = IntentClassifier(provider=provider, cache=cache, usage_tracker=tracker)
    first = classifier.classify("Unclear text xyz.")
    second = classifier.classify("Unclear text xyz.")
    assert first.method == "llm"
    assert second.method == "llm_cache"
    assert provider.calls == 1
    assert tracker.summary()["cache_hits"] == 1


def test_cache_key_changes_with_prompt_model_and_classifier_version() -> None:
    base = dict(
        normalized_text="same text",
        classifier_version=CLASSIFIER_VERSION,
        prompt_version=PROMPT_VERSION,
        provider="provider",
        model="model-a",
        settings={"temperature": 0},
    )
    original = stable_cache_key(**base)
    assert original != stable_cache_key(**{**base, "model": "model-b"})
    assert original != stable_cache_key(**{**base, "prompt_version": "prompt-v2"})
    assert original != stable_cache_key(**{**base, "classifier_version": "3"})


def test_deterministic_repeatability() -> None:
    text = "Please permanently erase my personal data."
    results = [classify_deletion_intent(text) for _ in range(10)]
    assert all(result == results[0] for result in results)


@pytest.mark.parametrize(
    "text",
    [
        "My account page is gone, but my old profile still appears when I search for it. Can you remove that search result too?",
        "I changed the email on this account before deleting it. Please check that nothing tied to the old address was left behind, even in systems that do not display the email.",
        "The privacy page still says my request failed. Please inspect the actual systems and tell me whether the account and identifiable analytics data have already been removed.",
        "I no longer need this account. Please remove my name and contact details, but keeping an internal deleted-account reference is fine if other required records still depend on it.",
    ],
)
def test_deletion_followup_and_residual_data_requests_are_delete(text: str) -> None:
    assert classify_deletion_intent(text).intent == DELETE


@pytest.mark.parametrize(
    "text",
    [
        "Remove my profile from marketing lists only.",
        "Deactivate my account temporarily.",
        "Suspend my account while I travel.",
        "I do not want my account deleted. Stop marketing emails instead.",
    ],
)
def test_scoped_removal_and_deactivation_do_not_authorize_deletion(text: str) -> None:
    assert classify_deletion_intent(text).intent == NOT_DELETE


def test_deactivation_combined_with_explicit_deletion_is_delete() -> None:
    result = classify_deletion_intent(
        "Deactivate my account temporarily, then permanently delete my personal data."
    )
    assert result.intent == DELETE


@pytest.mark.parametrize(
    "text",
    [
        "My account was deleted last year. Please export my invoices.",
        "The documentation says an account is deleted after 30 days. Is that true?",
        "If the account is deleted, can I create another one?",
    ],
)
def test_historical_or_descriptive_deletion_language_is_not_authorization(
    text: str, monkeypatch
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert classify_deletion_intent(text).intent != DELETE


def test_production_provider_selection_cannot_select_mock_from_configuration(
    monkeypatch,
) -> None:
    monkeypatch.setenv("INTENT_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert OpenAIIntentProvider.from_env(required=False) is None
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    provider = OpenAIIntentProvider.from_env(required=False)
    assert isinstance(provider, OpenAIIntentProvider)
    assert provider.provider_id == "openai"

