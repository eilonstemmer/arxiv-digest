from __future__ import annotations

import importlib

import pymupdf
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def mod(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "admin-pass-123")
    monkeypatch.setenv("PAYMENTS", "fake")
    import app.main
    return importlib.reload(app.main)


def client(mod):
    c = TestClient(mod.app)
    c.__enter__()  # run startup
    return c


def reg(c, email, code=None, role="student"):
    r = c.post("/api/register", json={"email": email, "name": "בודק", "password": "password1",
                                      "code": code, "role": role})
    assert r.status_code == 200, r.text
    return r.json()


def pay(c, body):
    r = c.post("/api/checkout", json=body)
    assert r.status_code == 200, r.text
    oid = r.json()["order_id"]
    assert c.post(f"/api/pay/fake/{oid}").status_code == 200
    return r.json()


def test_seed_and_public_catalogue(mod):
    c = client(mod)
    ps = c.get("/api/products?kind=booklet").json()
    assert len(ps) == 8 and not any(p["access"] for p in ps)
    assert c.get(f"/api/cover/{ps[0]['id']}").status_code == 200
    assert c.get(f"/api/view/{ps[0]['id']}/1").status_code == 401  # not logged in
    assert c.get("/api/videos").json()["videos"][0]["youtube_id"] is None


def test_buy_single_booklet_gives_access_to_that_one_only(mod):
    c = client(mod)
    reg(c, "a@example.com")
    ps = c.get("/api/products?kind=booklet").json()
    assert c.get(f"/api/view/{ps[0]['id']}/1").status_code == 403
    pay(c, {"kind": "digital", "product_id": ps[0]["id"]})
    r = c.get(f"/api/view/{ps[0]['id']}/1")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert "no-store" in r.headers["cache-control"]
    assert c.get(f"/api/view/{ps[1]['id']}/1").status_code == 403
    assert c.post("/api/checkout", json={"kind": "digital", "product_id": ps[0]["id"]}).status_code == 400


def test_subscription_seats_cap_and_teacher_area(mod):
    c = client(mod)
    reg(c, "coord@example.com")
    assert c.post("/api/checkout", json={"kind": "subscription", "seats": 2, "school_name": "x"}).status_code == 400
    out = pay(c, {"kind": "subscription", "seats": 3, "school_name": "בית ספר"})
    assert out["amount"] == 300
    me = c.get("/api/me").json()
    assert me["user"]["role"] == "coordinator" and me["school"]["seats"] == 3 and me["school"]["used"] == 1
    code = me["school"]["code"]
    teacher_items = c.get("/api/products?kind=teacher").json()
    assert all(p["access"] for p in teacher_items)

    s = TestClient(mod.app)
    reg(s, "s1@example.com", code)
    assert all(p["access"] for p in s.get("/api/products?kind=booklet").json())
    assert not any(p["access"] for p in s.get("/api/products?kind=teacher").json())  # students: no teacher area
    assert s.get("/api/videos").json()["access"]
    t = TestClient(mod.app)
    reg(t, "t1@example.com", me["school"]["teacher_code"])
    assert all(p["access"] for p in t.get("/api/products?kind=teacher").json())
    full = TestClient(mod.app).post("/api/register", json={"email": "s2@example.com", "name": "xx",
                                                          "password": "password1", "code": code})
    assert full.status_code == 400  # 3 of 3 seats used

    pay(c, {"kind": "seats", "seats": 2})
    assert c.get("/api/me").json()["school"]["seats"] == 5
    reg(TestClient(mod.app), "s2@example.com", code)


def test_one_session_per_account(mod):
    c1 = client(mod)
    reg(c1, "a@example.com")
    c2 = TestClient(mod.app)
    assert c2.post("/api/login", json={"email": "a@example.com", "password": "password1"}).status_code == 200
    assert c1.get("/api/me").json()["user"] is None
    assert c2.get("/api/me").json()["user"]["email"] == "a@example.com"


