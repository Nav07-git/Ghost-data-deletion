from __future__ import annotations

import csv
import io
import json
from dataclasses import replace
from pathlib import Path

import pytest

from code.evidence.attribution import AttributionIndex
from code.evidence.catalog import EvidenceCatalog, parse_activity
from code.evidence.common import make_observation, parse_time
from code.evidence.image_parser import parse_image, sidebar_ownership
from code.evidence.json_parser import parse_json
from code.evidence.log_parser import parse_log
from code.evidence.models import EvidenceFile, Identifier, ParseResult, TextRegion
from code.evidence.ocr import TesseractOCR, panel_lines, detect_panel_gutter
from code.evidence.pdf_parser import extract_pdf_pages, parse_pdf
from code.evidence.sql_parser import parse_sql
from code.evidence.visual_fallback import VisualFallback, validate_visual_payload
from code.evidence.acceptance_review import gap_review
from code.evidence.diagnostics import request_coverage
from code.identity import AuditChange, IdentityResolver, IdentitySnapshot
from code.intent_cache import IntentCache
from code.intent_provider import ProviderResponse
from code.intent_usage import IntentUsageTracker

ROOT = Path(__file__).resolve().parents[1]
CUTOFF = parse_time("2026-06-01T00:00:00Z")


@pytest.fixture
def source():
    return EvidenceFile("evidence_test", "test", "account_service", parse_time("2026-03-01T00:00:00Z"))


@pytest.fixture
def resolver():
    return IdentityResolver([
        IdentitySnapshot("user_A", "Shared Name", "new@example.com", "+1 123 4567", "a" * 64, parse_time("2026-01-02T00:00:00Z")),
        IdentitySnapshot("user_B", "Shared Name", "decoy@example.com", "+1 123 4568", "b" * 64, parse_time("2026-01-02T00:00:00Z")),
    ], [AuditChange("audit_old", "user_A", parse_time("2026-01-01T00:00:00Z"), "email", "old@example.com", "new@example.com")])


def test_sql_multiple_replicas_escaped_values_and_nulls(tmp_path, source):
    sql = tmp_path / "replicas.sql"
    sql.write_text("CREATE TABLE customer_profiles_primary(resource_id TEXT,email TEXT,full_name TEXT,phone TEXT); CREATE TABLE customer_profiles_failover_replica(resource_id TEXT,email TEXT,full_name TEXT,phone TEXT); INSERT INTO customer_profiles_primary VALUES('account_X','a@example.com','O''Brien',NULL); INSERT INTO customer_profiles_failover_replica VALUES('account_X','old@example.com','Other',NULL);", encoding="utf-8")
    result = parse_sql(sql, source)
    assert result.status == "PARSED", result.limitations
    assert len(result.observations) == 2
    assert len({item.resource_key for item in result.observations}) == 2
    assert result.observations[1].fields["full_name"] == "O'Brien"
    assert all(item.fields["phone"] is None for item in result.observations)
    assert all(item.location.startswith("table:") for item in result.observations)


@pytest.mark.parametrize("sql", ["ATTACH DATABASE 'external.db' AS other;", "SELECT load_extension('untrusted');", "PRAGMA temp_store_directory='outside';"])
def test_unsafe_sql_is_rejected(tmp_path, source, sql):
    path = tmp_path / "unsafe.sql"
    path.write_text(sql)
    result = parse_sql(path, source)
    assert result.status == "FAILED"
    assert not result.observations
    assert not (tmp_path / "external.db").exists()


def test_empty_sql_table_is_scope_not_absence(tmp_path, source):
    path = tmp_path / "empty.sql"
    path.write_text("CREATE TABLE customer_profiles(resource_id TEXT);")
    observation = parse_sql(path, source).observations[0]
    assert observation.fact_kind == "SCOPE"
    assert observation.observed_state is None


