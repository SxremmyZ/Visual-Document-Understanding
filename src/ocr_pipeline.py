"""PDF/image OCR processing for uploaded real-estate documents."""

from __future__ import annotations

import importlib.util
import os
from functools import lru_cache
from io import BytesIO
from collections.abc import Mapping
from pathlib import Path

import fitz
import numpy as np
from PIL import Image


SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}


# "mobile" OCR models are 2-40x faster on CPU than "server" ones with slightly lower accuracy
# (measured: ~8 s vs ~14 s per English page, ~3 s vs ~40 s per Korean page). Set OCR_MODEL_SIZE=server to switch.
OCR_MODEL_SIZE = os.getenv("OCR_MODEL_SIZE", "mobile")
# Without PaddleOCR (light/hosted installs) scanned pages are read by an ``ocr_fallback`` callback (Claude vision).
PADDLE_AVAILABLE = os.getenv("OCR_BACKEND") != "claude" and importlib.util.find_spec("paddleocr") is not None
MAX_FALLBACK_PAGES = int(os.getenv("MAX_SCANNED_PAGES", "20"))  # caps API spend on hosted copies
FALLBACK_THREADS = 4
MIN_TEXT_LAYER_CHARS = 150  # a PDF page with at least this much embedded text skips OCR
MAX_IMAGE_COVERAGE = 0.25   # ...unless pictures cover more than this share of the page (scan or chart)


@lru_cache(maxsize=2)
def get_ocr_engine(language: str):
    """Load PaddleOCR once per language, rather than on every Streamlit rerun."""
    from paddleocr import PaddleOCR
    options = dict(lang=language, use_doc_orientation_classify=False, use_doc_unwarping=False)
    if OCR_MODEL_SIZE == "mobile":
        recognizer = "en_PP-OCRv5_mobile_rec" if language == "en" else f"{language}_PP-OCRv5_mobile_rec"
        options.update(text_detection_model_name="PP-OCRv5_mobile_det",
                       text_recognition_model_name=recognizer, use_textline_orientation=False)
    return PaddleOCR(**options)


def _render(page: "fitz.Page") -> np.ndarray:
    pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    return np.asarray(Image.open(BytesIO(pixmap.tobytes("png"))).convert("RGB"))


def _page_count(path: Path) -> int:
    if path.suffix.lower() == ".pdf":
        with fitz.open(path) as document:
            return len(document)
    return 1


def _iter_page_images(path: Path, limit: int | None = None):
    """Render pages lazily, so asking for the first 3 pages of a 46-page PDF renders only 3."""
    if path.suffix.lower() == ".pdf":
        with fitz.open(path) as document:
            for index, page in enumerate(document):
                if limit is not None and index >= limit:
                    return
                yield _render(page)
    else:
        yield np.asarray(Image.open(path).convert("RGB"))


def document_page_pngs(path: Path, max_pages: int = 3) -> list[bytes]:
    """Render a bounded set of source pages for the image-first VLM pipeline."""
    page_bytes: list[bytes] = []
    for image in _iter_page_images(path, max_pages):
        buffer = BytesIO()
        Image.fromarray(image).save(buffer, format="PNG")
        page_bytes.append(buffer.getvalue())
    return page_bytes


def _embedded_text(page: "fitz.Page") -> str | None:
    """Return a PDF page's own text when it is a normal digital page; None when OCR is needed."""
    text = page.get_text().strip()
    if len(text) < MIN_TEXT_LAYER_CHARS:
        return None
    page_area = page.rect.width * page.rect.height
    image_area = sum(fitz.Rect(info["bbox"]).get_area() for info in page.get_image_info())
    return text if image_area / page_area <= MAX_IMAGE_COVERAGE else None


def _extract_lines(result: object) -> tuple[list[str], list[float]]:
    """Handle PaddleOCR 2.x list output and 3.x prediction output; return lines and scores."""
    lines: list[str] = []
    scores: list[float] = []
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
                            if len(value) > 1:
                                scores.append(float(value[1]))
            elif isinstance(item, Mapping):
                lines.extend(str(text) for text in item.get("rec_texts", []))
                scores.extend(float(score) for score in item.get("rec_scores", []))
    return lines, scores


PARALLEL_WORKERS = int(os.getenv("OCR_WORKERS", "3"))
PARALLEL_MIN_PAGES = 6  # starting a worker costs ~15 s (imports + model load), so only worth it for longer documents


