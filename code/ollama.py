"""Loopback-only Ollama transport. No cloud fallback, proxies, or redirects."""
import ipaddress
import json
import os
import re
import time
import urllib.request
from urllib.parse import urlparse
if __package__ in {None, ""}:
    from pathlib import Path
    import sys
    _root = str(Path(__file__).resolve().parents[1])
    if _root not in sys.path:
        sys.path.insert(0, _root)
    from code.intent_provider import ProviderResponse, IntentProviderError, INTENT_JSON_SCHEMA
else:
    from .intent_provider import ProviderResponse, IntentProviderError, INTENT_JSON_SCHEMA


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise IntentProviderError("Ollama redirects are forbidden")


class OllamaClient:
    provider_id = "ollama"

    def __init__(self, base_url=None, model=None, timeout=30):
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")).rstrip("/")
        url = urlparse(self.base_url)
        try:
            local = url.hostname == "localhost" or ipaddress.ip_address(url.hostname).is_loopback
        except ValueError:
            local = False
        if not local or url.scheme != "http" or url.username or url.password or url.path or url.query or url.fragment:
            raise ValueError("Only a loopback http Ollama endpoint is permitted")
        self.model_id = model or os.getenv("OLLAMA_MODEL", "qwen3-vl:2b")
        if self.model_id != "qwen3-vl:2b":
            raise ValueError("Stage 10 is pinned to local qwen3-vl:2b")
        self.timeout = timeout
        self.events = []
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, path, payload=None):
        request = urllib.request.Request(self.base_url + path,
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                return json.load(response)
        except Exception as exc:
            raise IntentProviderError(f"Local Ollama {path} failed: {type(exc).__name__}") from exc

    def verify(self):
        version = self.request("/api/version")
        models = self.request("/api/tags")["models"]
        selected = next((m for m in models if m["name"] == self.model_id), None)
        if selected is None:
            raise IntentProviderError("Required local model is not installed")
        return dict(version=version, model=selected)

    def chat(self, messages, *, tools=None, schema=None):
        # The installed model's template is {{ .Prompt }}. Render the Qwen
        # protocol explicitly rather than silently accepting broken /api/chat.
        # Closing the thinking prefix is necessary for this local import.
        prompt = ""
        for i, message in enumerate(messages):
            role = message["role"]
            content = message.get("content", "") or ""
            if i == 0 and tools:
                content += '\n\n# Tools\nYou may call functions. Function definitions:\n<tools>\n'
                content += '\n'.join(json.dumps(t["function"]) for t in tools)
                content += '\n</tools>\nReturn only JSON: {"calls":[{"name":"function_name","arguments":{}}]}. You can batch multiple calls. No prose outside JSON.\n'
            if role == "tool":
                role, content = "user", "<tool_response>\n" + content + "\n</tool_response>"
            if message.get("tool_calls"):
                content += json.dumps(dict(calls=[c["function"] for c in message["tool_calls"]]))
            prompt += f"<|im_start|>{role}\n{content}<|im_end|>\n"
        prompt += "<|im_start|>assistant\n<think>\n\n</think>\n\n"
        body = dict(model=self.model_id, prompt=prompt, raw=True, stream=False,
            keep_alive="10m", options=dict(temperature=0, seed=10, num_ctx=8192, num_predict=512, stop=["<|im_end|>", "<|im_start|>"]))
        if schema:
            body["format"] = schema
        elif tools:
            variants = [dict(type="object", properties=dict(name=dict(type="string",enum=[t["function"]["name"]]),
                arguments=t["function"]["parameters"]), required=["name","arguments"],additionalProperties=False) for t in tools]
            body["format"] = dict(type="object",properties=dict(calls=dict(type="array",minItems=1,maxItems=4,
                items=dict(anyOf=variants))),required=["calls"],additionalProperties=False)
        tick = time.perf_counter()
        event = dict(elapsed_seconds=None, input_tokens=None, output_tokens=None, error=None)
        try:
            if len(prompt) > 24000:
                raise IntentProviderError("Investigation context budget exceeded before generation")
            result = self.request("/api/generate", body)
            event.update(input_tokens=result.get("prompt_eval_count"), output_tokens=result.get("eval_count"),
                load_seconds=result.get("load_duration", 0)/1e9,
                prompt_seconds=result.get("prompt_eval_duration", 0)/1e9,
                generation_seconds=result.get("eval_duration", 0)/1e9)
            response = result.get("response", "")
            calls = []
            if tools and response.lstrip().startswith("{"):
                try:
                    payload = json.loads(response)
                    calls = [dict(function=f) for f in payload["calls"]]
                    response = ""
                except (json.JSONDecodeError,KeyError,TypeError) as exc:
                    raise IntentProviderError("Invalid structured local tool calls") from exc
            for match in re.findall(r"<tool_call>\s*(.*?)\s*</tool_call>", response, re.S):
                try:
                    function = json.loads(match)
                except json.JSONDecodeError as exc:
                    raise IntentProviderError("Malformed local tool call JSON") from exc
                calls.append(dict(function=function))
            message = dict(role="assistant", content=re.sub(r"<tool_call>.*?</tool_call>", "", response, flags=re.S).strip())
            if calls:
                message["tool_calls"] = calls
            return message
        except Exception as exc:
            event["error"] = type(exc).__name__
            raise
        finally:
            event["elapsed_seconds"] = time.perf_counter()-tick
            self.events.append(event)
            if getattr(self, "event_sink", None):
                self.event_sink(self.events)


class OllamaIntentProvider(OllamaClient):
    def settings_for_cache(self):
        return dict(endpoint=self.base_url, schema="intent-v1", temperature=0, seed=10, num_ctx=8192)

    def classify(self, request_text, prompt):
        message = self.chat([dict(role="system", content=prompt), dict(role="user", content=request_text)], schema=INTENT_JSON_SCHEMA)
        try:
            payload = json.loads(message["content"])
        except (KeyError, json.JSONDecodeError) as exc:
            raise IntentProviderError("Ollama returned invalid intent JSON") from exc
        event = self.events[-1]
        a, b = event["input_tokens"], event["output_tokens"]
        return ProviderResponse(payload, a, b, a+b if a is not None and b is not None else None, 0.0)
