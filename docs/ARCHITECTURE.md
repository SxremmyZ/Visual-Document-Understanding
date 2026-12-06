# Architecture (as implemented, audit of 2026-11-25)

This document describes the code that exists today. Anything marked **PROPOSED** or **MISSING** does not exist yet.
The intended stack (Streamlit, FastAPI, PostgreSQL/pgvector, Qwen2.5-VL, PaddleOCR, OpenCV, auth, Docker) differs
substantially from what is built.

## Intended vs actual

| Layer | Intended | Actual | Status |
|---|---|---|---|
| Frontend | Streamlit | Streamlit (`app.py` router, `app_pages/`) | IMPLEMENTED BUT NOT VERIFIED |
| Backend | FastAPI | None. Streamlit imports `src/*` in-process. `uvicorn` is installed in `.venv` but no code uses it. | NOT IMPLEMENTED |
| Database | PostgreSQL + pgvector | SQLite file `data/document_chat.db` (`src/document_store.py`) | PARTIALLY IMPLEMENTED (wrong engine) |
| Retrieval | pgvector embeddings | Lexical term-overlap scoring over SQLite chunks | PARTIALLY IMPLEMENTED |
| OCR pipeline | PaddleOCR | PaddleOCR 3.x (`src/ocr_pipeline.py`) | IMPLEMENTED BUT NOT VERIFIED |
| VLM pipeline | Qwen2.5-VL | **Anthropic Claude API** via the `anthropic` SDK (changed from Gemini on 2026-11-25) (`src/generator.py`). No Qwen code anywhere. | PARTIALLY IMPLEMENTED (different model, hosted API) |
| Preprocessing | OpenCV | None. `opencv-contrib-python` is installed only as a PaddleOCR dependency. The code never imports `cv2`. | NOT IMPLEMENTED |
| Auth | Yes | None | NOT IMPLEMENTED |
| Docker | Yes | No Dockerfile or compose file | NOT IMPLEMENTED |
| Evaluation | Yes | Per-question logging with a substring match (`evaluations` table) | PARTIALLY IMPLEMENTED |
| Tests | Yes | None | NOT IMPLEMENTED |

## A. High-level architecture (actual)

```mermaid
flowchart LR
    U[Browser] --> S[Streamlit app.py<br/>UI + orchestration]
    S --> OCR[ocr_pipeline.py<br/>PyMuPDF render + PaddleOCR.predict]
    S --> AN[document_analysis.py<br/>keyword classifier + regex fields]
    S --> ST[document_store.py<br/>SQLite + chunking + lexical search]
    S --> GEN[generator.py]
    GEN --> ST
    GEN --> OCR
    GEN -->|HTTPS| G[(Claude API)]
    ST --> DB[(data/document_chat.db)]
    S --> FS[(data/uploads/)]
```

Legacy code with no connection to the app (a leftover from a different project, a student Telegram Q&A RAG):
`src/ingest.py`, `src/vector_store.py`, `src/parser.py`, `data/raw/sample_telegram_data.json`, `data/chroma_db/`.
They import `chromadb` and `sentence-transformers`, neither of which is installed or listed in `requirements.txt`.

## B. Components

| Component | File | Responsibility | Depends on |
|---|---|---|---|
| UI / orchestration | `app.py` | Upload, process, pipeline selection (OCR / VLM / Compare), chat, evaluation log, CSV export | all `src` modules, `st.secrets` |
| OCR | `src/ocr_pipeline.py` | Render PDF pages at 2x, run PaddleOCR (`lang` en or korean), return text per page. Also renders up to 3 page PNGs for the VLM. | PyMuPDF, Pillow, numpy, paddleocr |
| Analysis | `src/document_analysis.py` | Keyword classifier into 5 types (not the 4 content types the spec requires), regex for dates/amounts/emails/phones/addresses | stdlib |
| Persistence | `src/document_store.py` | Schema, save/list/delete documents, chunking (850 chars, 150 overlap), lexical search, chat and evaluation records | sqlite3 |
| Generation | `src/generator.py` | OCR path: retrieve 4 chunks, then Claude text prompt (falls back to raw excerpts). VLM path: page images, then Claude multimodal prompt. | anthropic |

## C. Communication

- **Streamlit to backend**: direct Python function calls in the same process. There is **no HTTP API**.
- **To the database**: `sqlite3.connect()` per call. No pooling, no PostgreSQL.
- **To PaddleOCR**: `get_ocr_engine(language)` is `lru_cache`d and runs **locally in the Streamlit process**. Models download on first use (PaddleOCR default behaviour).
- **To the VLM**: the `anthropic` client makes HTTPS calls to Claude. The key comes from `st.secrets["ANTHROPIC_API_KEY"]`, falling back to the `ANTHROPIC_API_KEY` env var. The default model is `claude-sonnet-5-5` (override with `ANTHROPIC_MODEL`). Retries are handled by the SDK (max 3).
- **Result return**: both pipelines return text. The OCR path also returns source chunks. The VLM path returns no evidence. Results are shown in the chat and written to `evaluations` and `chat_messages`.

## D. Data flow (actual)

1. The user uploads PDF/PNG/JPG files in the sidebar.
2. `app.py` saves each file to `data/uploads/<uuid>.<ext>`. Validation is by file-type filter only. There is no size or page limit, and no content validation.
3. No preprocessing (no OpenCV, deskew or contrast). PDF pages are rendered at 2x.
4. **Ingest always runs OCR** (PaddleOCR), then classifies the text and stores pages and chunks.
5. When a question is asked, the user's pipeline choice decides whether the OCR path, the VLM path, or both run.
6. Answers are shown, with latency in ms measured around each call.
7. `save_evaluation` stores the answer, the optional typed ground truth, a substring `exact_match`, and latency. **Cost is not recorded.**
8. Chat history is global (one conversation, no memory sent to the model).

## E. Database (actual, SQLite)

```mermaid
erDiagram
    documents ||--o{ pages : has
    documents ||--o{ chunks : has
    documents ||--o{ evaluations : "SET NULL on delete"
    documents { text id PK  text original_name  text stored_path  text mime_type  int page_count  text document_type  real type_confidence  text created_at }
    pages { int id PK  text document_id FK  int page_number  text extracted_text }
    chunks { int id PK  text document_id FK  int page_number  int chunk_index  text content }
    chat_messages { int id PK  text role  text content  text created_at }
    evaluations { int id PK  text document_id FK  text document_type  text pipeline  text question  text answer  text ground_truth  int exact_match  int latency_ms  text created_at }
```

- **pgvector or embeddings: none** in the app.
- `evaluations` has no columns for content type, cost, tokens, failure category, or a manual correct/incorrect verdict.
- Current data (read-only check): 2 documents (1 `handwritten_note`, 1 `receipt_or_invoice`) and 3 evaluation rows. All 3 are OCR runs with **no ground truth**. There are 0 VLM runs.

## F. API

There are no FastAPI endpoints. **MISSING.** The only interface is the Streamlit UI.

## G. Deployment

Local only: `pip install -r requirements.txt && streamlit run app.py`. There is no Docker and no compose file. The only env contract is `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL`. Python is 3.12.0, and `datetime.UTC` needs 3.11 or later.

## H. Proposed target architecture (PROPOSED, not built)

Streamlit, then FastAPI (`/documents`, `/extract`, `/evaluate`), then PostgreSQL. OCR and VLM would be separate adapters with a common interface. The VLM would run on an external GPU or Colab behind an HTTP endpoint. See `DEVELOPMENT_ROADMAP.md`.

