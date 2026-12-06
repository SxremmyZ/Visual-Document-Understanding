"""Build docs/report/Estate_Mind_Report.pptx from data/benchmark/results.jsonl (measured results only)."""
from __future__ import annotations

import collections
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "docs" / "report"
rows = [json.loads(line) for line in (ROOT / "data" / "benchmark" / "results.jsonl").read_text().splitlines()]
INK, MUTED, BLUE, ORANGE, GREEN, RED = "1F2A37", "6B7280", "3B6EA5", "E08A2C", "4A9D5B", "C0392B"
TYPES = ["text", "table", "chart", "handwriting"]

# ---------- numbers ----------
by = {(r["file"], r["question"], r["pipeline"]): r for r in rows}
auto_rows = [by[(r["file"], r["question"], r["auto_route"])] for r in rows if r["pipeline"] == "ocr"]


def stats(subset):
    n = len(subset)
    return dict(n=n, ok=sum(r["correct"] for r in subset), lat=sum(r["latency_s"] for r in subset) / n,
                cost=sum(r["cost_usd"] for r in subset) / n,
                tin=sum(r["input_tokens"] for r in subset) / n, tout=sum(r["output_tokens"] for r in subset) / n)


def pick(pipeline, **kw):
    return [r for r in rows if r["pipeline"] == pipeline and all(r[k] == v for k, v in kw.items())]


S = {p: {t: stats(pick(p, content_type=t)) for t in TYPES} for p in ("ocr", "vlm")}
S["auto"] = {t: stats([r for r in auto_rows if r["content_type"] == t]) for t in TYPES}
ALL = {"ocr": stats(pick("ocr")), "vlm": stats(pick("vlm")), "auto": stats(auto_rows)}
LANG = {(p, l): stats(pick(p, language=l)) for p in ("ocr", "vlm") for l in ("en", "korean")}
BOTH_COST = ALL["ocr"]["cost"] + ALL["vlm"]["cost"]
QWEN_AVG = sum(r["qwen_s"] for r in pick("vlm")) / 16
pct = lambda s: f"{s['ok']}/{s['n']}"

# ---------- charts ----------
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=200)
width = 0.26
for i, (name, color, label) in enumerate([("ocr", f"#{BLUE}", "OCR + Claude"), ("vlm", f"#{ORANGE}", "Qwen VLM + Claude"), ("auto", f"#{GREEN}", "Auto-router")]):
    vals = [100 * S[name][t]["ok"] / S[name][t]["n"] for t in TYPES]
    bars = ax.bar([x + (i - 1) * width for x in range(4)], vals, width, label=label, color=color)
    ax.bar_label(bars, labels=[pct(S[name][t]) for t in TYPES], fontsize=9, padding=2)
ax.set_xticks(range(4), [t.capitalize() for t in TYPES]); ax.set_ylim(0, 118); ax.set_ylabel("Questions answered correctly (%)")
ax.set_title("Accuracy by content type (4 questions per type)", fontsize=13); ax.legend(frameon=False, loc="upper center", ncol=3, fontsize=10)
fig.tight_layout(); fig.savefig(REPORT / "chart_accuracy.png"); plt.close(fig)

fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.6), dpi=200)
labels = ["OCR", "VLM", "Auto"]
for ax, key, title, fmt in [(axes[0], "lat", "Avg latency per question (s)", "{:.1f}"), (axes[1], "cost", "Avg Claude cost per question (cents)", "{:.2f}")]:
    vals = [ALL[k][key] * (100 if key == "cost" else 1) for k in ("ocr", "vlm", "auto")]
    bars = ax.bar(labels, vals, color=[f"#{BLUE}", f"#{ORANGE}", f"#{GREEN}"])
    ax.bar_label(bars, labels=[fmt.format(v) for v in vals], padding=2); ax.set_title(title, fontsize=11)
    ax.set_ylim(0, max(vals) * 1.2)
fig.tight_layout(); fig.savefig(REPORT / "chart_speed_cost.png"); plt.close(fig)

# ---------- deck helpers ----------
prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
rgb = lambda h: RGBColor.from_string(h)


def textbox(slide, x, y, w, h, paragraphs, size=18, color=INK, bold=False, align=None, anchor=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); frame = box.text_frame; frame.word_wrap = True
    if anchor: frame.vertical_anchor = anchor
    for i, item in enumerate(paragraphs):
        text, opts = (item, {}) if isinstance(item, str) else item
        p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        run = p.add_run(); run.text = text; font = run.font
        font.size = Pt(opts.get("size", size)); font.bold = opts.get("bold", bold); font.color.rgb = rgb(opts.get("color", color))
        p.space_after = Pt(opts.get("after", 8))
        if align: p.alignment = align
    return box


