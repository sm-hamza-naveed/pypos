"""Load sample products/customers/suppliers so you can try the POS.  python seed_demo.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import init_db  # noqa: E402
from app.models import Customer, Product, Supplier, User  # noqa: E402
from app.services import move_stock  # noqa: E402

PRODUCTS = [
    # sku, barcode, name, category, cost, price, tax, stock, reorder
    ("BEV-001", "8901000000011", "Mineral Water 1L", "Beverages", 0.30, 0.60, 0, 120, 24),
    ("BEV-002", "8901000000028", "Cola 330ml Can", "Beverages", 0.45, 0.99, 5, 96, 24),
    ("BEV-003", "8901000000035", "Orange Juice 1L", "Beverages", 1.10, 2.25, 5, 30, 10),
    ("SNK-001", "8901000000042", "Potato Chips 150g", "Snacks", 0.80, 1.75, 5, 60, 12),
    ("SNK-002", "8901000000059", "Chocolate Bar", "Snacks", 0.50, 1.20, 5, 80, 20),
    ("SNK-003", "8901000000066", "Salted Peanuts 200g", "Snacks", 0.90, 1.95, 5, 8, 10),
    ("GRO-001", "8901000000073", "Basmati Rice 5kg", "Grocery", 6.50, 9.99, 0, 25, 5),
    ("GRO-002", "8901000000080", "Sugar 1kg", "Grocery", 0.85, 1.40, 0, 40, 10),
    ("GRO-003", "8901000000097", "Sunflower Oil 1L", "Grocery", 1.70, 2.80, 0, 35, 8),
    ("HOU-001", "8901000000103", "Dish Soap 500ml", "Household", 0.95, 1.99, 10, 22, 6),
    ("HOU-002", "8901000000110", "Paper Towels 2-pack", "Household", 1.40, 2.75, 10, 3, 6),
]

init_db()
with SessionLocal() as db:
    admin = db.scalar(select(User).where(User.username == "admin"))
    for sku, bc, name, cat, cost, price, tax, stock, reorder in PRODUCTS:
        if db.scalar(select(Product).where(Product.sku == sku)):
            continue
        p = Product(sku=sku, barcode=bc, name=name, category=cat, cost_price=cost, sell_price=price,
                    tax_rate=tax, reorder_level=reorder, stock_qty=0)
        db.add(p)
        db.flush()
        move_stock(db, p, stock, "opening", user_id=admin.id, note="Demo opening stock")
    if not db.scalar(select(Customer).limit(1)):
        db.add_all([Customer(name="John Carter", phone="555-0101"), Customer(name="Priya Nair", phone="555-0102")])
    if not db.scalar(select(Supplier).limit(1)):
        db.add_all([Supplier(name="Fresh Foods Wholesale", phone="555-0200"), Supplier(name="CleanCo Distributors")])
    db.commit()
print("Demo data loaded.")
