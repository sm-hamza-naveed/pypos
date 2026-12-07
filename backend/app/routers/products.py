from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Product, User
from ..schemas import ProductCreate, ProductOut, ProductUpdate
from ..security import current_user, manager_or_admin
from ..services import money, move_stock, qty

router = APIRouter(prefix="/api/products", tags=["products"])


@router.get("", response_model=List[ProductOut])
def list_products(
    q: str = "",
    category: str = "",
    active_only: bool = False,
    low_stock: bool = False,
    limit: int = Query(500, le=5000),
    db: Session = Depends(get_db),
    _: User = Depends(current_user),
):
    stmt = select(Product)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Product.name.ilike(like), Product.sku.ilike(like), Product.barcode.ilike(like)))
    if category:
        stmt = stmt.where(Product.category == category)
    if active_only:
        stmt = stmt.where(Product.is_active.is_(True))
    if low_stock:
        stmt = stmt.where(Product.stock_qty <= Product.reorder_level)
    return db.scalars(stmt.order_by(Product.name).limit(limit)).all()


@router.get("/categories", response_model=List[str])
def categories(db: Session = Depends(get_db), _: User = Depends(current_user)):
    rows = db.scalars(select(Product.category).where(Product.category != "").distinct().order_by(Product.category))
    return list(rows)


@router.get("/lookup/{code}", response_model=ProductOut)
def lookup(code: str, db: Session = Depends(get_db), _: User = Depends(current_user)):
    """Exact match on barcode or SKU — used by the barcode scanner on the POS screen."""
    p = db.scalar(select(Product).where(or_(Product.barcode == code, func.lower(Product.sku) == code.lower())))
    if not p:
        raise HTTPException(404, f"No product with barcode/SKU '{code}'")
    return p


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    p = db.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Product not found")
    return p


@router.post("", response_model=ProductOut)
def create_product(data: ProductCreate, db: Session = Depends(get_db), user: User = Depends(manager_or_admin)):
    payload = data.model_dump(exclude={"opening_stock"})
    payload["barcode"] = (payload.get("barcode") or "").strip() or None
    payload["cost_price"] = money(payload["cost_price"])
    payload["sell_price"] = money(payload["sell_price"])
    payload["reorder_level"] = qty(payload["reorder_level"])
    p = Product(**payload, stock_qty=0)
    db.add(p)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(400, "SKU or barcode already exists")
    if data.opening_stock:
        move_stock(db, p, data.opening_stock, "opening", user_id=user.id, note="Opening stock")
    db.commit()
    return p


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int, data: ProductUpdate, db: Session = Depends(get_db), _: User = Depends(manager_or_admin)
):
    p = db.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Product not found")
    for key, value in data.model_dump(exclude_unset=True).items():
        if key == "barcode":
            value = (value or "").strip() or None
        if key in ("cost_price", "sell_price") and value is not None:
            value = money(value)
        setattr(p, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(400, "SKU or barcode already exists")
    return p


@router.delete("/{product_id}")
def deactivate_product(product_id: int, db: Session = Depends(get_db), _: User = Depends(manager_or_admin)):
    """Products are never hard-deleted (they are referenced by sales history); they are deactivated."""
    p = db.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Product not found")
    p.is_active = False
    db.commit()
    return {"ok": True}