def new_slide(title, subtitle=None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    textbox(slide, 0.6, 0.35, 12.1, 0.8, [title], size=30, bold=True)
    if subtitle: textbox(slide, 0.6, 1.1, 12.1, 0.5, [subtitle], size=16, color=MUTED)
    bar = slide.shapes.add_shape(1, Inches(0.6), Inches(1.0), Inches(1.2), Inches(0.06)); bar.fill.solid(); bar.fill.fore_color.rgb = rgb(BLUE); bar.line.fill.background()
    return slide


def bullets(slide, x, y, w, h, items, size=18):
    textbox(slide, x, y, w, h, [("•  " + i if isinstance(i, str) else (("•  " + i[0]), i[1])) for i in items], size=size)


def table(slide, x, y, w, data, col_widths=None, size=13, row_h=0.42, header_color=INK):
    shape = slide.shapes.add_table(len(data), len(data[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(data)))
    t = shape.table
    for r, row in enumerate(data):
        for c, value in enumerate(row):
            cell = t.cell(r, c); cell.text = str(value); cell.margin_left = cell.margin_right = Inches(0.08)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            para = cell.text_frame.paragraphs[0]; para.font.size = Pt(size); para.font.bold = r == 0
            para.font.color.rgb = rgb("FFFFFF" if r == 0 else INK)
            cell.fill.solid(); cell.fill.fore_color.rgb = rgb(header_color if r == 0 else ("F3F4F6" if r % 2 == 0 else "FFFFFF"))
    if col_widths:
        for i, cw in enumerate(col_widths): t.columns[i].width = Inches(cw)
    return t


def footer(slide, text):
    textbox(slide, 0.6, 6.85, 12.1, 0.5, [text], size=11, color=MUTED)


# ---------- slides ----------
s = prs.slides.add_slide(prs.slide_layouts[6])
textbox(s, 0.8, 2.2, 11.7, 1.4, ["Estate Mind"], size=54, bold=True)
textbox(s, 0.8, 3.4, 11.7, 1.2, ["Visual document understanding for real estate", "OCR-first vs. vision-language (VLM) image-first: accuracy, speed and cost"], size=22, color=MUTED)
textbox(s, 0.8, 5.6, 11.7, 0.6, ["Project report  |  Measured results on 16 real-estate test questions (8 synthetic documents)"], size=14, color=MUTED)

s = new_slide("What problem does this solve?")
bullets(s, 0.6, 1.5, 6.2, 5, [
    "Real-estate work runs on documents: leases, rent rolls, transaction tables, price charts, handwritten viewing notes",
    "Staff re-read them by hand to answer simple questions (\"what is the deposit?\", \"which units are vacant?\")",
    "Two ways to read a document with AI: extract text first (OCR) or let a vision model look at the page",
    "They fail differently, so a buyer needs to know which to use for which document type",
])
textbox(s, 7.2, 1.6, 5.5, 0.5, ["Our answer"], size=20, bold=True, color=BLUE)
bullets(s, 7.2, 2.2, 5.5, 4.2, [
    "Upload a document, ask a question in plain language, in English or Korean",
    "Both approaches built and measured on the same questions",
    "An automatic router picks the approach per question from OCR confidence",
    "A business page for everyday use and an engineering page for diagnostics",
], size=17)

s = new_slide("What we built")
table(s, 0.6, 1.5, 12.1, [
    ["Component", "What it does", "Runs"],
    ["Estate Mind page", "Upload, ask questions, get one answer with source pages. No technical controls", "Streamlit"],
    ["Engineering Workbench", "Manual OCR / VLM / Compare, OCR language, latency per run, sources, extracted fields", "Streamlit"],
    ["PaddleOCR", "Reads page text and a confidence score for every line (English, Korean)", "Local"],
    ["Qwen2.5-VL-3B", "Looks at page images and writes notes about what is on them", "Local (Apple GPU)"],
    ["Claude Sonnet 5.5", "Writes the final answer from OCR text or from Qwen's notes", "Anthropic API"],
    ["SQLite", "Documents, pages, text chunks, chat history (shared by both pages)", "Local"],
], col_widths=[2.7, 7.4, 2.0], size=14, row_h=0.62)
footer(s, "Claude never reads the image itself in the VLM path: Qwen reads it locally, which keeps API cost and usage low.")

s = new_slide("Architecture")
s.shapes.add_picture(str(REPORT / "architecture.png"), Inches(0.9), Inches(1.35), width=Inches(11.5))

s = new_slide("Two pipelines, one question", "Same Claude model writes the answer; only the evidence it receives differs")
table(s, 0.6, 1.8, 12.1, [
    ["", "OCR baseline", "VLM image-first"],
    ["Reads the page with", "PaddleOCR (text only)", "Qwen2.5-VL-3B (sees layout, charts, handwriting)"],
    ["Finds the right part", "Keyword search over text chunks", "Reads up to the first 3 pages in full"],
    ["Claude receives", "Top 4 text chunks (~330 tokens)", "Qwen's page notes (~310 tokens)"],
    ["Strength", "Fast, exact on clean printed text and tables", "Can use visual structure; no OCR errors"],
    ["Weakness", "Loses which label belongs to which bar", "Slow (~33 s of local compute); small model can misread"],
], col_widths=[2.6, 4.4, 5.1], size=14, row_h=0.7)
textbox(s, 0.6, 6.2, 12.1, 0.6, ["Auto-router: use VLM when OCR confidence < 85%, or when the question's keywords are not in the OCR text; otherwise OCR."], size=15, color=BLUE, bold=True)

s = new_slide("Documents tested")
textbox(s, 0.6, 1.4, 5.0, 0.4, ["Real documents loaded in the app (2)"], size=18, bold=True, color=BLUE)
bullets(s, 0.6, 1.9, 5.2, 3.2, [
    "HBAI Capstone project pools, 46-page PDF; used for early question testing only",
    "상담북 (Korean handbook), 43-page PDF; OCR confidence only 58%, so the router sends it to VLM",
    "No accuracy was measured on these: no ground-truth answers exist for them",
], size=15)
textbox(s, 6.1, 1.4, 6.6, 0.4, ["Synthetic benchmark set (8 documents, all fictional)"], size=18, bold=True, color=BLUE)
table(s, 6.1, 1.9, 6.6, [
    ["Type", "English", "Korean"],
    ["Plain text", "Residential lease", "임대차 계약서"],
    ["Table", "Rent roll (6 units)", "실거래가 (5 sales)"],
    ["Chart", "Bar: rent by area", "Line: monthly price"],
    ["Handwriting", "Viewing notes (font)", "Viewing notes (simulated)"],
], col_widths=[1.6, 2.5, 2.5], size=13, row_h=0.5)
bullets(s, 0.6, 5.2, 12.1, 1.6, [
    "2 questions per document = 16 questions, each with a known correct answer (generated with the documents)",
    "Real handwriting was not tested: the handwriting files are a font and simulated strokes, so they are easier than real notes",
], size=15)

s = new_slide("Results by content type", "Automatic keyword check against the known answer (strict)")
s.shapes.add_picture(str(REPORT / "chart_accuracy.png"), Inches(0.5), Inches(1.7), width=Inches(7.4))
table(s, 8.2, 1.9, 4.6, [
    ["", "OCR", "VLM", "Auto"],
    ["Text", pct(S["ocr"]["text"]), pct(S["vlm"]["text"]), pct(S["auto"]["text"])],
    ["Table", pct(S["ocr"]["table"]), pct(S["vlm"]["table"]), pct(S["auto"]["table"])],
    ["Chart", pct(S["ocr"]["chart"]), pct(S["vlm"]["chart"]), pct(S["auto"]["chart"])],
    ["Handwriting", pct(S["ocr"]["handwriting"]), pct(S["vlm"]["handwriting"]), pct(S["auto"]["handwriting"])],
    ["All", pct(ALL["ocr"]), pct(ALL["vlm"]), pct(ALL["auto"])],
    ["English", pct(LANG["ocr", "en"]), pct(LANG["vlm", "en"]), ""],
    ["Korean", pct(LANG["ocr", "korean"]), pct(LANG["vlm", "korean"]), ""],
], col_widths=[1.5, 1.0, 1.0, 1.1], size=13, row_h=0.45)
footer(s, "Only 4 questions per type: one answer moves a type by 25 points. Treat this as a pilot, not proof. Two VLM misses (Korean lease end date, Korean chart peak month) gave the correct answer to the question asked but omitted extra detail the strict check required; reviewed by hand, VLM would be 14/16.")

s = new_slide("Speed and cost", "Measured on a 16 GB Apple-silicon laptop")
s.shapes.add_picture(str(REPORT / "chart_speed_cost.png"), Inches(0.5), Inches(1.7), width=Inches(7.2))
bullets(s, 8.0, 1.8, 4.9, 4.8, [
    f"OCR path: {ALL['ocr']['lat']:.1f} s per question after the document is read",
    f"VLM path: {ALL['vlm']['lat']:.0f} s, of which Qwen reading the page is ~{QWEN_AVG:.0f} s",
    f"Auto-router: {ALL['auto']['lat']:.1f} s average (3 of 16 questions went to VLM)",
    "Upload (OCR) took 5 to 14 s per English file and 11 to 86 s per Korean file (the Korean model also loads on first use)",
], size=15)
footer(s, "Latency is one run per question, so expect variation. Cost counts Claude tokens only; Qwen and PaddleOCR run locally at no API cost.")

s = new_slide("Cost per inquiry (approximate)")
table(s, 0.6, 1.5, 7.4, [
    ["Approach", "Tokens in / out", "Cost per question"],
    ["OCR + Claude (measured)", f"{ALL['ocr']['tin']:.0f} / {ALL['ocr']['tout']:.0f}", f"${ALL['ocr']['cost']:.4f}  (~0.2 cent)"],
    ["Qwen + Claude (measured)", f"{ALL['vlm']['tin']:.0f} / {ALL['vlm']['tout']:.0f}", f"${ALL['vlm']['cost']:.4f}  (~0.15 cent)"],
    ["Auto-router (measured)", "mixed", f"${ALL['auto']['cost']:.4f}"],
    ["Run both every time (measured)", "sum", f"${BOTH_COST:.4f}"],
    ["Images straight to Claude, 3 pages (estimate)", "~7,000 / ~100", "~$0.015"],
], col_widths=[3.6, 1.8, 2.0], size=13, row_h=0.6)
textbox(s, 8.4, 1.4, 4.4, 0.4, ["About 1,000 questions"], size=18, bold=True, color=BLUE)
bullets(s, 8.4, 1.9, 4.4, 3.0, [f"Auto-router: about ${ALL['auto']['cost']*1000:.0f}", f"Images to Claude: about $15 (estimate)"], size=16)
footer(s, "Prices used: Claude Sonnet 5.5 at $2 per million input and $10 per million output tokens. The image estimate assumes ~2,300 tokens per page (1568 px cap); it was not run. Plans or discounts can change real bills.")

s = new_slide("Why we do not run both pipelines on every question")
bullets(s, 0.6, 1.5, 12.1, 5, [
    "API budget and usage limits: this is a project on a limited API allowance. Running both doubles the Claude calls per question",
    "The first VLM design sent page images straight to Claude, roughly 7 times the cost of the OCR path (estimate). We moved page reading to local Qwen to avoid that",
    f"Speed: VLM adds ~{QWEN_AVG:.0f} s per question for little gain on clean documents. The business page should answer in seconds",
    f"Measured honestly: running both costs about ${BOTH_COST:.4f} per question, so dollars alone are not the main barrier after the Qwen change. Latency and API usage are",
    "So the business page uses the auto-router (one pipeline per question). The engineering page keeps \"Compare both\" for testing",
], size=18)

s = new_slide("Where each approach fails")
table(s, 0.6, 1.5, 12.1, [
    ["Case", "Pipeline", "What happened", "Why"],
    ["Chart: highest rent by area", "OCR", "Gave Downtown (wrong); Westlake is correct", "OCR returns numbers and names as separate text; the bar-to-label link is lost"],
    ["Chart: Downtown vs Southpark", "OCR", "Said $1,100 (wrong); correct is $850", "Same: guessed the pairing from text order"],
    ["Chart: highest rent by area", "VLM", "Said it had no rent figures", "3B model captured only the name \"Westlake\" from the chart"],
    ["Table: count of 59 sqm sales", "VLM", "Said 7 (wrong); correct is 2", "Small model miscounted table rows"],
    ["Korean questions", "Router", "Keywords \"not found\" so VLM used 3 times", "Keyword search does not split Korean particles (단지는 vs 단지)"],
], col_widths=[2.8, 1.1, 3.9, 4.3], size=12, row_h=0.72)
footer(s, "Both OCR misses were confident wrong answers on a chart, with OCR confidence ~99%. The router cannot catch them from confidence alone.")

s = new_slide("Recommendation: which approach for which document")
table(s, 0.6, 1.5, 12.1, [
    ["Document type", "Use", "Evidence and caveat"],
    ["Clean printed text (leases, contracts)", "OCR", "4/4 and ~1.5 s; VLM adds ~40 s"],
    ["Tables (rent rolls, transaction lists)", "OCR", "4/4 vs 3/4; the small VLM miscounted rows"],
    ["Charts with printed value labels", "OCR first, check", "OCR read labels but mis-paired bars 2 of 4 times; neither approach was reliable. A larger VLM is untested"],
    ["Handwriting", "OCR on this set; VLM for real notes", "Both 4/4, but our handwriting is a font. Real handwriting is untested"],
    ["Low-quality scans (OCR confidence < 85%)", "VLM", "Rule built into the router; only the 58% document triggers it, accuracy not measured"],
    ["Korean documents", "OCR, with better search", "OCR 8/8 vs VLM 5/8 (7/8 after review); fix keyword search for Korean"],
], col_widths=[3.7, 2.4, 6.0], size=13, row_h=0.65)

s = new_slide("Definition of done: where we stand")
textbox(s, 0.6, 1.4, 6.0, 0.4, ["Baseline"], size=20, bold=True, color=BLUE)
bullets(s, 0.6, 1.9, 6.0, 4.8, [
    "[x] Answers questions across 2+ content types (4 types, English and Korean)",
    "[x] Text-first OCR baseline on the same test set",
    "[x] Side-by-side results: win and loss per question (data/benchmark/results.jsonl)",
    "[~] Hand-checked ground truth: answers are known by construction, but our team has not reviewed them independently; test set documented in data/samples/QUESTIONS.md",
], size=15)
textbox(s, 6.9, 1.4, 6.0, 0.4, ["Target"], size=20, bold=True, color=BLUE)
bullets(s, 6.9, 1.9, 5.9, 4.8, [
    "[x] Four content types: text, tables, charts, handwriting",
    "[x] Accuracy per content type (but only 4 questions each)",
    "[x] Failure cases characterised (previous slide)",
    "[x] Cost and speed next to accuracy",
    "[~] Recommendation per document type: drafted, but based on a small synthetic pilot",
], size=15)
footer(s, "[x] done   [~] partly done. Not yet: real handwriting, real scans, more than 16 questions, a stronger VLM comparison.")

s = new_slide("What is not applied yet")
textbox(s, 0.6, 1.4, 6.0, 0.4, ["No deployment"], size=20, bold=True, color=RED)
bullets(s, 0.6, 1.9, 6.0, 4.8, [
    "Runs only on one laptop with streamlit run app.py",
    "No Docker, no hosting, no CI or automated tests",
    "Qwen needs ~7 GB of memory and a GPU; a cloud host would need a GPU or a different VLM",
    "SQLite and local files: one user at a time, no backups",
], size=15)
textbox(s, 6.9, 1.4, 6.0, 0.4, ["No security"], size=20, bold=True, color=RED)
bullets(s, 6.9, 1.9, 5.9, 4.8, [
    "No login or user separation: every user sees every document and chat",
    "Uploads checked by file extension only; no size, page or content limits",
    "Documents are stored unencrypted on disk; text and answers go to the Anthropic API",
    "The API key sits in a local secrets file; one key was exposed in a tracked example file and should be rotated",
    "No audit log, rate limiting or personal-data handling (leases contain names and addresses)",
], size=15)

s = new_slide("Next steps")
bullets(s, 0.6, 1.5, 12.1, 5, [
    "Grow the test set: 10+ questions per type and real scans and handwriting, with answers checked by two people",
    "Try a larger VLM (Qwen 7B or a cloud VLM) on charts and tables, since the 3B model was the weak link",
    "Fix Korean keyword search (split particles or use embeddings), so the router stops sending easy Korean questions to VLM",
    "Add a chart-aware rule: route chart-like pages to a visual check even when OCR confidence is high",
    "Security first pass: login, upload limits, key rotation; then Docker and a hosted demo",
], size=19)

# appendix
s = new_slide("Appendix: all 16 questions, strict check", "OK = correct answer found in the response")
data = [["Document", "Question", "OCR", "VLM"]]
for f, q in dict.fromkeys((r["file"], r["question"]) for r in rows):
    data.append([f.replace(".png", ""), q if len(q) < 48 else q[:45] + "...", "OK" if by[(f, q, "ocr")]["correct"] else "miss", "OK" if by[(f, q, "vlm")]["correct"] else "miss"])
table(s, 0.6, 1.6, 12.1, data, col_widths=[4.0, 6.3, 0.9, 0.9], size=10, row_h=0.285)

prs.save(REPORT / "Estate_Mind_Report.pptx")
print("saved", len(prs.slides), "slides")
