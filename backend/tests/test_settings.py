from fastapi.testclient import TestClient

from app.main import app


def test_public_settings_and_setup_wizard(client):
    pub = TestClient(app).get("/api/settings/public").json()  # no login needed
    assert pub["shop_name"] == "My Shop" and pub["setup_complete"] is False

    r = client.post("/api/settings/setup", json={"shop_name": "Corner Store", "currency": "Rs ", "admin_password": "s3cret!"})
    assert r.status_code == 200 and r.json()["setup_complete"] is True
    assert client.post("/api/settings/setup", json={"shop_name": "x", "currency": "x", "admin_password": "zzzzzz"}).status_code == 400
    # new admin password is active, default one is not
    c = TestClient(app)
    assert c.post("/api/auth/login", json={"username": "admin", "password": "admin123"}).status_code == 401
    assert c.post("/api/auth/login", json={"username": "admin", "password": "s3cret!"}).status_code == 200
    assert c.get("/api/settings/public").json()["currency"] == "Rs "


def test_update_settings_and_negative_stock(client):
    r = client.put("/api/settings", json={"shop_name": "Shop 2", "receipt_footer": "Come again", "allow_negative_stock": True})
    assert r.json()["shop_name"] == "Shop 2" and r.json()["allow_negative_stock"] is True
    p = client.post("/api/products", json={"sku": "N1", "name": "N", "sell_price": 1}).json()
    sale = client.post("/api/sales", json={"items": [{"product_id": p["id"], "qty": 2}], "paid_amount": 2})
    assert sale.status_code == 200
    assert client.get(f"/api/products/{p['id']}").json()["stock_qty"] == -2
    client.put("/api/settings", json={"allow_negative_stock": False})
    assert client.post("/api/sales", json={"items": [{"product_id": p["id"], "qty": 1}], "paid_amount": 1}).status_code == 400


def test_settings_admin_only(client):
    client.post("/api/users", json={"username": "mgr1", "password": "pass1", "role": "manager"})
    c = TestClient(app)
    tok = c.post("/api/auth/login", json={"username": "mgr1", "password": "pass1"}).json()["access_token"]
    c.headers["Authorization"] = f"Bearer {tok}"
    assert c.put("/api/settings", json={"shop_name": "hack"}).status_code == 403


def test_backup(client):
    r = client.post("/api/settings/backups")
    assert r.status_code == 200, r.text
    name = r.json()["name"]
    assert any(b["name"] == name for b in client.get("/api/settings/backups").json()["backups"])
    dl = client.get(f"/api/settings/backups/{name}")
    assert dl.status_code == 200 and dl.content[:15] == b"SQLite format 3"
    assert client.get("/api/settings/backups/..%5Csecret.key").status_code in (400, 404)
