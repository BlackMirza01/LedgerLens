from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LEDGERLENS_SECRET_KEY", "test-only-key-0123456789abcdef0123456789")

from app.auth import hash_password  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Category, Organisation, Role, SupplierRule, User  # noqa: E402

FIXTURES = ROOT / "fixtures"


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = Session()

    org = Organisation(name="Bottega Demo srl", vat_number="IT12345678901", country="IT")
    session.add(org)
    session.flush()

    for email, role in [
        ("bookkeeper@bottega.local", Role.bookkeeper.value),
        ("approver@bottega.local", Role.approver.value),
        ("admin@bottega.local", Role.admin.value),
    ]:
        session.add(
            User(
                email=email,
                full_name=email.split("@")[0],
                password_hash=hash_password("password123"),
                role=role,
                org_id=org.id,
            )
        )

    office = Category(org_id=org.id, name="Office supplies", code="OFF")
    hosting = Category(org_id=org.id, name="IT / Hosting", code="IT")
    session.add_all([office, hosting])
    session.flush()
    session.add(
        SupplierRule(
            org_id=org.id,
            supplier_vat="IT01555666777",
            supplier_name_contains="Ufficio",
            category_id=office.id,
        )
    )
    session.add(
        SupplierRule(
            org_id=org.id,
            supplier_vat="IT09887766554",
            supplier_name_contains="CloudHost",
            category_id=hosting.id,
        )
    )
    session.commit()

    yield session
    session.close()


@pytest.fixture()
def client(db_session, tmp_path, monkeypatch):
    from app import config as cfg
    from app import pipeline

    monkeypatch.setattr(cfg.settings, "upload_dir", tmp_path)
    tmp_path.mkdir(parents=True, exist_ok=True)

    def _override():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override

    # pipeline opens its own SessionLocal — point that at our test engine too
    monkeypatch.setattr(pipeline, "SessionLocal", lambda: db_session)

    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_header(client):
    r = client.post(
        "/api/auth/login",
        json={"email": "bookkeeper@bottega.local", "password": "password123"},
    )
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def approver_header(client):
    r = client.post(
        "/api/auth/login",
        json={"email": "approver@bottega.local", "password": "password123"},
    )
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def make_pending_doc(client):
    """Upload the large sample invoice and return a document waiting for approval."""

    def _make(headers):
        with (FIXTURES / "invoice_energia_big.txt").open("rb") as f:
            r = client.post(
                "/api/documents/upload?sync=true",
                headers=headers,
                files={"file": ("invoice_energia_big.txt", f, "text/plain")},
            )
        assert r.status_code == 200, r.text
        body = r.json()
        if body["status"] == "needs_review":
            inv = body["invoice"]
            patch = client.patch(
                f"/api/documents/{body['id']}/invoice",
                headers=headers,
                json={
                    "net_amount": 1262.30,
                    "vat_amount": 277.70,
                    "total_amount": 1540.0,
                    "invoice_number": inv["invoice_number"] or "EN-991",
                    "currency": "EUR",
                    "supplier_name": inv["supplier_name"] or "Energia Locale SpA",
                    "supplier_vat": inv["supplier_vat"] or "IT05544332211",
                },
            )
            assert patch.status_code == 200, patch.text
            body = patch.json()
        assert body["status"] == "pending_approval", body["status"]
        return body

    return _make
