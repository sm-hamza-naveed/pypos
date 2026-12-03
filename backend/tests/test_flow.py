def make_product(c, sku="P1", price=10, cost=6, tax=0, stock=0, **kw):
    r = c.post("/api/products", json={"sku": sku, "name": f"Item {sku}", "sell_price": price,
                                      "cost_price": cost, "tax_rate": tax, "opening_stock": stock, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def stock(c, pid):
    return c.get(f"/api/products/{pid}").json()["stock_qty"]


def test_auth_required():
    from fastapi.testclient import TestClient
    from app.main import app
    assert TestClient(app).get("/api/products").status_code == 401


def test_sale_totals_tax_and_discount(client):
    a = make_product(client, "A", price=100, tax=10, stock=10)
    b = make_product(client, "B", price=50, tax=0, stock=10)
    r = client.post("/api/sales", json={
        "items": [{"product_id": a["id"], "qty": 2, "discount": 20}, {"product_id": b["id"], "qty": 1}],
        "discount": 23, "paid_amount": 300, "payment_method": "cash"})
    assert r.status_code == 200, r.text
    s = r.json()
    # nets: A 180, B 50 -> subtotal 230; bill disc 23 -> A share 18, B share 5
    # A taxable 162 tax 16.2 -> 178.2; B 45 -> total 223.2
    assert s["subtotal"] == 230
    assert s["tax_total"] == 16.2
    assert s["total"] == 223.2
    assert s["change_amount"] == 76.8
    assert s["invoice_no"].startswith("INV-")
    assert stock(client, a["id"]) == 8


def test_insufficient_stock_and_underpayment(client):
    p = make_product(client, "X", stock=1)
    r = client.post("/api/sales", json={"items": [{"product_id": p["id"], "qty": 2}], "paid_amount": 100})
    assert r.status_code == 400 and "Insufficient" in r.json()["detail"]
    r = client.post("/api/sales", json={"items": [{"product_id": p["id"], "qty": 1}], "paid_amount": 5})
    assert r.status_code == 400
    assert stock(client, p["id"]) == 1  # nothing committed


def test_returns_partial_then_full(client):
    p = make_product(client, "R", price=10, stock=5)
    s = client.post("/api/sales", json={"items": [{"product_id": p["id"], "qty": 3}],
                                        "discount": 1, "paid_amount": 29}).json()
    line = s["items"][0]["id"]  # line total 29 -> 9.67/unit
    r1 = client.post("/api/returns", json={"sale_id": s["id"], "items": [{"sale_item_id": line, "qty": 1}]}).json()
    assert r1["refund_total"] == 9.67
    assert client.get(f"/api/sales/{s['id']}").json()["status"] == "partially_returned"
    # too many
    bad = client.post("/api/returns", json={"sale_id": s["id"], "items": [{"sale_item_id": line, "qty": 3}]})
    assert bad.status_code == 400
    r2 = client.post("/api/returns", json={"sale_id": s["id"],
                                           "items": [{"sale_item_id": line, "qty": 2, "restock": False}]}).json()
    assert r2["refund_total"] == 19.33  # exact remainder, no rounding drift
    sale = client.get(f"/api/sales/{s['id']}").json()
    assert sale["status"] == "returned" and sale["returned_total"] == 29
    assert stock(client, p["id"]) == 3  # 5 - 3 + 1 restocked (2 damaged, not restocked)


def test_purchase_weighted_cost(client):
    p = make_product(client, "C", cost=10, stock=10)
    sup = client.post("/api/suppliers", json={"name": "ACME"}).json()
    r = client.post("/api/purchases", json={"supplier_id": sup["id"], "items": [
        {"product_id": p["id"], "qty": 10, "unit_cost": 20, "tax_rate": 5, "update_sell_price": 30}]})
    assert r.status_code == 200, r.text
    assert r.json()["total"] == 210
    prod = client.get(f"/api/products/{p['id']}").json()
    assert prod["stock_qty"] == 20 and prod["cost_price"] == 15 and prod["sell_price"] == 30


def test_inventory_audit(client):
    p1 = make_product(client, "S1", cost=2, stock=10, category="Snacks")
    p2 = make_product(client, "S2", cost=3, stock=5, category="Snacks")
    make_product(client, "D1", stock=1, category="Drinks")
    audit = client.post("/api/inventory/audits", json={"category": "Snacks"}).json()
    assert audit["total_items"] == 2
    items = {i["product_id"]: i for i in audit["items"]}
    # a sale happens while counting
    client.post("/api/sales", json={"items": [{"product_id": p1["id"], "qty": 1}], "paid_amount": 10})
    a = client.put(f"/api/inventory/audits/{audit['id']}/counts", json={"counts": [
        {"item_id": items[p1["id"]]["id"], "counted_qty": 8, "note": "broken"},
    ]}).json()
    assert a["counted_items"] == 1 and a["variance_value"] == -4
    done = client.post(f"/api/inventory/audits/{audit['id']}/complete").json()
    assert done["status"] == "completed"
    assert stock(client, p1["id"]) == 7   # 10 -1 sold -2 variance
    assert stock(client, p2["id"]) == 5   # not counted -> untouched
    mv = client.get("/api/inventory/movements", params={"movement_type": "audit_adjustment"}).json()
    assert len(mv) == 1 and mv[0]["change_qty"] == -2
    assert client.post(f"/api/inventory/audits/{audit['id']}/complete").status_code == 400


def test_cashier_permissions(client):
    client.post("/api/users", json={"username": "cash1", "password": "pass1", "role": "cashier"})
    from fastapi.testclient import TestClient
    from app.main import app
    c2 = TestClient(app)
    tok = c2.post("/api/auth/login", json={"username": "cash1", "password": "pass1"}).json()["access_token"]
    c2.headers["Authorization"] = f"Bearer {tok}"
    assert c2.post("/api/products", json={"sku": "Z", "name": "Z"}).status_code == 403
    assert c2.post("/api/inventory/audits", json={}).status_code == 403
    assert c2.get("/api/products").status_code == 200


def test_reports(client):
    p = make_product(client, "Q", price=10, cost=4, stock=10)
    s = client.post("/api/sales", json={"items": [{"product_id": p["id"], "qty": 5}], "paid_amount": 50}).json()
    client.post("/api/returns", json={"sale_id": s["id"], "items": [{"sale_item_id": s["items"][0]["id"], "qty": 1}]})
    rep = client.get("/api/reports/summary").json()
    assert rep["gross_sales"] == 50 and rep["returns"] == 10 and rep["net_sales"] == 40
    assert rep["cogs"] == 16 and rep["gross_profit"] == 24
    assert client.get("/api/reports/daily?days=7").json()[-1]["net"] == 40
    assert client.get("/api/reports/top-products").json()[0]["qty"] == 4
