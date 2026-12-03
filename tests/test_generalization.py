"""A–J metamorphic checks. All mutations use temporary copies/synthetic data."""
import csv
import json
import re
import shutil
from dataclasses import replace
from pathlib import Path
import pytest
from test_policy import policy, resolver, obs, evaluate, ROOT, CUTOFF
from code.planner import build_plan, validate_output
from code.planner.pipeline import AuditPipeline, read_csv, hashes
from code.evidence.catalog import EvidenceCatalog
from code.evidence.ocr import TesseractOCR
from code.identity import IdentityResolver, IdentitySnapshot
from code.evidence.common import parse_time


def signature(rows):
    return [(p.deletion_status, p.steps, p.review_reasons,
             [(f.required_operation, f.outcome, f.reason_code, f.system_id, f.resource_id, f.evidence_ids) for f in e.findings]) for e, p, _ in rows]


@pytest.fixture(scope="module")
def production():
    engine = AuditPipeline(ROOT / "dataset", ROOT / ".cache")
    requests = read_csv(ROOT / "dataset/deletion_requests.csv") + read_csv(ROOT / "dataset/sample_deletion_requests.csv")
    return engine, requests, engine.predict(requests)


def test_A_all_evidence_renamed_I_reference_absent(tmp_path, production):
    engine, requests, baseline = production
    before = hashes(ROOT / "dataset")
    copied = tmp_path / "dataset"
    shutil.copytree(ROOT / "dataset", copied)
    (copied / "sample_output.csv").unlink()  # Temporary copy only.
    rows = read_csv(copied / "evidence_files.csv")
    for index, row in enumerate(rows):
        source = copied / row["file_path"]
        target = source.with_name(f"renamed-{index}.blob")
        source.rename(target)
        row["file_path"] = target.relative_to(copied).as_posix()
    with (copied / "evidence_files.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    renamed = AuditPipeline(copied, ROOT / ".cache")
    assert len(renamed.catalog.results) == len(engine.catalog.results)
    assert signature(renamed.predict(requests)) == signature(baseline)
    assert hashes(ROOT / "dataset") == before


def test_B_case_renaming_and_repeated_full_execution(production, tmp_path):
    engine, requests, baseline = production
    renamed = [{**r, "case_id": "renamed-" + r["case_id"]} for r in requests]
    assert signature(engine.predict(renamed)) == signature(baseline)
    assert signature(engine.predict(requests)) == signature(baseline)
    full = [row for row in baseline if row[1].case_id in {r["case_id"] for r in read_csv(ROOT / "dataset/deletion_requests.csv")}]
    first, second = tmp_path / "first.csv", tmp_path / "second.csv"
    engine.write_output(first, full)
    engine.write_output(second, full)
    assert first.read_bytes() == second.read_bytes()
    assert validate_output(first, [r[1].case_id for r in full], valid_evidence_ids=engine.valid_evidence_ids, evaluations={e.case_id: e for e, _, _ in full}) == 518


@pytest.mark.parametrize("uid,rid,fid", [("person-c71", "record-z92", "capture-303"), ("9a2c-7e1b", "27e-a7", "doc.new")])
def test_C_opaque_identity_resource_and_file_renaming(policy, resolver, uid, rid, fid):
    original = obs(result="FOUND", record_type="USER_PROFILE")
    baseline = build_plan(evaluate(policy, resolver, [original]))
    renamed_resolver = IdentityResolver([IdentitySnapshot(uid, "Alex Example", "new@example.com", "+1 123 4567", "a" * 64, parse_time("2026-01-02T00:00:00Z"))], [])
    from code.evidence.common import make_observation
    from code.evidence.models import EvidenceFile
    renamed = make_observation(EvidenceFile(fid, "never-seen", "account_service", original.captured_at), "json",
        {**original.fields, "resource_id": rid, "user_id": uid}, "row:1")
    result = build_plan(evaluate(policy, renamed_resolver, [renamed]))
    assert result.deletion_status == baseline.deletion_status
    assert [s["operation"] for s in result.steps] == [s["operation"] for s in baseline.steps]
    assert {s["resource_id"] for s in result.steps} == {rid}
    assert result.steps[0]["evidence_id"] == fid


def create_image(path, text):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("DejaVuSans.ttf", 28) if Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf").exists() else ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 28)
    image = Image.new("RGB", (1800, 300), "white")
    ImageDraw.Draw(image).text((40, 60), text, font=font, fill="black", spacing=22)
    image.save(path)


def write_manifest(path, files):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["file_id", "file_path", "origin", "captured_at"])
        for index, file in enumerate(files):
            writer.writerow([f"new-proof-{index}", file.name, "account_service", "2026-03-01T00:00:00Z"])


