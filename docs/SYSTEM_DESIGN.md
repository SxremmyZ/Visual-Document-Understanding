# Estate Mind: system design

Companion to `ARCHITECTURE.md` (audit of the code) and `UI_UX_DESIGN.md`. **[BUILT]** means it exists. **[PROPOSED]** means a design for later.

## 1. Design goals
1. Run the same document through an OCR-first and a vision-first pipeline.
2. Record accuracy, speed and cost per content type (text, tables, charts, handwriting).
3. Keep model inference separate from UI logic, so a runtime can be swapped.

## 2. Current system [BUILT]

```mermaid
flowchart LR
    U[User browser] --> UI[Streamlit app.py]
    UI --> OCRM[ocr_pipeline.py]
    UI --> AN[document_analysis.py]
    UI --> GEN[generator.py]
    UI --> DB[document_store.py]
    OCRM --> PDF[PyMuPDF render]
    OCRM --> PAD[PaddleOCR local]
    GEN --> DB
    GEN --> OCRM
    GEN -->|HTTPS| CL[(Claude API)]
    DB --> SQL[(SQLite document_chat.db)]
    UI --> FS[(data/uploads)]
```

Single process, single user, synchronous calls. There is no HTTP API of its own.

## 3. Sequence: a Compare question [BUILT]

```mermaid
sequenceDiagram
    actor U as User
    participant S as Streamlit
    participant D as document_store
    participant G as generator
    participant C as Claude API
    U->>S: question (Compare both)
    S->>G: generate_ocr_answer
    G->>D: search_chunks (lexical)
    D-->>G: top 4 chunks
    G->>C: text prompt + chunks
    C-->>G: answer
    G-->>S: answer + sources
    S->>G: generate_vlm_answer
    G->>G: render up to 3 pages, downscale
    G->>C: images + prompt
    C-->>G: answer
    G-->>S: answer
    S->>D: save_evaluation x2, add_chat_message x2
    S-->>U: both answers, latency, sources
```

## 4. Data model [BUILT, SQLite]

```mermaid
erDiagram
    documents ||--o{ pages : has
    documents ||--o{ chunks : has
    documents ||--o{ evaluations : logged_in
    documents { text id PK  text original_name  text stored_path  int page_count  text document_type  real type_confidence }
    pages { int id PK  text document_id FK  int page_number  text extracted_text }
    chunks { int id PK  text document_id FK  int page_number  int chunk_index  text content }
    evaluations { int id PK  text document_id FK  text pipeline  text question  text answer  text ground_truth  int exact_match  int latency_ms }
    chat_messages { int id PK  text role  text content }
```

## 5. Proposed extensions [PROPOSED]

### 5.1 Data model additions (needed for Target requirements)

| Change | Reason | Requirement |
|---|---|---|
| `documents.content_type` (text / table / chart / handwriting), `source`, `licence` | Group results and document the test set | T5, B4 |
| `evaluations.verdict` (correct / partial / wrong), `reviewer` | Human-checked scoring | B4, T6 |
| `evaluations.failure_category`, `failure_note` | Characterize failures | T7 |
| `evaluations.input_tokens`, `output_tokens`, `cost_usd`, `ocr_ms` | Cost and speed | T8 |

### 5.2 Evaluation flow

```mermaid
flowchart LR
    M[Test manifest CSV<br/>file, content type, question, ground truth] --> R[Batch runner]
    R --> O[OCR pipeline]
    R --> V[VLM pipeline]
    O --> E[(evaluations)]
    V --> E
    E --> X[Per-type metrics]
    X --> REP[Results + Recommendation]
```

Metrics by content type: normalized field match for text, cell-level match for tables, numeric tolerance for charts, CER/WER for handwriting.

### 5.3 Pipeline interface
Both pipelines should return one shape, so the batch runner and the UI do not depend on a specific model:
`{answer, latency_ms, input_tokens, output_tokens, cost_usd, evidence}`.

### 5.4 Not in the current scope
FastAPI, PostgreSQL/pgvector, authentication, Docker and OpenCV preprocessing are in the chosen stack. They are not part of the Baseline or Target Definition of Done, so they are not designed here. If added, FastAPI would sit between the UI and `src/*`.

## 6. Quality attributes

| Attribute | Current | Gap |
|---|---|---|
| Privacy | OCR path stays local. The VLM sends page images to Claude. | Warn the user. Use only synthetic or public documents. |
| Reproducibility | Runs logged with a timestamp | Model ID and prompt version are not stored |
| Performance | Lexical search loads all chunks. Classification reruns on each Streamlit rerun. | Cache or store results |
| Security | The key is read from `st.secrets` or an env var | No authentication |
| Testability | No tests | Unit tests for pure functions |

## 7. Presentation checklist (screenshots and diagrams)

Take these screenshots from the running app, and save them in `docs/screenshots/`:
1. Empty state with the info box.
2. The sidebar after uploading and processing a document (library card with fields expanded).
3. Compare mode with both answers and latency.
4. An OCR sources expander.
5. The evaluation log with the CSV button.
6. The no-key warning state.

Diagrams to include: the system flowchart (section 2), the sequence (section 3), the ER diagram (section 4), and the user flow in `UI_UX_DESIGN.md`. Render the Mermaid blocks in the GitHub preview or VS Code.
