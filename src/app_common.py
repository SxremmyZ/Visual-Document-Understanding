"""Setup and helpers shared by every Streamlit page."""

from __future__ import annotations

import os
from pathlib import Path
from uuid import uuid4

import streamlit as st

from src.document_analysis import classify_document
from src.document_store import (
    get_document_text,
    initialize_database,
    list_documents,
    save_document,
    update_document_classification,
)
from src.generator import DEFAULT_CLAUDE_MODEL, claude_transcribe
from src.ocr_pipeline import extract_pages

initialize_database()
try:
    api_key = st.secrets.get("ANTHROPIC_API_KEY", "") or os.getenv("ANTHROPIC_API_KEY", "")
    claude_model = st.secrets.get("ANTHROPIC_MODEL", "") or os.getenv("ANTHROPIC_MODEL", DEFAULT_CLAUDE_MODEL)
except FileNotFoundError:  # no secrets.toml: fall back to environment variables only
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    claude_model = os.getenv("ANTHROPIC_MODEL", DEFAULT_CLAUDE_MODEL)

# Documents processed before the evaluator existed have OCR text but no type.
for _document in list_documents():
    if _document["type_confidence"] == 0:
        _type, _confidence = classify_document(get_document_text(_document["id"]))
        update_document_classification(_document["id"], _type, _confidence)


def process_document(source_path: Path, original_name: str, mime_type: str | None, language: str,
                     progress=None) -> tuple[str, float, int]:
    """Run the repeatable, local OCR baseline and persist its classified result."""
    page_texts, ocr_confidence = extract_pages(
        source_path, language=language, progress=progress,
        ocr_fallback=lambda image: claude_transcribe(image, api_key, claude_model),
    )
    if not any(text.strip() for text in page_texts):
        raise ValueError("No readable text was detected in this file.")
    document_type, confidence = classify_document("\n".join(page_texts))
    save_document(
        document_id=str(uuid4()), original_name=original_name, stored_path=source_path,
        mime_type=mime_type, page_texts=page_texts, document_type=document_type,
        type_confidence=confidence, ocr_confidence=ocr_confidence,
    )
    return document_type, confidence, len(page_texts)
