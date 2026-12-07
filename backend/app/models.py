from __future__ import annotations

import warnings
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    exc as sa_exc,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

# SQLite stores NUMERIC as float; values are always quantized in the service
# layer, so the generic warning is noise.
warnings.filterwarnings("ignore", category=sa_exc.SAWarning, message=".*Decimal objects natively.*")

Money = Numeric(14, 2)
Qty = Numeric(14, 3)


def local_now() -> datetime:
    """Shop-local wall-clock time. A till works in local days (daily reports, receipts)."""
    return datetime.now().replace(microsecond=0)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="cashier")  # admin | manager | cashier
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=local_now)


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    barcode: Mapped[Optional[str]] = mapped_column(String(64), unique=True, index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    category: Mapped[str] = mapped_column(String(100), default="", index=True)
    unit: Mapped[str] = mapped_column(String(20), default="pcs")
    cost_price: Mapped[Decimal] = mapped_column(Money, default=0)
    sell_price: Mapped[Decimal] = mapped_column(Money, default=0)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(6, 3), default=0)  # percent
    stock_qty: Mapped[Decimal] = mapped_column(Qty, default=0)
    reorder_level: Mapped[Decimal] = mapped_column(Qty, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=local_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, onupdate=local_now)


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), index=True)
    phone: Mapped[str] = mapped_column(String(40), default="", index=True)
    email: Mapped[str] = mapped_column(String(120), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=local_now)


class Supplier(Base):
    __tablename__ = "suppliers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), index=True)
    contact_person: Mapped[str] = mapped_column(String(120), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    email: Mapped[str] = mapped_column(String(120), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=local_now)


class Sale(Base):
    __tablename__ = "sales"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_no: Mapped[str] = mapped_column(String(30), unique=True, index=True, default="")
    customer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("customers.id"), nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, index=True)
    subtotal: Mapped[Decimal] = mapped_column(Money, default=0)  # after line discounts, before tax
    discount: Mapped[Decimal] = mapped_column(Money, default=0)  # line discounts + bill discount
    tax_total: Mapped[Decimal] = mapped_column(Money, default=0)
    total: Mapped[Decimal] = mapped_column(Money, default=0)
    paid_amount: Mapped[Decimal] = mapped_column(Money, default=0)
    change_amount: Mapped[Decimal] = mapped_column(Money, default=0)
    payment_method: Mapped[str] = mapped_column(String(20), default="cash")
    status: Mapped[str] = mapped_column(String(20), default="completed")  # completed | partially_returned | returned
    returned_total: Mapped[Decimal] = mapped_column(Money, default=0)
    note: Mapped[str] = mapped_column(Text, default="")

    customer: Mapped[Optional[Customer]] = relationship()
    user: Mapped[User] = relationship()
    items: Mapped[List["SaleItem"]] = relationship(back_populates="sale", cascade="all, delete-orphan")


class SaleItem(Base):
    __tablename__ = "sale_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    product_name: Mapped[str] = mapped_column(String(200))
    sku: Mapped[str] = mapped_column(String(64), default="")
    qty: Mapped[Decimal] = mapped_column(Qty)
    unit_price: Mapped[Decimal] = mapped_column(Money)
    discount: Mapped[Decimal] = mapped_column(Money, default=0)  # line discount amount
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(6, 3), default=0)
    tax_amount: Mapped[Decimal] = mapped_column(Money, default=0)
    line_total: Mapped[Decimal] = mapped_column(Money)  # net amount paid for this line incl. tax, after bill discount share
    cost_price: Mapped[Decimal] = mapped_column(Money, default=0)
    returned_qty: Mapped[Decimal] = mapped_column(Qty, default=0)

    sale: Mapped[Sale] = relationship(back_populates="items")


class SaleReturn(Base):
    __tablename__ = "sale_returns"
    id: Mapped[int] = mapped_column(primary_key=True)
    return_no: Mapped[str] = mapped_column(String(30), unique=True, index=True, default="")
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, index=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    refund_method: Mapped[str] = mapped_column(String(20), default="cash")
    refund_total: Mapped[Decimal] = mapped_column(Money, default=0)

    sale: Mapped[Sale] = relationship()
    user: Mapped[User] = relationship()
    items: Mapped[List["SaleReturnItem"]] = relationship(back_populates="sale_return", cascade="all, delete-orphan")


