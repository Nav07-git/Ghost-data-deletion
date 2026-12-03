"""Production provider abstraction for multilingual deletion-intent inference."""

from __future__ import annotations

import json
import os
import random
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping, Protocol


class IntentProviderError(RuntimeError):
    """Base class for provider failures."""


class MissingCredentialsError(IntentProviderError):
    """Raised when production credentials are not configured."""


@dataclass(frozen=True)
class ProviderResponse:
    payload: Mapping[str, Any]
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None
    input_price_per_million_usd: float | None = None
    output_price_per_million_usd: float | None = None
    pricing_effective_date: str | None = None


class IntentModelProvider(Protocol):
    provider_id: str
    model_id: str

    def settings_for_cache(self) -> Mapping[str, Any]: ...

    def classify(self, request_text: str, prompt: str) -> ProviderResponse: ...


INTENT_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": ["DELETE", "NOT_DELETE", "UNCERTAIN"]},
        "language": {"type": ["string", "null"]},
        "rationale": {"type": "string"},
        "confidence": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
    },
    "required": ["intent", "language", "rationale", "confidence"],
    "additionalProperties": False,
}


class OpenAIIntentProvider:
    """OpenAI Responses API provider with strict JSON Schema output.

    Mock providers are intentionally absent from production code. Tests inject their
    own fakes through the IntentModelProvider protocol.
    """

    provider_id = "openai"
    output_schema = INTENT_JSON_SCHEMA
    schema_name = "deletion_intent"
    schema_version = "intent-v1"

    def __init__(
        self,
        *,
        api_key: str | None,
        model: str = "gpt-5-mini",
        base_url: str = "https://api.openai.com/v1",
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        input_price_per_million_usd: float | None = None,
        output_price_per_million_usd: float | None = None,
        pricing_effective_date: str | None = None,
    ) -> None:
        self.api_key = api_key
        self.model_id = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.max_retries = max(0, max_retries)
        self.input_price_per_million_usd = input_price_per_million_usd
        self.output_price_per_million_usd = output_price_per_million_usd
        self.pricing_effective_date = pricing_effective_date

    @classmethod
    def from_env(cls, *, required: bool = False) -> "OpenAIIntentProvider | None":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key and not required:
            return None
        return cls(
            api_key=api_key,
            model=os.getenv("OPENAI_INTENT_MODEL", "gpt-5-mini"),
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
            timeout_seconds=float(os.getenv("OPENAI_INTENT_TIMEOUT_SECONDS", "30")),
            max_retries=int(os.getenv("OPENAI_INTENT_MAX_RETRIES", "2")),
            input_price_per_million_usd=_optional_float(
                os.getenv("OPENAI_INPUT_PRICE_PER_MILLION_USD")
            ),
            output_price_per_million_usd=_optional_float(
                os.getenv("OPENAI_OUTPUT_PRICE_PER_MILLION_USD")
            ),
            pricing_effective_date=os.getenv("OPENAI_PRICING_EFFECTIVE_DATE"),
        )

    def settings_for_cache(self) -> Mapping[str, Any]:
        return {
            "endpoint": "responses",
            "max_retries": self.max_retries,
            "schema": self.schema_version,
            "temperature": "provider-default",
        }

    def classify(self, request_text: str, prompt: str) -> ProviderResponse:
        if not self.api_key:
            raise MissingCredentialsError("OPENAI_API_KEY is not configured")
        body = {
            "model": self.model_id,
            "input": [
                {"role": "system", "content": [{"type": "input_text", "text": prompt}]},
                {
                    "role": "user",
                    "content": [{"type": "input_text", "text": request_text}],
                },
            ],
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": self.schema_name,
                    "strict": True,
                    "schema": self.output_schema,
                }
            },
        }
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/responses",
            data=encoded,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        response_data: dict[str, Any] | None = None
        for attempt in range(self.max_retries + 1):
            try:
                with urllib.request.urlopen(
                    request, timeout=self.timeout_seconds
                ) as response:
                    response_data = json.loads(response.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                retryable = exc.code == 429 or 500 <= exc.code < 600
                if not retryable or attempt >= self.max_retries:
                    raise IntentProviderError(f"OpenAI HTTP error {exc.code}") from exc
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                if attempt >= self.max_retries:
                    raise IntentProviderError("OpenAI request failed") from exc
            delay = min(4.0, 0.5 * (2**attempt)) + random.uniform(0, 0.1)
            time.sleep(delay)
        if response_data is None:
            raise IntentProviderError("OpenAI request produced no response")
        payload = _extract_structured_payload(response_data)
        usage = response_data.get("usage") or {}
        input_tokens = _optional_int(usage.get("input_tokens"))
        output_tokens = _optional_int(usage.get("output_tokens"))
        total_tokens = _optional_int(usage.get("total_tokens"))
        if total_tokens is None and input_tokens is not None and output_tokens is not None:
            total_tokens = input_tokens + output_tokens
        cost = self._estimate_cost(input_tokens, output_tokens)
        return ProviderResponse(
            payload,
            input_tokens,
            output_tokens,
            total_tokens,
            cost,
            self.input_price_per_million_usd,
            self.output_price_per_million_usd,
            self.pricing_effective_date,
        )

    def _estimate_cost(
        self, input_tokens: int | None, output_tokens: int | None
    ) -> float | None:
        if (
            input_tokens is None
            or output_tokens is None
            or self.input_price_per_million_usd is None
            or self.output_price_per_million_usd is None
        ):
            return None
        return (
            input_tokens * self.input_price_per_million_usd
            + output_tokens * self.output_price_per_million_usd
        ) / 1_000_000


def _extract_structured_payload(response: Mapping[str, Any]) -> Mapping[str, Any]:
    text = response.get("output_text")
    if not isinstance(text, str):
        for item in response.get("output", []):
            if not isinstance(item, Mapping) or item.get("type") != "message":
                continue
            for content in item.get("content", []):
                if isinstance(content, Mapping) and content.get("type") == "output_text":
                    text = content.get("text")
                    break
            if isinstance(text, str):
                break
    if not isinstance(text, str):
        raise IntentProviderError("OpenAI response did not contain output text")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise IntentProviderError("OpenAI response was not valid JSON") from exc
    if not isinstance(payload, Mapping):
        raise IntentProviderError("OpenAI response JSON was not an object")
    return payload


def _optional_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    return float(value)


def _optional_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None

