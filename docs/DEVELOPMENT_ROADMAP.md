# Development roadmap

Scope: BASELINE and TARGET only. STRETCH (hybrid routing, evidence highlighting, confidence calibration) is excluded.
Each task lists: requirement, current status, files, dependencies, output, test, priority.

## P0: required for the application to function

| # | Task | Requirement | Status | Files | Depends on | Expected output | Test |
|---|---|---|---|---|---|---|---|
| 0.1 | Decide the VLM runtime. Options: (a) keep the hosted Claude API (done 2026-11-25), (b) Qwen2.5-VL via Transformers on Colab/GPU behind an HTTP endpoint (matches the manual and the stack). **Needs your decision.** | B1, B2 | Claude API, not yet verified live | `src/generator.py` | Your approval | A single VLM adapter that works | One real call returns text |
| 0.2 | Verify the Claude model ID with one live call. Show API errors in the UI instead of failing silently. | B1 | Unverified | `generator.py`, `app.py`, `secrets.toml.example` | 0.1 | The VLM path returns a real answer | One call |
| 0.3 | Guard `None` cases (no pipeline selected, no document selected, empty answers). | Function | Bug | `app.py` | none | No crash or empty message | Manual UI check |
| 0.4 | Resolve the legacy Chroma/Telegram files and fix `requirements.txt` (pin versions, Python >= 3.11). **Needs your approval to delete.** | Hygiene | Broken, unused | `src/ingest.py`, `vector_store.py`, `parser.py`, `requirements.txt` | Approval | Clean repo | `pip install` on a clean venv, app starts |
| 0.5 | Confirm that test files are synthetic or public. Add `docs/` PDF and a dataset section to the README. | Privacy | Not verified | `README.md` | Team | Documented sources and licences | Review |

## P1: required for BASELINE

| # | Task | Requirement | Status | Files | Depends on | Expected output | Test |
|---|---|---|---|---|---|---|---|
| 1.1 | Test-set manifest: one row per document with `content_type`, source, licence, ground truth fields. Extend `ground_truth_template.csv`. | B4 | Template only | `data/ground_truth_template.csv`, README | 0.5, team labelling | A hand-checked CSV | Team sign-off column filled |
| 1.2 | Batch runner: for each manifest row run both pipelines, store results. | B2, B3 | Missing | new `src/evaluate.py`, `document_store.py` | 0.1, 0.2, 1.1 | Paired result rows | Run on 2 to 3 documents |
| 1.3 | Normalized field matching (currency, dates, whitespace) replacing the raw substring. Rename `exact_match`. | B1, B4 | Weak | `document_store.py` | none | Reproducible score | Unit tests for the matcher |
| 1.4 | Side-by-side comparison view with a win/loss tally. | B3 | Partial | `app.py` | 1.2 | Per-document table | Manual UI check |
| 1.5 | Unit tests for pure functions (`chunk_text`, `classify_document`, matcher, `_extract_lines`). | Quality | None | new `tests/` | 1.3 | Passing pytest | `pytest` |

## P2: required for TARGET

| # | Task | Requirement | Status | Files | Depends on | Expected output | Test |
|---|---|---|---|---|---|---|---|
| 2.1 | Add the `content_type` field (text/table/chart/handwriting), assigned by hand. Prepare at least a few documents per type. | T5 | Missing | `document_store.py`, manifest | 1.1 | Labelled set | Count per type |
| 2.2 | Per-type metrics: field match, cell-level for tables, numeric tolerance for charts, CER/WER for handwriting. | T6 | Missing | `src/evaluate.py` | 2.1 | Accuracy table (pipeline x type, with n) | Unit tests on known examples |
| 2.3 | Cost capture (API usage tokens, or GPU time if self-hosted) and separate OCR time vs total time. | T8 | Latency only | `generator.py`, `evaluations` schema | 0.1 | Cost and speed columns | Spot check against the provider's usage page |
| 2.4 | Failure categories and a review step, applied to VLM and OCR errors. | T7 | Missing | `evaluations` schema, `app.py` | 1.2 | Categorized failures | Review of every wrong answer |
| 2.5 | Report page and export: accuracy, cost, speed per type, plus a written recommendation from real data. | T6 to T9 | Missing | `app.py`, `docs/` | 2.2 to 2.4 | Final comparison and recommendation | Reviewed by the team |

## P3: not required for the current scope (needs approval)

- FastAPI service layer, PostgreSQL/pgvector, authentication, Docker, OpenCV preprocessing. They are part of the chosen stack but **not** in the Baseline or Target Definition of Done.
  If you want them, FastAPI plus Docker would come first, since they enable running the VLM on a remote GPU.
- Korean-aware retrieval, re-OCR with stored language, conversation memory, performance caching.

## Suggested order

0.1 → 0.2 → 0.3 → 1.1 (the team starts labelling now, since it is the slowest part) → 1.3 → 1.2 → 1.4 → 2.1 → 2.2 → 2.3 → 2.4 → 2.5.