def test_print_order_and_admin(mod):
    c = client(mod)
    reg(c, "buyer@example.com")
    pid = c.get("/api/products").json()[0]["id"]
    ship = {"name": "ישראל ישראלי", "phone": "0500000000", "address": "הרצל 1", "city": "ירושלים"}
    assert pay(c, {"kind": "print", "product_id": pid, "qty": 2, "shipping": ship})["amount"] == 120
    assert c.get("/api/admin/orders").status_code == 403

    a = TestClient(mod.app)
    assert a.post("/api/login", json={"email": "admin@example.com", "password": "admin-pass-123"}).status_code == 200
    orders = a.get("/api/admin/orders?kind=print").json()
    assert len(orders) == 1 and orders[0]["payload"]["shipping"]["city"] == "ירושלים"
    a.patch(f"/api/admin/orders/{orders[0]['id']}", json={"status": "shipped"})
    assert a.get("/api/admin/overview").json()["print_open"] == 0

    doc = pymupdf.open()
    for i in range(2):
        doc.new_page().insert_text((72, 72), f"page {i + 1}")
    r = a.post("/api/admin/products", data={"title": "Test", "price": "30", "print_price": "",
                                            "published": "true"},
               files={"file": ("t.pdf", doc.tobytes(), "application/pdf")})
    assert r.status_code == 200
    new = a.get(f"/api/products/{r.json()['id']}").json()
    assert new["pages"] == 2 and new["print_price"] is None and new["access"]
    a.put("/api/admin/settings", json={"seat_price": 120})
    assert c.get("/api/settings").json()["seat_price"] == 120


def test_signup_cannot_become_admin(mod):
    c = client(mod)
    r = c.post("/api/register", json={"email": "admin@example.com", "name": "xx", "password": "password1"})
    assert r.status_code == 409  # admin already exists from env
    reg(c, "x@example.com")
    assert c.get("/api/admin/users").status_code == 403


def test_fake_pay_off_by_default(mod, monkeypatch):
    monkeypatch.delenv("PAYMENTS")
    import app.main
    m = importlib.reload(app.main)
    c = client(m)
    reg(c, "nopay@example.com")
    oid = c.post("/api/checkout", json={"kind": "digital", "product_id": 1}).json()["redirect"].split("=")[1]
    assert c.post(f"/api/pay/fake/{oid}").status_code == 404


def test_admin_password_follows_env(mod, monkeypatch):
    client(mod)  # creates admin with admin-pass-123
    monkeypatch.setenv("ADMIN_PASSWORD", "new-pass-456")
    import app.main
    c = client(importlib.reload(app.main))
    assert c.post("/api/login", json={"email": "admin@example.com", "password": "new-pass-456"}).status_code == 200
    assert c.post("/api/login", json={"email": "admin@example.com", "password": "admin-pass-123"}).status_code == 401


def test_fake_teacher_with_student_code_gets_student_role(mod):
    c = client(mod)
    me = reg(c, "x@example.com", "MEIR-DEMO", role="teacher")
    assert me["user"]["role"] == "student"
    assert reg(TestClient(mod.app), "y@example.com", "MEIR-T-DEMO")["user"]["role"] == "teacher"


def test_login_rate_limit_and_headers(mod):
    c = client(mod)
    reg(c, "rl@example.com")
    bad = {"email": "rl@example.com", "password": "wrong-pass"}
    assert [c.post("/api/login", json=bad).status_code for _ in range(6)] == [401] * 5 + [429]
    r = c.get("/index.html")
    assert r.headers["x-frame-options"] == "SAMEORIGIN" and "frame-ancestors 'self'" in r.headers["content-security-policy"]


def test_password_reset(mod):
    from app import mail
    mail.OUTBOX.clear()
    c = client(mod)
    reg(c, "forgot@example.com")
    assert c.post("/api/forgot", json={"email": "nobody@example.com"}).status_code == 200  # no leak
    assert mail.OUTBOX == []
    assert c.post("/api/forgot", json={"email": "forgot@example.com"}).status_code == 200
    link = mail.OUTBOX[-1]["text"].split("reset.html?t=")[1].split()[0]
    assert c.post("/api/reset", json={"token": "x" * 40, "password": "newpassword"}).status_code == 400
    r = c.post("/api/reset", json={"token": link, "password": "newpassword"})
    assert r.status_code == 200 and r.json()["user"]["email"] == "forgot@example.com"
    assert c.post("/api/reset", json={"token": link, "password": "another-pass"}).status_code == 400  # one use
    d = TestClient(mod.app)
    assert d.post("/api/login", json={"email": "forgot@example.com", "password": "password1"}).status_code == 401
    assert d.post("/api/login", json={"email": "forgot@example.com", "password": "newpassword"}).status_code == 200


