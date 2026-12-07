from datetime import date
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..models import InventoryAudit, InventoryAuditItem, Product, StockMovement, User, local_now
from ..schemas import AuditCountBatch, AuditCreate, AuditItemOut, AuditOut, MovementOut, StockAdjustIn
from ..security import current_user, manager_or_admin
from ..services import D, doc_no, money, move_stock, qty
from .sales import day_range

router = APIRouter(prefix="/api/inventory", tags=["inventory"])


# ---------------- stock ledger ----------------
@router.get("/movements", response_model=List[MovementOut])
def movements(
    product_id: Optional[int] = None,
    movement_type: str = "",
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    limit: int = Query(300, le=5000),
    db: Session = Depends(get_db),
    _: User = Depends(current_user),
):
    stmt = select(StockMovement).options(selectinload(StockMovement.product), selectinload(StockMovement.user))
    if product_id:
        stmt = stmt.where(StockMovement.product_id == product_id)
    if movement_type:
        stmt = stmt.where(StockMovement.movement_type == movement_type)
    start, end = day_range(date_from, date_to)
    if start:
        stmt = stmt.where(StockMovement.created_at >= start)
    if end:
        stmt = stmt.where(StockMovement.created_at < end)
    out = []
    for m in db.scalars(stmt.order_by(StockMovement.id.desc()).limit(limit)):
        o = MovementOut.model_validate(m)
        o.product_name = m.product.name
        o.sku = m.product.sku
        o.user_name = (m.user.full_name or m.user.username) if m.user else None
        out.append(o)
    return out


@router.post("/adjust", response_model=MovementOut)
def adjust(data: StockAdjustIn, db: Session = Depends(get_db), user: User = Depends(manager_or_admin)):
    """Manual correction (damage, expiry, found stock...). A reason note is mandatory."""
    p = db.get(Product, data.product_id)
    if not p:
        raise HTTPException(404, "Product not found")
    if data.change_qty == 0:
        raise HTTPException(400, "Quantity change cannot be zero")
    m = move_stock(db, p, data.change_qty, "manual_adjustment", ref_type="manual", user_id=user.id, note=data.note)
    db.commit()
    o = MovementOut.model_validate(m)
    o.product_name, o.sku, o.user_name = p.name, p.sku, user.full_name or user.username
    return o


@router.get("/valuation")
def valuation(db: Session = Depends(get_db), _: User = Depends(current_user)):
    rows = db.execute(
        select(
            Product.category,
            func.count(Product.id),
            func.coalesce(func.sum(Product.stock_qty), 0),
            func.coalesce(func.sum(Product.stock_qty * Product.cost_price), 0),
            func.coalesce(func.sum(Product.stock_qty * Product.sell_price), 0),
        )
        .where(Product.is_active.is_(True))
        .group_by(Product.category)
        .order_by(Product.category)
    ).all()
    cats = [
        {
            "category": c or "(uncategorised)",
            "products": n,
            "qty": float(q),
            "cost_value": float(money(cv)),
            "retail_value": float(money(rv)),
        }
        for c, n, q, cv, rv in rows
    ]
    return {
        "categories": cats,
        "total_cost_value": float(money(sum(D(c["cost_value"]) for c in cats))),
        "total_retail_value": float(money(sum(D(c["retail_value"]) for c in cats))),
    }


# ---------------- inventory audits (stock takes) ----------------
def audit_out(a: InventoryAudit, with_items: bool) -> AuditOut:
    out = AuditOut.model_validate(a, from_attributes=True)
    out.created_by_name = (a.user.full_name or a.user.username) if a.user else None
    out.completed_by_name = (a.completed_by.full_name or a.completed_by.username) if a.completed_by else None
    items = []
    total_value = Decimal(0)
    counted = variances = 0
    for it in a.items:
        io = AuditItemOut.model_validate(it)
        if it.counted_qty is not None:
            counted += 1
            var = D(it.counted_qty) - D(it.expected_qty)
            io.variance = float(var)
            io.variance_value = float(money(var * D(it.unit_cost)))
            total_value += money(var * D(it.unit_cost))
            if var != 0:
                variances += 1
        items.append(io)
    out.total_items = len(a.items)
    out.counted_items = counted
    out.variance_items = variances
    out.variance_value = float(total_value)
    out.items = items if with_items else None
    return out