def test_nested_json_arrays_and_paths(tmp_path, source):
    path = tmp_path / "nested.json"
    data = {"snapshots": [{"data_store": "search_service", "collection": "customer_search_documents", "records": [{"resource_id": "search_X", "document": {"email": "old@example.com", "phone": None}}]}]}
    path.write_text(json.dumps(data))
    result = parse_json(path, source)
    assert result.status == "PARSED"
    observation = result.observations[0]
    assert observation.location == "$.snapshots[0].records[0]"
    assert observation.source_system == "search_service"
    assert observation.fields["document"]["phone"] is None
    assert any(item.value == "old@example.com" for item in observation.identifiers)


def test_json_operation_success_remains_a_claim(source):
    observation = make_observation(source, "json", {"resource_id": "account_X", "operation": "DELETE_RECORD", "result": "SUCCESS"}, "$.operations[0]")
    assert observation.fact_kind == "OPERATION_CLAIM"
    assert observation.observed_state is None


@pytest.mark.parametrize("severity", ["12", "14", "15"])
def test_syslog_severity_does_not_lose_service_or_trace(tmp_path, source, severity):
    path = tmp_path / "sys.log"
    path.write_text(f'2026-02-01T00:00:00Z <{severity}>1 node account_service trace-A - - event="profile_lookup_completed" resource_id="account_X" rows="0"')
    observation = parse_log(path, source).observations[0]
    assert observation.source_system == "account_service"
    assert observation.fields["trace_id"] == "trace-A"


def test_log_multiline_trace_and_operation_claim(tmp_path, source):
    path = tmp_path / "events.log"
    path.write_text('2026-02-01T00:00:00Z service=account_service trace_id=t1 event=profile_lookup_started lookup_key=old@example.com\n2026-02-01T00:00:01Z service=account_service trace_id=t1 event=profile_lookup_completed resource_id=account_X rows=0\n  continuation detail\n2026-02-01T00:00:02Z service=account_service event=delete_success resource_id=account_X result=SUCCESS\n')
    result = parse_log(path, source)
    assert len(result.observations) == 3
    assert "continuation detail" in result.observations[1].raw_content
    assert result.observations[1].location == "line:2"
    assert result.observations[1].observed_state == "NOT_FOUND"
    assert result.observations[2].fact_kind == "OPERATION_CLAIM"
    assert result.observations[2].observed_state is None


def test_trace_links_started_lookup_to_readback(tmp_path, source, resolver):
    path = tmp_path / "events.log"
    path.write_text('2026-02-01T00:00:00Z service=account_service trace_id=t1 event=profile_lookup_started lookup_key=old@example.com\n2026-02-01T00:00:01Z service=account_service trace_id=t1 event=profile_lookup_completed resource_id=account_X rows=0\n')
    parsed = parse_log(path, source)
    index = AttributionIndex(tuple(parsed.observations))
    match = index.attribute(1, resolver, CUTOFF)
    assert match.user_ids == ("user_A",)
    assert match.basis[0].source_observation_id == parsed.observations[0].observation_id


def test_historical_exact_alias_attribution_and_decoys(source, resolver):
    target = make_observation(source, "json", {"resource_id": "account_X", "email": "old@example.com", "message": "Other customer's email decoy@example.com"}, "$.target")
    decoy = make_observation(source, "json", {"resource_id": "account_Y", "email": "decoy@example.com"}, "$.decoy")
    catalog = EvidenceCatalog([ParseResult(source, observations=[target, decoy])], resolver)
    identity = resolver.resolve("new@example.com", as_of=CUTOFF)
    matches = catalog.observations_for_identity(identity, CUTOFF)
    assert [match.observation.resource_id for match in matches] == ["account_X"]
    assert "audit_old" in matches[0].basis[0].identity_source_ids


