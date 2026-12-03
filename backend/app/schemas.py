from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth / users ----------
class LoginIn(BaseModel):
    username: str
    password: str


class UserOut(ORM):
    id: int
    username: str
    full_name: str
    role: str
    is_active: bool


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


Role = Literal["admin", "manager", "cashier"]


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    full_name: str = ""
    password: str = Field(min_length=4)
    role: Role = "cashier"


class UserUpdate(BaseModel):
    full_name: str | None = None
    role: Role | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=4)


class ChangePasswordIn(BaseModel):
    old_password: str
    new_password: str = Field(min_length=4)


# ---------- products ----------
class ProductBase(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    barcode: str | None = None
    name: str = Field(min_length=1, max_length=200)
    category: str = ""
    unit: str = "pcs"
    cost_price: float = Field(0, ge=0)
    sell_price: float = Field(0, ge=0)
    tax_rate: float = Field(0, ge=0, le=100)
    reorder_level: float = Field(0, ge=0)
    is_active: bool = True


class ProductCreate(ProductBase):
    opening_stock: float = Field(0, ge=0)


class ProductUpdate(BaseModel):
    sku: str | None = None
    barcode: str | None = None
    name: str | None = None
    category: str | None = None
    unit: str | None = None
    cost_price: float | None = Field(None, ge=0)
    sell_price: float | None = Field(None, ge=0)
    tax_rate: float | None = Field(None, ge=0, le=100)
    reorder_level: float | None = Field(None, ge=0)
    is_active: bool | None = None


class ProductOut(ORM):
    id: int
    sku: str
    barcode: str | None
    name: str
    category: str
    unit: str
    cost_price: float
    sell_price: float
    tax_rate: float
    stock_qty: float
    reorder_level: float
    is_active: bool


# ---------- partners ----------
class CustomerIn(BaseModel):
    name: str = Field(min_length=1)
    phone: str = ""
    email: str = ""
    address: str = ""


class CustomerOut(CustomerIn, ORM):
    id: int


class SupplierIn(BaseModel):
    name: str = Field(min_length=1)
    contact_person: str = ""
    phone: str = ""
    email: str = ""
    address: str = ""


class SupplierOut(SupplierIn, ORM):
    id: int


# ---------- sales ----------
PaymentMethod = Literal["cash", "card", "mobile", "credit", "other"]


class SaleItemIn(BaseModel):
    product_id: int
    qty: float = Field(gt=0)
    unit_price: float | None = Field(None, ge=0)  # override; defaults to product price
    discount: float = Field(0, ge=0)  # line discount amount


class SaleCreate(BaseModel):
    customer_id: int | None = None
    items: list[SaleItemIn] = Field(min_length=1)
    discount: float = Field(0, ge=0)  # bill-level discount amount
    paid_amount: float = Field(0, ge=0)
    payment_method: PaymentMethod = "cash"
    note: str = ""


class SaleItemOut(ORM):
    id: int
    product_id: int
    product_name: str
    sku: str
    qty: float
    unit_price: float
    discount: float
    tax_rate: float
    tax_amount: float
    line_total: float
    returned_qty: float


class SaleOut(ORM):
    id: int
    invoice_no: str
    created_at: datetime
    customer_id: int | None
    customer_name: str | None = None
    cashier: str | None = None
    subtotal: float
    discount: float
    tax_total: float
    total: float
    paid_amount: float
    change_amount: float
    payment_method: str
    status: str
    returned_total: float
    note: str
    items: list[SaleItemOut] = []


class SaleSummary(ORM):
    id: int
    invoice_no: str
    created_at: datetime
    customer_name: str | None = None
    cashier: str | None = None
    total: float
    payment_method: str
    status: str
    returned_total: float
    item_count: int = 0


# ---------- returns ----------
class ReturnItemIn(BaseModel):
    sale_item_id: int
    qty: float = Field(gt=0)
    restock: bool = True


class ReturnCreate(BaseModel):
    sale_id: int
    items: list[ReturnItemIn] = Field(min_length=1)
    reason: str = ""
    refund_method: PaymentMethod = "cash"


class ReturnItemOut(ORM):
    id: int
    sale_item_id: int
    product_id: int
    product_name: str
    qty: float
    unit_refund: float
    line_total: float
    restock: bool


class ReturnOut(ORM):
    id: int
    return_no: str
    sale_id: int
    invoice_no: str | None = None
    created_at: datetime
    reason: str
    refund_method: str
    refund_total: float
    processed_by: str | None = None
    items: list[ReturnItemOut] = []


# ---------- purchases ----------
class PurchaseItemIn(BaseModel):
    product_id: int
    qty: float = Field(gt=0)
    unit_cost: float = Field(ge=0)
    tax_rate: float = Field(0, ge=0, le=100)
    update_sell_price: float | None = Field(None, ge=0)


class PurchaseCreate(BaseModel):
    supplier_id: int
    supplier_invoice_no: str = ""
    items: list[PurchaseItemIn] = Field(min_length=1)
    paid_amount: float = Field(0, ge=0)
    note: str = ""


class PurchaseItemOut(ORM):
    id: int
    product_id: int
    product_name: str
    qty: float
    unit_cost: float
    tax_rate: float
    line_total: float


class PurchaseOut(ORM):
    id: int
    purchase_no: str
    supplier_id: int
    supplier_name: str | None = None
    supplier_invoice_no: str
    created_at: datetime
    subtotal: float
    tax_total: float
    total: float
    paid_amount: float
    note: str
    received_by: str | None = None
    items: list[PurchaseItemOut] = []


# ---------- inventory ----------
class StockAdjustIn(BaseModel):
    product_id: int
    change_qty: float  # +/- quantity
    note: str = Field(min_length=1)


class MovementOut(ORM):
    id: int
    product_id: int
    product_name: str | None = None
    sku: str | None = None
    created_at: datetime
    movement_type: str
    change_qty: float
    balance_after: float
    ref_type: str
    ref_id: int | None
    ref_no: str
    user_name: str | None = None
    note: str


class AuditCreate(BaseModel):
    category: str = ""  # empty -> all active products
    note: str = ""


class AuditCountIn(BaseModel):
    item_id: int
    counted_qty: float | None = Field(None, ge=0)
    note: str = ""


class AuditCountBatch(BaseModel):
    counts: list[AuditCountIn]


class AuditItemOut(ORM):
    id: int
    product_id: int
    product_name: str
    sku: str
    expected_qty: float
    counted_qty: float | None
    unit_cost: float
    note: str
    variance: float | None = None
    variance_value: float | None = None


class AuditOut(ORM):
    id: int
    audit_no: str
    status: str
    scope: str
    note: str
    created_at: datetime
    completed_at: datetime | None
    created_by_name: str | None = None
    completed_by_name: str | None = None
    total_items: int = 0
    counted_items: int = 0
    variance_items: int = 0
    variance_value: float = 0
    items: list[AuditItemOut] | None = None
