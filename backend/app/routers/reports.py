from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import Category, DocStatus, Document, Invoice, User
from app.schemas import SpendByCategory, SpendByMonth

router = APIRouter(prefix="/reports", tags=["reports"])

# counts as "in the books" for spend reports
_SPEND_STATUSES = (
    DocStatus.validated.value,
    DocStatus.pending_approval.value,
    DocStatus.approved.value,
)


@router.get("/spend-by-month", response_model=list[SpendByMonth])
def spend_by_month(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(
            Invoice.invoice_year.label("year"),
            func.strftime("%m", Invoice.invoice_date).label("month"),
            func.sum(Invoice.total_amount).label("total"),
            func.count(Invoice.id).label("count"),
        )
        .join(Document)
        .filter(
            Invoice.org_id == user.org_id,
            Document.status.in_(_SPEND_STATUSES),
            Invoice.invoice_date.isnot(None),
        )
        .group_by("year", "month")
        .order_by("year", "month")
        .all()
    )
    return [
        SpendByMonth(year=int(r.year or 0), month=int(r.month or 0), total=float(r.total or 0), count=r.count)
        for r in rows
    ]


@router.get("/spend-by-category", response_model=list[SpendByCategory])
def spend_by_category(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(
            Invoice.category_id,
            Category.name,
            func.sum(Invoice.total_amount).label("total"),
            func.count(Invoice.id).label("count"),
        )
        .join(Document)
        .outerjoin(Category, Category.id == Invoice.category_id)
        .filter(
            Invoice.org_id == user.org_id,
            Document.status.in_(_SPEND_STATUSES),
        )
        .group_by(Invoice.category_id, Category.name)
        .order_by(func.sum(Invoice.total_amount).desc())
        .all()
    )
    return [
        SpendByCategory(
            category_id=r.category_id,
            category_name=r.name or "Uncategorised",
            total=float(r.total or 0),
            count=r.count,
        )
        for r in rows
    ]


@router.get("/export.csv")
def export_csv(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(Invoice, Document, Category)
        .join(Document)
        .outerjoin(Category, Category.id == Invoice.category_id)
        .filter(Invoice.org_id == user.org_id)
        .order_by(Invoice.invoice_date.desc().nullslast())
        .all()
    )
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        [
            "document_id",
            "status",
            "supplier",
            "supplier_vat",
            "invoice_number",
            "invoice_date",
            "currency",
            "net",
            "vat",
            "total",
            "category",
        ]
    )
    for inv, doc, cat in rows:
        w.writerow(
            [
                doc.id,
                doc.status,
                inv.supplier_name,
                inv.supplier_vat,
                inv.invoice_number,
                inv.invoice_date.isoformat() if inv.invoice_date else "",
                inv.currency,
                inv.net_amount,
                inv.vat_amount,
                inv.total_amount,
                cat.name if cat else "",
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=ledgerlens-export.csv"},
    )