def test_shared_participant_records_are_preserved(source, resolver):
    observation = make_observation(source, "json", {"resource_id": "support_X", "participants": [{"user_id": "user_A"}, {"user_id": "user_B"}]}, "$.shared")
    match = AttributionIndex((observation,)).attribute(0, resolver, CUTOFF)
    assert match.status == "SHARED"
    assert match.user_ids == ("user_A", "user_B")


def test_conflicting_subject_fields_are_ambiguous(source, resolver):
    observation = make_observation(source, "json", {"resource_id": "account_X", "user_id": "user_A", "email": "decoy@example.com"}, "$.conflict")
    assert AttributionIndex((observation,)).attribute(0, resolver, CUTOFF).status == "AMBIGUOUS"


def test_unknown_stable_user_id_cannot_be_overridden_by_known_email(source, resolver):
    observation = make_observation(source, "json", {"resource_id": "account_X", "user_id": "user_UNKNOWN", "email": "old@example.com"}, "$.conflict")
    assert AttributionIndex((observation,)).attribute(0, resolver, CUTOFF).status == "AMBIGUOUS"


def test_unknown_explicit_subject_is_not_replaced_via_resource_join(source, resolver):
    owned = make_observation(source, "json", {"resource_id": "account_X", "user_id": "user_A"}, "$.known")
    different_subject = make_observation(source, "json", {"resource_id": "account_X", "user_id": "user_UNKNOWN"}, "$.unknown")
    match = AttributionIndex((owned, different_subject)).attribute(1, resolver, CUTOFF)
    assert match.status == "UNATTRIBUTED"
    assert not match.user_ids


def test_resource_owner_link_does_not_verify_an_unmapped_contained_email(source, resolver):
    owned = make_observation(source, "activity", {"resource_id": "marketing_X", "user_id": "user_A"}, "$.link", system="marketing_platform", fact_kind="IDENTITY_LINK")
    visible = make_observation(source, "png", {"resource_id": "marketing_X", "email": "unmapped@example.net"}, "$.screen", system="marketing_platform")
    match = AttributionIndex((owned, visible)).attribute(1, resolver, CUTOFF)
    assert match.status == "AMBIGUOUS"
    assert match.user_ids == ("user_A",)
    assert match.uncertainties
    assert any(item.kind == "unverified_subject_identifier" for item in match.basis)
    assert resolver.lookup_identifier("email", "unmapped@example.net", as_of=CUTOFF) == ()


def test_verified_stable_id_still_attributes_a_record_with_a_new_email(source, resolver):
    observation = make_observation(source, "json", {"resource_id": "account_X", "user_id": "user_A", "email": "unmapped@example.net"}, "$.record")
    assert AttributionIndex((observation,)).attribute(0, resolver, CUTOFF).status == "ATTRIBUTED"


def write_request(path):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["case_id", "email", "requested_at", "audit_at", "request_text"])
        writer.writeheader()
        writer.writerow(dict(case_id="synthetic", email="new@example.com", requested_at="2026-03-01T00:00:00Z", audit_at="2026-06-01T00:00:00Z", request_text="Delete my account."))


def test_gap_review_identifies_post_cutoff_proof_without_backfilling(tmp_path, source, resolver):
    request_path = tmp_path / "requests.csv"
    write_request(request_path)
    late = replace(source, captured_at=parse_time("2026-12-01T00:00:00Z"))
    observation = make_observation(late, "json", {"resource_id": "account_X", "user_id": "user_A"}, "$.late")
    catalog = EvidenceCatalog([ParseResult(late, observations=[observation])], resolver)
    reviewed = gap_review(catalog, resolver, request_path)
    assert reviewed[0]["cause"] == "POST_CUTOFF_SUBJECT_EVIDENCE_ONLY"
    assert reviewed[0]["hits"][0]["admissible"] is False


