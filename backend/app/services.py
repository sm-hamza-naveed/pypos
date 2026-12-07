"""Business rules shared by the routers: money maths and the stock ledger."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .models import Product, StockMovement

CENT = Decimal("0.01")
MILLI = Decimal("0.001")


def D(value) -> Decimal:
    if value is None:
        return Decimal(0)
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def money(value) -> Decimal:
    return D(value).quantize(CENT, rounding=ROUND_HALF_UP)


def qty(value) -> Decimal:
    return D(value).quantize(MILLI, rounding=ROUND_HALF_UP)


def move_stock(
    db: Session,
    product: Product,
    change,
    movement_type: str,
    *,
    ref_type: str = "",
    ref_id: Optional[int] = None,
    ref_no: str = "",
    user_id: Optional[int] = None,
    note: str = "",
    allow_negative: Optional[bool] = None,
) -> StockMovement:
    """Change a product's stock and write a ledger row. Caller commits."""
    change = qty(change)
    new_balance = qty(D(product.stock_qty) + change)
    if allow_negative is None:
        from . import settings_store

        allow_negative = settings_store.get(db, "allow_negative_stock")
    if new_balance < 0 and change < 0 and not allow_negative:
        raise HTTPException(
            400,
            f"Insufficient stock for '{product.name}' (available {D(product.stock_qty).normalize()}, "
            f"requested {(-change).normalize()})",
        )
    product.stock_qty = new_balance
    mv = StockMovement(
        product_id=product.id,
        movement_type=movement_type,
        change_qty=change,
        balance_after=new_balance,
        ref_type=ref_type,
        ref_id=ref_id,
        ref_no=ref_no,
        user_id=user_id,
        note=note,
    )
    db.add(mv)
    return mv


def doc_no(prefix: str, id_: int) -> str:
    return f"{prefix}-{id_:06d}"
