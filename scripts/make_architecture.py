"""Draw the architecture diagram to docs/report/architecture.png."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

LOCAL, CLOUD, UI, STORE = "#d6ecd8", "#fbd9b5", "#d3e3f7", "#e6e0f3"
fig, ax = plt.subplots(figsize=(16, 8.4), dpi=150)
ax.set_xlim(0, 16); ax.set_ylim(0, 8.4); ax.axis("off")


def box(x, y, w, h, text, color, size=11, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04,rounding_size=0.12",
                                fc=color, ec="#444", lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size,
            fontweight="bold" if bold else "normal", linespacing=1.35)


def arrow(x1, y1, x2, y2, label="", dy=0.16):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color="#333", lw=1.5))
    if label:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + dy, label, ha="center", fontsize=9, color="#333")


ax.text(8, 8.05, "Estate Mind - system architecture", ha="center", fontsize=17, fontweight="bold")

box(0.3, 3.6, 1.9, 1.2, "User\n(browser)", UI, 12, True)
box(2.8, 2.9, 2.6, 2.6, "Streamlit app\n\napp.py (router)\n\nEstate Mind page\nEngineering Workbench", UI, 11, True)
arrow(2.2, 4.2, 2.8, 4.2)

# Ingestion lane (top)
ax.text(8.0, 7.45, "INGESTION  (on upload, local)", ha="center", fontsize=11, fontweight="bold", color="#2d6a34")
box(6.0, 6.35, 1.9, 0.85, "Render pages\nPyMuPDF @2x", LOCAL, 10)
box(8.3, 6.35, 1.9, 0.85, "PaddleOCR\ntext + confidence", LOCAL, 10)
box(10.6, 6.35, 1.9, 0.85, "Classify type\n+ chunk text", LOCAL, 10)
box(12.9, 6.2, 2.7, 1.15, "SQLite + files\ndocuments, pages,\nchunks, chat", STORE, 10)
arrow(5.4, 5.0, 6.0, 6.7, "upload")
arrow(7.9, 6.77, 8.3, 6.77); arrow(10.2, 6.77, 10.6, 6.77); arrow(12.5, 6.77, 12.9, 6.77)

# Query lane
ax.text(9.3, 5.35, "QUESTION ANSWERING", ha="center", fontsize=11, fontweight="bold", color="#8a4b00")
box(5.75, 3.85, 2.75, 1.1, "Auto router\nOCR confidence >= 85%\nand keywords found?", UI, 9.5, True)
arrow(5.4, 4.2, 5.75, 4.4)

box(9.3, 4.0, 2.2, 0.95, "Keyword search\ntop 4 chunks", LOCAL, 10)
box(12.9, 4.0, 2.7, 0.95, "Claude Sonnet 5.5\nanswers from OCR text", CLOUD, 10, True)
arrow(8.5, 4.5, 9.3, 4.5); ax.text(8.9, 4.75, "yes", ha="center", fontsize=9); arrow(11.5, 4.5, 12.9, 4.5)

box(9.3, 1.9, 2.2, 1.15, "Qwen2.5-VL-3B\nreads page images\n(local, Apple GPU)", LOCAL, 10)
box(12.9, 1.9, 2.7, 1.15, "Claude Sonnet 5.5\nexplains Qwen's page\nnotes (text only)", CLOUD, 10, True)
arrow(8.5, 3.95, 9.3, 2.7); ax.text(8.55, 3.15, "no", ha="center", fontsize=9); arrow(11.5, 2.47, 12.9, 2.47)
arrow(11.2, 6.35, 10.4, 4.95, "chunks", dy=0.1)
ax.text(13.2, 5.35, "page images\n(from files)", ha="center", fontsize=8.5, color="#555")
ax.annotate("", xy=(11.0, 3.05), xytext=(12.9, 6.2), arrowprops=dict(arrowstyle="-|>", color="#777", lw=1.2, ls="--", connectionstyle="arc3,rad=0.25"))

box(5.9, 0.3, 5.8, 0.8, "Answer + source pages + latency  ->  chat (shared by both pages)", UI, 9)
arrow(14.2, 1.9, 11.3, 0.75); arrow(14.2, 4.0, 14.2, 3.05)
ax.add_patch(FancyBboxPatch((0.3, 0.3), 0.3, 0.3, boxstyle="round,pad=0.02", fc=LOCAL, ec="#444"))
ax.text(0.75, 0.45, "runs locally, no API cost", va="center", fontsize=9)
ax.add_patch(FancyBboxPatch((3.3, 0.3), 0.3, 0.3, boxstyle="round,pad=0.02", fc=CLOUD, ec="#444"))
ax.text(3.75, 0.45, "Anthropic API (billed)", va="center", fontsize=9)
fig.savefig(Path(__file__).resolve().parent.parent / "docs" / "report" / "architecture.png", bbox_inches="tight")
