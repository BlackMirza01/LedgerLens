from __future__ import annotations

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import get_current_user, require_any
from app.models import DocStatus, Document, Invoice, Role, User
from app.pipeline import revalidate_after_edit
from app.schemas import DocumentOut, InvoiceUpdateIn

router = APIRouter(tags=["review"])
audit = logging.getLogger("ledgerlens.audit")

# Statuses in which a document may still be corrected or rejected.
OPEN_STATUSES = {
    DocStatus.needs_review.value,
    DocStatus.validated.value,
    DocStatus.pending_approval.value,
}
REJECTABLE_STATUSES = OPEN_STATUSES | {DocStatus.duplicate.value, DocStatus.failed.value}


def _doc_query(db: Session):
    return db.query(Document).options(
        joinedload(Document.invoice).joinedload(Invoice.lines),
        joinedload(Document.validation_issues),
    )


@router.get("/review-queue", response_model=list[DocumentOut])
def review_queue(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (
        _doc_query(db)
        .filter(
            Document.org_id == user.org_id,
            Document.status == DocStatus.needs_review.value,
        )
        .order_by(Document.created_at.asc())
        .all()
    )


@router.patch("/documents/{doc_id}/invoice", response_model=DocumentOut)
def update_invoice(
    doc_id: int,
    body: InvoiceUpdateIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_any(Role.bookkeeper.value)),
):
    doc = _doc_query(db).filter(Document.id == doc_id, Document.org_id == user.org_id).first()
    if not doc or not doc.invoice:
        raise HTTPException(404, "Document/invoice not found")
    if doc.status not in OPEN_STATUSES:
        raise HTTPException(409, f"A document in status {doc.status} can no longer be edited")

    inv = doc.invoice
    data = body.model_dump(exclude_unset=True)
    changes = {
        key: (getattr(inv, key), val) for key, val in data.items() if getattr(inv, key) != val
    }
    audit.info("invoice_edit doc=%s user=%s changes=%s", doc.id, user.id, changes)
    for key, val in data.items():
        setattr(inv, key, val)
    if inv.invoice_date is not None:
        inv.invoice_year = inv.invoice_date.year

    # bump confidence a bit once a human touched it
    if doc.confidence is None or doc.confidence < 0.9:
        doc.confidence = 0.95
    doc.source_kind = "manual"

    revalidate_after_edit(db, doc)
    return _doc_query(db).filter(Document.id == doc_id).first()


@router.get("/approvals", response_model=list[DocumentOut])
def approvals_queue(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return (
        _doc_query(db)
        .filter(
            Document.org_id == user.org_id,
            Document.status == DocStatus.pending_approval.value,
        )
        .order_by(Document.created_at.asc())
        .all()
    )


@router.post("/documents/{doc_id}/approve", response_model=DocumentOut)
def approve(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_any(Role.approver.value)),
):
    doc = _doc_query(db).filter(Document.id == doc_id, Document.org_id == user.org_id).first()
    if not doc or not doc.invoice:
        raise HTTPException(404, "Document not found")
    if doc.status != DocStatus.pending_approval.value:
        raise HTTPException(400, f"Status is {doc.status}, not pending_approval")
    if doc.uploaded_by == user.id:
        raise HTTPException(403, "You cannot approve a document you uploaded")
    doc.status = DocStatus.approved.value
    doc.invoice.approved_by = user.id
    doc.invoice.approved_at = datetime.utcnow()
    db.commit()
    audit.info("invoice_approve doc=%s user=%s", doc.id, user.id)
    return _doc_query(db).filter(Document.id == doc_id).first()


@router.post("/documents/{doc_id}/reject", response_model=DocumentOut)
def reject(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_any(Role.approver.value, Role.bookkeeper.value)),
):
    doc = _doc_query(db).filter(Document.id == doc_id, Document.org_id == user.org_id).first()
    if not doc:
        raise HTTPException(404, "Document not found")
    if doc.status not in REJECTABLE_STATUSES:
        raise HTTPException(409, f"A document in status {doc.status} cannot be rejected")
    doc.status = DocStatus.rejected.value
    db.commit()
    audit.info("invoice_reject doc=%s user=%s", doc.id, user.id)
    return _doc_query(db).filter(Document.id == doc_id).first()
