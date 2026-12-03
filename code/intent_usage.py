"""Usage accounting for deterministic and model-backed intent decisions."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any


@dataclass(frozen=True)
class UsageEvent:
    timestamp: str
    provider: str | None
    model: str | None
    request_hash: str
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    latency_ms: float | None
    estimated_cost_usd: float | None
    status: str
    from_cache: bool
    error_type: str | None = None
    input_price_per_million_usd: float | None = None
    output_price_per_million_usd: float | None = None
    pricing_effective_date: str | None = None


class IntentUsageTracker:
    def __init__(self, jsonl_path: str | Path | None = None) -> None:
        self.jsonl_path = Path(jsonl_path) if jsonl_path else None
        self._events: list[UsageEvent] = []
        self._decision_counts = {"deterministic": 0, "llm": 0, "uncertain": 0}
        self._lock = RLock()

    @property
    def events(self) -> tuple[UsageEvent, ...]:
        return tuple(self._events)

    def record_event(self, event: UsageEvent) -> None:
        with self._lock:
            self._events.append(event)
            if self.jsonl_path:
                self.jsonl_path.parent.mkdir(parents=True, exist_ok=True)
                with self.jsonl_path.open("a", encoding="utf-8", newline="\n") as stream:
                    stream.write(json.dumps(asdict(event), ensure_ascii=False) + "\n")

    def record_decision(self, method: str, intent: str) -> None:
        with self._lock:
            if method.startswith("deterministic"):
                self._decision_counts["deterministic"] += 1
            elif method in {"llm", "llm_cache"}:
                self._decision_counts["llm"] += 1
            if intent == "UNCERTAIN":
                self._decision_counts["uncertain"] += 1

    def summary(self) -> dict[str, Any]:
        events = self.events
        live = [event for event in events if not event.from_cache]
        hits = sum(event.from_cache for event in events)
        known_input = [event.input_tokens for event in live if event.input_tokens is not None]
        known_output = [event.output_tokens for event in live if event.output_tokens is not None]
        known_total = [event.total_tokens for event in live if event.total_tokens is not None]
        known_cost = [
            event.estimated_cost_usd
            for event in live
            if event.estimated_cost_usd is not None
        ]
        return {
            "model_calls": len(live),
            "cache_hits": hits,
            "cache_hit_rate": hits / len(events) if events else 0.0,
            "input_tokens": sum(known_input) if known_input else None,
            "output_tokens": sum(known_output) if known_output else None,
            "total_tokens": (
                sum(known_total)
                if known_total
                else (sum(known_input) + sum(known_output) if known_input or known_output else None)
            ),
            "estimated_cost_usd": sum(known_cost) if known_cost else None,
            "deterministic_requests": self._decision_counts["deterministic"],
            "llm_fallback_requests": self._decision_counts["llm"],
            "uncertain_requests": self._decision_counts["uncertain"],
        }


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

