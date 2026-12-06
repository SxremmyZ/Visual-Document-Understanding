"""Generate synthetic real-estate sample documents (text, table, chart, handwriting x English, Korean).

All names, addresses and figures are fictional. Output: data/samples/*.png and QUESTIONS.md.
Run: .venv/bin/python scripts/make_samples.py
"""

from __future__ import annotations

import random
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent.parent / "data" / "samples"
OUT.mkdir(parents=True, exist_ok=True)
W, H = 1240, 1754  # A4 at 150 dpi
KO_FONT = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
EN_FONT = "/System/Library/Fonts/Helvetica.ttc"
KO_SERIF = "/System/Library/Fonts/Supplemental/AppleMyungjo.ttf"
EN_HAND = "/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf"


def font(path: str, size: int, index: int = 0) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size, index=index)


def page() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (W, H), "white")
    return image, ImageDraw.Draw(image)


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        current = ""
        # Korean has few spaces, so wrap by word and fall back to characters for long words.
        for token in paragraph.split(" "):
            candidate = f"{current} {token}".strip()
            if draw.textlength(candidate, font=fnt) <= width:
                current = candidate
                continue
            if current:
                lines.append(current)
            current = token
        lines.append(current)
    return lines


def text_document(path: Path, title: str, clauses: list[str], lang: str) -> None:
    image, draw = page()
    path_font = KO_FONT if lang == "ko" else EN_FONT
    title_font, body_font = font(path_font, 44), font(path_font, 28)
    draw.text((W // 2, 110), title, font=title_font, fill="black", anchor="mm")
    draw.line([(100, 160), (W - 100, 160)], fill="black", width=3)
    y = 210
    for clause in clauses:
        for line in wrap(draw, clause, body_font, W - 200):
            draw.text((100, y), line, font=body_font, fill="black")
            y += 44
        y += 22
    image.save(path)


def table_document(path: Path, title: str, header: list[str], rows: list[list[str]], lang: str, widths: list[int]) -> None:
    image, draw = page()
    path_font = KO_FONT if lang == "ko" else EN_FONT
    draw.text((W // 2, 110), title, font=font(path_font, 40), fill="black", anchor="mm")
    head_font, cell_font = font(path_font, 26, 1 if lang == "ko" else 1), font(path_font, 26)
    x0, y0, row_h = 90, 220, 64
    for r, row in enumerate([header] + rows):
        y = y0 + r * row_h
        x = x0
        for c, value in enumerate(row):
            draw.rectangle([x, y, x + widths[c], y + row_h], outline="black", width=2,
                           fill="#e8e8e8" if r == 0 else "white")
            draw.text((x + 14, y + row_h // 2), value, font=head_font if r == 0 else cell_font,
                      fill="black", anchor="lm")
            x += widths[c]
    image.save(path)


def handwriting_en(path: Path, lines: list[str]) -> None:
    rnd = random.Random(7)
    image, draw = page()
    for y in range(260, H - 100, 70):
        draw.line([(80, y), (W - 80, y)], fill="#b9c8e8", width=2)
    draw.line([(150, 120), (150, H - 60)], fill="#e8a0a0", width=2)
    fnt = font(EN_HAND, 44)
    y = 215
    for line in lines:
        draw.text((175, y + rnd.randint(-3, 3)), line, font=fnt, fill="#1d2f6f")
        y += 70
    image = image.rotate(-0.8, fillcolor="white", resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(0.6))
    image.save(path)


def handwriting_ko(path: Path, lines: list[str]) -> None:
    """Simulated handwriting: per-character jitter in size, baseline and rotation."""
    rnd = random.Random(11)
    image, draw = page()
    for y in range(260, H - 100, 80):
        draw.line([(80, y), (W - 80, y)], fill="#b9c8e8", width=2)
    y = 215
    for line in lines:
        x = 120
        for char in line:
            size = rnd.randint(40, 50)
            glyph_font = font(KO_SERIF, size)
            tile = Image.new("RGBA", (size + 30, size + 30), (255, 255, 255, 0))
            ImageDraw.Draw(tile).text((15, 8), char, font=glyph_font, fill="#1d2f6f")
            tile = tile.rotate(rnd.uniform(-7, 7), resample=Image.BICUBIC)
            image.paste(tile, (int(x), y + rnd.randint(-6, 6)), tile)
            x += draw.textlength(char, font=glyph_font) * rnd.uniform(0.95, 1.1)
        y += 80
    image = image.rotate(0.7, fillcolor="white", resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(0.7))
    image.save(path)


def chart_en(path: Path) -> None:
    names = ["Downtown", "Eastside", "Northgate", "Southpark", "Westlake"]
    values = [2400, 1950, 1700, 1550, 2800]
    fig, ax = plt.subplots(figsize=(8.5, 6), dpi=150)
    bars = ax.bar(names, values, color="#3b6ea5")
    ax.bar_label(bars, labels=[f"${v:,}" for v in values], padding=3)
    ax.set_title("Median Monthly Rent by Neighborhood, Q3 2026", fontsize=14)
    ax.set_ylabel("Monthly rent (USD)")
    ax.set_ylim(0, 3200)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_ko(path: Path) -> None:
    font_manager.fontManager.addfont("/System/Library/Fonts/Supplemental/AppleGothic.ttf")
    plt.rcParams["font.family"] = "AppleGothic"
    plt.rcParams["axes.unicode_minus"] = False
    months = ["1월", "2월", "3월", "4월", "5월", "6월"]
    values = [11.2, 11.4, 11.9, 12.3, 12.1, 12.8]
    fig, ax = plt.subplots(figsize=(8.5, 6), dpi=150)
    ax.plot(months, values, marker="o", color="#c0392b")
    for month, value in zip(months, values):
        ax.annotate(f"{value}", (month, value), textcoords="offset points", xytext=(0, 9), ha="center")
    ax.set_title("마포구 아파트 월별 평균 매매가 (2026년)", fontsize=14)
    ax.set_ylabel("평균 매매가 (억원)")
    ax.set_ylim(10.5, 13.5)
    ax.grid(alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


text_document(OUT / "en_text_lease.png", "RESIDENTIAL LEASE AGREEMENT", [
    "This Lease Agreement is made between Harbor View Properties LLC (the \"Landlord\") and Michael Turner (the \"Tenant\") for the property located at 1425 Maple Street, Unit 4B, Austin, Texas 78701.",
    "1. Term. The lease begins on January 1, 2027 and ends on December 31, 2027 (12 months).",
    "2. Rent. The Tenant shall pay monthly rent of $2,350, due on the 1st day of each month. A late fee of $75 applies if rent is received after the 5th day of the month.",
    "3. Security Deposit. The Tenant shall pay a security deposit of $2,350 before move-in.",
    "4. Pets. One cat is permitted with an additional non-refundable pet deposit of $300. No other animals are allowed.",
    "5. Termination. Either party must give 60 days written notice before the end of the term if the lease will not be renewed.",
    "Signed: Harbor View Properties LLC            Michael Turner",
], "en")
text_document(OUT / "ko_text_lease.png", "부동산 임대차 계약서", [
    "임대인 한강부동산(주) (대표 김민수)과 임차인 이지은은 아래 부동산에 관하여 다음과 같이 임대차 계약을 체결한다.",
    "제1조 (부동산의 표시) 소재지: 서울특별시 마포구 월드컵로 25길 12, 302호. 전용면적 59제곱미터.",
    "제2조 (계약기간) 임대차 기간은 2027년 3월 1일부터 2029년 2월 28일까지 24개월로 한다.",
    "제3조 (보증금 및 월세) 보증금은 5,000만원으로 하고, 월세는 80만원으로 하며 매월 5일에 지급한다. 관리비는 월 10만원이다.",
    "제4조 (특약사항) 반려동물은 허용되지 않는다. 임차인은 계약 만료 2개월 전까지 갱신 여부를 통보하여야 한다.",
    "임대인: 한강부동산(주) 김민수 (인)          임차인: 이지은 (인)",
], "ko")
table_document(OUT / "en_table_rent_roll.png", "Maple Court Apartments - Rent Roll (October 2026)",
    ["Unit", "Beds", "Area (sq ft)", "Monthly Rent", "Status"],
    [["1A", "1", "650", "$1,450", "Occupied"], ["1B", "2", "900", "$1,980", "Occupied"],
     ["2A", "2", "920", "$2,050", "Vacant"], ["2B", "3", "1,200", "$2,600", "Occupied"],
     ["3A", "1", "640", "$1,500", "Vacant"], ["3B", "3", "1,250", "$2,700", "Occupied"]],
    "en", [140, 140, 240, 280, 260])
table_document(OUT / "ko_table_transactions.png", "마포구 아파트 실거래가 내역 (2026년 하반기)",
    ["단지명", "전용면적(㎡)", "층", "거래금액(만원)", "거래일"],
    [["마포래미안", "84", "12", "118,000", "2026-09-14"], ["상암월드", "59", "7", "79,500", "2026-09-22"],
     ["합정힐스", "84", "15", "124,500", "2026-10-03"], ["망원자이", "74", "5", "96,000", "2026-10-11"],
     ["연남팰리스", "59", "9", "82,000", "2026-10-25"]],
    "ko", [260, 220, 100, 280, 240])
chart_en(OUT / "en_chart_rent_by_area.png")
chart_ko(OUT / "ko_chart_price_trend.png")
handwriting_en(OUT / "en_handwriting_viewing_notes.png", [
    "Viewing notes - 22 Oak Avenue",
    "3 bed, 2 bath, built 1998",
    "Asking price: $489,000",
    "Roof replaced in 2021",
    "Kitchen needs update (about $15k)",
    "HOA fee: $120 per month",
    "Seller flexible on closing date",
])
handwriting_ko(OUT / "ko_handwriting_viewing_notes.png", [
    "집 보러 간 메모 - 망원동 빌라",
    "3층, 전세 2억 5천만원",
    "엘리베이터 없음, 남향",
    "주차 1대 가능",
    "관리비 7만원",
    "입주 가능일 4월 10일",
])

(OUT / "QUESTIONS.md").write_text('''# Sample documents and test questions

All content is fictional. Upload the PNGs from this folder on the Engineering Workbench or Estate Mind page.
`ko_handwriting_*` is *simulated* handwriting (a font with per-character jitter), so it is easier than real
handwriting. For a true test, write the same notes on paper and photograph them.

| File | Type | Question | Expected answer |
|---|---|---|---|
| en_text_lease.png | Plain text | What is the monthly rent and the late fee? | $2,350 rent; $75 late fee after the 5th |
| en_text_lease.png | Plain text | Are pets allowed? | One cat, with a $300 non-refundable pet deposit |
| ko_text_lease.png | Plain text | 보증금과 월세는 얼마인가요? | 보증금 5,000만원, 월세 80만원 (관리비 월 10만원) |
| ko_text_lease.png | Plain text | 계약 기간은 언제까지인가요? | 2027년 3월 1일부터 2029년 2월 28일까지 (24개월) |
| en_table_rent_roll.png | Table | Which units are vacant? | 2A and 3A |
| en_table_rent_roll.png | Table | What is the total monthly rent of the occupied units? | $8,730 (1A+1B+2B+3B) |
| ko_table_transactions.png | Table | 거래금액이 가장 높은 단지는? | 합정힐스, 124,500만원 |
| ko_table_transactions.png | Table | 전용면적 59㎡ 거래는 몇 건인가요? | 2건 (상암월드, 연남팰리스) |
| en_chart_rent_by_area.png | Chart | Which neighborhood has the highest median rent? | Westlake, $2,800 |
| en_chart_rent_by_area.png | Chart | How much higher is Downtown than Southpark? | $850 ($2,400 vs $1,550) |
| ko_chart_price_trend.png | Chart | 평균 매매가가 가장 높았던 달은? | 6월, 12.8억원 |
| ko_chart_price_trend.png | Chart | 1월부터 6월까지 얼마나 올랐나요? | 1.6억원 (11.2억 → 12.8억) |
| en_handwriting_viewing_notes.png | Handwriting | What is the asking price and HOA fee? | $489,000; $120 per month |
| en_handwriting_viewing_notes.png | Handwriting | When was the roof replaced? | 2021 |
| ko_handwriting_viewing_notes.png | Handwriting | 전세 보증금은 얼마인가요? | 2억 5천만원 |
| ko_handwriting_viewing_notes.png | Handwriting | 입주 가능일은 언제인가요? | 4월 10일 |

Tip: OCR language must be set to Korean on the Engineering Workbench when processing the `ko_*` files.
''')
print(sorted(p.name for p in OUT.iterdir()))