def test_admin_delete_product(mod):
    c = client(mod)
    assert c.post("/api/login", json={"email": "admin@example.com", "password": "admin-pass-123"}).status_code == 200
    pid = c.get("/api/products").json()[0]["id"]
    u = TestClient(mod.app)
    reg(u, "buyer-del@example.com")
    assert u.delete(f"/api/admin/products/{pid}").status_code == 403  # not admin
    assert c.delete(f"/api/admin/products/{pid}").status_code == 200
    assert all(p["id"] != pid for p in c.get("/api/admin/products").json())
    assert c.get(f"/api/cover/{pid}").status_code == 404
    assert c.delete(f"/api/admin/products/{pid}").status_code == 404


def test_coupons(mod):
    a = client(mod)
    assert a.post("/api/login", json={"email": "admin@example.com", "password": "admin-pass-123"}).status_code == 200
    u = TestClient(mod.app)
    reg(u, "coupon@example.com")
    assert u.post("/api/admin/coupons", json={"value": 10}).status_code == 403  # not admin
    codes = a.post("/api/admin/coupons", json={"prefix": "purim", "count": 3, "kind": "percent", "value": 50,
                                               "applies": "digital", "max_uses": 1}).json()["codes"]
    assert len(set(codes)) == 3 and all(c.startswith("PURIM-") for c in codes)
    assert a.post("/api/admin/coupons", json={"code": "free100", "kind": "percent", "value": 100}).status_code == 200
    assert a.post("/api/admin/coupons", json={"code": "FREE100", "value": 5}).status_code == 400  # duplicate
    assert a.post("/api/admin/coupons", json={"code": "OLD", "value": 5, "expires": "2020-01-01"}).status_code == 200
    assert a.post("/api/admin/coupons", json={"value": 150}).status_code == 400  # >100%

    ps = u.get("/api/products?kind=booklet").json()
    o = u.post("/api/checkout", json={"kind": "digital", "product_id": ps[0]["id"]}).json()
    price = o["amount"]
    r = u.post(f"/api/orders/{o['order_id']}/coupon", json={"code": codes[0].lower()})
    assert r.status_code == 200 and r.json()["amount"] == price - price * 50 // 100 and r.json()["discount"] > 0
    assert u.post(f"/api/pay/free/{o['order_id']}").status_code == 400  # still costs money
    assert u.delete(f"/api/orders/{o['order_id']}/coupon").json()["amount"] == price  # remove restores
    u.post(f"/api/orders/{o['order_id']}/coupon", json={"code": codes[0]})
    assert u.post(f"/api/pay/fake/{o['order_id']}").status_code == 200
    # single-use coupon is now spent
    o2 = u.post("/api/checkout", json={"kind": "digital", "product_id": ps[1]["id"]}).json()
    assert u.post(f"/api/orders/{o2['order_id']}/coupon", json={"code": codes[0]}).status_code == 400
    assert u.post(f"/api/orders/{o2['order_id']}/coupon", json={"code": "OLD"}).status_code == 400  # expired
    assert u.post(f"/api/orders/{o2['order_id']}/coupon", json={"code": "NOPE"}).status_code == 400
    # wrong purchase type
    p = u.post("/api/checkout", json={"kind": "print", "product_id": ps[1]["id"], "qty": 1, "shipping": {
        "name": "aa bb", "phone": "0501234567", "address": "הרצל 1", "city": "חיפה"}}).json()
    assert u.post(f"/api/orders/{p['order_id']}/coupon", json={"code": codes[1]}).status_code == 400
    # 100% coupon: confirm without payment, even with demo payments off
    mod.PAYMENTS = "off"
    assert u.post(f"/api/orders/{o2['order_id']}/coupon", json={"code": "FREE100"}).json()["amount"] == 0
    assert u.post(f"/api/pay/free/{o2['order_id']}").status_code == 200
    assert u.get(f"/api/products/{ps[1]['id']}").json()["access"]
    used = {c["code"]: c["used"] for c in a.get("/api/admin/coupons").json()}
    assert used[codes[0]] == 1 and used["FREE100"] == 1
    assert u.get(f"/api/orders/{o2['order_id']}").json()["payment_frame"] is None  # no frame without provider
