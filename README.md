# Estate Mind: VLM/OCR based Document Processing

## Current MVP: property document OCR chatbot

The first working increment is intentionally smaller than the full OCR/VLM comparison project. It is a single-user local chatbot for a real-estate agent:

- Upload PDF, PNG, JPG, or JPEG property documents.
- Store original uploads locally in `data/uploads/`.
- Render PDF pages and extract text with PaddleOCR.
- Persist document metadata, page text, retrieval chunks, and one chat history in a local SQLite database.
- Retrieve relevant OCR passages across all uploaded documents, with document-name and page-number citations.
- Ask Claude to compose a grounded answer from retrieved OCR text. If Claude is not configured or unavailable, the UI displays the most relevant OCR excerpts instead.
- Remove a document and its associated OCR/retrieval records from the app.

## Evaluation workbench

The app now supports the project comparison workflow:

- Every uploaded document is locally classified from its PaddleOCR text (for example, contract/lease, receipt/invoice, property listing, identity document, or general document).
- The OCR baseline exposes reviewable field candidates: dates, amounts, emails, telephone numbers, and address-like lines.
- Choose **OCR baseline**, **VLM image-first**, or **Compare both**. The VLM path sends up to the first three rendered page images directly to Claude; the OCR baseline sends only retrieved PaddleOCR text.
- Enter a team-checked expected answer before a run to store an automatic containment-match result and latency for each pipeline.
- Download the stored evaluation log as CSV. Use `data/ground_truth_template.csv` as the team's hand-checking format.

The type classifier and field extraction are deliberately explainable baseline heuristics, not claimed ground truth. Team review remains the source of truth for evaluation.

### Run locally

1. Create and activate a Python virtual environment (Python 3.10–3.12 is recommended for the OCR stack).
2. Install dependencies (full local set: PaddleOCR + Qwen2.5-VL):

   ```bash
   pip install -r requirements-local.txt
   ```

   `requirements.txt` is the lightweight set used for hosting: digital PDFs are read directly and scanned
   pages or images are read by Claude's vision instead of PaddleOCR.

3. Start the app:

   ```bash
   streamlit run app.py
   ```