def _ocr_pages_parallel(path: Path, language: str, indices: list[int], on_page) -> dict[int, tuple[list[str], list[float]]]:
    """OCR pages in several subprocesses; ``on_page()`` is called in this thread as each page finishes."""
    import json
    import queue
    import subprocess
    import sys
    import threading

    workers = min(PARALLEL_WORKERS, len(indices))
    results: dict[int, tuple[list[str], list[float]]] = {}
    events: queue.Queue = queue.Queue()
    processes: list[subprocess.Popen] = []

    def drain(process: subprocess.Popen) -> None:
        for line in process.stdout:  # type: ignore[union-attr]
            if line.startswith("{"):
                events.put(json.loads(line))
        events.put(None)

    for number in range(workers):
        command = [sys.executable, "-W", "ignore", "-m", "src.ocr_worker", str(path), language,
                   *map(str, indices[number::workers])]
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                   cwd=Path(__file__).resolve().parent.parent)
        processes.append(process)
        threading.Thread(target=drain, args=(process,), daemon=True).start()
    finished = 0
    try:
        while finished < workers:
            event = events.get()
            if event is None:
                finished += 1
                continue
            results[event["index"]] = (event["lines"], event["scores"])
            on_page()
    finally:
        for process in processes:
            process.kill() if process.poll() is None else None
    missing = [index for index in indices if index not in results]
    if missing:
        raise RuntimeError(f"OCR workers did not return pages {missing[:5]}")
    return results


def extract_pages(path: Path, language: str = "en", progress=None,
                  ocr_fallback=None) -> tuple[list[str], float | None]:
    """Return text per page plus mean recognition confidence (0-1).

    Digital PDF pages use their embedded text (instant, confidence 1.0); scans and images use PaddleOCR,
    spread over several processes for long documents. ``progress(done, total)`` is called after each page.
    """
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError("Supported files are PDF, PNG, JPG, and JPEG.")
    total = _page_count(path)
    is_pdf = path.suffix.lower() == ".pdf"
    texts: dict[int, str] = {}
    scores: dict[int, list[float]] = {}
    done = 0

    def tick() -> None:
        nonlocal done
        done += 1
        if progress:
            progress(done, total)

    needs_ocr: list[int] = []
    if is_pdf:
        with fitz.open(path) as document:
            for index in range(total):
                embedded = _embedded_text(document[index])
                if embedded is None:
                    needs_ocr.append(index)
                else:
                    texts[index], scores[index] = embedded, [1.0] * max(len(embedded.splitlines()), 1)
                    tick()
    else:
        needs_ocr = [0]

    if needs_ocr and not PADDLE_AVAILABLE:
        if ocr_fallback is None:
            raise RuntimeError("PaddleOCR is not installed, so scanned pages cannot be read.")
        if len(needs_ocr) > MAX_FALLBACK_PAGES:
            raise ValueError(f"This file has {len(needs_ocr)} scanned pages; the hosted version reads at most "
                             f"{MAX_FALLBACK_PAGES} per file. Split the file and upload it in parts.")
        from concurrent.futures import ThreadPoolExecutor, as_completed

        images = (_render(page) for page in _iter_pdf_pages(path, needs_ocr)) if is_pdf else _iter_page_images(path)
        with ThreadPoolExecutor(FALLBACK_THREADS) as pool:
            futures = {pool.submit(ocr_fallback, image): index for index, image in zip(needs_ocr, images)}
            for future in as_completed(futures):
                index = futures[future]
                texts[index], scores[index] = future.result(), []
                tick()
    elif is_pdf and len(needs_ocr) >= PARALLEL_MIN_PAGES and PARALLEL_WORKERS > 1:
        for index, (lines, line_scores) in _ocr_pages_parallel(path, language, needs_ocr, tick).items():
            texts[index], scores[index] = "\n".join(lines), line_scores
    elif needs_ocr:
        engine = get_ocr_engine(language)
        images = (_render(page) for page in _iter_pdf_pages(path, needs_ocr)) if is_pdf else _iter_page_images(path)
        for index, image in zip(needs_ocr, images):
            # PaddleOCR 3.x removed the old ``cls`` argument; predict() is its replacement.
            lines, line_scores = _extract_lines(list(engine.predict(image)))
            texts[index], scores[index] = "\n".join(lines), line_scores
            tick()

    all_scores = [score for index in sorted(scores) for score in scores[index]]
    return [texts[index] for index in range(total)], (sum(all_scores) / len(all_scores) if all_scores else None)


def _iter_pdf_pages(path: Path, indices: list[int]):
    with fitz.open(path) as document:
        for index in indices:
            yield document[index]


def extract_text(path: Path, language: str = "en") -> list[str]:
    """Return OCR text, one entry per original document page."""
    return extract_pages(path, language)[0]
