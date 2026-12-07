from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Product, Purchase, Sale, SaleItem, SaleReturn, User
from ..security import current_user
from ..services import D, money

router = APIRouter(prefix="/api", tags=["reports"])


def _sum(db, col, *where):
    return D(db.scalar(select(func.coalesce(func.sum(col), 0)).where(*where)))


@router.get("/reports/summary")
def summary(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    db: Session = Depends(get_db),
    _: User = Depends(current_user),
):
    """Sales / returns / purchases / profit for a date range (defaults to today)."""
    date_from = date_from or date.today()
    date_to = date_to or date_from
    start = datetime.combine(date_from, time.min)
    end = datetime.combine(date_to + timedelta(days=1), time.min)

    in_range = (Sale.created_at >= start, Sale.created_at < end)
    gross_sales = _sum(db, Sale.total, *in_range)
    sale_count = db.scalar(select(func.count(Sale.id)).where(*in_range)) or 0
    tax = _sum(db, Sale.tax_total, *in_range)
    discounts = _sum(db, Sale.discount, *in_range)
    returns = _sum(db, SaleReturn.refund_total, SaleReturn.created_at >= start, SaleReturn.created_at < end)
    purchases = _sum(db, Purchase.total, Purchase.created_at >= start, Purchase.created_at < end)

    # cost of goods sold on the net-of-tax amount of lines not returned
    rows = db.execute(
        select(SaleItem.qty, SaleItem.returned_qty, SaleItem.cost_price, SaleItem.line_total, SaleItem.tax_amount)
        .join(Sale)
        .where(*in_range)
    ).all()
    revenue_ex_tax = cogs = Decimal(0)
    for q, rq, cost, lt, tx in rows:
        q, rq = D(q), D(rq)
        if q == 0:
            continue
        kept = (q - rq) / q
        revenue_ex_tax += (D(lt) - D(tx)) * kept
        cogs += D(cost) * (q - rq)

    by_method = db.execute(
        select(Sale.payment_method, func.count(Sale.id), func.coalesce(func.sum(Sale.total), 0))
        .where(*in_range)
        .group_by(Sale.payment_method)
    ).all()

    return {
        "date_from": date_from,
        "date_to": date_to,
        "sale_count": sale_count,
        "gross_sales": float(money(gross_sales)),
        "returns": float(money(returns)),
        "net_sales": float(money(gross_sales - returns)),
        "tax_collected": float(money(tax)),
        "discounts": float(money(discounts)),
        "purchases": float(money(purchases)),
        "cogs": float(money(cogs)),
        "gross_profit": float(money(revenue_ex_tax - cogs)),
        "average_sale": float(money(gross_sales / sale_count)) if sale_count else 0.0,
        "by_payment_method": [
            {"method": m, "count": c, "total": float(money(t))} for m, c, t in by_method
        ],
    }


@router.get("/reports/daily")
def daily(days: int = 30, db: Session = Depends(get_db), _: User = Depends(current_user)):
    start_day = date.today() - timedelta(days=days - 1)
    start = datetime.combine(start_day, time.min)
    sales = dict(
        db.execute(
            select(func.date(Sale.created_at), func.sum(Sale.total)).where(Sale.created_at >= start).group_by(func.date(Sale.created_at))
        ).all()
    )
    rets = dict(
        db.execute(
            select(func.date(SaleReturn.created_at), func.sum(SaleReturn.refund_total))
            .where(SaleReturn.created_at >= start)
            .group_by(func.date(SaleReturn.created_at))
        ).all()
    )
    out = []
    for i in range(days):
        d = (start_day + timedelta(days=i)).isoformat()
        s, r = D(sales.get(d)), D(rets.get(d))
        out.append({"date": d, "sales": float(money(s)), "returns": float(money(r)), "net": float(money(s - r))})
    return out


@router.get("/reports/top-products")
def top_products(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    limit: int = 10,
    db: Session = Depends(get_db),
    _: User = Depends(current_user),
):
    date_from = date_from or (date.today() - timedelta(days=29))
    date_to = date_to or date.today()
    start = datetime.combine(date_from, time.min)
    end = datetime.combine(date_to + timedelta(days=1), time.min)
    net_qty = func.sum(SaleItem.qty - SaleItem.returned_qty)
    rows = db.execute(
        select(SaleItem.product_id, SaleItem.product_name, net_qty, func.sum(SaleItem.line_total))
        .join(Sale)
        .where(Sale.created_at >= start, Sale.created_at < end)
        .group_by(SaleItem.product_id, SaleItem.product_name)
        .order_by(net_qty.desc())
        .limit(limit)
    ).all()
    return [{"product_id": pid, "name": n, "qty": float(q), "amount": float(money(a))} for pid, n, q, a in rows]


@router.get("/reports/low-stock")
def low_stock(db: Session = Depends(get_db), _: User = Depends(current_user)):
    rows = db.scalars(
        select(Product)
        .where(Product.is_active.is_(True), Product.stock_qty <= Product.reorder_level)
        .order_by(Product.stock_qty)
    ).all()
    return [
        {"id": p.id, "sku": p.sku, "name": p.name, "stock_qty": float(p.stock_qty), "reorder_level": float(p.reorder_level)}
        for p in rows
    ]