def test_ambiguous_file_candidates_do_not_inflate_confirmed_coverage(tmp_path, source, resolver):
    request_path = tmp_path / "requests.csv"
    write_request(request_path)
    owner = make_observation(source, "activity", {"resource_id": "account_X", "user_id": "user_A"}, "$.owner", fact_kind="IDENTITY_LINK")
    unknown = make_observation(source, "json", {"resource_id": "account_X", "email": "unmapped@example.net"}, "$.unknown")
    catalog = EvidenceCatalog([ParseResult(source, observations=[owner, unknown])], resolver)
    summary = request_coverage(catalog, resolver, request_path)
    assert summary["with_file_evidence"] == 0
    assert summary["with_candidate_file_evidence"] == 1
    assert gap_review(catalog, resolver, request_path)[0]["cause"] == "AMBIGUOUS_OWNERSHIP_RELATIONSHIP"


def test_matching_resource_number_without_ownership_cannot_link_subject(source, resolver):
    identity = resolver.resolve("new@example.com", as_of=CUTOFF)
    observation = make_observation(source, "sql", {"resource_id": "account_A"}, "$.anonymous", system="account_service")
    catalog = EvidenceCatalog([ParseResult(source, observations=[observation])], resolver)
    assert catalog.observations_for_identity(identity, CUTOFF) == ()


def test_bordered_panes_do_not_mix_owners_on_same_baseline():
    words = [TextRegion("account_X", (30, 100, 130, 115), .99), TextRegion("old@example.com", (150, 100, 280, 115), .99), TextRegion("decoy@example.com", (430, 100, 580, 115), .99)]
    lines = panel_lines(words, 400, sidebar_width=200)
    assert len(lines) == 2
    assert all(not ("old@example.com" in line.text and "decoy@example.com" in line.text) for _, line in lines)


def test_explicit_panel_owner_has_resource_and_pixel_provenance(source, resolver):
    lines = [TextRegion("account_X", (430, 310, 550, 325), .99), TextRegion("Owner old@example.com", (430, 350, 650, 365), .99)]
    records = sidebar_ownership(lines, source, method="test_ocr", image_height=1000)
    assert len(records) == 1
    assert records[0].resource_id == "account_X"
    assert records[0].fields["owner_bbox"] == (430, 350, 650, 365)
    assert AttributionIndex(tuple(records)).attribute(0, resolver, CUTOFF).user_ids == ("user_A",)


def test_plain_nearby_text_is_not_an_explicit_panel_owner(source):
    lines = [TextRegion("account_X", (430, 310, 550, 325), .99), TextRegion("old@example.com", (430, 350, 650, 365), .99)]
    assert sidebar_ownership(lines, source, method="test_ocr", image_height=1000) == []


def test_activity_history_is_not_selected_resource_ownership(source):
    lines = [TextRegion("account_X", (430, 310, 550, 325), .99), TextRegion("Activity", (430, 350, 500, 365), .99), TextRegion("subject user_B", (430, 390, 600, 405), .99)]
    assert sidebar_ownership(lines, source, method="test_ocr", image_height=1000) == []


def test_no_panel_gutter_is_inferred_from_a_blank_image():
    from PIL import Image
    assert detect_panel_gutter(Image.new("RGB", (900, 700), "white")) is None


def test_same_resource_id_in_other_system_or_replica_does_not_link(source, resolver):
    owned = make_observation(source, "sql", {"resource_id": "same", "user_id": "user_A"}, "one", system="account_service", replica="primary")
    other = make_observation(source, "sql", {"resource_id": "same"}, "two", system="search_service", replica="primary")
    replica = make_observation(source, "sql", {"resource_id": "same"}, "three", system="account_service", replica="replica")
    index = AttributionIndex((owned, other, replica))
    assert index.attribute(1, resolver, CUTOFF).status == "UNATTRIBUTED"
    assert index.attribute(2, resolver, CUTOFF).status == "UNATTRIBUTED"


