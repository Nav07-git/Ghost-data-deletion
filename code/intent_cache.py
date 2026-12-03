"""Persistent, version-aware cache for model-backed intent classifications."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from threading import RLock
from typing import Any, Mapping


def stable_cache_key(
    *,
    normalized_text: str,
    classifier_version: str,
    prompt_version: str,
    provider: str,
    model: str,
    settings: Mapping[str, Any],
) -> str:
    payload = {
        "classifier_version": classifier_version,
        "model": model,
        "normalized_text": normalized_text,
        "prompt_version": prompt_version,
        "provider": provider,
        "settings": dict(settings),
    }
    encoded = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class IntentCache:
    """Small SQLite cache kept outside the immutable competition datasets."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS intent_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def get(self, cache_key: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT payload_json FROM intent_cache WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()
        if row is None:
            return None
        try:
            value = json.loads(row[0])
        except (TypeError, json.JSONDecodeError):
            return None
        return value if isinstance(value, dict) else None

    def put(self, cache_key: str, payload: Mapping[str, Any], created_at: str) -> None:
        encoded = json.dumps(
            dict(payload), ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO intent_cache(cache_key, payload_json, created_at)
                VALUES (?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    created_at = excluded.created_at
                """,
                (cache_key, encoded, created_at),
            )

