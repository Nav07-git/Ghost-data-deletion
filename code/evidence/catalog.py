"""Manifest-driven one-pass ingestion. Every entry receives a diagnostic."""
from __future__ import annotations

import csv
import hashlib
import re
import time
from pathlib import Path

from ..identity import IdentityResolution, IdentityResolver
from .attribution import AttributionIndex
from .common import make_observation, parse_time, tokens
from .image_parser import parse_image
from .json_parser import parse_json
from .log_parser import parse_log
from .models import EvidenceFile, ParseResult
from .ocr import TesseractOCR
from .pdf_parser import parse_pdf
from .sql_parser import parse_sql


class EvidenceCatalog:
    def __init__(self, results: list[ParseResult], resolver: IdentityResolver | None = None):
        self.results = tuple(results)
        self.resolver = resolver
        self.observations = tuple(sorted((observation for result in results for observation in result.observations), key=lambda item: (item.evidence_id, item.location, item.observation_id)))
        started = time.perf_counter()
        self.index = AttributionIndex(self.observations)
        self.indexing_ms = (time.perf_counter() - started) * 1000
        self.ingestion_ms = sum(result.duration_ms for result in results)

    @classmethod
    def from_manifest(cls, manifest_path, evidence_root=None, *, identity_resolver=None, activity_path=None, ocr=None, visual_fallback=None):
        manifest_path = Path(manifest_path)
        # Manifest paths in this repository are relative to dataset/, not dataset/evidence/.
        root = Path(evidence_root).resolve() if evidence_root else manifest_path.parent.resolve()
        results = []
        with manifest_path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                captured = parse_time(row.get("captured_at"))
                if captured is None:
                    raise ValueError(f"Manifest {row.get('file_id')}: invalid captured_at")
                evidence = EvidenceFile(row["file_id"], row["file_path"], row["origin"], captured)
                started = time.perf_counter()
                path = (root / row["file_path"]).resolve()
                result = ParseResult(evidence)
                try:
                    if root not in path.parents:
                        raise ValueError("Manifest path escapes evidence root")
                    if not path.is_file():
                        raise FileNotFoundError(path)
                    content = path.read_bytes()
                    digest = hashlib.sha256(content).hexdigest()
                    # Route binary signatures before names; text is validated by
                    # its parser. Renaming a file never changes its semantics.
                    if content.startswith(b"%PDF-"):
                        format_name = ".pdf"
                    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
                        format_name = ".png"
                    else:
                        prefix = content.decode("utf-8-sig").lstrip()
                        format_name = ".json" if prefix.startswith(("{", "[")) and not re.match(r"\[[A-Z]+\]", prefix) else ".sql" if re.search(r"\bCREATE\s+TABLE\b", prefix, re.I) else ".log"
                        if format_name == ".log" and path.suffix.lower() not in {".log", ".txt"} and not re.search(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:", prefix):
                            format_name = "unknown"
                    parsers = {".sql": parse_sql, ".json": parse_json, ".log": parse_log, ".txt": parse_log}
                    if format_name == ".pdf":
                        result = parse_pdf(path, evidence, ocr=ocr, visual_fallback=visual_fallback)
                    elif format_name == ".png":
                        result = parse_image(path, evidence, ocr=ocr, visual_fallback=visual_fallback)
                    elif format_name in parsers:
                        result = parsers[format_name](path, evidence)
                    else:
                        result.status = "UNSUPPORTED"
                        result.limitations.append(f"Unsupported evidence format {path.suffix}")
                    result.content_hash = digest
                except Exception as exc:
                    result.status = "FAILED"
                    result.limitations.append(f"{type(exc).__name__}: {exc}")
                if result.status == "PARSED" and result.limitations:
                    result.status = "LIMITED"
                result.duration_ms = (time.perf_counter() - started) * 1000
                results.append(result)
        if activity_path:
            results.append(parse_activity(Path(activity_path)))
        return cls(results, identity_resolver)

    def observations_for_identity(self, resolved_identity: IdentityResolution, audit_at):
        if self.resolver is None:
            raise ValueError("An IdentityResolver must be supplied for attribution")
        cutoff = parse_time(audit_at) if isinstance(audit_at, str) else audit_at
        if cutoff is None or cutoff.tzinfo is None:
            raise ValueError("audit_at must be timezone-aware")
        if resolved_identity.as_of > cutoff:
            resolved_identity = self.resolver.resolve(resolved_identity.request_email, as_of=cutoff)
        return self.index.for_identity(resolved_identity, self.resolver, cutoff)


def parse_activity(path: Path) -> ParseResult:
    from datetime import datetime, timezone
    evidence = EvidenceFile("system_activity", str(path), "system_activity", datetime.min.replace(tzinfo=timezone.utc))
    result = ParseResult(evidence)
    started = time.perf_counter()
    try:
        result.content_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for number, row in enumerate(csv.DictReader(stream), 2):
                event_time = parse_time(row["event_time"])
                if event_time is None:
                    result.limitations.append(f"line {number}: invalid event_time")
                    continue
                source = EvidenceFile(row["activity_id"], str(path), row["source_system"], event_time)
                explicit_link = row["event_type"] == "LINK_RESOURCE_IDENTITY" and row["reported_result"] == "SUCCESS" and bool(re.search(r"\b(?:linked|confirmed|belongs)\b", row["details"], re.IGNORECASE)) and not re.search(r"\b(?:not linked|failed|unconfirmed)\b", row["details"], re.IGNORECASE)
                if explicit_link:
                    reference = re.search(r"\(([^()]+)\)", row["details"])
                    if reference:
                        row["display_reference"] = reference[1]
                identities = tokens(row["details"], "details", "subject") if explicit_link else None
                result.observations.append(make_observation(source, "activity", row, f"line:{number}", system=row["target_system"], observed_at=event_time, identifiers=identities, method="csv_native", fact_kind="IDENTITY_LINK" if explicit_link else "OPERATION_CLAIM"))
    except Exception as exc:
        result.status = "FAILED"
        result.limitations.append(f"Activity read failed: {exc}")
    result.duration_ms = (time.perf_counter() - started) * 1000
    return result
