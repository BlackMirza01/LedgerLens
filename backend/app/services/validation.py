"""Invoice sanity checks — nothing fancy, just the stuff that catches OCR slip-ups."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.config import settings
from app.schemas import InvoiceExtraction


@dataclass
class Issue:
    code: str
    message: str
    severity: str = "error"  # error forces review; warn is informational


def validate_extraction(ext: InvoiceExtraction) -> list[Issue]:
    issues: list[Issue] = []

    if not ext.invoice_number:
        issues.append(Issue("missing_number", "Invoice number is empty"))
    if ext.invoice_date is None:
        issues.append(Issue("missing_date", "Invoice date is missing"))
    elif ext.invoice_date > date.today():
        issues.append(Issue("future_date", f"Date {ext.invoice_date} is in the future", "warn"))
    elif ext.invoice_date.year < 2000:
        issues.append(Issue("weird_date", f"Date {ext.invoice_date} looks wrong"))

    if not ext.currency or len(ext.currency) != 3:
        issues.append(Issue("bad_currency", f"Currency '{ext.currency}' is not a 3-letter code"))

    if not ext.supplier_name and not ext.supplier_vat:
        issues.append(Issue("missing_supplier", "No supplier name or VAT"))

    # lines + VAT ≈ total (±0.02)
    if ext.lines:
        lines_net = round(sum(line.line_total for line in ext.lines), 2)
        lines_vat = round(sum(line.line_vat for line in ext.lines), 2)
        lines_gross = round(lines_net + lines_vat, 2)
        if abs(lines_gross - ext.total_amount) > 0.02:
            issues.append(
                Issue(
                    "lines_vs_total",
                    f"Lines+VAT ({lines_gross}) ≠ total ({ext.total_amount})",
                )
            )
        # also check header net/vat vs lines
        if abs(lines_net - ext.net_amount) > 0.02:
            issues.append(
                Issue(
                    "lines_vs_net",
                    f"Line nets ({lines_net}) ≠ header net ({ext.net_amount})",
                    "warn",
                )
            )
    else:
        # no lines — still check net+vat≈total
        recomputed = round(ext.net_amount + ext.vat_amount, 2)
        if abs(recomputed - ext.total_amount) > 0.02:
            issues.append(
                Issue(
                    "net_vat_total",
                    f"net+vat ({recomputed}) ≠ total ({ext.total_amount})",
                )
            )

    if ext.total_amount <= 0:
        issues.append(Issue("non_positive_total", "Total must be > 0"))

    if ext.confidence < settings.low_confidence:
        issues.append(
            Issue(
                "low_confidence",
                f"Extraction confidence {ext.confidence:.2f} below {settings.low_confidence}",
                "warn",  # still sends to review via pipeline logic
            )
        )

    return issues


def needs_review(ext: InvoiceExtraction, issues: list[Issue]) -> bool:
    if ext.confidence < settings.low_confidence:
        return True
    if any(i.severity == "error" for i in issues):
        return True
    # XML with confidence 1.0 and clean math → skip review
    if ext.source_kind == "fatturapa" and not any(i.severity == "error" for i in issues):
        return False
    return False
