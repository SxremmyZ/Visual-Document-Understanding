"""PDF/image OCR processing for uploaded real-estate documents."""

from __future__ import annotations

from functools import lru_cache
from io import BytesIO
from collections.abc import Mapping
from pathlib import Path

import fitz
import numpy as np
from PIL import Image


SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}


@lru_cache(maxsize=2)
def get_ocr_engine(language: str):
    """Load PaddleOCR once per language, rather than on every Streamlit rerun."""
    from paddleocr import PaddleOCR
    return PaddleOCR(lang=language, use_doc_orientation_classify=False, use_doc_unwarping=False)


def _page_images(path: Path) -> list[np.ndarray]:
    if path.suffix.lower() == ".pdf":
        document = fitz.open(path)
        try:
            images: list[np.ndarray] = []
            for page in document:
                pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                image = Image.open(BytesIO(pixmap.tobytes("png"))).convert("RGB")
                images.append(np.asarray(image))
            return images
        finally:
            document.close()
    return [np.asarray(Image.open(path).convert("RGB"))]


def document_page_pngs(path: Path, max_pages: int = 3) -> list[bytes]:
    """Render a bounded set of source pages for the image-first VLM pipeline."""
    images = _page_images(path)[:max_pages]
    page_bytes: list[bytes] = []
    for image in images:
        buffer = BytesIO()
        Image.fromarray(image).save(buffer, format="PNG")
        page_bytes.append(buffer.getvalue())
    return page_bytes


def _extract_lines(result: object) -> list[str]:
    """Handle PaddleOCR 2.x list output and 3.x prediction output."""
    lines: list[str] = []
    if isinstance(result, list):
        for item in result:
            if not isinstance(item, Mapping) and hasattr(item, "json"):
                item = item.json.get("res", {})
            if isinstance(item, list):
                for line in item:
                    if isinstance(line, (list, tuple)) and len(line) > 1:
                        value = line[1]
                        if isinstance(value, (list, tuple)) and value:
                            lines.append(str(value[0]))
            elif isinstance(item, Mapping):
                lines.extend(str(text) for text in item.get("rec_texts", []))
    return lines


def extract_text(path: Path, language: str = "en") -> list[str]:
    """Return OCR text, one entry per original document page."""
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError("Supported files are PDF, PNG, JPG, and JPEG.")
    engine = get_ocr_engine(language)
    page_texts: list[str] = []
    for image in _page_images(path):
        # PaddleOCR 3.x removed the old ``cls`` argument.  The predict API is
        # its supported replacement and returns an OCRResult per input image.
        result = list(engine.predict(image))
        page_texts.append("\n".join(_extract_lines(result)))
    return page_texts
