"""Evaluation workbench for OCR-first and VLM image-first document processing."""

from __future__ import annotations

import csv
import shutil
import time
from io import StringIO
from pathlib import Path
from uuid import uuid4

import streamlit as st

from src.document_analysis import classify_document, document_type_label, extract_baseline_fields
from src.document_store import (
    UPLOADS_DIR,
    add_chat_message,
    clear_chat_history,
    delete_document,
    get_document,
    get_document_text,
    get_chat_history,
    initialize_database,
    list_documents,
    list_evaluations,
    list_untracked_uploads,
    save_document,
    save_evaluation,
    update_document_classification,
)
from src.generator import generate_ocr_answer, generate_vlm_answer
from src.ocr_pipeline import SUPPORTED_EXTENSIONS, extract_text


st.set_page_config(page_title="Document pipeline evaluator", page_icon=":material/compare:", layout="wide")
initialize_database()
st.session_state.setdefault("messages", get_chat_history())
gemini_api_key = st.secrets.get("GEMINI_API_KEY", "")
gemini_model = st.secrets.get("GEMINI_MODEL", "gemini-3.8-flash")

# Documents processed before the evaluator existed have OCR text but no type.
for existing_document in list_documents():
    if existing_document["type_confidence"] == 0:
        detected_type, detected_confidence = classify_document(get_document_text(existing_document["id"]))
        update_document_classification(existing_document["id"], detected_type, detected_confidence)


def process_document(source_path: Path, original_name: str, mime_type: str | None, language: str) -> tuple[str, float, int]:
    """Run the repeatable, local OCR baseline and persist its classified result."""
    page_texts = extract_text(source_path, language=language)
    if not any(text.strip() for text in page_texts):
        raise ValueError("No readable text was detected in this file.")
    document_type, confidence = classify_document("\n".join(page_texts))
    save_document(
        document_id=str(uuid4()), original_name=original_name, stored_path=source_path,
        mime_type=mime_type, page_texts=page_texts, document_type=document_type,
        type_confidence=confidence,
    )
    return document_type, confidence, len(page_texts)


with st.sidebar:
    st.title("Evaluation controls")
    st.caption("Compare OCR-first text processing against image-first VLM processing.")
    if gemini_api_key:
        st.success("Gemini API key configured", icon=":material/check_circle:")
    else:
        st.warning("Gemini API key not configured", icon=":material/key_off:")

    pipeline = st.segmented_control(
        "Pipeline", ["OCR baseline", "VLM image-first", "Compare both"],
        default="OCR baseline", key="pipeline",
    )
    ocr_language = st.selectbox(
        "OCR language", options=["en", "korean"],
        format_func=lambda value: "English" if value == "en" else "Korean",
    )
    uploaded_files = st.file_uploader(
        "Add test documents", type=["pdf", "png", "jpg", "jpeg"], accept_multiple_files=True,
        help="Files are stored locally, then classified from PaddleOCR text.",
    )
    if st.button("Process uploads", type="primary", icon=":material/document_scanner:", disabled=not uploaded_files):
        processed = 0
        for uploaded_file in uploaded_files or []:
            suffix = Path(uploaded_file.name).suffix.lower()
            destination = UPLOADS_DIR / f"{uuid4()}{suffix}"
            with destination.open("wb") as output:
                shutil.copyfileobj(uploaded_file, output)
            try:
                with st.status(f"Running OCR baseline: {uploaded_file.name}", expanded=True) as status:
                    document_type, confidence, pages = process_document(
                        destination, uploaded_file.name, uploaded_file.type, ocr_language
                    )
                    status.update(
                        label=f"Processed {uploaded_file.name}: {document_type_label(document_type)} ({pages} pages)",
                        state="complete",
                    )
                    processed += 1
            except Exception as error:
                destination.unlink(missing_ok=True)
                st.error(f"Could not process {uploaded_file.name}: {error}")
        if processed:
            st.success(f"Added {processed} document(s) to the test library.")
            st.rerun()

    untracked_uploads = list_untracked_uploads(SUPPORTED_EXTENSIONS)
    if untracked_uploads and st.button("Process copied files", icon=":material/folder_open:"):
        processed = 0
        for source_path in untracked_uploads:
            try:
                with st.status(f"Running OCR baseline: {source_path.name}", expanded=True) as status:
                    document_type, confidence, pages = process_document(source_path, source_path.name, None, ocr_language)
                    status.update(
                        label=f"Processed {source_path.name}: {document_type_label(document_type)} ({pages} pages)",
                        state="complete",
                    )
                    processed += 1
            except Exception as error:
                st.error(f"Could not process {source_path.name}: {error}")
        if processed:
            st.success(f"Added {processed} copied document(s) to the test library.")
            st.rerun()

    st.divider()
    documents = list_documents()
    document_by_id = {document["id"]: document for document in documents}
    selected_document_id = st.selectbox(
        "Evaluation document", options=list(document_by_id),
        format_func=lambda identifier: document_by_id[identifier]["original_name"],
        disabled=not documents,
    ) if documents else None
    ground_truth = st.text_area(
        "Ground truth answer (optional)",
        placeholder="Team-reviewed expected answer. Used only for the evaluation log.",
        height=90,
    )
    st.caption("VLM sends up to the first three rendered pages of the selected document to Gemini.")

    st.divider()
    st.subheader(f"Test library ({len(documents)})")
    for document in documents:
        with st.container(border=True):
            st.write(document["original_name"])
            st.caption(
                f"{document_type_label(document['document_type'])} · "
                f"classification confidence {document['type_confidence']:.0%} · {document['page_count']} page(s)"
            )
            with st.expander("OCR baseline fields"):
                st.json(extract_baseline_fields(get_document_text(document["id"]), document["document_type"]))
            if st.button("Remove", key=f"remove-{document['id']}", icon=":material/delete:"):
                delete_document(document["id"])
                st.rerun()
    if st.button("Clear chat", icon=":material/delete_sweep:"):
        clear_chat_history()
        st.session_state.messages = []
        st.rerun()

