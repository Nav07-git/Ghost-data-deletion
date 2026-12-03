"""Execute SQLite snapshot data in a private, restricted in-memory connection."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .common import make_observation
from .models import EvidenceFile, ParseResult


def parse_sql(path: Path, evidence: EvidenceFile) -> ParseResult:
    result = ParseResult(evidence)
    connection = sqlite3.connect(":memory:")
    connection.enable_load_extension(False)
    denied = {
        sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH, sqlite3.SQLITE_ALTER_TABLE,
        sqlite3.SQLITE_DROP_TABLE, sqlite3.SQLITE_DELETE, sqlite3.SQLITE_UPDATE,
        sqlite3.SQLITE_CREATE_TRIGGER, sqlite3.SQLITE_CREATE_VTABLE,
    }

    def authorize(action, arg1, arg2, database, trigger):
        if (action in denied and not (action == sqlite3.SQLITE_UPDATE and arg1 == "sqlite_master")) or (action == sqlite3.SQLITE_FUNCTION and str(arg2).lower() in {"load_extension", "readfile", "writefile"}):
            return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_PRAGMA and arg1 != "foreign_keys":
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    connection.set_authorizer(authorize)
    ticks = 0

    def budget():
        nonlocal ticks
        ticks += 1
        return int(ticks > 100000)

    connection.set_progress_handler(budget, 1000)
    try:
        connection.executescript(path.read_text(encoding="utf-8-sig"))
        # Private database is now read-only. PRAGMA schema reads are enabled locally.
        # Python 3.10's sqlite3 requires a callable (None support arrived later).
        connection.set_authorizer(lambda *args: sqlite3.SQLITE_OK)
        connection.execute("PRAGMA query_only=ON")
        connection.row_factory = sqlite3.Row
        tables = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        result.metadata["schemas"] = {}
        for table in tables:
            quoted = '"' + table.replace('"', '""') + '"'
            columns = [dict(row) for row in connection.execute(f"PRAGMA table_info({quoted})")]
            result.metadata["schemas"][table] = columns
            rows = connection.execute(f"SELECT * FROM {quoted}").fetchall()
            if not rows:
                result.observations.append(make_observation(evidence, "sql", {"table": table, "row_count": 0}, f"table:{table}", replica=table, observed_at=evidence.captured_at, fact_kind="SCOPE"))
            for index, row in enumerate(rows, 1):
                fields = dict(row)
                if isinstance(fields.get("record_json"), str):
                    try:
                        fields["record"] = json.loads(fields["record_json"])
                    except json.JSONDecodeError:
                        result.limitations.append(f"{table} row {index}: invalid record_json")
                system = fields.get("origin_system")
                collection = fields.get("collection_name") or table
                if table.startswith("customer_profiles_"):
                    system, collection = "account_service", "customer_profiles"
                result.observations.append(make_observation(evidence, "sql", fields, f"table:{table}/row:{index}", system=system, collection=collection, replica=table, observed_at=evidence.captured_at, method="sqlite3_in_memory", fact_kind="SCOPE" if table == "snapshot_scope" else "OBSERVATION"))
    except (sqlite3.Error, OSError, UnicodeError) as exc:
        result.status = "FAILED"
        result.observations.clear()  # Never expose a partially executed snapshot as complete.
        result.limitations.append(f"SQL snapshot rejected: {type(exc).__name__}: {exc}")
    finally:
        connection.close()
    return result
