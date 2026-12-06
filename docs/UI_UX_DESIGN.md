# Estate Mind: UI/UX design

Scope: the Streamlit prototype in `app.py`. **[BUILT]** marks what exists today. **[PROPOSED]** marks design that is not implemented.
The product compares OCR-first and VLM-first document understanding (C1 spec). The UI exists to run that comparison and record results.

## 1. Users and goals

| User | Goal | Key need |
|---|---|---|
| Team evaluator (primary) | Run the same question through OCR and VLM on a test document and record which is right | Side-by-side answers, ground truth entry, speed, an exportable log |
| Real-estate agent (target buyer) | Ask questions about contracts, receipts, notes | Cited answers, a short learning curve |
| Reviewer / grader | See where each approach wins and loses | Per-content-type results and failure notes |

## 2. User flows

```mermaid
flowchart TD
    A[Open app] --> B[Pick OCR language]
    B --> C[Upload PDF/PNG/JPG]
    C --> D[Process uploads: OCR + classify + store]
    D --> E[Document appears in Test library with type and fields]
    E --> F[Select evaluation document]
    F --> G[Optional: type ground truth]
    G --> H[Choose pipeline: OCR / VLM / Compare]
    H --> I[Ask question in chat]
    I --> J[Answers with latency + OCR sources]
    J --> K[Run saved to Evaluation log]
    K --> L[Download CSV]
```

[BUILT] Every step above exists. Not built: the step that labels the content type, any reviewer verdict, and any result summary.

## 3. Screen inventory (BUILT)

The app is one page with a sidebar. It uses `layout="wide"`.

| Area | Elements (in `app.py`) | Purpose |
|---|---|---|
| Sidebar: status | "Evaluation controls" title, Claude key status (green or warning) | Shows whether the VLM can run |
| Sidebar: run settings | Pipeline segmented control, OCR language select | Choose the approach and OCR language |
| Sidebar: intake | Multi-file uploader, **Process uploads**, **Process copied files** (shown only when untracked files exist) | Add documents |
| Sidebar: evaluation | Document select, ground-truth text area | Choose the target and expected answer |
| Sidebar: library | One bordered card per document: name, type, confidence, pages, "OCR baseline fields" expander (JSON), **Remove** | Review OCR-derived metadata |
| Sidebar: chat | **Clear chat** | Reset history |
| Main: header | "Estate Mind" title, one-line caption, an info box when empty | Orientation |
| Main: chat | Message history, chat input | Ask and read answers |
| Main: answers | One block per pipeline: answer, latency, sources expander (OCR only) | Compare outputs |
| Main: evaluation log | Match caption, dataframe (last 100 runs), **Download evaluation CSV** | Results record |

### Current layout wireframe

```
+---------------------------+-------------------------------------------------+
| Evaluation controls       |  Estate Mind                                    |
| [Claude key: configured]  |  Upload a test document, review ... compare ... |
| Pipeline [OCR|VLM|Both]   |                                                 |
| OCR language [English v]  |  (user) What is the total amount?               |
| [ Upload files ]          |  (assistant)                                    |
| [Process uploads]         |    ### OCR baseline        ... Latency: 820 ms  |
| ----------------------    |       > OCR baseline sources                    |
| Evaluation document [v]   |    ### VLM image-first     ... Latency: 4100 ms |
| Ground truth [........]   |                                                 |
| ----------------------    |  [ Ask a question about the selected document ] |
| Test library (2)          |  ---------------------------------------------- |
|  [card] name, type, pages |  Evaluation log                                 |
|   > OCR baseline fields   |  3/5 answers contain the supplied ground truth  |
|   [Remove]                |  [ dataframe of runs ]   [Download CSV]         |
| [Clear chat]              |                                                 |
+---------------------------+-------------------------------------------------+
```

## 4. Usability assessment of the current prototype

Strengths: one-page flow with a clear sequence, a persistent library, latency shown next to every answer, sources on OCR answers, CSV export, and an explainable baseline (fields and type shown to the user).

| # | Issue | Evidence in `app.py` | Severity |
|---|---|---|---|
| U1 | Compare mode shows answers stacked, not side by side | `st.markdown` per pipeline in a loop | High (the spec asks for side-by-side) |
| U2 | Results are one flat log. Accuracy is a single overall count, not per content type | `matches/evaluated` caption | High (Target requires per-type) |
| U3 | No content-type concept (text/table/chart/handwriting) and no failure notes | not present | High |
| U4 | Empty or confusing states: deselecting the pipeline control, or no document selected, can produce an empty answer or an error | `pipeline` can be `None` | Medium |
| U5 | The sidebar is crowded: intake, evaluation inputs and the library are all in one column | sidebar block | Medium |
| U6 | Ground truth is typed per question, so it is easy to forget or mistype | text area | Medium |
| U7 | The VLM path sends images to an external service with only a small caption as a warning | caption in sidebar | Medium (privacy) |
| U8 | No progress detail for the slow first OCR run (model download) | `st.status` label only | Low |
| U9 | The CSV and table omit answers, cost and the document name's content type | `list_evaluations` columns | Medium |
| U10 | Chat history is global, not per document | `chat_messages` table | Low |

## 5. Proposed UI design [PROPOSED, not built]

Goal: make the comparison the centre of the interface. Use tabs on the main page and keep the sidebar for intake only.

| Tab | Content | Fixes |
|---|---|---|
| **Ask** | Document picker, pipeline control, chat. In Compare mode, two columns (OCR left, VLM right) each showing answer, latency, tokens/cost, and a **Correct / Wrong / Partial** control. | U1, U4, U6 |
| **Library** | Table of documents with content type (set by hand), source, licence and ground-truth status. Details open in an expander. | U3, U5 |
| **Results** | Accuracy table: pipeline x content type (with n), speed and cost columns, win/loss list, CSV export. | U2, U9 |
| **Failures** | Wrong answers with a failure category and a free-text note, filtered by pipeline. | U3 |
| **Recommendation** | Per-type recommendation, generated from the Results data and edited by the team. | Spec T9 |

### Proposed Compare view wireframe

```
+-------------------------------------------------------------+
| Ask | Library | Results | Failures | Recommendation          |
+-------------------------------------------------------------+
| Document [invoice_03.png v]   Type: Table   GT: checked     |
| Question: What is the amount in row 3, column "Qty"?        |
+--------------------------------+----------------------------+
| OCR baseline                   | VLM (Claude)               |
| "15"                           | "12"                       |
| 0.8 s - $0.000             | 3.9 s - $0.006             |
| Verdict: (o) Correct ( ) Wrong | Verdict: ( ) Correct (o) Wrong |
| Evidence: 2 chunks [view]      | Failure: [wrong cell v]    |
+--------------------------------+----------------------------+
```

### Design principles
- One question, two answers, same screen, same document.
- Show time and cost beside every answer.
- Show the privacy notice before any image leaves the machine.
- Never display a score without its sample size.
- Human verdicts override the automatic substring match.

## 6. Interaction details

| Situation | Behaviour |
|---|---|
| No key | Warning in the sidebar. The OCR path still works and shows raw excerpts. [BUILT] |
| No documents | Info box prompts the user to process a document. [BUILT] |
| OCR finds no text | Error "No readable text was detected", file removed. [BUILT] |
| API error | The answer text now includes the error type. [BUILT] |
| Pipeline deselected | [PROPOSED] Default back to OCR baseline and show a hint. |
| Slow first OCR | [PROPOSED] Show the "downloading models" note. |

Accessibility notes: Streamlit's built-in widgets give keyboard access and labels. The design uses text labels, not colour alone, for verdicts.
