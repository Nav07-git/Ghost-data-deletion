"""Language-agnostic deletion-intent classifier.

The deterministic layer is deliberately conservative. Text not conclusively
handled there is sent to a configured multilingual provider or returned as
UNCERTAIN. This module performs no identity or compliance evaluation.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

try:
    from .intent_cache import IntentCache, stable_cache_key
    from .intent_provider import (
        IntentModelProvider,
        IntentProviderError,
        OpenAIIntentProvider,
    )
    from .intent_usage import IntentUsageTracker, UsageEvent, utc_now
except ImportError:  # Allows `python code/intent.py` from the repository root.
    from intent_cache import IntentCache, stable_cache_key
    from intent_provider import (  # type: ignore
        IntentModelProvider,
        IntentProviderError,
        OpenAIIntentProvider,
    )
    from intent_usage import IntentUsageTracker, UsageEvent, utc_now  # type: ignore


DELETE = "DELETE"
NOT_DELETE = "NOT_DELETE"
UNCERTAIN = "UNCERTAIN"
ALLOWED_INTENTS = frozenset({DELETE, NOT_DELETE, UNCERTAIN})
CLASSIFIER_VERSION = "2.2.0"
PROMPT_VERSION = "intent-prompt-2026-10-v1"


@dataclass(frozen=True)
class IntentResult:
    intent: str
    method: str
    language: str | None
    rationale: str
    confidence: float | None
    original_text: str
    normalized_text: str
    request_hash: str


MODEL_PROMPT = """You classify whether a user's text authorizes deletion.
Interpret the original text directly in any language, including code-switching.

DELETE: the user clearly authorizes account deletion, permanent erasure of
personal data, or removal of personal information associated with them. A clear
deletion instruction remains DELETE when combined with access/export/correction,
or when legally required records may be retained.

NOT_DELETE: access, portability/export, correction, marketing opt-out,
notification preferences, general privacy/deletion-procedure inquiries, or an
explicit instruction rejecting/withdrawing deletion, with no current deletion
authorization.

UNCERTAIN: contradictory current instructions, ambiguous references, unclear
authorization, insufficient context, or text you cannot reliably interpret.

