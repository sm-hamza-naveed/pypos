from datetime import date
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..models import Product, Purchase, PurchaseItem, Supplier, User
from ..schemas import PurchaseCreate, PurchaseOut
from ..security import current_user, manager_or_admin
from ..services import D, doc_no, money, move_stock, qty
from .sales import day_range

router = APIRouter(prefix="/api/purchases", tags=["purchases"])


def purchase_out(p: Purchase) -> PurchaseOut:
    out = PurchaseOut.model_validate(p)
    out.supplier_name = p.supplier.name if p.supplier else None
    out.received_by = (p.user.full_name or p.user.username) if p.user else None
    return out


@router.post("", response_model=PurchaseOut)
def create_purchase(data: PurchaseCreate, db: Session = Depends(get_db), user: User = Depends(manager_or_admin)):
    """Record received goods: stock goes up and cost price becomes the weighted average cost."""
    if not db.get(Supplier, data.supplier_id):
        raise HTTPException(400, "Supplier not found")
    pur = Purchase(
        supplier_id=data.supplier_id,
        user_id=user.id,
        supplier_invoice_no=data.supplier_invoice_no,
        note=data.note,
    )
    db.add(pur)
    db.flush()
    pur.purchase_no = doc_no("PUR", pur.id)

    subtotal = tax_total = Decimal(0)
    for it in data.items:
        product = db.get(Product, it.product_id)
        if not product:
            raise HTTPException(400, f"Product #{it.product_id} not found")
        q, cost = qty(it.qty), money(it.unit_cost)
        net = money(q * cost)
        tax = money(net * D(it.tax_rate) / 100)
        subtotal += net
        tax_total += tax

        old_qty = max(D(product.stock_qty), Decimal(0))
        if old_qty + q > 0:
            product.cost_price = money((old_qty * D(product.cost_price) + q * cost) / (old_qty + q))
        if it.update_sell_price is not None:
            product.sell_price = money(it.update_sell_price)

        pur.items.append(
            PurchaseItem(
                product_id=product.id, product_name=product.name, qty=q, unit_cost=cost,
                tax_rate=D(it.tax_rate), line_total=net + tax,
            )
        )
        move_stock(db, product, q, "purchase", ref_type="purchase", ref_id=pur.id, ref_no=pur.purchase_no, user_id=user.id)

    pur.subtotal = money(subtotal)
    pur.tax_total = money(tax_total)
    pur.total = money(subtotal + tax_total)
    pur.paid_amount = money(data.paid_amount)
    db.commit()
    db.refresh(pur)
    return purchase_out(pur)


@router.get("", response_model=List[PurchaseOut])
def list_purchases(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    supplier_id: Optional[int] = None,
    limit: int = Query(200, le=2000),
    db: Session = Depends(get_db),
    _: User = Depends(current_user),
):
    stmt = select(Purchase).options(
        selectinload(Purchase.items), selectinload(Purchase.supplier), selectinload(Purchase.user)
    )
    start, end = day_range(date_from, date_to)
    if start:
        stmt = stmt.where(Purchase.created_at >= start)
    if end:
        stmt = stmt.where(Purchase.created_at < end)
    if supplier_id:
        stmt = stmt.where(Purchase.supplier_id == supplier_id)
    return [purchase_out(p) for p in db.scalars(stmt.order_by(Purchase.id.desc()).limit(limit))]


@router.get("/{purchase_id}", response_model=PurchaseOut)
def get_purchase(purchase_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    p = db.get(Purchase, purchase_id)
    if not p:
        raise HTTPException(404, "Purchase not found")
    return purchase_out(p)