st.title("Document pipeline evaluator")
st.caption("Upload a test document, review its OCR-derived type and fields, then compare both pipelines on the same question.")

if not st.session_state.messages:
    st.info("Start by processing a document. For comparison, enter a team-checked expected answer in the sidebar before asking a question.")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input("Ask a question about the selected test document", submit_mode="disable")
if prompt:
    if not documents:
        st.error("Process at least one document before asking a question.")
        st.stop()
    user_message = {"role": "user", "content": prompt}
    st.session_state.messages.append(user_message)
    add_chat_message(**user_message)
    with st.chat_message("user"):
        st.markdown(prompt)

    selected_document = get_document(selected_document_id) if selected_document_id else None
    with st.chat_message("assistant"):
        with st.status("Running selected pipeline", expanded=False) as status:
            answers: list[tuple[str, str, list[dict[str, object]], int]] = []
            if pipeline in ("OCR baseline", "Compare both"):
                started_at = time.perf_counter()
                ocr_answer, sources = generate_ocr_answer(
                    prompt, gemini_api_key, selected_document_id, gemini_model
                )
                answers.append(("ocr_baseline", ocr_answer, sources, int((time.perf_counter() - started_at) * 1000)))
            if pipeline in ("VLM image-first", "Compare both") and selected_document:
                started_at = time.perf_counter()
                vlm_answer = generate_vlm_answer(
                    prompt, Path(selected_document["stored_path"]), selected_document["document_type"],
                    gemini_api_key, gemini_model,
                )
                answers.append(("vlm_image_first", vlm_answer, [], int((time.perf_counter() - started_at) * 1000)))
            status.update(label="Pipeline run complete", state="complete")

        rendered_answers: list[str] = []
        for pipeline_name, answer, sources, latency_ms in answers:
            title = "OCR baseline" if pipeline_name == "ocr_baseline" else "VLM image-first"
            st.markdown(f"### {title}\n{answer}\n\n*Latency: {latency_ms} ms*")
            if sources:
                with st.expander(f"{title} sources"):
                    for source in sources:
                        st.markdown(f"**{source['original_name']} — page {source['page_number']}**")
                        st.caption(str(source["content"]))
            save_evaluation(
                selected_document_id, selected_document["document_type"], pipeline_name,
                prompt, answer, ground_truth, latency_ms,
            )
            rendered_answers.append(f"**{title}**\n\n{answer}")

    assistant_message = {"role": "assistant", "content": "\n\n---\n\n".join(rendered_answers)}
    st.session_state.messages.append(assistant_message)
    add_chat_message(**assistant_message)

st.divider()
st.header("Evaluation log")
evaluations = list_evaluations()
if evaluations:
    evaluated = [item for item in evaluations if item["exact_match"] is not None]
    matches = sum(item["exact_match"] for item in evaluated)
    st.caption(f"{len(evaluations)} runs recorded · {matches}/{len(evaluated)} answers contain the supplied ground truth.")
    st.dataframe(evaluations, hide_index=True)
    csv_buffer = StringIO()
    writer = csv.DictWriter(csv_buffer, fieldnames=evaluations[0].keys())
    writer.writeheader()
    writer.writerows(evaluations)
    st.download_button("Download evaluation CSV", csv_buffer.getvalue(), "evaluation_results.csv", "text/csv", icon=":material/download:")
else:
    st.caption("No evaluation runs yet. Add an optional team-checked ground truth answer, then run a pipeline.")