Do not infer intent from metadata. Do not invent facts. Mentioning or quoting a
word meaning delete is not authorization. Return only the required JSON object."""


# Compact high-precision phrases, not a language allowlist. Other languages fall
# through to the multilingual provider rather than being rejected.
_POSITIVE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (language, re.compile(pattern, re.IGNORECASE))
    for language, pattern in (
        ("en", r"\b(?:delete|erase)\s+(?:this\s+|my\s+|the\s+)?(?:account|profile|personal\s+(?:data|information))\b"),
        ("en", r"\b(?:i am|i['’]?m)\s+deleting\s+my\s+account\b"),
        ("en", r"\b(?:close|remove)\s+(?:this\s+|my\s+|the\s+)?(?:account|profile)\b"),
        ("en", r"\b(?:want|would like|need)\b.{0,45}\baccount\b.{0,65}\b(?:permanently\s+)?(?:deleted|erased)\b"),
        ("en", r"\baccount\b.{0,55}\bwould like (?:it\s+)?(?:permanently\s+)?(?:deleted|erased)\b"),
        ("en", r"\bremove\s+(?:all\s+)?(?:personal\s+)?(?:data|information|details)\s+(?:associated|linked|connected)\s+with\b"),
        ("en", r"\b(?:delete|remove)\s+(?:any\s+|all\s+|the\s+|this\s+|that\s+|my\s+)?(?:remaining\s+|old\s+)?(?:copy|copies|records?|search result|export file|archive|traces?|name|contact details)\b"),
        ("en", r"\b(?:personal details|direct identifiers|contact details).{0,80}\bremove\s+(?:the\s+)?rest\b"),
        ("en", r"\brequest(?:ing)?\s+(?:the\s+)?(?:permanent\s+)?(?:deletion|erasure)\b"),
        ("en", r"\brequest\s+for\s+(?:permanent\s+)?account\s+deletion\b"),
        ("en", r"\baccount[- ]deletion request\b|\b(?:begin|start|continue|process)\s+(?:the\s+)?deletion process\b"),
        ("en", r"\b(?:verify|check|confirm|audit|tell me whether).{0,45}\b(?:account|profile).{0,30}\b(?:deleted|removed|gone|closed)\b"),
        ("en", r"\b(?:inspect|investigate|check).{0,45}\b(?:actual systems|records?|copies|identifiable).{0,50}\b(?:removed|gone|left|deletion)\b"),
        ("en", r"\b(?:finish|complete)\s+(?:the\s+)?deletion\b"),
        ("mul", r"(?:account|profile|खाता|கணக்கு|계정|アカウント|账户|帳戶|حساب|cuenta|conta|compte|konto).{0,20}\bdelete\b|\bdelete\b.{0,20}(?:account|profile|खाता|கணக்கு|계정|アカウント|账户|帳戶|حساب|cuenta|conta|compte|konto)"),
        ("hi", r"(?:मेरा|मेरे)\s+(?:खाता|व्यक्तिगत डेटा).{0,20}(?:हटा|मिटा|नष्ट).{0,10}(?:दें|करें)"),
        ("ta", r"(?:என்|எனது).{0,20}(?:கணக்கை|தனிப்பட்ட தரவை).{0,20}(?:நீக்க|அழிக்க)"),
        ("ko", r"(?:계정|개인\s*정보|개인\s*데이터).{0,20}(?:영구\s*)?삭제(?:를\s*요청|해\s*주세요|해주세요)?"),
        ("ja", r"(?:アカウント|個人(?:情報|データ)).{0,20}(?:完全な|永久)?削除(?:を依頼|してください|をお願いします)?"),
        ("zh", r"(?:永久)?(?:删除|刪除|清除).{0,15}(?:我的|本人)?(?:账户|帳戶|账号|帳號|个人信息|個人資料|个人数据)"),
        ("ar", r"(?:احذف|حذف|امسح|إزالة).{0,20}(?:حسابي|الحساب|بياناتي الشخصية|معلوماتي الشخصية)"),
        ("es", r"(?:elimin(?:a|ar|ación)|borr(?:a|ar)).{0,25}(?:mi\s+)?(?:cuenta|datos personales|información personal)"),
        ("pt", r"(?:exclu(?:a|ir|são)|apag(?:ar|ue)).{0,25}(?:minha\s+)?(?:conta|dados pessoais|informações pessoais)"),
        ("fr", r"(?:suppression|supprim(?:er|ez)|effac(?:er|ez)).{0,25}(?:mon\s+|mes\s+|la\s+|de\s+mon\s+)?(?:compte|données personnelles|informations personnelles)"),
        ("de", r"(?:lösch(?:e|en|t)|entfern(?:e|en|t)).{0,25}(?:mein(?:e|en)?\s+)?(?:konto|personenbezogenen daten|persönlichen daten)"),
    )
)

_NEGATED_DELETE_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(?:do not|don't|dont|never|please don't)\s+(?:delete|erase|close|remove)\s+(?:my\s+|the\s+)?(?:account|profile|data|information)\b",
        r"\bnot\s+(?:delete|erase|close|remove)\s+(?:my\s+|the\s+)?(?:account|profile|data|information)\b",
        r"\b(?:do not|don't|dont)\s+want\s+(?:my\s+|the\s+)?(?:account|profile|it)\s+(?:deleted|erased|removed|closed)\b",
        r"\b(?:not|isn't|is not)\s+(?:asking|a request)\s+(?:for|to)\s+(?:deletion|delete|erase)",
        r"\bwithout\s+(?:deleting|removing|erasing)\b",
        r"\b(?:keep|leave)\s+(?:my\s+|the\s+)?(?:account|profile|records?|data).{0,25}(?:active|intact|in place|as it is)\b",
        r"\b(?:please\s+)?keep\s+(?:my\s+|the\s+)?(?:account|profile)(?:\s+open)?(?:[.!]|$)",
        r"\bi still (?:need|use|want)\s+(?:my\s+|the\s+)?account\b",
        r"삭제하지\s*마|削除しない|削除しないで|不要删除|不要刪除|لا\s+(?:تحذف|تمسح)",
        r"(?:no|não|ne|nicht)\s+(?:elimine|eliminar|exclua|excluir|supprimez|supprimer|löschen).{0,20}(?:cuenta|conta|compte|konto)?",
    )
)

_WITHDRAWAL_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(?:withdraw|cancel|revoke)\s+(?:my\s+|the\s+)?(?:deletion|erasure)\s+request\b",
        r"\bpreviously asked for deletion.{0,40}\b(?:but|however)\b.{0,30}\b(?:now|only)\b",
        r"\bchanged my mind.{0,30}(?:delete|deletion|erase)",
    )
)

_PROCEDURAL_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(?:how|where)\s+(?:do|can|could|would)\s+i\s+(?:delete|erase|close)\b",
        r"\bwhat (?:would|will) happen if i (?:delete|erase|close)\b",
        r"\bif i (?:delete|erase|close).{0,40}\bwhat (?:would|will) happen\b",
        r"\b(?:thinking about|considering|might|may)\s+(?:deleting|delete|erasing|closing)\b",
        r"\b(?:deletion|erasure)\s+(?:policy|procedure|process)\??$",
    )
)

_QUOTED_DISCUSSION_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"[\"“'](?:delete|erase|close|remove)\s+(?:my\s+)?(?:account|profile)[\"”'].{0,50}\b(?:phrase|wording|mean|example|policy)\b",
        r"\b(?:phrase|words?|message)\s+[\"“'](?:delete|erase|close|remove).{0,35}[\"”']",
    )
)

_NON_DELETE_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(?:show|tell|send)\s+me\s+(?:a copy of\s+)?(?:my|the)\s+(?:personal\s+)?(?:data|information)\b",
        r"\b(?:access|download|export|portable format|data portability|copy of)\b",
        r"\b(?:correct|update|change|replace|misspelled|out of date)\b.{0,50}\b(?:name|surname|email|address|phone|mobile|profile|account)\b",
        r"\b(?:stop|turn off|deactivate|unsubscribe|opt(?: me)? out|remove me from)\b.{0,35}\b(?:marketing|promotional|emails?|notifications?|mailing lists?)\b",
        r"\b(?:reset|recover|unlock)\b.{0,25}\b(?:login|password|account|access)\b",
        r"\bwhat personal information (?:do you|you) hold\b",
    )
)

_SCOPED_NON_DELETE_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bremove\s+(?:me|my\s+(?:profile|account))\s+from\s+(?:the\s+)?(?:marketing|promotional|mailing)\s+(?:lists?|emails?)\s+only\b",
        r"\b(?:deactivate|disable|suspend)\s+(?:my\s+|the\s+)?account\b(?:.{0,30}\btemporarily\b)?",
    )
)

_PRIOR_DELETION_CONTEXT_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(?:account|profile)\s+(?:page\s+|itself\s+)?is\s+(?:already\s+)?gone\b",
        r"\bbefore\s+deleting\s+(?:it|the account|my account)\b",
        r"\b(?:privacy|deletion)\s+(?:page|request|workflow).{0,35}\b(?:failed|complete|completed)\b",
        r"\b(?:was told|received confirmation).{0,35}\b(?:deletion|account).{0,20}\b(?:complete|completed|deleted)\b",
    )
)

_DELETION_FOLLOWUP_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(?:remove|delete).{0,35}\b(?:search result|copy|records?|export|traces?|personal details)\b",
        r"\bcheck\s+that\s+nothing.{0,70}\b(?:left|left behind|remains?)\b",
        r"\b(?:inspect|check|verify).{0,60}\b(?:systems?|account|profile|analytics|data).{0,60}\b(?:removed|deleted|gone|left|remains?)\b",
        r"\b(?:finish|complete)\s+(?:the\s+)?deletion\b",
    )
)


def normalize_request_text(request_text: str) -> str:
    if not isinstance(request_text, str):
        raise TypeError("request_text must be a string")
    normalized = unicodedata.normalize("NFKC", request_text)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized.casefold()


def request_hash(normalized_text: str) -> str:
    return hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()


class IntentClassifier:
    def __init__(
        self,
        *,
        provider: IntentModelProvider | None = None,
        cache: IntentCache | None = None,
        usage_tracker: IntentUsageTracker | None = None,
    ) -> None:
        self.provider = provider
        self.cache = cache
        self.usage = usage_tracker or IntentUsageTracker()

    def classify(self, request_text: str) -> IntentResult:
        original = request_text if isinstance(request_text, str) else ""
        try:
            normalized = normalize_request_text(request_text)
        except TypeError:
            normalized = ""
        digest = request_hash(normalized)
        if not normalized:
            return self._finish(
                IntentResult(
                    UNCERTAIN,
                    "input_validation",
                    None,
                    "The request is empty or is not a text string.",
                    None,
                    original,
                    normalized,
                    digest,
                )
            )

        deterministic = _deterministic_classification(original, normalized, digest)
        if deterministic is not None:
            return self._finish(deterministic)
        if self.provider is None:
            return self._finish(
                IntentResult(
                    UNCERTAIN,
                    "llm_unavailable",
                    None,
                    "Deterministic rules were inconclusive and no production multilingual provider is configured.",
                    None,
                    original,
                    normalized,
                    digest,
                )
            )
        return self._classify_with_provider(original, normalized, digest)

    def _classify_with_provider(
        self, original: str, normalized: str, digest: str
    ) -> IntentResult:
        provider = self.provider
        assert provider is not None
        key = stable_cache_key(
            normalized_text=normalized,
            classifier_version=CLASSIFIER_VERSION,
            prompt_version=PROMPT_VERSION,
            provider=provider.provider_id,
            model=provider.model_id,
            settings=provider.settings_for_cache(),
        )
        if self.cache:
            cached = self.cache.get(key)
            validated = _validate_model_payload(cached) if cached else None
            if validated:
                result = _result_from_model(
                    validated, original, normalized, digest, method="llm_cache"
                )
                self.usage.record_event(
                    UsageEvent(
                        utc_now(),
                        provider.provider_id,
                        provider.model_id,
                        digest,
                        None,
                        None,
                        None,
                        0.0,
                        None,
                        "success",
                        True,
                    )
                )
                return self._finish(result)

        started = time.perf_counter()
        response = None
        try:
            response = provider.classify(original, MODEL_PROMPT)
            payload = _validate_model_payload(response.payload)
            if payload is None:
                raise IntentProviderError("Provider response failed schema validation")
            latency_ms = (time.perf_counter() - started) * 1000
            self.usage.record_event(
                UsageEvent(
                    utc_now(),
                    provider.provider_id,
                    provider.model_id,
                    digest,
                    response.input_tokens,
                    response.output_tokens,
                    response.total_tokens,
                    latency_ms,
                    response.estimated_cost_usd,
                    "success",
                    False,
                    None,
                    response.input_price_per_million_usd,
                    response.output_price_per_million_usd,
                    response.pricing_effective_date,
                )
            )
            if self.cache:
                self.cache.put(key, payload, utc_now())
            return self._finish(
                _result_from_model(payload, original, normalized, digest, method="llm")
            )
        except Exception as exc:  # Provider/API failures must fail closed to uncertainty.
            response = getattr(exc, "response", None) or response
            latency_ms = (time.perf_counter() - started) * 1000
            self.usage.record_event(
                UsageEvent(
                    utc_now(),
                    provider.provider_id,
                    provider.model_id,
                    digest,
                    response.input_tokens if response else None,
                    response.output_tokens if response else None,
                    response.total_tokens if response else None,
                    latency_ms,
                    response.estimated_cost_usd if response else None,
                    "failure",
                    False,
                    type(exc).__name__,
                )
            )
            return self._finish(
                IntentResult(
                    UNCERTAIN,
                    "llm_error",
                    None,
                    f"Multilingual provider failed safely ({type(exc).__name__}).",
                    None,
                    original,
                    normalized,
                    digest,
                )
            )

    def _finish(self, result: IntentResult) -> IntentResult:
        self.usage.record_decision(result.method, result.intent)
        return result


def classify_deletion_intent(
    request_text: str,
    *,
    provider: IntentModelProvider | None = None,
    cache: IntentCache | None = None,
    usage_tracker: IntentUsageTracker | None = None,
) -> IntentResult:
    """Classify one request; callers inject local inference explicitly.

    Production pipeline and CLI supply Ollama. Library-only callers remain
    offline and return UNCERTAIN rather than performing implicit network I/O.
    """
    selected_provider = provider
    selected_cache = cache
    classifier = IntentClassifier(
        provider=selected_provider, cache=selected_cache, usage_tracker=usage_tracker
    )
    return classifier.classify(request_text)


def _deterministic_classification(
    original: str, normalized: str, digest: str
) -> IntentResult | None:
    def decision(intent, method, reason):
        return IntentResult(intent, method, _language_hint(normalized), reason,
                            None, original, normalized, digest)

    if re.search(r'\bnever\s*mind[,; ]+\s*(?:please\s+)?keep\s+my\s+(?:account|profile)[.!]?$', normalized):
        return decision(NOT_DELETE, 'deterministic_withdrawal', 'The final instruction explicitly withdraws deletion and keeps the account.')
    if re.search(r'\b(?:account|profile)\s+(?:belonging to|owned by|of)\b|\bon behalf of\b|\b(?:colleague|friend|sister|brother|spouse|client|customer)[\x27’]s\s+(?:account|profile)\b', normalized):
        return None  # Ownership/representative authority needs semantic review.

    # Do not turn an unfulfilled condition or somebody else's quoted instruction
    # into present authorization. Inconclusive cases still reach the real model.
    if re.search(r'(?:^|[.!?]\s*)if\b[^.!?]*\b(?:delete|erase|close|remove)\b|\b(?:delete|erase|close|remove)\b[^.!?]*\bunless\b', normalized) and not any(p.search(normalized) for p in _PROCEDURAL_PATTERNS):
        return None
    if re.fullmatch(r'(?:please\s+)?translate\s+["“].+["”]\s+into\s+[^.!?]+[.!?]?', normalized):
        return decision(NOT_DELETE, 'deterministic_quoted_discussion', 'The request asks for translation of quoted wording.')
    if re.search(r'\bi (?:did|do) not ask (?:you )?to (?:delete|erase|close)\b', normalized):
        return decision(NOT_DELETE, 'deterministic_negation', 'The user explicitly denies authorizing deletion.')
    if re.search(r'\bonly asking what (?:that|it) means\b', normalized):
        return decision(NOT_DELETE, 'deterministic_inquiry', 'The user explicitly limits the request to an explanation.')
    if re.search(r'["“][^"”]*\b(?:delete|erase|close)\b[^"”]*["”]', normalized) and not any(p.search(normalized) for p in _QUOTED_DISCUSSION_PATTERNS):
        return None
    if any(pattern.search(normalized) for pattern in _WITHDRAWAL_PATTERNS):
        return IntentResult(
            NOT_DELETE,
            "deterministic_withdrawal",
            _language_hint(normalized),
            "The current request explicitly withdraws or supersedes deletion.",
            None,
            original,
            normalized,
            digest,
        )

    positive_matches = [
        (language, match)
        for language, pattern in _POSITIVE_PATTERNS
        if (match := pattern.search(normalized))
    ]
    negated_matches = [
        match for pattern in _NEGATED_DELETE_PATTERNS if (match := pattern.search(normalized))
    ]
    if negated_matches:
        masked = _mask_matches(normalized, negated_matches)
        independent_positive = any(pattern.search(masked) for _, pattern in _POSITIVE_PATTERNS)
        if independent_positive:
            return IntentResult(
                UNCERTAIN,
                "deterministic_contradiction",
                _language_hint(normalized),
                "The text contains both an independent deletion instruction and an instruction not to delete.",
                None,
                original,
                normalized,
                digest,
            )
        return IntentResult(
            NOT_DELETE,
            "deterministic_negation",
            _language_hint(normalized),
            "The user explicitly rejects deletion or asks that the account/data remain.",
            None,
            original,
            normalized,
            digest,
        )

    if any(pattern.search(normalized) for pattern in _PROCEDURAL_PATTERNS):
        # An inquiry in one sentence must not swallow a separate authorization.
        clauses = re.split(r'[.!?]+', normalized)
        if any(any(p.search(clause) for _, p in _POSITIVE_PATTERNS)
               and not any(p.search(clause) for p in _PROCEDURAL_PATTERNS)
               for clause in clauses if clause.strip()):
            return decision(DELETE, 'deterministic_delete', 'A separate unnegated instruction authorizes deletion in addition to the inquiry.')
        return IntentResult(
            NOT_DELETE,
            "deterministic_inquiry",
            _language_hint(normalized),
            "The text asks about deletion hypothetically or procedurally without authorizing it.",
            None,
            original,
            normalized,
            digest,
        )

    if any(pattern.search(normalized) for pattern in _QUOTED_DISCUSSION_PATTERNS):
        return IntentResult(
            NOT_DELETE,
            "deterministic_quoted_discussion",
            _language_hint(normalized),
            "Deletion wording is quoted or discussed rather than authorized.",
            None,
            original,
            normalized,
            digest,
        )

    scoped_non_delete_matches = [
        match
        for pattern in _SCOPED_NON_DELETE_PATTERNS
        if (match := pattern.search(normalized))
    ]
    if scoped_non_delete_matches:
        masked = _mask_matches(normalized, scoped_non_delete_matches)
        independent_positive = any(pattern.search(masked) for _, pattern in _POSITIVE_PATTERNS)
        if not independent_positive:
            return IntentResult(
                NOT_DELETE,
                "deterministic_scoped_non_delete",
                _language_hint(normalized),
                "The request is limited to marketing removal or temporary account deactivation and does not authorize deletion.",
                None,
                original,
                normalized,
                digest,
            )

    has_prior_deletion_context = any(
        pattern.search(normalized) for pattern in _PRIOR_DELETION_CONTEXT_PATTERNS
    )
    has_deletion_followup = any(
        pattern.search(normalized) for pattern in _DELETION_FOLLOWUP_PATTERNS
    )
    if has_prior_deletion_context and has_deletion_followup:
        return IntentResult(
            DELETE,
            "deterministic_deletion_followup",
            _language_hint(normalized),
            "The user grounds the request in an existing deletion and asks to remove or verify residual personal data.",
            None,
            original,
            normalized,
            digest,
        )

    if positive_matches:
        language = positive_matches[0][0]
        return IntentResult(
            DELETE,
            "deterministic_delete",
            language,
            "The request contains an explicit, unnegated instruction to delete an account or personal data.",
            None,
            original,
            normalized,
            digest,
        )

    if any(pattern.search(normalized) for pattern in _NON_DELETE_PATTERNS):
        return IntentResult(
            NOT_DELETE,
            "deterministic_non_delete",
            _language_hint(normalized),
            "The request clearly asks for access, export, correction, account help, or preference changes without deletion.",
            None,
            original,
            normalized,
            digest,
        )
    return None


def _mask_matches(text: str, matches: Iterable[re.Match[str]]) -> str:
    masked = text
    for match in sorted(matches, key=lambda item: item.start(), reverse=True):
        masked = (
            masked[: match.start()]
            + (" " * (match.end() - match.start()))
            + masked[match.end() :]
        )
    return masked


def _validate_model_payload(payload: Any) -> dict[str, Any] | None:
    if not isinstance(payload, Mapping) or set(payload) != {
        "intent",
        "language",
        "rationale",
        "confidence",
    }:
        return None
    intent = payload.get("intent")
    language = payload.get("language")
    rationale = payload.get("rationale")
    confidence = payload.get("confidence")
    if intent not in ALLOWED_INTENTS:
        return None
    if language is not None and (not isinstance(language, str) or not language.strip()):
        return None
    if not isinstance(rationale, str) or not rationale.strip():
        return None
    if confidence is not None:
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            return None
        if not 0 <= float(confidence) <= 1:
            return None
        confidence = float(confidence)
    return {
        "intent": intent,
        "language": language.strip() if isinstance(language, str) else None,
        "rationale": rationale.strip(),
        "confidence": confidence,
    }


def _result_from_model(
    payload: Mapping[str, Any],
    original: str,
    normalized: str,
    digest: str,
    *,
    method: str,
) -> IntentResult:
    return IntentResult(
        str(payload["intent"]),
        method,
        payload.get("language"),
        str(payload["rationale"]),
        payload.get("confidence"),
        original,
        normalized,
        digest,
    )


def _language_hint(text: str) -> str | None:
    for language, pattern in _POSITIVE_PATTERNS:
        if pattern.search(text):
            return language
    if re.search(r"[\uac00-\ud7af]", text):
        return "ko"
    if re.search(r"[\u3040-\u30ff]", text):
        return "ja"
    if re.search(r"[\u4e00-\u9fff]", text):
        return "zh"
    if re.search(r"[\u0600-\u06ff]", text):
        return "ar"
    if re.search(r"[\u0900-\u097f]", text):
        return "hi"
    if re.search(r"[\u0b80-\u0bff]", text):
        return "ta"
    return "en" if re.search(r"[a-z]", text) else None


def classify_csv(
    path: str | Path, classifier: IntentClassifier
) -> list[tuple[str, IntentResult]]:
    rows: list[tuple[str, IntentResult]] = []
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            rows.append((row["case_id"], classifier.classify(row["request_text"])))
    return rows


def diagnostic_summary(rows: Iterable[tuple[str, IntentResult]]) -> dict[str, Any]:
    materialized = list(rows)
    counts = {intent: 0 for intent in sorted(ALLOWED_INTENTS)}
    methods: dict[str, int] = {}
    manual_review: list[dict[str, str]] = []
    for case_id, result in materialized:
        counts[result.intent] += 1
        methods[result.method] = methods.get(result.method, 0) + 1
        if result.intent == UNCERTAIN:
            manual_review.append(
                {"case_id": case_id, "method": result.method, "reason": result.rationale}
            )
    return {
        "total": len(materialized),
        "intent_counts": counts,
        "method_counts": dict(sorted(methods.items())),
        "manual_review": manual_review,
    }


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default="dataset/deletion_requests.csv")
    parser.add_argument("--json", action="store_true", help="Print machine-readable diagnostics")
    args = parser.parse_args()
    tracker = IntentUsageTracker()
    from code.ollama import OllamaIntentProvider
    provider = OllamaIntentProvider()
    cache = IntentCache(".cache/intent/intent_cache.sqlite3") if provider else None
    classifier = IntentClassifier(provider=provider, cache=cache, usage_tracker=tracker)
    started = time.perf_counter()
    rows = classify_csv(args.dataset, classifier)
    report = diagnostic_summary(rows)
    report["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 3)
    report["usage"] = tracker.summary()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())

