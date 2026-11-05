"""OCR-first and image-first VLM answer generation for comparison."""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path

from src.document_store import search_chunks
from src.ocr_pipeline import document_page_pngs


LOGGER = logging.getLogger(__name__)
DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"


def _gemini_generate(contents: object, api_key: str | None, model: str | None = None) -> str | None:
    """Call Gemini with bounded retry for transient 503 capacity failures."""
    api_key = api_key or os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        LOGGER.exception("google-genai is not installed")
        return None

    client = genai.Client(api_key=api_key)
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=model or os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL),
                contents=contents,
                config=types.GenerateContentConfig(temperature=0.1, max_output_tokens=600),
            )
            return response.text.strip() if response.text else None
        except Exception as error:
            message = str(error)
            retryable = "503" in message or "UNAVAILABLE" in message or "429" in message
            if not retryable or attempt == 2:
                LOGGER.exception("Gemini generation failed")
                return None
            time.sleep(1.5 * (2**attempt))
    return None


def _ocr_prompt(question: str, context: str) -> str:
    return f"""You are a careful document assistant. Answer only from the OCR context below.
Do not use outside knowledge or invent facts. If the answer is absent, say so.
Write a direct, concise answer.

OCR context:
{context}

Question: {question}
Answer:"""


def generate_ocr_answer(question: str, gemini_api_key: str | None, document_id: str | None = None,
                        model: str | None = None) -> tuple[str, list[dict[str, object]]]:
    """Text-first baseline: PaddleOCR text -> retrieval -> optional Gemini answer."""
    sources = search_chunks(question, limit=4, document_id=document_id)
    if not sources:
        return "I could not find that information in the selected OCR text.", []
    context = "\n\n".join(
        f"Document: {source['original_name']} | Page: {source['page_number']}\n{source['content']}"
        for source in sources
    )
    answer = _gemini_generate(_ocr_prompt(question, context), gemini_api_key, model)
    if answer:
        return answer, sources
    excerpts = "\n\n".join(
        f"{source['original_name']} (page {source['page_number']}):\n{source['content']}"
        for source in sources[:2]
    )
    return "The OCR baseline could not obtain a model answer. Relevant OCR excerpts:\n\n" + excerpts, sources


def generate_vlm_answer(question: str, document_path: Path, document_type: str,
                        gemini_api_key: str | None, model: str | None = None) -> str:
    """Image-first VLM path: rendered page images are sent directly to Gemini."""
    try:
        from google.genai import types

        images = document_page_pngs(document_path)
        if not images:
            return "The selected document has no pages to analyse."
        prompt = f"""You are an image-first document understanding assistant. Analyse the
attached document page images directly, rather than relying on OCR text supplied by the
application. The local OCR classifier labels this document as '{document_type}'.
Answer the user's question using only visible information. If the answer is not visible,
say so. Keep the answer concise and identify any uncertainty caused by image quality.

Question: {question}"""
        contents = [prompt, *[types.Part.from_bytes(data=image, mime_type="image/png") for image in images]]
        answer = _gemini_generate(contents, gemini_api_key, model)
        if answer:
            return answer
        return "The VLM pipeline could not obtain a response from Gemini after retries."
    except Exception:
        LOGGER.exception("VLM image preparation failed")
        return "The VLM pipeline could not prepare this document's page images."
