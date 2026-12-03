"""Page extraction: PyMuPDF native blocks, pdfplumber tables/text, then OCR."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import re

from .common import resource_tokens, make_observation, tokens
from .models import EvidenceFile, Identifier, PageExtraction, ParseResult, TextRegion
from .ocr import TesseractOCR, spatial_lines


def extract_pdf_pages(path: Path, *, ocr: TesseractOCR | None = None, visual_fallback=None) -> list[PageExtraction]:
    import fitz

    pages = []
    try:
        import pdfplumber
        secondary = pdfplumber.open(path)
    except Exception as exc:
        secondary = None
        secondary_error = f"pdfplumber unavailable: {type(exc).__name__}"
    with fitz.open(path) as document:
        try:
            for index, page in enumerate(document):
                blocks = []
                limitations = []
                methods = []
                try:
                    native = page.get_text("text", sort=True)
                    blocks = [TextRegion(block[4], tuple(block[:4])) for block in page.get_text("blocks", sort=True) if block[6] == 0]
                    methods.append("pymupdf_native")
                except Exception as exc:
                    native = ""
                    limitations.append(f"PyMuPDF page extraction failed: {type(exc).__name__}")
                text = native
                tables = []
                if secondary:
                    try:
                        second_page = secondary.pages[index]
                        for table in second_page.find_tables():
                            tables.append({"bbox": list(table.bbox), "rows": table.extract()})
                        if tables:
                            methods.append("pdfplumber_tables")
                        second_text = second_page.extract_text(layout=False) or ""
                        # Retain separately when a secondary extractor recovers missing tokens.
                        if set(second_text.split()) - set(native.split()):
                            methods.append("pdfplumber_text")
                            text = native + "\n" + second_text if native.strip() else second_text
                            blocks.append(TextRegion(second_text))
                    except Exception as exc:
                        limitations.append(f"pdfplumber page failed: {type(exc).__name__}")
                else:
                    limitations.append(secondary_error)
                image_based = bool(page.get_images()) and len(text.strip()) < 200
                insufficient = len(text.strip()) < 24 or "\ufffd" in text or image_based
                if insufficient:
                    pixels = None
                    ocr_text = ""
                    if ocr is None:
                        limitations.append("Native text insufficient; OCR not configured. Empty extraction proves no absence.")
                    else:
                        try:
                            pixels = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                            words = ocr.extract(pixels.tobytes("png"))
                            ocr_lines = spatial_lines(words)
                            methods.append("tesseract_ocr")
                            # OCR coordinates converted from rendered pixels to PDF points.
                            blocks.extend(TextRegion(word.text, tuple(v / 2 for v in word.bbox) if word.bbox else None, word.confidence) for word in words)
                            ocr_text = "\n".join(line.text for line in ocr_lines)
                            text += "\n" + ocr_text
                            limitations.append("OCR text is probabilistic; identifiers require exact-match validation and low-confidence review.")
                            if not ocr_text.strip():
                                limitations.append("OCR produced no usable text; page remains unresolved.")
                        except Exception as exc:
                            limitations.append(f"Required OCR failed: {type(exc).__name__}: {exc}")
                    if visual_fallback and (not ocr_text.strip() or any(block.confidence is not None and block.confidence < 0.8 for block in blocks)):
                        try:
                            pixels = pixels or page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                            regions, issues = visual_fallback.extract(pixels.tobytes("png"))
                            methods.append("multimodal_model")
                            blocks.extend(TextRegion(region.text, tuple(v / 2 for v in region.bbox) if region.bbox else None, region.confidence) for region in regions)
                            text += "\n" + "\n".join(region.text for region in regions)
                            limitations.extend(issues + ["Model transcription requires review; native/OCR disagreements remain unresolved."])
                        except Exception as exc:
                            limitations.append(f"Multimodal fallback failed: {type(exc).__name__}: {exc}")
                pages.append(PageExtraction(index + 1, text, methods, blocks, tables, limitations))
        finally:
            if secondary:
                secondary.close()
    return pages


def parse_pdf(path: Path, evidence: EvidenceFile, *, ocr: TesseractOCR | None = None, visual_fallback=None) -> ParseResult:
    result = ParseResult(evidence)
    try:
        pages = extract_pdf_pages(path, ocr=ocr, visual_fallback=visual_fallback)
        result.metadata["pages"] = [asdict(page) for page in pages]
        for page in pages:
            result.limitations.extend(f"page {page.page_number}: {message}" for message in page.limitations)
            # A page is retained as a document, not as a Cartesian user/resource join.
            fields = {"text": page.text, "blocks": [asdict(block) for block in page.blocks], "tables": page.tables}
            users = {item.value for item in tokens(page.text) if item.kind == "user_id"}
            emails = {item.value for item in tokens(page.text) if item.kind == "email"}
            single_subject = len(users) <= 1 and len(emails) <= 1 and bool(users or emails)
            resources = set(resource_tokens(page.text))
            if single_subject and len(resources) == 1:
                fields["resource_id"] = next(iter(resources))
            # A scoped native attachment is itself a remaining content copy.
            # This observes the artifact, never a state claimed by its prose.
            native = bool(page.methods) and all(method in {"pymupdf_native", "pdfplumber_text", "pdfplumber_tables"} for method in page.methods)
            labeled_reference = any(resource_tokens(line) and re.search(
                r"\b(?:(?:support|attachment)\s+(?:reference|id)|resource_id\s*[:=])", line, re.I)
                for line in page.text.splitlines())
            artifact = (evidence.origin == "support_platform" and single_subject and len(resources) == 1
                        and native and not page.limitations and labeled_reference)
            if artifact:
                fields["result"] = "FOUND"
                fields["record_type"] = "SUPPORT_ATTACHMENT"
            result.observations.append(make_observation(evidence, "pdf", fields, f"page:{page.page_number}", raw=page.text, method="+".join(page.methods), fact_kind="ARTIFACT_CONTENT" if artifact else "DOCUMENT", identifiers=tokens(page.text, role="subject" if single_subject else "mention"), uncertainties=tuple(page.limitations)))
            # Lines with explicit subject/resource references can be independently attributed.
            for line_no, line in enumerate(page.text.splitlines(), 1):
                identifiers = tokens(line, "line", "subject")
                resources = resource_tokens(line)
                if not identifiers:
                    continue
                row = {"text": line}
                if len(resources) == 1:
                    row["resource_id"] = resources[0]
                result.observations.append(make_observation(evidence, "pdf", row, f"page:{page.page_number}/line:{line_no}", raw=line, method="+".join(page.methods), fact_kind="DOCUMENT", identifiers=identifiers))
        if result.limitations:
            result.status = "LIMITED"
        if not pages:
            result.status = "FAILED"
            result.limitations.append("PDF has no pages; evidence requires review.")
    except Exception as exc:
        result.status = "FAILED"
        result.limitations.append(f"PDF extraction failed: {type(exc).__name__}: {exc}")
    return result
