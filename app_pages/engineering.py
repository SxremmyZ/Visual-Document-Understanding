"""Engineering page: manual OCR / VLM pipeline selection and diagnostics."""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from uuid import uuid4

import streamlit as st

from src.app_common import api_key, claude_model, process_document
from src.document_analysis import document_type_label, extract_baseline_fields
from src.document_store import (
    UPLOADS_DIR,
    add_chat_message,
    clear_chat_history,
    delete_document,
    get_document,
    get_document_text,
    get_chat_history,
    list_documents,
    list_untracked_uploads,
)
from src.generator import generate_ocr_answer, generate_vlm_answer
from src.ocr_pipeline import SUPPORTED_EXTENSIONS

st.session_state.messages = get_chat_history()
st.session_state.setdefault("upload_timings", [])


def note_upload(name: str, pages: int, seconds: float) -> None:
    """Remember OCR processing time; the page reruns after upload, which would erase the status box."""
    st.session_state.upload_timings.append(
        f"{name}: {pages} page(s) in {seconds:.1f} s ({seconds / max(pages, 1):.1f} s/page)"
    )
    del st.session_state.upload_timings[:-10]
  # shared with the Estate Mind page

with st.sidebar:
    st.title("Evaluation controls")
    st.caption("Compare OCR-first text processing against image-first VLM processing.")
    if api_key:
        st.success(f"Claude API key configured ({claude_model})", icon=":material/check_circle:")
    else:
        st.warning("Claude API key not configured", icon=":material/key_off:")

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
                    started_at = time.perf_counter()
                    bar = st.progress(0.0, text="Starting...")
                    document_type, confidence, pages = process_document(
                        destination, uploaded_file.name, uploaded_file.type, ocr_language,
                        progress=lambda done, total, bar=bar: bar.progress(done / total, text=f"Page {done} of {total}"),
                    )
                    elapsed = time.perf_counter() - started_at
                    note_upload(uploaded_file.name, pages, elapsed)
                    status.update(
                        label=f"Processed {uploaded_file.name}: {document_type_label(document_type)} ({pages} pages) in {elapsed:.1f} s",
                        state="complete",
                    )
                    processed += 1
            except Exception as error:
                destination.unlink(missing_ok=True)
                st.error(f"Could not process {uploaded_file.name}: {error}")
        if processed:
            st.success(f"Added {processed} document(s) to the test library.")
            st.rerun()

    if st.session_state.upload_timings:
        with st.expander("Upload processing time (OCR)", expanded=True):
            for entry in st.session_state.upload_timings:
                st.caption(entry)

    untracked_uploads = list_untracked_uploads(SUPPORTED_EXTENSIONS)
    if untracked_uploads and st.button("Process copied files", icon=":material/folder_open:"):
        processed = 0
        for source_path in untracked_uploads:
            try:
                with st.status(f"Running OCR baseline: {source_path.name}", expanded=True) as status:
                    started_at = time.perf_counter()
                    bar = st.progress(0.0, text="Starting...")
                    document_type, confidence, pages = process_document(
                        source_path, source_path.name, None, ocr_language,
                        progress=lambda done, total, bar=bar: bar.progress(done / total, text=f"Page {done} of {total}"),
                    )
                    elapsed = time.perf_counter() - started_at
                    note_upload(source_path.name, pages, elapsed)
                    status.update(
                        label=f"Processed {source_path.name}: {document_type_label(document_type)} ({pages} pages) in {elapsed:.1f} s",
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
    st.caption("Qwen2.5-VL reads up to the first three pages locally; Claude then explains the result.")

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

st.title("Engineering Workbench")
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
        run_started = time.perf_counter()
        with st.status("Running selected pipeline", expanded=False) as status:
            answers: list[tuple[str, str, list[dict[str, object]], int]] = []
            if pipeline in ("OCR baseline", "Compare both"):
                started_at = time.perf_counter()
                ocr_answer, sources = generate_ocr_answer(
                    prompt, api_key, selected_document_id, claude_model
                )
                answers.append(("ocr_baseline", ocr_answer, sources, int((time.perf_counter() - started_at) * 1000)))
            if pipeline in ("VLM image-first", "Compare both") and selected_document:
                started_at = time.perf_counter()
                vlm_answer = generate_vlm_answer(
                    prompt, Path(selected_document["stored_path"]), selected_document["document_type"],
                    api_key, claude_model,
                )
                answers.append(("vlm_image_first", vlm_answer, [], int((time.perf_counter() - started_at) * 1000)))
            status.update(label=f"Pipeline run complete in {time.perf_counter() - run_started:.1f} s", state="complete")

        rendered_answers: list[str] = []
        for pipeline_name, answer, sources, latency_ms in answers:
            title = "OCR baseline" if pipeline_name == "ocr_baseline" else "VLM image-first"
            latency = f"*Latency: {latency_ms / 1000:.1f} s ({latency_ms} ms)*"
            st.markdown(f"### {title}\n{answer}\n\n{latency}")
            if sources:
                with st.expander(f"{title} sources"):
                    for source in sources:
                        st.markdown(f"**{source['original_name']} — page {source['page_number']}**")
                        st.caption(str(source["content"]))
            rendered_answers.append(f"**{title}**\n\n{answer}\n\n{latency}")

    assistant_message = {"role": "assistant", "content": "\n\n---\n\n".join(rendered_answers)}
    st.session_state.messages.append(assistant_message)
    add_chat_message(**assistant_message)