class SaleReturnItem(Base):
    __tablename__ = "sale_return_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    return_id: Mapped[int] = mapped_column(ForeignKey("sale_returns.id"), index=True)
    sale_item_id: Mapped[int] = mapped_column(ForeignKey("sale_items.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    product_name: Mapped[str] = mapped_column(String(200))
    qty: Mapped[Decimal] = mapped_column(Qty)
    unit_refund: Mapped[Decimal] = mapped_column(Money)
    line_total: Mapped[Decimal] = mapped_column(Money)
    restock: Mapped[bool] = mapped_column(Boolean, default=True)

    sale_return: Mapped[SaleReturn] = relationship(back_populates="items")


class Purchase(Base):
    __tablename__ = "purchases"
    id: Mapped[int] = mapped_column(primary_key=True)
    purchase_no: Mapped[str] = mapped_column(String(30), unique=True, index=True, default="")
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    supplier_invoice_no: Mapped[str] = mapped_column(String(60), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, index=True)
    subtotal: Mapped[Decimal] = mapped_column(Money, default=0)
    tax_total: Mapped[Decimal] = mapped_column(Money, default=0)
    total: Mapped[Decimal] = mapped_column(Money, default=0)
    paid_amount: Mapped[Decimal] = mapped_column(Money, default=0)
    note: Mapped[str] = mapped_column(Text, default="")

    supplier: Mapped[Supplier] = relationship()
    user: Mapped[User] = relationship()
    items: Mapped[List["PurchaseItem"]] = relationship(back_populates="purchase", cascade="all, delete-orphan")


class PurchaseItem(Base):
    __tablename__ = "purchase_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    purchase_id: Mapped[int] = mapped_column(ForeignKey("purchases.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    product_name: Mapped[str] = mapped_column(String(200))
    qty: Mapped[Decimal] = mapped_column(Qty)
    unit_cost: Mapped[Decimal] = mapped_column(Money)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(6, 3), default=0)
    line_total: Mapped[Decimal] = mapped_column(Money)

    purchase: Mapped[Purchase] = relationship(back_populates="items")


class StockMovement(Base):
    """Every change to stock_qty is recorded here (the stock ledger)."""

    __tablename__ = "stock_movements"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, index=True)
    movement_type: Mapped[str] = mapped_column(String(30), index=True)
    # sale | sale_return | purchase | audit_adjustment | manual_adjustment | opening
    change_qty: Mapped[Decimal] = mapped_column(Qty)
    balance_after: Mapped[Decimal] = mapped_column(Qty)
    ref_type: Mapped[str] = mapped_column(String(30), default="")
    ref_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ref_no: Mapped[str] = mapped_column(String(30), default="")
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")

    product: Mapped[Product] = relationship()
    user: Mapped[Optional[User]] = relationship()


class InventoryAudit(Base):
    __tablename__ = "inventory_audits"
    id: Mapped[int] = mapped_column(primary_key=True)
    audit_no: Mapped[str] = mapped_column(String(30), unique=True, index=True, default="")
    status: Mapped[str] = mapped_column(String(20), default="in_progress")  # in_progress | completed | cancelled
    scope: Mapped[str] = mapped_column(String(100), default="")  # category name or "" for all
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=local_now)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    completed_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    completed_by: Mapped[Optional[User]] = relationship(foreign_keys=[completed_by_id])
    items: Mapped[List["InventoryAuditItem"]] = relationship(back_populates="audit", cascade="all, delete-orphan")


class InventoryAuditItem(Base):
    __tablename__ = "inventory_audit_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    audit_id: Mapped[int] = mapped_column(ForeignKey("inventory_audits.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    product_name: Mapped[str] = mapped_column(String(200))
    sku: Mapped[str] = mapped_column(String(64), default="")
    expected_qty: Mapped[Decimal] = mapped_column(Qty)  # system stock when the audit started
    counted_qty: Mapped[Optional[Decimal]] = mapped_column(Qty, nullable=True)
    unit_cost: Mapped[Decimal] = mapped_column(Money, default=0)
    note: Mapped[str] = mapped_column(Text, default="")

    audit: Mapped[InventoryAudit] = relationship(back_populates="items")


class Setting(Base):
    """Shop settings editable from the UI (Settings page)."""

    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