def test_explicit_parent_relationship_is_used(source, resolver):
    parent = make_observation(source, "json", {"resource_id": "support_X", "user_id": "user_A"}, "parent", system="support_platform")
    child = make_observation(source, "json", {"resource_id": "attachment_X", "parent_resource_id": "support_X", "parent_system": "support_platform"}, "child", system="support_platform")
    index = AttributionIndex((parent, child))
    assert index.attribute(1, resolver, CUTOFF).user_ids == ("user_A",)
    matches = index.for_identity(resolver.resolve("new@example.com", as_of=CUTOFF), resolver, CUTOFF)
    assert len(matches) == 2


def test_later_capture_cannot_attribute_earlier_observation(source, resolver):
    earlier = make_observation(source, "json", {"resource_id": "account_X"}, "early")
    later = make_observation(replace(source, captured_at=parse_time("2026-12-01T00:00:00Z")), "json", {"resource_id": "account_X", "user_id": "user_A"}, "late")
    index = AttributionIndex((earlier, later))
    assert index.attribute(0, resolver, CUTOFF).status == "UNATTRIBUTED"
    assert index.attribute(1, resolver, CUTOFF).status == "EXCLUDED_AFTER_CUTOFF"


def test_explicit_artifact_reference_link_has_provenance(source, resolver):
    link = make_observation(source, "activity", {"resource_id": "object_X", "display_reference": "receipt.pdf", "user_id": "user_A"}, "activity", system="object_storage", fact_kind="IDENTITY_LINK")
    image = make_observation(source, "png", {"display_references": ["receipt.pdf"]}, "region", system="object_storage", fact_kind="DOCUMENT")
    decoy = make_observation(source, "png", {"display_references": ["receipt2.pdf"]}, "decoy", system="object_storage", fact_kind="DOCUMENT")
    index = AttributionIndex((link, image, decoy))
    assert index.attribute(1, resolver, CUTOFF).user_ids == ("user_A",)
    assert index.attribute(2, resolver, CUTOFF).status == "UNATTRIBUTED"
    assert index.attribute(1, resolver, CUTOFF).basis[0].source_observation_id == link.observation_id


def test_mention_only_email_does_not_prove_ownership(source, resolver):
    observation = make_observation(source, "json", {"resource_id": "account_X", "message": "A person mentioned old@example.com"}, "$.mention")
    assert AttributionIndex((observation,)).attribute(0, resolver, CUTOFF).status == "UNATTRIBUTED"


def test_observation_event_after_cutoff_is_excluded(source, resolver):
    observation = make_observation(source, "json", {"resource_id": "account_X", "user_id": "user_A", "observed_at": "2026-12-01T00:00:00Z"}, "$.future")
    assert AttributionIndex((observation,)).attribute(0, resolver, CUTOFF).status == "EXCLUDED_AFTER_CUTOFF"


def test_activity_correlation_keeps_claims_and_activity_id(tmp_path, source, resolver):
    path = tmp_path / "activity.csv"
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames="activity_id,event_time,event_type,source_system,target_system,resource_id,reported_result,details".split(","))
        writer.writeheader()
        writer.writerow(dict(activity_id="activity_X", event_time="2026-02-01T00:00:00Z", event_type="LINK_RESOURCE_IDENTITY", source_system="catalog", target_system="account_service", resource_id="account_X", reported_result="SUCCESS", details="Catalog linked account_X to user_A and old@example.com."))
        writer.writerow(dict(activity_id="activity_Y", event_time="2026-02-01T00:00:01Z", event_type="DELETE_RECORD", source_system="worker", target_system="account_service", resource_id="account_X", reported_result="SUCCESS", details="Delete reported success."))
    result = parse_activity(path)
    index = AttributionIndex(tuple(result.observations))
    assert result.observations[0].evidence_id == "activity_X"
    assert index.attribute(1, resolver, CUTOFF).user_ids == ("user_A",)
    assert result.observations[1].observed_state is None


