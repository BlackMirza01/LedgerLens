"""Duplicate detection: exact file hash, invoice identity, fuzzy amount/date."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.models import DocStatus, Document, Invoice
from app.schemas import InvoiceExtraction


def find_hash_duplicate(db: Session, org_id: int, sha256: str, exclude_id: int | None = None) -> Document | None:
    q = db.query(Document).filter(
        Document.org_id == org_id,
        Document.sha256 == sha256,
        Document.status != DocStatus.rejected.value,
    )
    if exclude_id is not None:
        q = q.filter(Document.id != exclude_id)
    return q.first()


def find_identity_duplicate(
    db: Session,
    org_id: int,
    supplier_vat: str,
    invoice_number: str,
    invoice_year: int | None,
    exclude_doc_id: int | None = None,
) -> Invoice | None:
    if not supplier_vat or not invoice_number or invoice_year is None:
        return None
    q = (
        db.query(Invoice)
        .join(Document)
        .filter(
            Invoice.org_id == org_id,
            Invoice.supplier_vat == supplier_vat,
            Invoice.invoice_number == invoice_number,
            Invoice.invoice_year == invoice_year,
            Document.status.notin_([DocStatus.rejected.value, DocStatus.duplicate.value]),
        )
    )
    if exclude_doc_id is not None:
        q = q.filter(Invoice.document_id != exclude_doc_id)
    return q.first()


def find_fuzzy_duplicate(
    db: Session,
    org_id: int,
    ext: InvoiceExtraction,
    exclude_doc_id: int | None = None,
) -> Invoice | None:
    """Same supplier VAT, amount within tol, date within N days."""
    if not ext.supplier_vat or ext.invoice_date is None:
        return None
    lo = ext.total_amount - settings.fuzzy_amount_tol
    hi = ext.total_amount + settings.fuzzy_amount_tol
    date_lo = ext.invoice_date - timedelta(days=settings.fuzzy_date_days)
    date_hi = ext.invoice_date + timedelta(days=settings.fuzzy_date_days)

    q = (
        db.query(Invoice)
        .join(Document)
        .filter(
            Invoice.org_id == org_id,
            Invoice.supplier_vat == ext.supplier_vat,
            Invoice.total_amount >= lo,
            Invoice.total_amount <= hi,
            Invoice.invoice_date >= date_lo,
            Invoice.invoice_date <= date_hi,
            Document.status.notin_([DocStatus.rejected.value, DocStatus.duplicate.value]),
        )
    )
    if exclude_doc_id is not None:
        q = q.filter(Invoice.document_id != exclude_doc_id)
    # skip exact identity matches — those are handled separately
    if ext.invoice_number:
        q = q.filter(Invoice.invoice_number != ext.invoice_number)
    return q.first()
