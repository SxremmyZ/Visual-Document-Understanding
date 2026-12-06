"""OCR-first and image-first VLM answer generation for comparison."""

from __future__ import annotations

import base64
import importlib.util
import logging
import os
from io import BytesIO
from pathlib import Path

from PIL import Image

from src.document_store import query_terms, search_chunks
from src.ocr_pipeline import document_page_pngs


LOGGER = logging.getLogger(__name__)
DEFAULT_CLAUDE_MODEL = "claude-sonnet-5-5"
MAX_IMAGE_EDGE = 1568  # Claude downscales larger images anyway; this also keeps uploads under the size limit.
LAST_ERROR: str | None = None
LAST_USAGE: dict[str, int] = {}  # input/output tokens of the most recent Claude call


def _fit_image(png_bytes: bytes) -> bytes:
    """Downscale oversized page images so requests stay small and valid."""
    image = Image.open(BytesIO(png_bytes))
    if max(image.size) <= MAX_IMAGE_EDGE:
        return png_bytes
    image.thumbnail((MAX_IMAGE_EDGE, MAX_IMAGE_EDGE))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _claude_generate(content: str | list[dict[str, object]], api_key: str | None,
                     model: str | None = None, max_tokens: int = 600) -> str | None:
    """Call the Claude Messages API. The SDK retries transient 429/5xx errors itself."""
    global LAST_ERROR
    LAST_ERROR = None
    LAST_USAGE.clear()
    api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        LAST_ERROR = "No Anthropic API key configured."
        return None
    try:
        import anthropic
    except ImportError:
        LAST_ERROR = "The anthropic package is not installed (pip install anthropic)."
        LOGGER.exception(LAST_ERROR)
        return None

    client = anthropic.Anthropic(api_key=api_key, max_retries=3, timeout=90.0)
    try:
        response = client.messages.create(
            model=model or os.getenv("ANTHROPIC_MODEL", DEFAULT_CLAUDE_MODEL),
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": content}],
        )
    except anthropic.APIError as error:
        LAST_ERROR = f"{type(error).__name__}: {error}"
        LOGGER.exception("Claude generation failed")
        return None
    LAST_USAGE.update(input_tokens=response.usage.input_tokens, output_tokens=response.usage.output_tokens)
    text = "".join(block.text for block in response.content if block.type == "text").strip()
    return text or None


def _ocr_prompt(question: str, context: str) -> str:
    return f"""You are a careful document assistant. Answer only from the OCR context below.
Do not use outside knowledge or invent facts. If the answer is absent, say so.
Follow any length or format instructions in the question exactly (for example, if asked
for one sentence, reply with exactly one sentence). Otherwise be concise.

OCR context:
{context}

Question: {question}
Answer:"""


def generate_ocr_answer(question: str, api_key: str | None, document_id: str | None = None,
                        model: str | None = None) -> tuple[str, list[dict[str, object]]]:
    """Text-first baseline: PaddleOCR text -> retrieval -> optional Claude answer."""
    sources = search_chunks(question, limit=4, document_id=document_id)
    if not sources:
        return "I could not find that information in the selected OCR text.", []
    context = "\n\n".join(
        f"Document: {source['original_name']} | Page: {source['page_number']}\n{source['content']}"
        for source in sources
    )
    answer = _claude_generate(_ocr_prompt(question, context), api_key, model)
    if answer:
        return answer, sources
    excerpts = "\n\n".join(
        f"{source['original_name']} (page {source['page_number']}):\n{source['content']}"
        for source in sources[:2]
    )
    reason = f" ({LAST_ERROR})" if LAST_ERROR else ""
    return f"The OCR baseline could not obtain a model answer{reason}. Relevant OCR excerpts:\n\n" + excerpts, sources


def _vlm_explain_prompt(question: str, document_type: str, page_reads: list[str]) -> str:
    pages = "\n\n".join(f"--- Page {i} (read by Qwen2.5-VL) ---\n{text}" for i, text in enumerate(page_reads, 1))
    return f"""You are a careful document assistant. A vision-language model (Qwen2.5-VL) has read
the page images of a document directly and produced the notes below. Using only these notes,
explain the answer to the user's question. If the notes do not contain
the answer, say so. Mention uncertainty only if it matters to the answer.
Follow any length or format instructions in the question exactly (for example, if asked
for one sentence, reply with exactly one sentence). Otherwise be concise.
The local OCR classifier labels this document as '{document_type}' (it can be wrong; do not mention this label in your answer).

{pages}

Question: {question}
Answer:"""


