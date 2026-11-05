"""Local OCR-baseline document classification and field extraction."""

from __future__ import annotations

import re
from collections import Counter


DOCUMENT_TYPE_RULES = {
    "receipt_or_invoice": ("invoice", "receipt", "subtotal", "total", "tax", "amount due", "payment"),
    "contract_or_lease": ("agreement", "contract", "lease", "tenant", "landlord", "party", "term"),
    "property_listing": ("bedroom", "bathroom", "square feet", "property", "listing", "rent", "deposit"),
    "identity_document": ("passport", "date of birth", "nationality", "identity card", "id number"),
    "handwritten_note": ("dear", "note", "reminder", "call", "meeting"),
}


def classify_document(text: str) -> tuple[str, float]:
    """Classify a document using explainable keyword evidence from OCR text."""
    normalized = text.lower()
    scores = {
        name: sum(1 for keyword in keywords if keyword in normalized)
        for name, keywords in DOCUMENT_TYPE_RULES.items()
    }
    document_type, score = max(scores.items(), key=lambda item: item[1], default=("general_document", 0))
    if score == 0:
        return "general_document", 0.0
    return document_type, round(score / len(DOCUMENT_TYPE_RULES[document_type]), 2)


def extract_baseline_fields(text: str, document_type: str) -> dict[str, list[str] | str]:
    """Extract common, reviewable fields from OCR text without an LLM."""
    compact = " ".join(text.split())
    dates = re.findall(r"\b(?:\d{1,2}[/-]){2}\d{2,4}\b|\b\d{4}[/-]\d{1,2}[/-]\d{1,2}\b", compact)
    amounts = re.findall(r"(?:[$€£₩]|KRW\s?|USD\s?)\s?[\d,]+(?:\.\d{2})?", compact, flags=re.IGNORECASE)
    emails = re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", compact)
    phones = re.findall(r"\+?\d[\d ()-]{7,}\d", compact)
    address_lines = [
        line.strip() for line in text.splitlines()
        if re.search(r"\b\d{1,5}\s+.+\b(street|st\.?|road|rd\.?|avenue|ave\.?|building|apt\.?|suite)\b", line, re.I)
    ]

    def unique(values: list[str], limit: int = 5) -> list[str]:
        return list(dict.fromkeys(value.strip() for value in values if value.strip()))[:limit]

    return {
        "document_type": document_type,
        "dates": unique(dates),
        "amounts": unique(amounts),
        "emails": unique(emails),
        "phones": unique(phones),
        "addresses": unique(address_lines),
        "word_count": str(len(compact.split())),
    }


def document_type_label(document_type: str) -> str:
    return document_type.replace("_", " ").title()