def test_D_new_native_pdf_scanned_pdf_png_E_changed_pixels(tmp_path):
    import fitz
    text = "resource_id: RZ739 user_id: PersonQ739\nresult: FOUND\nobserved_at: 2026-02-01T00:00:00Z"
    png, native, scan = [tmp_path / name for name in ("novel.png", "novel.pdf", "scan.pdf")]
    create_image(png, text)
    with fitz.open() as doc:
        page = doc.new_page(width=1000, height=400)
        page.insert_text((40, 60), text, fontsize=16)
        doc.save(native)
    with fitz.open() as doc:
        page = doc.new_page(width=900, height=150)
        page.insert_image(page.rect, filename=str(png))
        doc.save(scan)
    write_manifest(tmp_path / "evidence_files.csv", [native, scan, png])
    resolver = IdentityResolver([IdentitySnapshot("PersonQ739", "Test", "novel@example.com", "", "", parse_time("2026-01-01T00:00:00Z"))], [])
    ocr = TesseractOCR(cache_dir=tmp_path / "cache")
    catalog = EvidenceCatalog.from_manifest(tmp_path / "evidence_files.csv", identity_resolver=resolver, ocr=ocr)
    identity = resolver.resolve("novel@example.com", as_of=CUTOFF)
    attributed = catalog.observations_for_identity(identity, CUTOFF)
    for result in catalog.results:
        assert result.status != "FAILED", result.limitations
        assert any(o.resource_id == "RZ739" for o in result.observations)
        assert any(a.observation.evidence_id == result.evidence.file_id and a.status == "ATTRIBUTED" for a in attributed)
        assert "FOUND" in "\n".join(o.raw_content for o in result.observations)
    assert "pymupdf_native" in catalog.results[0].metadata["pages"][0]["methods"]
    assert "tesseract_ocr" in catalog.results[1].metadata["pages"][0]["methods"]
    assert ocr.calls == 2
    create_image(png, text.replace("FOUND", "ABSENT").replace("RZ739", "RZ840"))
    changed = EvidenceCatalog.from_manifest(tmp_path / "evidence_files.csv", identity_resolver=resolver, ocr=ocr)
    assert "ABSENT" in "\n".join(o.raw_content for o in changed.results[2].observations)
    assert [o.raw_content for o in changed.results[2].observations] != [o.raw_content for o in catalog.results[2].observations]
    assert changed.results[2].limitations  # OCR may read zero as O; never repair it.
    assert changed.results[2].content_hash != catalog.results[2].content_hash
    assert ocr.calls == 3 and ocr.cache_hits == 1
    # Dynamic OCR evidence stays uncertain for temporal state, not a trusted guess.
    from code.temporal.timeline import project
    assert all(not project(o).reliable for o in changed.results[2].observations)
    from code.temporal import TemporalReconstructor
    from code.policy import PolicyEngine
    from code.intent import IntentClassifier
    evaluation = PolicyEngine.from_csv(ROOT / "dataset/deletion_rules.csv").evaluate_request(
        dict(case_id="new", email="novel@example.com", audit_at=CUTOFF, request_text="Delete my account."),
        TemporalReconstructor(changed), classifier=IntentClassifier())
    assert evaluation.reconstruction.resources
    assert all(f.outcome == "INDETERMINATE" for f in evaluation.findings)
    assert not build_plan(evaluation).steps  # extracted prose is not invented structured state


def test_F_remove_evidence_drops_unsupported_steps(policy, resolver):
    assert build_plan(evaluate(policy, resolver, [obs(result="FOUND")])).steps
    missing = build_plan(evaluate(policy, resolver, []))
    assert missing.steps == () and missing.review_reasons


