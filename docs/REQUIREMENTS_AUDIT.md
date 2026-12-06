# Requirements audit (as of 2026-11-25)

Source of truth: `Capstone Project C1 Manual.pdf` (currently at `~/Downloads/`, **not** in `docs/`).
Rule applied: with no evidence, a requirement is NOT VERIFIED. No accuracy, speed or cost number is claimed here.

## Component status

| Component | Status | Notes |
|---|---|---|
| Streamlit frontend | IMPLEMENTED BUT NOT VERIFIED | Code compiles. The app was not launched in this audit. |
| FastAPI backend | NOT IMPLEMENTED | |
| PostgreSQL / pgvector | NOT IMPLEMENTED | SQLite is used instead. |
| PaddleOCR | IMPLEMENTED BUT NOT VERIFIED | The 3 OCR runs stored in the DB suggest it ran, but there is no accuracy evidence. |
| VLM | PARTIALLY IMPLEMENTED | Claude API (switched from Gemini), not Qwen. 0 recorded runs. Not yet verified with a live call. |
| OpenCV preprocessing | NOT IMPLEMENTED | |
| Authentication | NOT IMPLEMENTED | |
| Validation | PARTIALLY IMPLEMENTED | File-type filter only. |
| Chatbot / Q&A | IMPLEMENTED BUT NOT VERIFIED | |
| Retrieval | PARTIALLY IMPLEMENTED | Lexical only, weak for Korean. |
| Evaluation | PARTIALLY IMPLEMENTED | Substring match and latency only. |
| Tests | NOT IMPLEMENTED | |
| Docker | NOT IMPLEMENTED | |
| Legacy Chroma/Telegram code | BROKEN / unrelated | Missing dependencies, never imported. |

## Definition of Done

| Requirement | Current implementation | Status | Evidence | Missing work |
|---|---|---|---|---|
| B1. Extract fields / answer questions across at least 2 content types | Q&A over OCR text or page images. Regex "baseline fields" (OCR only). | IMPLEMENTED BUT NOT VERIFIED | `app.py`, `generator.py`, `document_analysis.py`. DB holds 2 docs, 0 VLM runs. | A defined field schema per content type. Run on a documented test set with results. |
| B2. Text-first OCR baseline on the same test set | OCR path implemented. Both pipelines can run on the same selected document ("Compare both"). | PARTIALLY IMPLEMENTED | `generate_ocr_answer`. 3 OCR eval rows, no paired VLM rows. | A fixed test set. A batch runner so every document goes through both pipelines. |
| B3. Side-by-side results, where each wins and loses | Chat shows both answers one after the other. The log table is a flat list. | PARTIALLY IMPLEMENTED | `app.py` lines for "Compare both" and the evaluation log | A paired comparison view (per document/question), a win/loss tally, and an exportable report. |
| B4. Hand-checked ground truth, test set documented | Free-text ground truth typed per question. `data/ground_truth_template.csv` has 2 placeholder rows. | NOT VERIFIED | 0 of 3 eval rows have ground truth. No test-set document. README has no dataset section. | A team-checked ground-truth file, test-set manifest (source, licence, content type), and a reviewer sign-off field. |
| T5. Four content types: text, tables, charts, handwriting | Classifier has 5 *document* types (receipt, contract, listing, ID, note). It has no table/chart/handwriting content-type concept. | NOT IMPLEMENTED | `DOCUMENT_TYPE_RULES`. The `handwritten_note` rule is only keywords such as "dear"/"note". | A `content_type` label on each test document (set by hand, not guessed). Test documents for charts and tables. |
| T6. Accuracy per content type | None. `app.py` shows a single overall `matches/evaluated` count. | NOT IMPLEMENTED | `app.py`, evaluation caption | Metric per content type, grouped aggregation by pipeline x content type. |
| T7. Failure characterization (where/why vision fails) | Nothing recorded. | NOT IMPLEMENTED | `evaluations` has no failure field. | Failure-category field, a review step, a failure write-up (also for OCR failures). |
| T8. Cost and speed compared with accuracy | Latency in ms is recorded. Cost is not. Latency covers the whole call, including retries and sleeps. | PARTIALLY IMPLEMENTED | `save_evaluation`, `time.perf_counter` in `app.py` | Token/usage capture from the API response, cost estimate, separate OCR time vs total, hardware noted. |
| T9. Per-document-type recommendation | Not present. | NOT IMPLEMENTED | | Depends on T5 to T8. Written from real results only. |
| Privacy: public or team-generated data only, licences recorded | Cannot verify. 2 files in `data/uploads/` have unknown origin. They were not opened. | NOT VERIFIED | `data/uploads/` (git-ignored) | The team must confirm that both files are synthetic or public. Add dataset source/licence to the README. |

## Evaluation framework assessment

| Capability | Present? |
|---|---|
| Same document through both pipelines | Manual, one question at a time |
| Save both outputs | Yes (`evaluations.answer`) |
| Compare to manually verified ground truth | Typed by hand per run, substring check only |
| Accuracy per content type | No |
| Processing time | Partial (total latency) |
| Cost estimate | No |
| Failure cases recorded | No |

**Metric suggestions (by content type)**
- Plain text and fields: normalized exact match (case, whitespace, currency, dates) per field, plus character error rate for transcription.
- Tables: cell-level accuracy (the value must sit in the correct row and column), not text similarity.
- Charts: numeric tolerance (e.g. within a stated percentage) and correct-category match.
- Handwriting: character error rate and word error rate, plus field exact match.
- Report each with a count (n) and confidence caveat, since the set will be small.

## Other findings relevant to the audit

- The manual treats model choice as constrained by free environments (Colab). The code uses a hosted API with a model name that could not be checked. This is a **deviation from the specification** that needs your decision.
- The README claims VLM is "deferred", but it is implemented. It also says files remain local, which is untrue for the VLM path (images go to Google).
- `requirements.txt` lacks any dependency for the intended stack.
