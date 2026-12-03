"""LangChain + ChatOllama integration pinned to local qwen3-vl:2b.

Provides additive LangChain adapters for:
1. Multilingual/ambiguous deletion-intent classification (IntentModelProvider)
2. Multimodal image/scanned-PDF fallback interpretation (VisualModelProvider)
3. Bounded investigation tool calling (OllamaClient-compatible chat & verify)
"""
from __future__ import annotations

import base64
import ipaddress
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlparse

_CODE_DIR = str(Path(__file__).resolve().parent)
if _CODE_DIR in sys.path:
    sys.path = [p for p in sys.path if p != _CODE_DIR]

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_ollama import ChatOllama

from .intent_provider import INTENT_JSON_SCHEMA, IntentProviderError, ProviderResponse

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "qwen3-vl:2b"

VISUAL_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "regions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "bbox": {
                        "type": "array",
                        "items": {"type": "number"},
                        "minItems": 4,
                        "maxItems": 4,
                    },
                    "confidence": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
                },
                "required": ["text", "bbox", "confidence"],
                "additionalProperties": False,
            },
        },
        "limitations": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["regions", "limitations"],
    "additionalProperties": False,
}


def validate_loopback_url(base_url: str | None = None) -> str:
    resolved = (base_url or os.getenv("OLLAMA_BASE_URL", DEFAULT_OLLAMA_BASE_URL)).rstrip("/")
    url = urlparse(resolved)
    try:
        local = url.hostname == "localhost" or ipaddress.ip_address(url.hostname).is_loopback
    except ValueError:
        local = False
    if not local or url.scheme != "http" or url.username or url.password or url.path or url.query or url.fragment:
        raise ValueError("Only a loopback http Ollama endpoint is permitted")
    return resolved


