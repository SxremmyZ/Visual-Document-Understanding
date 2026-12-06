"""Subprocess worker: OCR the given page indices of a file and print one JSON line per page.

Usage: python -m src.ocr_worker <path> <language> <index> [<index> ...]
Run as a separate process so several workers can use several CPU cores (PaddleOCR is not thread-safe).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import fitz

from src.ocr_pipeline import _extract_lines, _render, get_ocr_engine


def main() -> None:
    path, language, indices = Path(sys.argv[1]), sys.argv[2], [int(i) for i in sys.argv[3:]]
    engine = get_ocr_engine(language)
    with fitz.open(path) as document:
        for index in indices:
            lines, scores = _extract_lines(list(engine.predict(_render(document[index]))))
            print(json.dumps({"index": index, "lines": lines, "scores": scores}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
