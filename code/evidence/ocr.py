"""Local Tesseract OCR with content-addressed caching and original word boxes."""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import sqlite3
from pathlib import Path

from .models import TextRegion


class TesseractOCR:
    VERSION = "tesseract-layout-v1"

    def __init__(self, cache_dir: str | Path | None = None, *, timeout: int = 60):
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.timeout = timeout
        self.calls = 0
        self.cache_hits = 0
        self._version = None

    def _configure(self):
        try:
            import pytesseract
        except ImportError as exc:
            raise RuntimeError("pytesseract is unavailable; install requirements-evidence.txt") from exc
        portable = Path(__file__).resolve().parents[2] / ".tools/tesseract/tesseract.exe"
        executable = os.getenv("TESSERACT_CMD") or (str(portable) if portable.is_file() else None) or shutil.which("tesseract")
        if not executable:
            for candidate in (
                Path(__file__).resolve().parents[2] / ".tools/tesseract/tesseract.exe",
                Path(os.getenv("ProgramFiles", "C:/Program Files")) / "Tesseract-OCR/tesseract.exe",
                Path(os.getenv("LOCALAPPDATA", "C:/")) / "Programs/Tesseract-OCR/tesseract.exe",
            ):
                if candidate.is_file():
                    executable = str(candidate)
                    break
        if not executable:
            raise RuntimeError("Tesseract executable unavailable: install Tesseract and set TESSERACT_CMD or PATH; evidence remains unreadable")
        pytesseract.pytesseract.tesseract_cmd = executable
        if self._version is None:
            self._version = str(pytesseract.get_tesseract_version())
        return pytesseract

    def extract(self, image_bytes: bytes, *, psm: int = 11) -> list[TextRegion]:
        from PIL import Image, ImageOps

        pytesseract = self._configure()
        if psm not in {6, 7, 11}:
            raise ValueError("Unsupported OCR page-segmentation mode")
        settings = f"{self.VERSION}|{self._version}|eng|--psm {psm}|scale=2"
        digest = hashlib.sha256(image_bytes + settings.encode()).hexdigest()
        cache_file = self.cache_dir / "ocr.sqlite3" if self.cache_dir else None
        if cache_file:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(cache_file) as db:
                db.execute("CREATE TABLE IF NOT EXISTS ocr_cache (key TEXT PRIMARY KEY, payload TEXT NOT NULL)")
                row = db.execute("SELECT payload FROM ocr_cache WHERE key=?", (digest,)).fetchone()
            if row:
                try:
                    regions = [TextRegion(item["text"], tuple(item["bbox"]), item["confidence"]) for item in json.loads(row[0])]
                    if all(isinstance(region.text, str) and len(region.bbox) == 4 for region in regions):
                        self.cache_hits += 1
                        return regions
                except (ValueError, TypeError, KeyError):
                    pass
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        # Upscaling improves small UI labels; returned boxes use original pixels.
        scale = 2
        prepared = ImageOps.autocontrast(ImageOps.grayscale(image)).resize((image.width * scale, image.height * scale))
        data = pytesseract.image_to_data(prepared, lang="eng", config=f"--psm {psm}", output_type=pytesseract.Output.DICT, timeout=self.timeout)
        self.calls += 1
        regions = []
        for index, text in enumerate(data["text"]):
            if not text.strip():
                continue
            x, y = data["left"][index] / scale, data["top"][index] / scale
            w, h = data["width"][index] / scale, data["height"][index] / scale
            confidence = float(data["conf"][index])
            regions.append(TextRegion(text, (x, y, x + w, y + h), confidence / 100 if confidence >= 0 else None))
        if cache_file and regions:
            from dataclasses import asdict
            with sqlite3.connect(cache_file) as db:
                db.execute("INSERT OR REPLACE INTO ocr_cache VALUES (?, ?)", (digest, json.dumps([asdict(region) for region in regions])))
        return regions


def spatial_lines(regions: list[TextRegion], *, max_gap: float | None = None) -> list[TextRegion]:
    """Group words by baseline; no spelling or identifier correction."""
    lines: list[list[TextRegion]] = []
    for word in sorted(regions, key=lambda item: ((item.bbox or (0, 0, 0, 0))[1], (item.bbox or (0, 0, 0, 0))[0])):
        if word.bbox is None:
            lines.append([word])
            continue
        center = (word.bbox[1] + word.bbox[3]) / 2
        target = next((line for line in reversed(lines[-8:]) if line[0].bbox and abs((line[0].bbox[1] + line[0].bbox[3]) / 2 - center) <= 6), None)
        if target is None:
            lines.append([word])
        else:
            target.append(word)
    segments = []
    for line in lines:
        line.sort(key=lambda item: item.bbox[0] if item.bbox else 0)
        segment = []
        for word in line:
            if segment and max_gap is not None and word.bbox and segment[-1].bbox and word.bbox[0] - segment[-1].bbox[2] > max_gap:
                segments.append(segment)
                segment = []
            segment.append(word)
        if segment:
            segments.append(segment)
    output = []
    for line in segments:
        boxes = [item.bbox for item in line if item.bbox]
        bbox = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)) if boxes else None
        scores = [item.confidence for item in line if item.confidence is not None]
        output.append(TextRegion(" ".join(item.text for item in line), bbox, min(scores) if scores else None))
    return output


def detect_panel_gutter(image) -> float | None:
    """Detect a pair of long vertical panel borders; never guess from text proximity.

    The right-side search is a layout convention, not a fixed pixel template.
    If strong paired borders are absent, no panel-ownership join is enabled.
    """
    from PIL import ImageChops
    gray = image.convert("L")
    width, height = gray.size
    top, bottom = int(height * .27), int(height * .8)
    edges = ImageChops.difference(gray, ImageChops.offset(gray, 1, 0)).point(lambda value: 255 if 8 <= value <= 100 else 0)
    columns = []
    for x in range(int(width * .55), int(width * .9)):
        column = edges.crop((x, top, x + 1, bottom))
        histogram = column.histogram()
        if histogram[255] > .7 * (bottom - top):
            columns.append(x)
    runs: list[list[int]] = []
    for x in columns:
        if runs and x == runs[-1][-1] + 1:
            runs[-1].append(x)
        else:
            runs.append([x])
    pairs = [(left, right) for left, right in zip(runs, runs[1:]) if 5 <= right[0] - left[-1] <= max(40, width * .025)]
    if len(pairs) != 1:
        return None
    left, right = pairs[0]
    return (left[-1] + right[0]) / 2


def panel_lines(words: list[TextRegion], gutter: float | None, *, sidebar_width: float | None = None) -> list[tuple[str, TextRegion]]:
    if gutter is None:
        return [("unsegmented", line) for line in spatial_lines(words)]
    left, right, crossing = [], [], []
    for word in words:
        if word.bbox is None or word.bbox[0] < gutter < word.bbox[2]:
            crossing.append(word)
        elif word.bbox[2] <= gutter:
            left.append(word)
        else:
            right.append(word)
    return ([("main", line) for line in spatial_lines(left)]
            + [("sidebar", line) for line in spatial_lines(right, max_gap=sidebar_width * .33 if sidebar_width else None)]
            + [("crossing", line) for line in spatial_lines(crossing)])
