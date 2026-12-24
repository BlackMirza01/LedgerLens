from __future__ import annotations

from datetime import date, datetime
from enum import Enum

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Role(str, Enum):
    bookkeeper = "bookkeeper"
    approver = "approver"
    admin = "admin"


class DocStatus(str, Enum):
    uploaded = "uploaded"
    extracting = "extracting"
    needs_review = "needs_review"
    validated = "validated"
    pending_approval = "pending_approval"
    approved = "approved"
    rejected = "rejected"
    duplicate = "duplicate"
    failed = "failed"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(32), default=Role.bookkeeper.value)
    org_id: Mapped[int | None] = mapped_column(ForeignKey("organisations.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    org: Mapped[Organisation | None] = relationship(back_populates="users")


class Organisation(Base):
    __tablename__ = "organisations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    vat_number: Mapped[str] = mapped_column(String(32), default="")
    country: Mapped[str] = mapped_column(String(2), default="IT")

    users: Mapped[list[User]] = relationship(back_populates="org")
    documents: Mapped[list[Document]] = relationship(back_populates="org")
    categories: Mapped[list[Category]] = relationship(back_populates="org")
    supplier_rules: Mapped[list[SupplierRule]] = relationship(back_populates="org")


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organisations.id"))
    name: Mapped[str] = mapped_column(String(128))
    code: Mapped[str] = mapped_column(String(32), default="")

    org: Mapped[Organisation] = relationship(back_populates="categories")


class SupplierRule(Base):
    __tablename__ = "supplier_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organisations.id"))
    # match on VAT first, fall back to name contains
    supplier_vat: Mapped[str] = mapped_column(String(32), default="")
    supplier_name_contains: Mapped[str] = mapped_column(String(255), default="")
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))

    org: Mapped[Organisation] = relationship(back_populates="supplier_rules")
    category: Mapped[Category] = relationship()


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organisations.id"))
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    original_filename: Mapped[str] = mapped_column(String(512))
    stored_path: Mapped[str] = mapped_column(String(1024))
    content_type: Mapped[str] = mapped_column(String(128), default="")
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(32), default=DocStatus.uploaded.value)
    source_kind: Mapped[str] = mapped_column(String(32), default="unknown")  # fatturapa|mock|manual
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    duplicate_of_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    org: Mapped[Organisation] = relationship(back_populates="documents")
    invoice: Mapped[Invoice | None] = relationship(back_populates="document", uselist=False)
    validation_issues: Mapped[list[ValidationIssue]] = relationship(back_populates="document")


class Invoice(Base):
    __tablename__ = "invoices"
    # identity uniqueness is enforced in the pipeline (duplicates service),
    # not here — we still want the extracted row around when we flag a dupe

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), unique=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organisations.id"))

    supplier_name: Mapped[str] = mapped_column(String(255), default="")
    supplier_vat: Mapped[str] = mapped_column(String(32), default="")
    customer_name: Mapped[str] = mapped_column(String(255), default="")
    customer_vat: Mapped[str] = mapped_column(String(32), default="")

    invoice_number: Mapped[str] = mapped_column(String(64), default="")
    invoice_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    invoice_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="EUR")

    net_amount: Mapped[float] = mapped_column(Float, default=0.0)
    vat_amount: Mapped[float] = mapped_column(Float, default=0.0)
    total_amount: Mapped[float] = mapped_column(Float, default=0.0)

    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), nullable=True)
    needs_approval: Mapped[bool] = mapped_column(Boolean, default=False)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")

    document: Mapped[Document] = relationship(back_populates="invoice")
    lines: Mapped[list[InvoiceLine]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan"
    )
    category: Mapped[Category | None] = relationship()


class InvoiceLine(Base):
    __tablename__ = "invoice_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    description: Mapped[str] = mapped_column(String(512), default="")
    quantity: Mapped[float] = mapped_column(Float, default=1.0)
    unit_price: Mapped[float] = mapped_column(Float, default=0.0)
    vat_rate: Mapped[float] = mapped_column(Float, default=22.0)
    line_total: Mapped[float] = mapped_column(Float, default=0.0)  # net
    line_vat: Mapped[float] = mapped_column(Float, default=0.0)

    invoice: Mapped[Invoice] = relationship(back_populates="lines")


class ValidationIssue(Base):
    __tablename__ = "validation_issues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    code: Mapped[str] = mapped_column(String(64))
    message: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(16), default="error")  # error|warn

    document: Mapped[Document] = relationship(back_populates="validation_issues")