def test_G_after_cutoff_excluded(policy, resolver):
    current = obs(result="FOUND")
    assert build_plan(evaluate(policy, resolver, [current])).steps
    late = replace(current, captured_at=parse_time("2027-01-01T00:00:00Z"))
    evaluation = evaluate(policy, resolver, [late])
    assert evaluation.reconstruction.excluded_evidence
    assert not build_plan(evaluation).steps


def test_H_loaded_policy_change_changes_obligations_and_plan(tmp_path, policy, resolver):
    from code.policy import PolicyEngine
    path = tmp_path / "deletion_rules.csv"
    rows = read_csv(ROOT / "dataset/deletion_rules.csv")
    for row in rows:
        if row["data_category"] == "USER_PROFILE":
            row["required_action"] = "RETAIN"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    observations = [obs(result="FOUND")]
    before = build_plan(evaluate(policy, resolver, observations))
    after = build_plan(evaluate(PolicyEngine.from_csv(path), resolver, observations))
    assert before.deletion_status == "INCOMPLETE" and after.deletion_status == "COMPLETE"
    assert [s["operation"] for s in after.steps] == ["VERIFY_RECORD_PRESENT"]


def test_J_production_scan_and_reference_read_isolation():
    import ast
    violations = []
    known_literals = set()
    for name in ("deletion_requests.csv", "sample_deletion_requests.csv", "user_identities.csv", "system_activity.csv", "evidence_files.csv"):
        for row in read_csv(ROOT / "dataset" / name):
            known_literals.update(row[k] for k in ("case_id", "email", "user_id", "resource_id", "file_id") if row.get(k))
            if row.get("file_path"):
                known_literals.add(Path(row["file_path"]).name)
    corpus_pattern = re.compile(r"(?<![\w])(?:" + "|".join(re.escape(v) for v in sorted(known_literals, key=len, reverse=True)) + r")(?![\w])")
    for path in (ROOT / "code").rglob("*.py"):
        if "evaluation" in path.parts or path.name in {"diagnostics.py", "acceptance_review.py"}:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                value = node.value
                if corpus_pattern.search(value) or re.search(r"\b(?:case|evidence|user|account|support|backup|analytics|export)_\d+\b|\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|\bsample_output\.csv\b|\b[\w-]+\.(?:pdf|png)\b", value):
                    violations.append(f"{path.relative_to(ROOT)}:{node.lineno}: {value[:160]}")
    assert violations == []


def test_failed_extraction_cannot_silently_certify_completion(production):
    from code.evidence.models import EvidenceFile, ParseResult
    engine, requests, baseline = production
    clone = AuditPipeline.__new__(AuditPipeline)
    clone.__dict__.update(engine.__dict__)
    failed = ParseResult(EvidenceFile("unread-source", "new.png", "unknown", parse_time("2020-01-01T00:00:00Z")), status="FAILED", limitations=["Tesseract unavailable"])
    clone.catalog = EvidenceCatalog(list(engine.catalog.results) + [failed], engine.catalog.resolver)
    complete_id = next(p.case_id for _, p, _ in baseline if p.deletion_status == "COMPLETE")
    result = clone.predict([r for r in requests if r["case_id"] == complete_id])[0][1]
    assert result.deletion_status == "INCOMPLETE"
    assert "EXTRACTION_COVERAGE_LIMITED" in result.review_reasons


def test_handover_category_is_not_a_cross_user_trace(tmp_path, resolver):
    from code.evidence.log_parser import parse_log
    from code.evidence.models import EvidenceFile
    path = tmp_path / "handover.txt"
    path.write_text("- 2026-03-01T00:00:00Z | analytics_platform | metrics-first | ANALYTICS_PROFILE | IDENTIFIABLE | new@example.com\n"
                    "- 2026-03-01T00:00:00Z | analytics_platform | metrics-other | ANALYTICS_PROFILE | ANONYMIZED | no direct identifier\n", encoding="utf-8")
    parsed = parse_log(path, EvidenceFile("new-file", path.name, "handover", parse_time("2026-03-01T00:00:00Z")))
    assert all("trace_id" not in o.fields and "event" not in o.fields for o in parsed.observations)
    assert parsed.observations[1].fact_kind == "OBSERVATION"
    catalog = EvidenceCatalog([parsed], resolver)
    assert catalog.index.attribute(1, resolver, parse_time(CUTOFF)).status == "UNATTRIBUTED"
