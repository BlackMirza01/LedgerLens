from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_any
from app.models import Category, Role, SupplierRule, User
from app.schemas import CategoryIn, CategoryOut, SupplierRuleOut

router = APIRouter(tags=["categories"])


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(Category).filter(Category.org_id == user.org_id).order_by(Category.name).all()


@router.post("/categories", response_model=CategoryOut)
def create_category(
    body: CategoryIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_any(Role.admin.value, Role.bookkeeper.value)),
):
    cat = Category(org_id=user.org_id, name=body.name, code=body.code)
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


@router.get("/supplier-rules", response_model=list[SupplierRuleOut])
def list_rules(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(SupplierRule).filter(SupplierRule.org_id == user.org_id).all()


@router.delete("/categories/{cat_id}")
def delete_category(
    cat_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_any(Role.admin.value)),
):
    cat = db.query(Category).filter(Category.id == cat_id, Category.org_id == user.org_id).first()
    if not cat:
        raise HTTPException(404, "Not found")
    db.delete(cat)
    db.commit()
    return {"ok": True}
