from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..models import Customer, Product, Sale, SaleItem, User
from ..schemas import SaleCreate, SaleOut, SaleSummary
from ..security import current_user
from ..services import D, doc_no, money, move_stock, qty

router = APIRouter(prefix="/api/sales", tags=["sales"])


def sale_out(s: Sale) -> SaleOut:
    out = SaleOut.model_validate(s)
    out.customer_name = s.customer.name if s.customer else None
    out.cashier = (s.user.full_name or s.user.username) if s.user else None
    return out


def day_range(date_from: Optional[date], date_to: Optional[date]):
    start = datetime.combine(date_from, time.min) if date_from else None
    end = datetime.combine(date_to + timedelta(days=1), time.min) if date_to else None
    return start, end


@router.post("", response_model=SaleOut)
def create_sale(data: SaleCreate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if data.customer_id and not db.get(Customer, data.customer_id):
        raise HTTPException(400, "Customer not found")
    if data.payment_method == "credit" and not data.customer_id:
        raise HTTPException(400, "Credit sales require a customer")

    # 1. price each line (tax-exclusive prices)
    lines = []
    for item in data.items:
        product = db.get(Product, item.product_id)
        if not product or not product.is_active:
            raise HTTPException(400, f"Product #{item.product_id} not found or inactive")
        q = qty(item.qty)
        price = money(item.unit_price if item.unit_price is not None else product.sell_price)
        gross = money(q * price)
        line_disc = money(item.discount)
        if line_disc > gross:
            raise HTTPException(400, f"Discount on '{product.name}' exceeds the line amount")
        lines.append({"product": product, "qty": q, "price": price, "line_disc": line_disc, "net": gross - line_disc})

    subtotal = money(sum((l["net"] for l in lines), Decimal(0)))
    bill_disc = money(data.discount)
    if bill_disc > subtotal:
        raise HTTPException(400, "Discount exceeds the bill subtotal")

    # 2. spread the bill discount over lines proportionally, then compute tax per line
    remaining_disc = bill_disc
    tax_total = Decimal(0)
    total = Decimal(0)
    for i, l in enumerate(lines):
        if i == len(lines) - 1:
            share = remaining_disc
        else:
            share = money(bill_disc * l["net"] / subtotal) if subtotal else Decimal(0)
            remaining_disc -= share
        taxable = l["net"] - share
        tax = money(taxable * D(l["product"].tax_rate) / 100)
        l["share"], l["tax"], l["line_total"] = share, tax, taxable + tax
        tax_total += tax
        total += taxable + tax
    total = money(total)

    # 3. payment
    paid = money(data.paid_amount)
    if data.payment_method in ("card", "mobile", "other") and paid == 0:
        paid = total
    if data.payment_method != "credit" and paid < total:
        raise HTTPException(400, f"Paid amount {paid} is less than total {total}")
    change = paid - total if paid > total else Decimal(0)

    sale = Sale(
        customer_id=data.customer_id,
        user_id=user.id,
        subtotal=subtotal,
        discount=money(bill_disc + sum((l["line_disc"] for l in lines), Decimal(0))),
        tax_total=money(tax_total),
        total=total,
        paid_amount=paid,
        change_amount=money(change),
        payment_method=data.payment_method,
        note=data.note,
    )
    db.add(sale)
    db.flush()
    sale.invoice_no = doc_no("INV", sale.id)

    for l in lines:
        p: Product = l["product"]
        sale.items.append(
            SaleItem(
                product_id=p.id,
                product_name=p.name,
                sku=p.sku,
                qty=l["qty"],
                unit_price=l["price"],
                discount=l["line_disc"] + l["share"],
                tax_rate=p.tax_rate,
                tax_amount=l["tax"],
                line_total=money(l["line_total"]),
                cost_price=p.cost_price,
            )
        )
        move_stock(db, p, -l["qty"], "sale", ref_type="sale", ref_id=sale.id, ref_no=sale.invoice_no, user_id=user.id)

    db.commit()
    db.refresh(sale)
    return sale_out(sale)


@router.get("", response_model=List[SaleSummary])
def list_sales(
    q: str = "",
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    status: str = "",
    limit: int = Query(200, le=2000),
    db: Session = Depends(get_db),
    _: User = Depends(current_user),
):
    stmt = select(Sale).options(selectinload(Sale.items), selectinload(Sale.customer), selectinload(Sale.user))
    start, end = day_range(date_from, date_to)
    if start:
        stmt = stmt.where(Sale.created_at >= start)
    if end:
        stmt = stmt.where(Sale.created_at < end)
    if status:
        stmt = stmt.where(Sale.status == status)
    if q:
        stmt = stmt.outerjoin(Customer).where(Sale.invoice_no.ilike(f"%{q}%") | Customer.name.ilike(f"%{q}%"))
    rows = db.scalars(stmt.order_by(Sale.id.desc()).limit(limit)).all()
    out = []
    for s in rows:
        o = SaleSummary.model_validate(s)
        o.customer_name = s.customer.name if s.customer else None
        o.cashier = (s.user.full_name or s.user.username) if s.user else None
        o.item_count = len(s.items)
        out.append(o)
    return out


@router.get("/by-invoice/{invoice_no}", response_model=SaleOut)
def get_by_invoice(invoice_no: str, db: Session = Depends(get_db), _: User = Depends(current_user)):
    s = db.scalar(select(Sale).where(Sale.invoice_no == invoice_no.strip().upper()))
    if not s:
        raise HTTPException(404, "Invoice not found")
    return sale_out(s)


@router.get("/{sale_id}", response_model=SaleOut)
def get_sale(sale_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    s = db.get(Sale, sale_id)
    if not s:
        raise HTTPException(404, "Sale not found")
    return sale_out(s)
