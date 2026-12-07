from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Customer, Supplier, User
from ..schemas import CustomerIn, CustomerOut, SupplierIn, SupplierOut
from ..security import current_user, manager_or_admin

router = APIRouter(prefix="/api", tags=["partners"])


@router.get("/customers", response_model=List[CustomerOut])
def list_customers(q: str = "", db: Session = Depends(get_db), _: User = Depends(current_user)):
    stmt = select(Customer)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Customer.name.ilike(like), Customer.phone.ilike(like), Customer.email.ilike(like)))
    return db.scalars(stmt.order_by(Customer.name).limit(500)).all()


@router.post("/customers", response_model=CustomerOut)
def create_customer(data: CustomerIn, db: Session = Depends(get_db), _: User = Depends(current_user)):
    c = Customer(**data.model_dump())
    db.add(c)
    db.commit()
    return c


@router.put("/customers/{cid}", response_model=CustomerOut)
def update_customer(cid: int, data: CustomerIn, db: Session = Depends(get_db), _: User = Depends(current_user)):
    c = db.get(Customer, cid)
    if not c:
        raise HTTPException(404, "Customer not found")
    for k, v in data.model_dump().items():
        setattr(c, k, v)
    db.commit()
    return c


@router.get("/suppliers", response_model=List[SupplierOut])
def list_suppliers(q: str = "", db: Session = Depends(get_db), _: User = Depends(current_user)):
    stmt = select(Supplier)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Supplier.name.ilike(like), Supplier.phone.ilike(like)))
    return db.scalars(stmt.order_by(Supplier.name).limit(500)).all()


@router.post("/suppliers", response_model=SupplierOut)
def create_supplier(data: SupplierIn, db: Session = Depends(get_db), _: User = Depends(manager_or_admin)):
    s = Supplier(**data.model_dump())
    db.add(s)
    db.commit()
    return s


@router.put("/suppliers/{sid}", response_model=SupplierOut)
def update_supplier(sid: int, data: SupplierIn, db: Session = Depends(get_db), _: User = Depends(manager_or_admin)):
    s = db.get(Supplier, sid)
    if not s:
        raise HTTPException(404, "Supplier not found")
    for k, v in data.model_dump().items():
        setattr(s, k, v)
    db.commit()
    return s
