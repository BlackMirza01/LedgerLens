"""Document processing pipeline.

Stages run inline by default; upload endpoint can also kick them off
in a daemon thread so the HTTP response returns quickly.
Retries are intentionally dumb — three tries then mark failed.
"""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.extractors.fatturapa import parse_fatturapa
from app.extractors.mock import extract_mock
from app.models import DocStatus, Document, Invoice, InvoiceLine, ValidationIssue
from app.schemas import InvoiceExtraction, InvoiceLineExtraction
from app.services.categorisation import match_category
from app.services.duplicates import (
    find_fuzzy_duplicate,
    find_hash_duplicate,
    find_identity_duplicate,
)
from app.services.validation import needs_review, validate_extraction

log = logging.getLogger("ledgerlens.pipeline")

MAX_RETRIES = 3


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_xml(filename: str, content_type: str) -> bool:
    low = filename.lower()
    return low.endswith(".xml") or "xml" in (content_type or "").lower()


def extract_from_file(path: Path, filename: str, content_type: str) -> InvoiceExtraction:
    if _is_xml(filename, content_type):
        return parse_fatturapa(path)
    return extract_mock(path, filename)


def _persist_extraction(db: Session, doc: Document, ext: InvoiceExtraction) -> Invoice:
    year = ext.invoice_date.year if ext.invoice_date else None
    inv = doc.invoice
    if inv is None:
        inv = Invoice(document_id=doc.id, org_id=doc.org_id)
        db.add(inv)
        db.flush()

    inv.supplier_name = ext.supplier_name
    inv.supplier_vat = ext.supplier_vat
    inv.customer_name = ext.customer_name
    inv.customer_vat = ext.customer_vat
    inv.invoice_number = ext.invoice_number
    inv.invoice_year = year
    inv.invoice_date = ext.invoice_date
    inv.currency = ext.currency
    inv.net_amount = ext.net_amount
    inv.vat_amount = ext.vat_amount
    inv.total_amount = ext.total_amount
    inv.notes = ext.notes

    # replace lines
    inv.lines.clear()
    db.flush()
    for line in ext.lines:
        inv.lines.append(
            InvoiceLine(
                description=line.description,
                quantity=line.quantity,
                unit_price=line.unit_price,
                vat_rate=line.vat_rate,
                line_total=line.line_total,
                line_vat=line.line_vat,
            )
        )

    doc.confidence = ext.confidence
    doc.source_kind = ext.source_kind
    return inv


def process_document(db: Session, doc_id: int) -> Document:
    doc = db.get(Document, doc_id)
    if not doc:
        raise ValueError(f"document {doc_id} missing")

    # early hash dupe (another file with same bytes already in)
    other = find_hash_duplicate(db, doc.org_id, doc.sha256, exclude_id=doc.id)
    if other:
        doc.status = DocStatus.duplicate.value
        doc.duplicate_of_id = other.id
        doc.error_message = f"Same file hash as document #{other.id}"
        db.commit()
        db.refresh(doc)
        return doc

    doc.status = DocStatus.extracting.value
    db.commit()

    path = Path(doc.stored_path)
    last_err: Exception | None = None
    ext: InvoiceExtraction | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            ext = extract_from_file(path, doc.original_filename, doc.content_type)
            break
        except Exception as exc:  # noqa: BLE001 — pipeline should swallow & retry
            last_err = exc
            log.warning("extract attempt %s failed for doc %s: %s", attempt, doc_id, exc)
            time.sleep(0.05 * attempt)

    if ext is None:
        doc.status = DocStatus.failed.value
        doc.error_message = f"extraction failed: {last_err}"
        db.commit()
        db.refresh(doc)
        return doc

    inv = _persist_extraction(db, doc, ext)

    # clear old issues
    for issue in list(doc.validation_issues):
        db.delete(issue)
    db.flush()

    issues = validate_extraction(ext)
    for issue in issues:
        db.add(
            ValidationIssue(
                document_id=doc.id,
                code=issue.code,
                message=issue.message,
                severity=issue.severity,
            )
        )

    # identity / fuzzy dupes
    ident = find_identity_duplicate(
        db,
        doc.org_id,
        ext.supplier_vat,
        ext.invoice_number,
        ext.invoice_date.year if ext.invoice_date else None,
        exclude_doc_id=doc.id,
    )
    if ident:
        doc.status = DocStatus.duplicate.value
        doc.duplicate_of_id = ident.document_id
        doc.error_message = (
            f"Duplicate invoice {ext.invoice_number}/{ext.supplier_vat} "
            f"(doc #{ident.document_id})"
        )
        db.commit()
        db.refresh(doc)
        return doc

    fuzzy = find_fuzzy_duplicate(db, doc.org_id, ext, exclude_doc_id=doc.id)
    if fuzzy:
        doc.status = DocStatus.duplicate.value
        doc.duplicate_of_id = fuzzy.document_id
        doc.error_message = f"Fuzzy match vs document #{fuzzy.document_id}"
        db.commit()
        db.refresh(doc)
        return doc

    cat_id = match_category(db, doc.org_id, ext.supplier_vat, ext.supplier_name)
    inv.category_id = cat_id

    if needs_review(ext, issues):
        doc.status = DocStatus.needs_review.value
        db.commit()
        db.refresh(doc)
        return doc

    # clean extract → validated, maybe approval gate
    inv.needs_approval = inv.total_amount > settings.approval_threshold
    if inv.needs_approval:
        doc.status = DocStatus.pending_approval.value
    else:
        doc.status = DocStatus.validated.value

    db.commit()
    db.refresh(doc)
    return doc


