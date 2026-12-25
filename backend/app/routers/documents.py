from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.deps import get_current_user, require_any
from app.models import DocStatus, Document, Invoice, Role, User
from app.pipeline import process_document, process_document_async, sha256_file
from app.schemas import DocumentOut
from app.uploads import read_limited

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_EXT = {".pdf", ".jpg", ".jpeg", ".png", ".xml", ".txt"}


def _doc_query(db: Session):
    return db.query(Document).options(
        joinedload(Document.invoice).joinedload(Invoice.lines),
        joinedload(Document.validation_issues),
    )


@router.get("", response_model=list[DocumentOut])
def list_documents(
    status: str | None = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = (
        _doc_query(db)
        .filter(Document.org_id == user.org_id)
        .order_by(Document.created_at.desc())
    )
    if status:
        q = q.filter(Document.status == status)
    return q.all()


@router.get("/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    doc = _doc_query(db).filter(Document.id == doc_id, Document.org_id == user.org_id).first()
    if not doc:
        raise HTTPException(404, "Document not found")
    return doc


@router.post("/upload", response_model=DocumentOut)
async def upload_document(
    file: UploadFile = File(...),
    sync: bool = Query(False, description="Run pipeline inline (handy for tests)"),
    db: Session = Depends(get_db),
    user: User = Depends(require_any(Role.bookkeeper.value, Role.approver.value)),
):
    if not user.org_id:
        raise HTTPException(400, "User has no organisation")

    filename = file.filename or "upload.bin"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(400, f"Unsupported type {ext}")

    data = await read_limited(file, settings.max_upload_bytes)
    if not data:
        raise HTTPException(400, "Empty file")

    dest_name = f"{uuid.uuid4().hex}{ext}"
    dest = settings.upload_dir / dest_name
    dest.write_bytes(data)
    digest = sha256_file(dest)

    doc = Document(
        org_id=user.org_id,
        uploaded_by=user.id,
        original_filename=filename,
        stored_path=str(dest),
        content_type=file.content_type or "",
        sha256=digest,
        status=DocStatus.uploaded.value,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    if sync:
        process_document(db, doc.id)
    else:
        process_document_async(doc.id)

    return _doc_query(db).filter(Document.id == doc.id).first()


@router.post("/{doc_id}/reprocess", response_model=DocumentOut)
def reprocess(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_any(Role.bookkeeper.value, Role.admin.value)),
):
    doc = db.query(Document).filter(Document.id == doc_id, Document.org_id == user.org_id).first()
    if not doc:
        raise HTTPException(404, "Document not found")
    if doc.status == DocStatus.approved.value:
        raise HTTPException(409, "Approved documents cannot be reprocessed")
    if doc.invoice:
        db.delete(doc.invoice)
        db.commit()
    process_document(db, doc.id)
    return _doc_query(db).filter(Document.id == doc_id).first()
