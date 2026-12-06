"""Business page: upload documents and ask questions, with no technical controls."""

from __future__ import annotations

import shutil
from pathlib import Path
from uuid import uuid4

import streamlit as st

from src.app_common import api_key, claude_model, process_document
from src.document_store import (
    UPLOADS_DIR, add_chat_message, clear_chat_history, delete_document, get_chat_history,
    get_document, list_documents,
)
from src import business_theme
from src.generator import generate_auto_answer

messages = get_chat_history()  # shared with the Engineering Workbench

USER_AVATAR, BOT_AVATAR = ":material/person:", ":material/home_work:"
SUGGESTIONS = ["Summarize this document", "What are the key dates and amounts?", "Who are the parties involved?"]
business_theme.apply()

with st.sidebar:
    st.header("Your documents")
    uploads = st.file_uploader(
        "Upload documents", type=["pdf", "png", "jpg", "jpeg"], accept_multiple_files=True,
        key=f"business_uploader_{st.session_state.get('uploader_round', 0)}",
        help="PDF, PNG or JPG files.",
    )
    if uploads and st.button("Add documents", type="primary", icon=":material/upload:"):
        for upload in uploads:
            destination = UPLOADS_DIR / f"{uuid4()}{Path(upload.name).suffix.lower()}"
            with destination.open("wb") as output:
                shutil.copyfileobj(upload, output)
            try:
                bar = st.progress(0.0, text=f"Reading {upload.name}...")
                process_document(
                    destination, upload.name, upload.type, "en",
                    progress=lambda done, total, bar=bar, name=upload.name: bar.progress(
                        done / total, text=f"Reading {name}: page {done} of {total}"),
                )
                bar.empty()
            except Exception:
                destination.unlink(missing_ok=True)
                st.error(f"Sorry, {upload.name} could not be read. Try a clearer copy of the file.")
        st.session_state["uploader_round"] = st.session_state.get("uploader_round", 0) + 1
        st.rerun()

    documents = list_documents()
    document_by_id = {document["id"]: document for document in documents}
    selected_id = st.selectbox(
        "Ask about", options=list(document_by_id),
        format_func=lambda identifier: document_by_id[identifier]["original_name"],
    ) if documents else None
    if selected_id and st.button("Remove this document", icon=":material/delete:"):
        delete_document(selected_id)
        st.rerun()

    st.divider()
    if st.button("New conversation", icon=":material/refresh:"):
        clear_chat_history()
        st.rerun()

business_theme.hero(len(documents), bool(api_key))

if not documents:
    business_theme.steps()
elif not messages:
    st.markdown('<div class="em-label">Try asking</div>', unsafe_allow_html=True)
    for column, suggestion in zip(st.columns(len(SUGGESTIONS)), SUGGESTIONS):
        if column.button(suggestion, use_container_width=True):
            st.session_state["pending_question"] = suggestion
            st.rerun()

for message in messages:
    with st.chat_message(message["role"], avatar=USER_AVATAR if message["role"] == "user" else BOT_AVATAR):
        st.markdown(message["content"])

question = st.chat_input("Ask a question about your document", disabled=not documents) \
    or st.session_state.pop("pending_question", None)
if question:
    add_chat_message("user", question)
    with st.chat_message("user", avatar=USER_AVATAR):
        st.markdown(question)
    with st.chat_message("assistant", avatar=BOT_AVATAR):
        with st.spinner("Reading your document... complicated pages can take a few minutes."):
            answer, sources, pipeline, _reason = generate_auto_answer(
                question, get_document(selected_id), api_key, claude_model,
            )
        st.markdown(answer)
        if pipeline == "vlm":
            st.caption("Checked the page images directly for accuracy.")
        elif sources:
            pages = sorted({source["page_number"] for source in sources})
            st.caption("Based on page " + ", ".join(str(page) for page in pages))
    add_chat_message("assistant", answer)
