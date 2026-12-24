from sqlalchemy.orm import Session

from app.models import SupplierRule


def match_category(db: Session, org_id: int, supplier_vat: str, supplier_name: str) -> int | None:
    rules = db.query(SupplierRule).filter(SupplierRule.org_id == org_id).all()
    vat = (supplier_vat or "").strip().upper()
    name = (supplier_name or "").lower()

    for rule in rules:
        if rule.supplier_vat and rule.supplier_vat.strip().upper() == vat:
            return rule.category_id
    for rule in rules:
        needle = (rule.supplier_name_contains or "").lower().strip()
        if needle and needle in name:
            return rule.category_id
    return None