To enable natural-language answers, create an Anthropic (Claude Console) API key, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`, and paste the key there as ANTHROPIC_API_KEY. The key file is ignored by Git. In the OCR pipeline only the retrieved OCR passages and the question are sent to Claude. The VLM pipeline sends rendered page images of the selected document to Claude.

### Deploy free on Streamlit Community Cloud

1. Push this repository to GitHub (never commit `.streamlit/secrets.toml`).
2. On share.streamlit.io choose **Create app**, pick the repo, branch and `app.py`; under Advanced settings choose Python 3.12.
3. Paste your secrets (see `.streamlit/secrets.toml.example`: `ANTHROPIC_API_KEY`, `APP_PASSWORD`) into the Secrets box.

The hosted copy is password protected, has no PaddleOCR or Qwen (about 1 GB RAM), reads at most 20 scanned pages per file
(`MAX_SCANNED_PAGES`), and loses uploads and chat history whenever the app restarts.

### Deferred scope

VLM processing, OCR/VLM model selection, authentication, multiple conversations, PostgreSQL/pgvector, cloud storage, and deployment remain deliberately out of this MVP.

## Project Overview
### Problem
Based on the workflows and systems used by real estate agencies, there are several areas where they may be losing potential customers or failing to maximize their income:

1. The information as rental house location, room pictures are saved in Google Drive alike clouds. It has to manually updated or deleted if it gets Occupied.
2. In official Contract document, mostly is written that Customer has to write 1-2 months before about moving out. 
3. Preferences of Owners that rent the house, and Customers are mostly written on paper and thrown away. Possible crucial information is thrown when reaching again to offer new options or continuing living in same house.
4. If real-estate is growing and has more customers, no official website with AI Q/A based on database with FAQ that could potentially increase word of mouth.
### Target users
Real estate agencies that still rely on manual or fragmented systems for managing, processing, and retrieving information from business documents.
### Solution
By identifying the actual audience experiencing these problems, we can see clear opportunities for applying NLP, RAG, and VLM technologies. However, in accordance with the C1 project’s requirements, we will first focus on:

- Make analysis between OCR & VLM pipeline performance.
- Test on PDF, Scans, text, handwritten, mixed-format.
    - Contract between Customer & House Owner.
    - Building related documents from House owner.
    - Customer ID, passport.
    - Deposit Payment, First Rent payment, Brokerage-fee receipts
    - Relevant information, scribbled on notes.
    - Maintenance invoices, utility bills
- Optimize the software for specific documents types using OCR, VLM and if time constraint allows - make the Hybrid.

## Team

**Team 2**

### Team members
6 members: 
* 12230270 - IBT - Dilnozakhon 
* 12230336 - IBT - Jasmina
* 12235569 - IBT - Shukarna
* 12235639 - ISE - Ozodbek
* 12235608 - ISE - Daesan
* 12230340 - ISE - Tselmuun

### Team Roles & Responsibilities
<img width="2460" height="830" alt="Role-Sheet" src="https://github.com/user-attachments/assets/ac4f0eac-29b0-491c-8f38-b7d1504ad06b" />

### Presentation Order
1. N2 - Code-Switched Voice Agent - Team 4
2. **C1 - Visual Document Understanding - Team 2**
3. C2b - Video Translation and Dubbing - Team 1
4. S1 - Case Study and Portfolio Generator - Team 5
5. S2 - Personalized Learning Roadmap - Team 3

---

## Architecture & Technical Spec-s

### C4 Model
Level 1

<img width="822" height="311" alt="Team2_VDU_C1" src="https://github.com/user-attachments/assets/19168cec-2a32-40ee-9e03-60447334aeee" />

Level 2

<img width="1170" height="2080" alt="이미지" src="https://github.com/user-attachments/assets/d10c4c6a-e06d-413a-a66e-6ae1aaf38fab" />

<img width="872" height="1052" alt="Team2_VDU_C2" src="https://github.com/user-attachments/assets/a2c3e3d3-cf56-42b5-97d8-e6be8e9230b3" />


### Data Source
Document Types
| Document Type | What We Test |
|---|---| 
| Rental contract | Text + layout + relationships | 
| Receipt | Text + tables | 
| Bank transfer record | Text + relationships | 
| Property information  | Text + tables + relationships | 
| Handwritten notes | Handwriting |
| Hybrid | Text + handwriting |

Potential Dataset Sources
- SROIE - https://www.kaggle.com/datasets/urbikn/sroie-datasetv2
- FUNSD - https://benlee73.tistory.com/21
- AI hub Korean handwriting Dataset - https://aihub.or.kr/aihubdata/data/view.do?currMenu=115&topMenu=100&aihubDataSe=data&dataSetSn=81
- Actual document template with generated data / manually written (several samples)

Difficulty
- Finding enough datasets on Korean Language for similar documents that Real Estate Agencies rely on. 

### FRD
| Requirement ID | Related DoD | Tier | Description | Check Method | Questions |
|---|---|---|---|---|---|
| FR-01 | DoD-01 | Baseline | Extracts specified fields from document images, or answers questions about them. | Select fields & ask related questions. | |
| FR-02 | DoD-02 | Baseline | System should process documents containing tables. | Take invoices and ask relational questions to see if it sees the relations. | |
| FR-03 | DoD-03 | Baseline | System should process handwritten documents. | Test handwritten documents and check if it extracts the information correctly. | |
| FR-04 | DoD-04 | Target | Accuracy report per document type. | We will check against ground-checked datasets. | |

### Test plan

**Success criteria**
* Meet the baseline and target DoD requirements.
- Process the selected document types for above 80% accuracy. 
- Identify and categorize pipeline failures.

**Test method**
- Upload 30 documents covering plain text, tables, charts, handwriting, and different formatting.

**We should be able to answer for these questions:**
- if we put X document type, what pipeline does it the best?
- what makes the inefficient pipeline - inefficient?
