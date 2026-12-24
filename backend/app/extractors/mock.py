"""Deterministic fake extraction for PDF/JPG/PNG/txt.

No OCR cloud — we peek at the filename + optional sidecar text, then
hash the seed so the same file always yields the same "OCR" result.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, timedelta
from pathlib import Path

from app.schemas import InvoiceExtraction, InvoiceLineExtraction

# a few canned suppliers so demos look less random
SUPPLIERS = [
    ("Forniture Ufficio Rossi Srl", "IT01555666777"),
    ("CloudHost Italia SpA", "IT09887766554"),
    ("Tipografia Verde snc", "IT01234567890"),
    ("Energia Locale SpA", "IT05544332211"),
    ("Caffè del Corso Srl", "IT03322110099"),
]

CATEGORIES_HINT = {
    "host": "CloudHost Italia SpA",
    "cloud": "CloudHost Italia SpA",
    "energia": "Energia Locale SpA",
    "power": "Energia Locale SpA",
    "caff": "Caffè del Corso Srl",
    "coffee": "Caffè del Corso Srl",
    "ufficio": "Forniture Ufficio Rossi Srl",
    "office": "Forniture Ufficio Rossi Srl",
    "stampa": "Tipografia Verde snc",
    "print": "Tipografia Verde snc",
}


def _seed_int(blob: bytes) -> int:
    return int(hashlib.sha256(blob).hexdigest()[:8], 16)


def _read_sidecar_text(path: Path) -> str:
    # if someone dropped a .txt next to a "pdf" for the demo, use it
    for ext in (".txt", ".text"):
        side = path.with_suffix(ext)
        if side.exists():
            return side.read_text(encoding="utf-8", errors="ignore")
    # or the file itself might be plain text pretending to be a pdf
    try:
        raw = path.read_bytes()
        if b"\x00" not in raw[:200]:
            return raw.decode("utf-8", errors="ignore")
    except OSError:
        pass
    return ""


def _parse_heuristics(text: str, filename: str) -> dict:
    found: dict = {}
    # invoice number patterns
    m = re.search(r"(?:fattura|invoice|n[°o.]?)\s*[:#]?\s*([A-Z0-9][-/A-Z0-9]+)", text, re.I)
    if m:
        found["invoice_number"] = m.group(1).strip()
    m = re.search(r"(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})", text)
    if m:
        raw = m.group(1)
        try:
            if "/" in raw:
                d, mo, y = raw.split("/")
                found["invoice_date"] = date(int(y), int(mo), int(d))
            else:
                found["invoice_date"] = date.fromisoformat(raw)
        except ValueError:
            pass
    m = re.search(r"(?:totale|total|importo)\s*[:€]?\s*([0-9]+[.,][0-9]{2})", text, re.I)
    if m:
        found["total"] = float(m.group(1).replace(",", "."))
    m = re.search(r"IT\d{11}", text)
    if m:
        found["supplier_vat"] = m.group(0)
    # filename hints
    low = filename.lower()
    for key, name in CATEGORIES_HINT.items():
        if key in low:
            found["supplier_name"] = name
            break
    return found


def extract_mock(path: Path | str, filename: str | None = None) -> InvoiceExtraction:
    path = Path(path)
    filename = filename or path.name
    blob = path.read_bytes()
    seed = _seed_int(blob + filename.encode())
    text = _read_sidecar_text(path)
    hints = _parse_heuristics(text + "\n" + filename, filename)

    supplier = SUPPLIERS[seed % len(SUPPLIERS)]
    supplier_name = hints.get("supplier_name", supplier[0])
    supplier_vat = hints.get("supplier_vat", supplier[1])

    # amount from seed unless heuristics found one
    base = 50 + (seed % 950)  # 50..999
    # bump some over the approval threshold for demos
    if "big" in filename.lower() or "approval" in filename.lower():
        base = 1200 + (seed % 800)
    total = float(hints.get("total", base + (seed % 100) / 100.0))
    vat_rate = 22.0
    net = round(total / (1 + vat_rate / 100), 2)
    vat = round(total - net, 2)

    inv_date = hints.get("invoice_date")
    if inv_date is None:
        inv_date = date(2024, 1, 1) + timedelta(days=seed % 600)

    inv_num = hints.get("invoice_number") or f"FT-{seed % 10000:04d}"

    # dial confidence down when we had almost no text to go on
    confidence = 0.92 if text.strip() else 0.62
    if hints.get("total") and hints.get("invoice_number"):
        confidence = 0.88
    if "lowconf" in filename.lower():
        confidence = 0.45

    # optional broken totals for validation demos
    if "badmath" in filename.lower():
        vat = round(vat + 5.0, 2)  # won't add up
        confidence = min(confidence, 0.70)

    line = InvoiceLineExtraction(
        description=f"Servizio / merce ({filename})",
        quantity=1.0,
        unit_price=net,
        vat_rate=vat_rate,
        line_total=net,
        line_vat=vat,
    )

    return InvoiceExtraction(
        supplier_name=supplier_name,
        supplier_vat=supplier_vat,
        customer_name="Bottega Demo srl",
        customer_vat="IT12345678901",
        invoice_number=inv_num,
        invoice_date=inv_date,
        currency="EUR",
        net_amount=net,
        vat_amount=vat,
        total_amount=round(total, 2) if "badmath" not in filename.lower() else round(total, 2),
        lines=[line],
        confidence=confidence,
        source_kind="mock",
        notes="mock extraction — not real OCR",
    )