def test_failed_activity_link_does_not_establish_ownership(tmp_path, resolver):
    path = tmp_path / "failed.csv"
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow("activity_id,event_time,event_type,source_system,target_system,resource_id,reported_result,details".split(","))
        writer.writerow(["activity_failed", "2026-02-01T00:00:00Z", "LINK_RESOURCE_IDENTITY", "catalog", "account_service", "account_X", "FAILED", "Catalog failed to link account_X to user_A and old@example.com."])
    result = parse_activity(path)
    assert result.observations[0].fact_kind == "OPERATION_CLAIM"
    assert AttributionIndex(tuple(result.observations)).attribute(0, resolver, CUTOFF).status == "UNATTRIBUTED"


def test_manifest_accounts_for_missing_corrupt_unknown_and_path_escape(tmp_path):
    (tmp_path / "bad.json").write_text("{bad")
    (tmp_path / "unknown.bin").write_bytes(b"x")
    manifest = tmp_path / "manifest.csv"
    with manifest.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["file_id", "file_path", "origin", "captured_at"])
        for i, path in enumerate(["missing.log", "bad.json", "unknown.bin", "../escape.sql"]):
            writer.writerow([f"evidence_{i}", path, "test", "2026-01-01T00:00:00Z"])
    catalog = EvidenceCatalog.from_manifest(manifest, tmp_path)
    assert [item.status for item in catalog.results] == ["FAILED", "FAILED", "UNSUPPORTED", "FAILED"]
    assert all(item.limitations for item in catalog.results)


def native_pdf(path):
    import fitz
    with fitz.open() as document:
        page = document.new_page()
        page.insert_text((60, 60), "user_A old@example.com support_X 2026-02-01T01:02:03Z")
        for y in (100, 125, 150):
            page.draw_line((50, y), (400, y))
        for x in (50, 220, 400):
            page.draw_line((x, 100), (x, 150))
        page.insert_text((55, 117), "Resource")
        page.insert_text((225, 117), "Owner")
        page.insert_text((55, 142), "account_X")
        page.insert_text((225, 142), "old@example.com")
        document.save(path)


def test_native_pdf_and_tables_preserve_page_boxes_and_exact_identifiers(tmp_path, source):
    path = tmp_path / "native.pdf"
    native_pdf(path)
    pages = extract_pdf_pages(path)
    assert pages[0].methods[0] == "pymupdf_native"
    assert "pdfplumber_tables" in pages[0].methods
    assert pages[0].blocks[0].bbox is not None
    assert pages[0].page_number == 1
    assert "old@example.com" in pages[0].text
    assert "2026-02-01T01:02:03Z" in pages[0].text
    assert pages[0].tables[0]["rows"][1] == ["account_X", "old@example.com"]


def test_native_pdf_does_not_call_ocr(tmp_path):
    path = tmp_path / "native.pdf"
    native_pdf(path)
    class NoOCR:
        def extract(self, content):
            pytest.fail("Native PDF should not call OCR")
    extract_pdf_pages(path, ocr=NoOCR())


def scanned_pdf(path):
    import fitz
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("RGB", (1400, 240), "white")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("arial.ttf", 36)
    except OSError:
        font = ImageFont.load_default(size=36)
    draw.text((20, 50), "user_A old@example.com account_X", font=font, fill="black")
    png = io.BytesIO()
    image.save(png, format="PNG")
    with fitz.open() as document:
        page = document.new_page(width=700, height=120)
        page.insert_image(page.rect, stream=png.getvalue())
        document.save(path)


def test_scanned_pdf_uses_real_tesseract_and_has_word_confidence(tmp_path):
    path = tmp_path / "scanned.pdf"
    scanned_pdf(path)
    pages = extract_pdf_pages(path, ocr=TesseractOCR())
    assert "tesseract_ocr" in pages[0].methods, pages[0].limitations
    assert "old@example.com" in pages[0].text
    assert any(block.confidence is not None for block in pages[0].blocks)


