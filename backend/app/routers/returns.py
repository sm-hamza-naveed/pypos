from datetime import date
from decimal import Decimal
from typing import List, Optional, Set

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..models import Product, Sale, SaleItem, SaleReturn, SaleReturnItem, User
from ..schemas import ReturnCreate, ReturnOut
from ..security import current_user
from ..services import D, doc_no, money, move_stock, qty
from .sales import day_range

router = APIRouter(prefix="/api/returns", tags=["sales returns"])


def return_out(r: SaleReturn) -> ReturnOut:
    out = ReturnOut.model_validate(r)
    out.invoice_no = r.sale.invoice_no if r.sale else None
    out.processed_by = (r.user.full_name or r.user.username) if r.user else None
    return out


@router.post("", response_model=ReturnOut)
def create_return(data: ReturnCreate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    sale = db.get(Sale, data.sale_id)
    if not sale:
        raise HTTPException(404, "Sale not found")
    items_by_id = {i.id: i for i in sale.items}

    ret = SaleReturn(sale_id=sale.id, user_id=user.id, reason=data.reason, refund_method=data.refund_method)
    db.add(ret)
    db.flush()
    ret.return_no = doc_no("RET", ret.id)

    seen: Set[int] = set()
    refund_total = Decimal(0)
    for ri in data.items:
        si: Optional[SaleItem] = items_by_id.get(ri.sale_item_id)
        if si is None:
            raise HTTPException(400, f"Line #{ri.sale_item_id} does not belong to invoice {sale.invoice_no}")
        if si.id in seen:
            raise HTTPException(400, "Duplicate line in return")
        seen.add(si.id)
        q = qty(ri.qty)
        available = D(si.qty) - D(si.returned_qty)
        if q > available:
            raise HTTPException(
                400, f"Cannot return {q.normalize()} of '{si.product_name}': only {available.normalize()} returnable"
            )
        # Refund at the effective price paid (incl. discounts and tax). When the rest of the
        # line is being returned, refund the exact remainder so rounding never drifts.
        already_refunded = D(
            db.scalar(select(func.coalesce(func.sum(SaleReturnItem.line_total), 0)).where(SaleReturnItem.sale_item_id == si.id))
        )
        unit_refund = money(D(si.line_total) / D(si.qty))
        line_refund = money(D(si.line_total) - already_refunded) if q == available else money(unit_refund * q)

        si.returned_qty = qty(D(si.returned_qty) + q)
        ret.items.append(
            SaleReturnItem(
                sale_item_id=si.id,
                product_id=si.product_id,
                product_name=si.product_name,
                qty=q,
                unit_refund=unit_refund,
                line_total=line_refund,
                restock=ri.restock,
            )
        )
        refund_total += line_refund
        if ri.restock:
            product = db.get(Product, si.product_id)
            move_stock(
                db, product, q, "sale_return",
                ref_type="sale_return", ref_id=ret.id, ref_no=ret.return_no, user_id=user.id,
                note=f"Return against {sale.invoice_no}",
            )

    ret.refund_total = money(refund_total)
    sale.returned_total = money(D(sale.returned_total) + refund_total)
    fully = all(D(i.returned_qty) >= D(i.qty) for i in sale.items)
    sale.status = "returned" if fully else "partially_returned"
    db.commit()
    db.refresh(ret)
    return return_out(ret)


@router.get("", response_model=List[ReturnOut])
def list_returns(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    sale_id: Optional[int] = None,
    limit: int = Query(200, le=2000),
    db: Session = Depends(get_db),
    _: User = Depends(current_user),
):
    stmt = select(SaleReturn).options(
        selectinload(SaleReturn.items), selectinload(SaleReturn.sale), selectinload(SaleReturn.user)
    )
    start, end = day_range(date_from, date_to)
    if start:
        stmt = stmt.where(SaleReturn.created_at >= start)
    if end:
        stmt = stmt.where(SaleReturn.created_at < end)
    if sale_id:
        stmt = stmt.where(SaleReturn.sale_id == sale_id)
    return [return_out(r) for r in db.scalars(stmt.order_by(SaleReturn.id.desc()).limit(limit))]


@router.get("/{return_id}", response_model=ReturnOut)
def get_return(return_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    r = db.get(SaleReturn, return_id)
    if not r:
        raise HTTPException(404, "Return not found")
    return return_out(r)