def process_document_async(doc_id: int) -> None:
    def _run() -> None:
        db = SessionLocal()
        try:
            process_document(db, doc_id)
        except Exception:  # noqa: BLE001
            log.exception("pipeline crashed for doc %s", doc_id)
            try:
                doc = db.get(Document, doc_id)
                if doc:
                    doc.status = DocStatus.failed.value
                    doc.error_message = "pipeline crashed"
                    db.commit()
            except Exception:  # noqa: BLE001
                log.exception("could not mark doc %s as failed", doc_id)
        finally:
            db.close()

    t = threading.Thread(target=_run, daemon=True, name=f"pipeline-{doc_id}")
    t.start()


def revalidate_after_edit(db: Session, doc: Document) -> Document:
    """After a human fixes fields in the review UI, re-run checks."""
    inv = doc.invoice
    if not inv:
        return doc

    ext = InvoiceExtraction(
        supplier_name=inv.supplier_name,
        supplier_vat=inv.supplier_vat,
        customer_name=inv.customer_name,
        customer_vat=inv.customer_vat,
        invoice_number=inv.invoice_number,
        invoice_date=inv.invoice_date,
        currency=inv.currency,
        net_amount=inv.net_amount,
        vat_amount=inv.vat_amount,
        total_amount=inv.total_amount,
        lines=[
            InvoiceLineExtraction(
                description=ln.description,
                quantity=ln.quantity,
                unit_price=ln.unit_price,
                vat_rate=ln.vat_rate,
                line_total=ln.line_total,
                line_vat=ln.line_vat,
            )
            for ln in inv.lines
        ],
        confidence=doc.confidence or 1.0,
        source_kind="manual",
    )

    for issue in list(doc.validation_issues):
        db.delete(issue)
    db.flush()

    issues = validate_extraction(ext)
    for issue in issues:
        db.add(
            ValidationIssue(
                document_id=doc.id,
                code=issue.code,
                message=issue.message,
                severity=issue.severity,
            )
        )

    if any(i.severity == "error" for i in issues):
        doc.status = DocStatus.needs_review.value
    else:
        inv.needs_approval = inv.total_amount > settings.approval_threshold
        doc.status = (
            DocStatus.pending_approval.value if inv.needs_approval else DocStatus.validated.value
        )
        # re-categorise if empty
        if inv.category_id is None:
            inv.category_id = match_category(db, doc.org_id, inv.supplier_vat, inv.supplier_name)

    db.commit()
    db.refresh(doc)
    return doc