def validate_model_id(model: str | None = None) -> str:
    resolved = model or os.getenv("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    if resolved != DEFAULT_OLLAMA_MODEL:
        raise ValueError(f"Local model is pinned to {DEFAULT_OLLAMA_MODEL}")
    return resolved


def build_chat_ollama(
    *,
    base_url: str | None = None,
    model: str | None = None,
    timeout: float = 30.0,
    num_ctx: int = 8192,
    num_predict: int = 512,
    temperature: float = 0.0,
    seed: int = 10,
    reasoning: bool = False,
    format: Any = None,
) -> ChatOllama:
    """Initialize a loopback-only ChatOllama instance for qwen3-vl:2b."""
    endpoint = validate_loopback_url(base_url)
    model_id = validate_model_id(model)
    kwargs: dict[str, Any] = {
        "model": model_id,
        "base_url": endpoint,
        "temperature": temperature,
        "seed": seed,
        "num_ctx": num_ctx,
        "num_predict": num_predict,
        "keep_alive": "10m",
        "reasoning": reasoning,
        "client_kwargs": {"timeout": timeout},
    }
    if format is not None:
        kwargs["format"] = format
    return ChatOllama(**kwargs)


def _extract_usage(message: AIMessage) -> tuple[int | None, int | None, int | None]:
    meta = getattr(message, "usage_metadata", None)
    if isinstance(meta, Mapping):
        inp = meta.get("input_tokens")
        out = meta.get("output_tokens")
        tot = meta.get("total_tokens")
        if tot is None and inp is not None and out is not None:
            tot = inp + out
        return inp, out, tot
    resp_meta = getattr(message, "response_metadata", None) or {}
    if isinstance(resp_meta, Mapping):
        inp = resp_meta.get("prompt_eval_count")
        out = resp_meta.get("eval_count")
        tot = inp + out if inp is not None and out is not None else None
        return inp, out, tot
    return None, None, None


def _to_langchain_messages(messages: list[Mapping[str, Any]]) -> list[Any]:
    converted = []
    for idx, msg in enumerate(messages):
        role = msg.get("role")
        content = msg.get("content", "") or ""
        if role == "system":
            converted.append(SystemMessage(content=content))
        elif role == "user":
            converted.append(HumanMessage(content=content))
        elif role == "assistant":
            tool_calls = []
            for call_idx, tc in enumerate(msg.get("tool_calls") or ()):
                fn = tc.get("function", {})
                args = fn.get("arguments", {})
                if isinstance(args, str):
                    args = json.loads(args)
                tool_calls.append(
                    {
                        "name": fn.get("name", ""),
                        "args": args if isinstance(args, dict) else {},
                        "id": tc.get("id") or f"call_{idx}_{call_idx}",
                        "type": "tool_call",
                    }
                )
            converted.append(AIMessage(content=content, tool_calls=tool_calls))
        elif role == "tool":
            converted.append(
                ToolMessage(
                    content=content,
                    tool_call_id=msg.get("tool_call_id") or f"call_{idx}",
                    name=msg.get("tool_name"),
                )
            )
        else:
            converted.append(HumanMessage(content=content))
    return converted


class LangChainOllamaClient:
    """ChatOllama-backed client preserving the OllamaClient interface."""

    provider_id = "langchain_ollama"

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = validate_loopback_url(base_url)
        self.model_id = validate_model_id(model)
        self.timeout = timeout
        self.events: list[dict[str, Any]] = []
        self.llm = build_chat_ollama(
            base_url=self.base_url,
            model=self.model_id,
            timeout=self.timeout,
        )

    def verify(self) -> dict[str, Any]:
        import ollama as ollama_sdk

        try:
            sdk = ollama_sdk.Client(host=self.base_url, timeout=self.timeout)
            tags = sdk.list()
            models = tags.get("models", []) if isinstance(tags, Mapping) else getattr(tags, "models", [])
            names = [
                m.get("name") or m.get("model") if isinstance(m, Mapping) else getattr(m, "model", None)
                for m in models
            ]
            if self.model_id not in names:
                raise IntentProviderError("Required local model is not installed")
            return {"model": self.model_id, "installed": True}
        except IntentProviderError:
            raise
        except Exception as exc:
            raise IntentProviderError(f"Local Ollama verification failed: {type(exc).__name__}") from exc

    def chat(
        self,
        messages: list[Mapping[str, Any]],
        *,
        tools: list[dict[str, Any]] | None = None,
        schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        lc_messages = _to_langchain_messages(messages)
        runnable: Any = self.llm
        if schema is not None:
            runnable = build_chat_ollama(
                base_url=self.base_url,
                model=self.model_id,
                timeout=self.timeout,
                format=schema,
            )
        elif tools:
            runnable = self.llm.bind_tools(tools)

        tick = time.perf_counter()
        event: dict[str, Any] = {
            "elapsed_seconds": None,
            "input_tokens": None,
            "output_tokens": None,
            "error": None,
        }
        try:
            response: AIMessage = runnable.invoke(lc_messages)
            inp, out, _ = _extract_usage(response)
            event.update(input_tokens=inp, output_tokens=out)
            content = response.content if isinstance(response.content, str) else json.dumps(response.content)
            result: dict[str, Any] = {"role": "assistant", "content": content.strip()}
            raw_calls = getattr(response, "tool_calls", None) or []
            if raw_calls:
                result["tool_calls"] = [
                    {
                        "id": tc.get("id"),
                        "function": {"name": tc["name"], "arguments": tc.get("args", {})},
                    }
                    for tc in raw_calls
                ]
            return result
        except Exception as exc:
            event["error"] = type(exc).__name__
            raise IntentProviderError(f"LangChain ChatOllama invocation failed: {type(exc).__name__}") from exc
        finally:
            event["elapsed_seconds"] = time.perf_counter() - tick
            self.events.append(event)
            if getattr(self, "event_sink", None):
                self.event_sink(self.events)


class LangChainIntentProvider:
    """LangChain ChatOllama implementation of IntentModelProvider."""

    provider_id = "langchain_ollama"

    def __init__(
        self,
        *,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = validate_loopback_url(base_url)
        self.model_id = validate_model_id(model)
        self.timeout = timeout
        self.llm = build_chat_ollama(
            base_url=self.base_url,
            model=self.model_id,
            timeout=self.timeout,
            format=INTENT_JSON_SCHEMA,
        )

    def settings_for_cache(self) -> Mapping[str, Any]:
        return {
            "endpoint": self.base_url,
            "backend": "langchain_ollama",
            "schema": "intent-v1",
            "temperature": 0,
            "seed": 10,
            "num_ctx": 8192,
        }

    def classify(self, request_text: str, prompt: str) -> ProviderResponse:
        try:
            response: AIMessage = self.llm.invoke(
                [SystemMessage(content=prompt), HumanMessage(content=request_text)]
            )
            content = response.content if isinstance(response.content, str) else json.dumps(response.content)
            payload = json.loads(content)
        except Exception as exc:
            raise IntentProviderError(f"LangChain Ollama intent failed: {type(exc).__name__}") from exc
        inp, out, tot = _extract_usage(response)
        return ProviderResponse(payload, inp, out, tot, 0.0)


class LangChainVisualProvider:
    """LangChain ChatOllama multimodal implementation of VisualModelProvider."""

    provider_id = "langchain_ollama"

    def __init__(
        self,
        *,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.base_url = validate_loopback_url(base_url)
        self.model_id = validate_model_id(model)
        self.timeout = timeout
        self.llm = build_chat_ollama(
            base_url=self.base_url,
            model=self.model_id,
            timeout=self.timeout,
            format=VISUAL_JSON_SCHEMA,
        )

    def settings_for_cache(self) -> Mapping[str, Any]:
        return {
            "endpoint": self.base_url,
            "backend": "langchain_ollama",
            "schema": "visual-v1",
            "temperature": 0,
            "seed": 10,
            "num_ctx": 8192,
        }

    def extract(self, image_bytes: bytes, prompt: str) -> ProviderResponse:
        encoded = base64.b64encode(image_bytes).decode("ascii")
        message = HumanMessage(
            content=[
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{encoded}"}},
            ]
        )
        try:
            response: AIMessage = self.llm.invoke([message])
            content = response.content if isinstance(response.content, str) else json.dumps(response.content)
            payload = json.loads(content)
        except Exception as exc:
            raise IntentProviderError(f"LangChain Ollama visual extraction failed: {type(exc).__name__}") from exc
        inp, out, tot = _extract_usage(response)
        return ProviderResponse(payload, inp, out, tot, 0.0)
