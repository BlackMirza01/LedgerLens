"""Seed Bottega Demo + a couple of sample docs.

Run from backend/:  python -m app.seed
"""

from __future__ import annotations

import os
import secrets
import shutil
import uuid
from pathlib import Path

from app.auth import hash_password
from app.config import settings
from app.database import SessionLocal, init_db
from app.models import (
    Category,
    DocStatus,
    Document,
    Organisation,
    Role,
    SupplierRule,
    User,
)
from app.pipeline import process_document, sha256_file

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def seed(reset: bool = False) -> None:
    init_db()
    db = SessionLocal()
    try:
        existing = db.query(Organisation).filter(Organisation.vat_number == "IT12345678901").first()
        if existing and not reset:
            print(f"Already seeded (org id={existing.id}). Pass reset=True to wipe users/docs.")
            return

        if existing and reset:
            # lazy wipe — drop all tables is heavier; just skip for MVP
            print("Org exists; continuing idempotent user/category upserts")

        org = existing or Organisation(
            name="Bottega Demo srl",
            vat_number="IT12345678901",
            country="IT",
        )
        if not existing:
            db.add(org)
            db.flush()

        demo_password = os.environ.get("LEDGERLENS_DEMO_PASSWORD") or secrets.token_urlsafe(12)
        pw_hash = hash_password(demo_password)
        users = [
            ("bookkeeper@bottega.local", "Anna Bookkeeper", Role.bookkeeper.value),
            ("approver@bottega.local", "Marco Approver", Role.approver.value),
            ("admin@bottega.local", "Sofia Admin", Role.admin.value),
        ]
        for email, name, role in users:
            u = db.query(User).filter(User.email == email).first()
            if not u:
                db.add(
                    User(
                        email=email,
                        full_name=name,
                        password_hash=pw_hash,
                        role=role,
                        org_id=org.id,
                    )
                )
            else:
                u.org_id = org.id
                u.role = role

        cats = {
            "office": ("Office supplies", "OFF"),
            "hosting": ("IT / Hosting", "IT"),
            "utilities": ("Utilities", "UTIL"),
            "food": ("Food & coffee", "FOOD"),
            "print": ("Printing", "PRINT"),
        }
        cat_ids: dict[str, int] = {}
        for key, (name, code) in cats.items():
            c = (
                db.query(Category)
                .filter(Category.org_id == org.id, Category.code == code)
                .first()
            )
            if not c:
                c = Category(org_id=org.id, name=name, code=code)
                db.add(c)
                db.flush()
            cat_ids[key] = c.id

        rules = [
            ("IT01555666777", "", cat_ids["office"]),
            ("IT09887766554", "CloudHost", cat_ids["hosting"]),
            ("IT05544332211", "Energia", cat_ids["utilities"]),
            ("IT03322110099", "Caffè", cat_ids["food"]),
            ("IT01234567890", "Tipografia", cat_ids["print"]),
        ]
        for vat, name_c, cid in rules:
            exists = (
                db.query(SupplierRule)
                .filter(
                    SupplierRule.org_id == org.id,
                    SupplierRule.supplier_vat == vat,
                    SupplierRule.category_id == cid,
                )
                .first()
            )
            if not exists:
                db.add(
                    SupplierRule(
                        org_id=org.id,
                        supplier_vat=vat,
                        supplier_name_contains=name_c,
                        category_id=cid,
                    )
                )

        db.commit()

        # copy fixtures into uploads and process
        samples = [
            "fattura_ufficio.xml",
            "fattura_hosting.xml",
            "invoice_cloud_host.txt",
            "invoice_energia_big.txt",
        ]
        bookkeeper = db.query(User).filter(User.email == "bookkeeper@bottega.local").first()
        for fname in samples:
            src = FIXTURES / fname
            if not src.exists():
                print(f"skip missing fixture {fname}")
                continue
            # avoid re-importing same hash
            digest = sha256_file(src)
            if db.query(Document).filter(Document.org_id == org.id, Document.sha256 == digest).first():
                print(f"skip already imported {fname}")
                continue
            dest = settings.upload_dir / f"{uuid.uuid4().hex}{src.suffix}"
            shutil.copy(src, dest)
            doc = Document(
                org_id=org.id,
                uploaded_by=bookkeeper.id if bookkeeper else None,
                original_filename=fname,
                stored_path=str(dest),
                content_type="application/xml" if fname.endswith(".xml") else "text/plain",
                sha256=digest,
                status=DocStatus.uploaded.value,
            )
            db.add(doc)
            db.commit()
            process_document(db, doc.id)
            print(f"imported {fname} → status={doc.status}")

        print(f"Seed done. Demo users: bookkeeper@, approver@, admin@bottega.local / {demo_password}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