def test_scanned_pdf_without_ocr_is_explicitly_unresolved(tmp_path):
    path = tmp_path / "scanned.pdf"
    scanned_pdf(path)
    page = extract_pdf_pages(path)[0]
    assert any("OCR not configured" in message for message in page.limitations)


def test_corrupt_pdf_is_failed_not_empty_evidence(tmp_path, source):
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"not pdf")
    result = parse_pdf(path, source)
    assert result.status == "FAILED"
    assert result.limitations


def test_secondary_pdf_extractor_recovers_native_failure(tmp_path, monkeypatch):
    import fitz
    path = tmp_path / "native.pdf"
    native_pdf(path)
    def failure(*args, **kwargs):
        raise RuntimeError("native extraction failed")
    monkeypatch.setattr(fitz.Page, "get_text", failure)
    page = extract_pdf_pages(path)[0]
    assert "pdfplumber_text" in page.methods
    assert "old@example.com" in page.text
    assert page.limitations


def test_image_without_tesseract_has_explicit_failure(source):
    path = ROOT / "dataset/evidence/images/marketing_profile_console.png"
    result = parse_image(path, source, ocr=None)
    assert result.status == "FAILED"
    assert "Tesseract" in result.limitations[0]


def test_configured_but_unavailable_tesseract_is_reported(source, monkeypatch):
    ocr = TesseractOCR()
    def unavailable():
        raise RuntimeError("Tesseract executable unavailable")
    monkeypatch.setattr(ocr, "_configure", unavailable)
    result = parse_image(ROOT / "dataset/evidence/images/marketing_profile_console.png", source, ocr=ocr)
    assert result.status == "FAILED"
    assert "unavailable" in result.limitations[0]


def test_actual_supplied_pdfs_and_pngs_are_processed():
    ocr = TesseractOCR(ROOT / ".cache/evidence")
    documents = list((ROOT / "dataset/evidence/documents").glob("*.pdf"))
    assert len(documents) == 4
    for path in documents:
        pages = extract_pdf_pages(path, ocr=ocr)
        assert pages and all(page.text.strip() for page in pages)
        assert all(page.methods[0] == "pymupdf_native" for page in pages)
    for path in (ROOT / "dataset/evidence/images").glob("*.png"):
        words = ocr.extract(path.read_bytes())
        assert words, path
        assert all(word.bbox is not None for word in words)


def test_deterministic_duplicate_observation_preserves_distinct_locations(source):
    first = make_observation(source, "json", {"resource_id": "account_X"}, "$.records[0]")
    second = make_observation(source, "json", {"resource_id": "account_X"}, "$.records[1]")
    assert first.observation_id != second.observation_id
    assert first == make_observation(source, "json", {"resource_id": "account_X"}, "$.records[0]")


def test_visual_fallback_schema_cache_and_measured_usage(tmp_path):
    class Provider:
        provider_id, model_id = "test", "test-only"
        calls = 0
        def settings_for_cache(self):
            return {"schema": "v1"}
        def extract(self, image_bytes, prompt):
            self.calls += 1
            return ProviderResponse({"regions": [{"text": "user_A", "bbox": [1, 2, 30, 40], "confidence": 0.8}], "limitations": []}, 10, 5, 15, 0.001)
    provider = Provider()
    tracker = IntentUsageTracker()
    fallback = VisualFallback(provider, cache=IntentCache(tmp_path / "cache.sqlite"), usage=tracker)
    assert fallback.extract(b"image")[0][0].text == "user_A"
    fallback.extract(b"image")
    assert provider.calls == 1
    assert tracker.summary()["total_tokens"] == 15
    assert tracker.summary()["cache_hits"] == 1
    with pytest.raises(ValueError):
        validate_visual_payload({"regions": [{"text": "invented", "bbox": [-1, 0, 2, 3], "confidence": 2}], "limitations": []})
