"""Screenshot OCR retaining word boxes, row boundaries and explicit uncertainty."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import io
import re

from .common import RESOURCE, resource_tokens, make_observation, tokens
from .models import EvidenceFile, ParseResult, TextRegion
from .ocr import TesseractOCR, panel_lines, spatial_lines, detect_panel_gutter


def sidebar_ownership(lines, evidence, *, method, image_height):
    """Require a bordered panel, resource heading and explicit ownership label."""
    headings = []
    for line in lines:
        if line.bbox is None or line.bbox[1] < image_height * .25:
            continue
        match = re.fullmatch(r"(?:(?:Raw document|Raw event)\s*[-:·]?\s*)?([\w]+)(?:\s*[-:·]\s*Raw event)?", line.text, re.IGNORECASE)
        if match and RESOURCE.fullmatch(match[1]):
            headings.append((line, match[1]))
    if len(headings) != 1:
        return []
    heading, resource = headings[0]
    records = []
    for index, line in enumerate(lines):
        if not line.bbox or line.bbox[1] <= heading.bbox[3]:
            continue
        if re.fullmatch(r"Activity|History|Related records|Events", line.text, re.IGNORECASE):
            break
        match = re.fullmatch(r"(Owner|Account|Selector|customer_reference|subject)\s+(.+)", line.text, re.IGNORECASE)
        if match is None:
            continue
        identifiers = tokens(match[2], "labeled_panel_ownership", "subject")
        if not identifiers:
            continue
        fields = {"resource_id": resource, "owner_label": match[1], "owner_value": match[2], "heading_bbox": heading.bbox, "owner_bbox": line.bbox, "layout_basis": "bordered_sidebar_resource_heading_and_explicit_owner_label"}
        uncertainties = ("Low OCR confidence in panel heading or ownership field; review image.",) if any(score is not None and score < .8 for score in [heading.confidence, line.confidence]) else ()
        records.append(make_observation(evidence, "png", fields, f"panel:sidebar/{method}/ownership:{index}", raw=heading.text + "\n" + line.text, method=method, fact_kind="DOCUMENT", identifiers=identifiers, uncertainties=uncertainties))
    return records


def parse_image(path: Path, evidence: EvidenceFile, *, ocr: TesseractOCR | None = None, visual_fallback=None) -> ParseResult:
    result = ParseResult(evidence, status="LIMITED")
    try:
        from PIL import Image
        with Image.open(path) as image:
            image.verify()
        image = Image.open(path).convert("RGB")
        if ocr is None:
            raise RuntimeError("Tesseract OCR is not configured")
        words = ocr.extract(path.read_bytes())
        gutter = detect_panel_gutter(image)
        segmented = panel_lines(words, gutter, sidebar_width=image.width - gutter if gutter else None)
        result.metadata["panel_gutter_x"] = gutter
        result.metadata["words"] = [asdict(word) for word in words]
        result.metadata["method"] = "tesseract_ocr"
        if not words:
            result.limitations.append("OCR returned no text. Image is unresolved; this is not absence evidence.")
        else:
            result.limitations.append("Screenshot OCR needs review for identifier errors and layout associations; no fuzzy correction is performed.")
        for number, (panel, line) in enumerate(segmented, 1):
            uncertainties = []
            if line.confidence is not None and line.confidence < 0.8:
                uncertainties.append("Low OCR confidence; review exact identifiers against the image.")
            fields = {"text": line.text, "bbox": line.bbox, "ocr_confidence": line.confidence, "panel": panel}
            fields["display_references"] = re.findall(r"(?<![\w])[\w-]+\.(?:pdf|zip|tar\.zst)(?![\w])", line.text)
            resources = resource_tokens(line.text)
            if len(resources) == 1:
                fields["resource_id"] = resources[0]
            result.observations.append(make_observation(evidence, "png", fields, f"region:{number}", raw=line.text, method="tesseract_ocr", fact_kind="DOCUMENT", identifiers=tokens(line.text, "ocr_line", "subject"), uncertainties=tuple(uncertainties)))
        if gutter is not None:
            primary_lines = [line for panel, line in segmented if panel == "sidebar"]
            ownership = sidebar_ownership(primary_lines, evidence, method="tesseract_ocr", image_height=image.height)
            try:
                x0, y0 = int(gutter) + 1, int(image.height * .25)
                crop = image.crop((x0, y0, image.width, image.height))
                buffer = io.BytesIO()
                crop.save(buffer, format="PNG")
                supplemental = ocr.extract(buffer.getvalue(), psm=6)
                mapped = [TextRegion(word.text, (word.bbox[0] + x0, word.bbox[1] + y0, word.bbox[2] + x0, word.bbox[3] + y0), word.confidence) for word in supplemental if word.bbox]
                result.metadata["supplemental_words"] = [asdict(word) for word in mapped]
                result.metadata["supplemental_method"] = "tesseract_ocr_psm6_sidebar"
                supplemental_lines = spatial_lines(mapped, max_gap=(image.width - gutter) * .33)
                for number, line in enumerate(supplemental_lines, 1):
                    issues = ("Low supplemental OCR confidence; retain original reading for review.",) if line.confidence is not None and line.confidence < .8 else ()
                    fields = {"text": line.text, "bbox": line.bbox, "ocr_confidence": line.confidence, "panel": "sidebar", "display_references": re.findall(r"(?<![\w])[\w-]+\.(?:pdf|zip|tar\.zst)(?![\w])", line.text)}
                    resources = resource_tokens(line.text)
                    if len(resources) == 1:
                        fields["resource_id"] = resources[0]
                    result.observations.append(make_observation(evidence, "png", fields, f"supplemental_region:{number}", raw=line.text, method="tesseract_ocr_psm6_sidebar", fact_kind="DOCUMENT", identifiers=tokens(line.text, "ocr_line", "subject"), uncertainties=issues))
                ownership.extend(sidebar_ownership(supplemental_lines, evidence, method="tesseract_ocr_psm6_sidebar", image_height=image.height))
            except Exception as exc:
                result.limitations.append(f"Supplemental sidebar OCR failed: {type(exc).__name__}: {exc}")
            readings = {}
            for record in ownership:
                readings.setdefault((record.resource_id, record.fields["owner_label"].casefold()), set()).add(record.fields["owner_value"])
            from dataclasses import replace
            for record in ownership:
                variants = readings[(record.resource_id, record.fields["owner_label"].casefold())]
                if len(variants) > 1:
                    record = replace(record, identifiers=tuple(replace(item, role="mention") for item in record.identifiers), uncertainties=record.uncertainties + ("Conflicting OCR ownership readings retained; no spelling correction or direct identity assertion.",))
                result.observations.append(record)
    except Exception as exc:
        result.status = "FAILED"
        result.limitations.append(f"Image OCR failed: {type(exc).__name__}: {exc}")
    important = [item for item in result.observations if item.identifiers or item.resource_id or item.fields.get("display_references")]
    if visual_fallback and (not important or any(item.uncertainties for item in important)):
        try:
            regions, limitations = visual_fallback.extract(path.read_bytes())
            result.limitations.extend(limitations)
            for number, region in enumerate(regions, 1):
                result.observations.append(make_observation(evidence, "png", {"text": region.text, "bbox": region.bbox}, f"model_region:{number}", raw=region.text, method="multimodal_model", fact_kind="DOCUMENT", identifiers=tokens(region.text), uncertainties=("Model interpretation requires review against image; conflicts must not overwrite OCR.",)))
            result.status = "LIMITED"
        except Exception as exc:
            result.limitations.append(f"Multimodal fallback failed: {type(exc).__name__}: {exc}")
    return result
