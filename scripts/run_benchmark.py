"""Benchmark OCR vs VLM pipelines on data/samples. Appends one JSON line per run to data/benchmark/results.jsonl.

Run: .venv/bin/python scripts/run_benchmark.py
Cost uses Claude Sonnet 5.5 list prices ($2 / $10 per 1M input / output tokens). Qwen runs locally ($0 API).
"""

from __future__ import annotations

import json
import re
import sys
import time
import tomllib
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import shutil  # noqa: E402

from src import generator, qwen_vlm  # noqa: E402
from src.document_analysis import classify_document  # noqa: E402
from src.document_store import (  # noqa: E402
    UPLOADS_DIR, delete_document, get_document, initialize_database, list_documents, save_document, search_chunks,
)
from src.ocr_pipeline import extract_pages  # noqa: E402

SAMPLES = ROOT / "data" / "samples"
OUT = ROOT / "data" / "benchmark" / "results.jsonl"
PRICE_IN, PRICE_OUT = 2.00 / 1e6, 10.00 / 1e6

# (file, content type, language, question, accepted-answer groups: every group needs one of its variants)
TESTS = [
    ("en_text_lease.png", "text", "en", "What is the monthly rent and the late fee?", [["2,350", "2350"], ["75"]]),
    ("en_text_lease.png", "text", "en", "Are pets allowed?", [["cat"], ["300"]]),
    ("ko_text_lease.png", "text", "korean", "보증금과 월세는 얼마인가요?", [["5,000만", "5000만", "5천만", "오천만"], ["80만"]]),
    ("ko_text_lease.png", "text", "korean", "계약 기간은 언제까지인가요?", [["2027"], ["2029"]]),
    ("en_table_rent_roll.png", "table", "en", "Which units are vacant?", [["2A"], ["3A"]]),
    ("en_table_rent_roll.png", "table", "en", "What is the total monthly rent of the occupied units?", [["8,730", "8730"]]),
    ("ko_table_transactions.png", "table", "korean", "거래금액이 가장 높은 단지는?", [["합정힐스"]]),
    ("ko_table_transactions.png", "table", "korean", "전용면적 59㎡ 거래는 몇 건인가요?", [["2건", "2 건", "두 건", "2개", "두 개", "2 transactions"]]),
    ("en_chart_rent_by_area.png", "chart", "en", "Which neighborhood has the highest median rent?", [["Westlake"], ["2,800", "2800"]]),
    ("en_chart_rent_by_area.png", "chart", "en", "How much higher is Downtown than Southpark?", [["850"]]),
    ("ko_chart_price_trend.png", "chart", "korean", "평균 매매가가 가장 높았던 달은?", [["6월"], ["12.8"]]),
    ("ko_chart_price_trend.png", "chart", "korean", "1월부터 6월까지 얼마나 올랐나요?", [["1.6"]]),
    ("en_handwriting_viewing_notes.png", "handwriting", "en", "What is the asking price and HOA fee?", [["489,000", "489000"], ["120"]]),
    ("en_handwriting_viewing_notes.png", "handwriting", "en", "When was the roof replaced?", [["2021"]]),
    ("ko_handwriting_viewing_notes.png", "handwriting", "korean", "전세 보증금은 얼마인가요?", [["2억 5천", "2억5천", "2.5억", "25,000만", "2억 5,000", "2억5,000", "2억 5000"]]),
    ("ko_handwriting_viewing_notes.png", "handwriting", "korean", "입주 가능일은 언제인가요?", [["4월 10일", "4월10일"]]),
]


def is_correct(answer: str, groups: list[list[str]]) -> bool:
    text = answer.lower()
    return all(any(variant.lower() in text for variant in group) for group in groups)


def main() -> None:
    secrets = tomllib.load(open(ROOT / ".streamlit" / "secrets.toml", "rb"))
    key, model = secrets["ANTHROPIC_API_KEY"], secrets["ANTHROPIC_MODEL"]
    initialize_database()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["file"], r["question"], r["pipeline"]) for r in map(json.loads, OUT.read_text().splitlines())} if OUT.exists() else set()

    qwen_time = {"s": 0.0}
    original_read = qwen_vlm.read_page

    def timed_read(png: bytes, question: str) -> str:
        started = time.perf_counter()
        try:
            return original_read(png, question)
        finally:
            qwen_time["s"] += time.perf_counter() - started

    qwen_vlm.read_page = timed_read

    for filename in dict.fromkeys(test[0] for test in TESTS):
        tests = [t for t in TESTS if t[0] == filename]
        language = tests[0][2]
        stored = UPLOADS_DIR / f"{uuid4()}.png"
        shutil.copy(SAMPLES / filename, stored)
        started = time.perf_counter()
        page_texts, ocr_conf = extract_pages(stored, language)
        ocr_seconds = time.perf_counter() - started
        doc_type, type_conf = classify_document("\n".join(page_texts))
        document_id = str(uuid4())
        save_document(document_id, f"BENCH_{filename}", stored, "image/png", page_texts, doc_type, type_conf, ocr_conf)
        document = get_document(document_id)
        print(f"{filename}: OCR {ocr_seconds:.1f}s conf={ocr_conf and round(ocr_conf, 3)} chars={sum(map(len, page_texts))}", flush=True)
        try:
            for _, content_type, lang, question, groups in tests:
                for pipeline in ("ocr", "vlm"):
                    if (filename, question, pipeline) in done:
                        continue
                    qwen_time["s"] = 0.0
                    started = time.perf_counter()
                    if pipeline == "ocr":
                        answer, _ = generator.generate_ocr_answer(question, key, document_id, model)
                    else:
                        answer = generator.generate_vlm_answer(question, stored, doc_type, key, model)
                    latency = time.perf_counter() - started
                    usage = dict(generator.LAST_USAGE)
                    cost = usage.get("input_tokens", 0) * PRICE_IN + usage.get("output_tokens", 0) * PRICE_OUT
                    route, reason = generator.choose_pipeline(question, document, search_chunks(question, 4, document_id))
                    record = {
                        "file": filename, "content_type": content_type, "language": lang, "question": question,
                        "pipeline": pipeline, "answer": answer, "correct": is_correct(answer, groups),
                        "latency_s": round(latency, 2), "qwen_s": round(qwen_time["s"], 2),
                        "input_tokens": usage.get("input_tokens", 0), "output_tokens": usage.get("output_tokens", 0),
                        "cost_usd": round(cost, 6), "ocr_confidence": ocr_conf, "ocr_seconds": round(ocr_seconds, 2),
                        "auto_route": route, "auto_reason": reason,
                    }
                    with OUT.open("a") as handle:
                        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                    print(f"  {pipeline} {'OK ' if record['correct'] else 'BAD'} {latency:.1f}s ${cost:.4f} | {question[:40]}", flush=True)
        finally:
            delete_document(document_id)
            stored.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
