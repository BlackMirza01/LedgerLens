from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginIn(BaseModel):
    # plain str — demo uses *.local which EmailStr rejects
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    org_id: int | None = None

    model_config = {"from_attributes": True}


class InvoiceLineExtraction(BaseModel):
    description: str = ""
    quantity: float = 1.0
    unit_price: float = 0.0
    vat_rate: float = 22.0
    line_total: float = 0.0
    line_vat: float = 0.0


class InvoiceExtraction(BaseModel):
    """What the extractor hands back — XML or mock, same shape."""

    supplier_name: str = ""
    supplier_vat: str = ""
    customer_name: str = ""
    customer_vat: str = ""
    invoice_number: str = ""
    invoice_date: date | None = None
    currency: str = "EUR"
    net_amount: float = 0.0
    vat_amount: float = 0.0
    total_amount: float = 0.0
    lines: list[InvoiceLineExtraction] = Field(default_factory=list)
    confidence: float = 1.0
    source_kind: Literal["fatturapa", "mock", "manual"] = "mock"
    notes: str = ""


class InvoiceLineOut(BaseModel):
    id: int
    description: str
    quantity: float
    unit_price: float
    vat_rate: float
    line_total: float
    line_vat: float

    model_config = {"from_attributes": True}


class InvoiceOut(BaseModel):
    id: int
    document_id: int
    supplier_name: str
    supplier_vat: str
    customer_name: str
    customer_vat: str
    invoice_number: str
    invoice_year: int | None
    invoice_date: date | None
    currency: str
    net_amount: float
    vat_amount: float
    total_amount: float
    category_id: int | None
    needs_approval: bool
    approved_by: int | None
    approved_at: datetime | None
    notes: str
    lines: list[InvoiceLineOut] = []

    model_config = {"from_attributes": True}


class ValidationIssueOut(BaseModel):
    id: int
    code: str
    message: str
    severity: str

    model_config = {"from_attributes": True}


class DocumentOut(BaseModel):
    id: int
    original_filename: str
    content_type: str
    sha256: str
    status: str
    source_kind: str
    confidence: float | None
    error_message: str | None
    duplicate_of_id: int | None
    created_at: datetime
    invoice: InvoiceOut | None = None
    validation_issues: list[ValidationIssueOut] = []

    model_config = {"from_attributes": True}


class InvoiceUpdateIn(BaseModel):
    supplier_name: str | None = None
    supplier_vat: str | None = None
    invoice_number: str | None = None
    invoice_date: date | None = None
    currency: str | None = None
    net_amount: float | None = None
    vat_amount: float | None = None
    total_amount: float | None = None
    category_id: int | None = None
    notes: str | None = None


class CategoryOut(BaseModel):
    id: int
    name: str
    code: str

    model_config = {"from_attributes": True}


class CategoryIn(BaseModel):
    name: str
    code: str = ""


class SupplierRuleOut(BaseModel):
    id: int
    supplier_vat: str
    supplier_name_contains: str
    category_id: int

    model_config = {"from_attributes": True}


class SpendByMonth(BaseModel):
    year: int
    month: int
    total: float
    count: int


class SpendByCategory(BaseModel):
    category_id: int | None
    category_name: str
    total: float
    count: int