def generate_vlm_answer(question: str, document_path: Path, document_type: str,
                        api_key: str | None, model: str | None = None) -> str:
    """Image-first path: Qwen2.5-VL reads the page images locally, then Claude explains."""
    if not VLM_ENABLED:
        return "Visual reading is turned off on this deployment (no GPU). Use the OCR pipeline instead."
    try:
        images = document_page_pngs(document_path)
        if not images:
            return "The selected document has no pages to analyse."
        from src.qwen_vlm import read_page

        page_reads = [read_page(_fit_image(image), question) for image in images]
        answer = _claude_generate(_vlm_explain_prompt(question, document_type, page_reads), api_key, model)
        if answer:
            return answer
        notes = "\n\n".join(f"Page {i}:\n{text}" for i, text in enumerate(page_reads, 1))
        return (f"Claude could not explain the result ({LAST_ERROR or 'no response'}). "
                f"Raw Qwen2.5-VL page reads:\n\n{notes}")
    except Exception as error:
        LOGGER.exception("VLM pipeline failed")
        return f"The VLM pipeline failed: {type(error).__name__}: {error}"


# Qwen needs torch + transformers (and a GPU to be usable); light installs and hosted copies skip it.
VLM_ENABLED = (os.getenv("DISABLE_VLM") != "1" and importlib.util.find_spec("torch") is not None
               and importlib.util.find_spec("transformers") is not None)
OCR_CONFIDENCE_THRESHOLD = 0.85  # mean PaddleOCR line confidence below this => text is unreliable


def choose_pipeline(question: str, document: dict[str, object],
                    sources: list[dict[str, object]]) -> tuple[str, str]:
    """Pick 'ocr' or 'vlm' from OCR quality and whether the OCR text can answer the question."""
    if not VLM_ENABLED:
        return "ocr", "visual reading is disabled on this deployment"
    ocr_confidence = document.get("ocr_confidence")
    if isinstance(ocr_confidence, (int, float)) and ocr_confidence < OCR_CONFIDENCE_THRESHOLD:
        return "vlm", f"OCR confidence {ocr_confidence:.0%} is below {OCR_CONFIDENCE_THRESHOLD:.0%}"
    if query_terms(question) and not any(source["score"] > 0 for source in sources):
        return "vlm", "question keywords were not found in the OCR text"
    return "ocr", "OCR text looks reliable and matches the question"


def generate_auto_answer(question: str, document: dict[str, object],
                         api_key: str | None, model: str | None = None) -> tuple[str, list[dict[str, object]], str, str]:
    """Route by confidence. Returns (answer, sources, pipeline, reason)."""
    sources = search_chunks(question, limit=4, document_id=str(document["id"]))
    pipeline, reason = choose_pipeline(question, document, sources)
    if pipeline == "vlm":
        answer = generate_vlm_answer(question, Path(str(document["stored_path"])),
                                     str(document["document_type"]), api_key, model)
        return answer, [], pipeline, reason
    answer, sources = generate_ocr_answer(question, api_key, str(document["id"]), model)
    return answer, sources, pipeline, reason


TRANSCRIBE_PROMPT = """Transcribe everything on this document page exactly as written, in reading order.
Keep the original language (Korean stays Korean). Render tables as rows with ' | ' between cells.
For a chart or graph, give its title, axis labels, and every value or label you can read, and say which
label each value belongs to. For handwriting, transcribe it as best you can. Output only the transcription."""


def claude_transcribe(image, api_key: str | None, model: str | None = None) -> str:
    """Read one page image (numpy RGB array) with Claude's vision. Used where PaddleOCR is not installed."""
    from io import BytesIO

    from PIL import Image

    buffer = BytesIO()
    Image.fromarray(image).save(buffer, format="PNG")
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                     "data": base64.standard_b64encode(_fit_image(buffer.getvalue())).decode("ascii")}},
        {"type": "text", "text": TRANSCRIBE_PROMPT},
    ]
    text = _claude_generate(content, api_key, model, max_tokens=2000)
    if text is None:
        raise RuntimeError(LAST_ERROR or "Claude could not read this page.")
    return text