@router.post("/audits", response_model=AuditOut)
def start_audit(data: AuditCreate, db: Session = Depends(get_db), user: User = Depends(manager_or_admin)):
    """Snapshot current system quantities so staff can count the shelves."""
    stmt = select(Product).where(Product.is_active.is_(True))
    if data.category:
        stmt = stmt.where(Product.category == data.category)
    products = db.scalars(stmt.order_by(Product.category, Product.name)).all()
    if not products:
        raise HTTPException(400, "No active products in that scope")
    audit = InventoryAudit(scope=data.category, note=data.note, user_id=user.id)
    db.add(audit)
    db.flush()
    audit.audit_no = doc_no("AUD", audit.id)
    for p in products:
        audit.items.append(
            InventoryAuditItem(
                product_id=p.id, product_name=p.name, sku=p.sku, expected_qty=p.stock_qty, unit_cost=p.cost_price
            )
        )
    db.commit()
    db.refresh(audit)
    return audit_out(audit, True)


@router.get("/audits", response_model=List[AuditOut])
def list_audits(db: Session = Depends(get_db), _: User = Depends(current_user)):
    audits = db.scalars(
        select(InventoryAudit)
        .options(selectinload(InventoryAudit.items), selectinload(InventoryAudit.user), selectinload(InventoryAudit.completed_by))
        .order_by(InventoryAudit.id.desc())
    ).all()
    return [audit_out(a, False) for a in audits]


@router.get("/audits/{audit_id}", response_model=AuditOut)
def get_audit(audit_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    a = db.get(InventoryAudit, audit_id)
    if not a:
        raise HTTPException(404, "Audit not found")
    return audit_out(a, True)


@router.put("/audits/{audit_id}/counts", response_model=AuditOut)
def save_counts(audit_id: int, data: AuditCountBatch, db: Session = Depends(get_db), _: User = Depends(current_user)):
    """Cashiers may help count; only managers can finalize."""
    a = db.get(InventoryAudit, audit_id)
    if not a:
        raise HTTPException(404, "Audit not found")
    if a.status != "in_progress":
        raise HTTPException(400, "Audit is closed")
    by_id = {i.id: i for i in a.items}
    for c in data.counts:
        it = by_id.get(c.item_id)
        if not it:
            raise HTTPException(400, f"Item #{c.item_id} not in this audit")
        it.counted_qty = qty(c.counted_qty) if c.counted_qty is not None else None
        it.note = c.note
    db.commit()
    return audit_out(a, True)


@router.post("/audits/{audit_id}/complete", response_model=AuditOut)
def complete_audit(audit_id: int, db: Session = Depends(get_db), user: User = Depends(manager_or_admin)):
    """Post variances to stock. Adjustment = counted − snapshot, applied to current stock, so
    sales made while counting are not lost. Uncounted lines are left unchanged."""
    a = db.get(InventoryAudit, audit_id)
    if not a:
        raise HTTPException(404, "Audit not found")
    if a.status != "in_progress":
        raise HTTPException(400, "Audit is closed")
    if not any(i.counted_qty is not None for i in a.items):
        raise HTTPException(400, "Nothing has been counted yet")
    for it in a.items:
        if it.counted_qty is None:
            continue
        delta = D(it.counted_qty) - D(it.expected_qty)
        if delta != 0:
            product = db.get(Product, it.product_id)
            move_stock(
                db, product, delta, "audit_adjustment",
                ref_type="audit", ref_id=a.id, ref_no=a.audit_no, user_id=user.id,
                note=it.note or "Stock take variance", allow_negative=True,
            )
    a.status = "completed"
    a.completed_at = local_now()
    a.completed_by_id = user.id
    db.commit()
    return audit_out(a, True)


@router.post("/audits/{audit_id}/cancel", response_model=AuditOut)
def cancel_audit(audit_id: int, db: Session = Depends(get_db), user: User = Depends(manager_or_admin)):
    a = db.get(InventoryAudit, audit_id)
    if not a:
        raise HTTPException(404, "Audit not found")
    if a.status != "in_progress":
        raise HTTPException(400, "Audit is closed")
    a.status = "cancelled"
    a.completed_at = local_now()
    a.completed_by_id = user.id
    db.commit()
    return audit_out(a, False)
