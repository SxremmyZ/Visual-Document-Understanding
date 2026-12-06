"""Local Qwen2.5-VL page reader for the image-first pipeline."""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from io import BytesIO

from PIL import Image

LOGGER = logging.getLogger(__name__)
# Official weights from the Qwen organisation on Hugging Face. Override with QWEN_VL_MODEL.
DEFAULT_QWEN_MODEL = "Qwen/Qwen2.5-VL-3B-Instruct"
MAX_PIXELS = 1024 * 28 * 28  # ~800k px per page: keeps memory manageable on a laptop.
MAX_NEW_TOKENS = 700


@lru_cache(maxsize=1)
def _load_model():
    """Load Qwen2.5-VL once per process (first call downloads several GB)."""
    import torch
    from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration

    name = os.getenv("QWEN_VL_MODEL", DEFAULT_QWEN_MODEL)
    device = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
    dtype = torch.float32 if device == "cpu" else torch.bfloat16
    LOGGER.info("Loading %s on %s", name, device)
    model = Qwen2_5_VLForConditionalGeneration.from_pretrained(name, dtype=dtype).to(device).eval()
    processor = AutoProcessor.from_pretrained(name, max_pixels=MAX_PIXELS)
    return model, processor, device


def read_page(png_bytes: bytes, question: str) -> str:
    """Ask Qwen2.5-VL to transcribe and extract what is relevant to the question from one page."""
    import torch

    model, processor, device = _load_model()
    image = Image.open(BytesIO(png_bytes)).convert("RGB")
    messages = [{
        "role": "user",
        "content": [
            {"type": "image"},
            {"type": "text", "text": (
                "Read this document page carefully. First list the page's key content "
                "(headings, names, dates, amounts, tables, terms) faithfully, then state any "
                f"information relevant to this question: {question}\n"
                "Report only what is visible; do not guess."
            )},
        ],
    }]
    text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = processor(text=[text], images=[image], return_tensors="pt").to(device)
    with torch.inference_mode():
        output = model.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=False)
    generated = output[:, inputs["input_ids"].shape[1]:]
    return processor.batch_decode(generated, skip_special_tokens=True)[0].strip()
