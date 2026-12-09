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


SHIP = {"name": "aa bb", "phone": "0501234567", "address": "הרצל 1", "city": "חיפה"}


def admin(c):
    a = TestClient(c.app)
    assert a.post("/api/login", json={"email": "admin@example.com", "password": "admin-pass-123"}).status_code == 200
    return a


def pay(c, body):
    """Checkout, report the bank transfer, admin confirms it."""
    r = c.post("/api/checkout", json=body)
    assert r.status_code == 200, r.text
    oid = r.json()["order_id"]
    assert c.post(f"/api/orders/{oid}/transferred").json()["status"] == "awaiting"
    assert admin(c).post(f"/api/admin/orders/{oid}/confirm").status_code == 200
    return r.json()


def test_seed_and_public_catalogue(mod):
    c = client(mod)
    ps = c.get("/api/products?kind=booklet").json()
    assert len(ps) == 8 and not any(p["access"] for p in ps)
    assert c.get(f"/api/cover/{ps[0]['id']}").status_code == 200
    assert c.get(f"/api/view/{ps[0]['id']}/1").status_code == 401  # not logged in
    assert c.get("/api/videos").json()["videos"][0]["youtube_id"] is None


def test_print_order_gives_digital_copy_after_admin_confirms(mod):
    c = client(mod)
    reg(c, "a@example.com")
    ps = [p for p in c.get("/api/products?kind=booklet").json() if p["print_price"] is not None]
    assert c.post("/api/checkout", json={"kind": "digital", "product_id": ps[0]["id"]}).status_code == 400  # no digital sales
    o = c.post("/api/checkout", json={"kind": "print", "product_id": ps[0]["id"], "qty": 80, "shipping": SHIP}).json()
    assert o["amount"] == ps[0]["print_price"] * 80
    c.post(f"/api/orders/{o['order_id']}/transferred")
    assert c.get(f"/api/view/{ps[0]['id']}/1").status_code == 403  # not until the admin confirms
    assert c.get("/api/me/purchases").json()[0]["status"] == "awaiting"
    a = admin(c)
    assert c.post(f"/api/admin/orders/{o['order_id']}/confirm").status_code == 403  # buyer can't confirm
    assert a.post(f"/api/admin/orders/{o['order_id']}/confirm").status_code == 200
    r = c.get(f"/api/view/{ps[0]['id']}/1")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert "no-store" in r.headers["cache-control"]
    assert c.get(f"/api/view/{ps[1]['id']}/1").status_code == 403
    assert [x["status"] for x in a.get("/api/admin/orders?kind=print").json()] == ["paid"]  # now in the shipping list


def test_bank_details_and_reject(mod):
    c = client(mod)
    reg(c, "bank@example.com")
    a = admin(c)
    assert c.put("/api/admin/settings", json={"bank_account": "1"}).status_code == 403
    a.put("/api/admin/settings", json={"bank_holder": "מאיר", "bank_name": "לאומי (10)", "bank_branch": "800", "bank_account": "12345"})
    o = c.post("/api/checkout", json={"kind": "subscription", "seats": 3, "school_name": "x y"}).json()
    got = c.get(f"/api/orders/{o['order_id']}").json()
    assert got["bank"]["bank_account"] == "12345" and got["bank"]["bank_holder"] == "מאיר"
    c.post(f"/api/orders/{o['order_id']}/transferred")
    assert a.get("/api/admin/overview").json()["awaiting"] == 1
    assert a.post(f"/api/admin/orders/{o['order_id']}/reject").status_code == 200
    assert c.get(f"/api/orders/{o['order_id']}").json()["status"] == "pending"
    assert c.get("/api/me").json()["school"] is None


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
                                               "applies": "print", "max_uses": 1}).json()["codes"]
    assert len(set(codes)) == 3 and all(c.startswith("PURIM-") for c in codes)
    assert a.post("/api/admin/coupons", json={"code": "free100", "kind": "percent", "value": 100}).status_code == 200
    assert a.post("/api/admin/coupons", json={"code": "FREE100", "value": 5}).status_code == 400  # duplicate
    assert a.post("/api/admin/coupons", json={"code": "OLD", "value": 5, "expires": "2020-01-01"}).status_code == 200
    assert a.post("/api/admin/coupons", json={"value": 150}).status_code == 400  # >100%

    ps = u.get("/api/products?kind=booklet").json()
    ps = [p for p in ps if p["print_price"] is not None]
    o = u.post("/api/checkout", json={"kind": "print", "product_id": ps[0]["id"], "qty": 1, "shipping": SHIP}).json()
    price = o["amount"]
    r = u.post(f"/api/orders/{o['order_id']}/coupon", json={"code": codes[0].lower()})
    assert r.status_code == 200 and r.json()["amount"] == price - price * 50 // 100 and r.json()["discount"] > 0
    assert u.post(f"/api/pay/free/{o['order_id']}").status_code == 400  # still costs money
    assert u.delete(f"/api/orders/{o['order_id']}/coupon").json()["amount"] == price  # remove restores
    u.post(f"/api/orders/{o['order_id']}/coupon", json={"code": codes[0]})
    u.post(f"/api/orders/{o['order_id']}/transferred")
    assert a.post(f"/api/admin/orders/{o['order_id']}/confirm").status_code == 200
    # single-use coupon is now spent
    o2 = u.post("/api/checkout", json={"kind": "print", "product_id": ps[1]["id"], "qty": 1, "shipping": SHIP}).json()
    assert u.post(f"/api/orders/{o2['order_id']}/coupon", json={"code": codes[0]}).status_code == 400
    assert u.post(f"/api/orders/{o2['order_id']}/coupon", json={"code": "OLD"}).status_code == 400  # expired
    assert u.post(f"/api/orders/{o2['order_id']}/coupon", json={"code": "NOPE"}).status_code == 400
    # wrong purchase type
    p = u.post("/api/checkout", json={"kind": "subscription", "seats": 3, "school_name": "x y"}).json()
    assert u.post(f"/api/orders/{p['order_id']}/coupon", json={"code": codes[1]}).status_code == 400
    # 100% coupon: confirm without payment
    assert u.post(f"/api/orders/{o2['order_id']}/coupon", json={"code": "FREE100"}).json()["amount"] == 0
    assert u.post(f"/api/pay/free/{o2['order_id']}").status_code == 200
    assert u.get(f"/api/products/{ps[1]['id']}").json()["access"]
    used = {c["code"]: c["used"] for c in a.get("/api/admin/coupons").json()}
    assert used[codes[0]] == 1 and used["FREE100"] == 1


def login(c, email, pw="password1"):
    assert c.post("/api/login", json={"email": email, "password": pw}).status_code == 200


def test_account_settings(mod):
    c = client(mod)
    reg(c, "me@example.com")
    assert c.patch("/api/me", json={"name": "שם חדש"}).json()["user"]["name"] == "שם חדש"
    assert c.patch("/api/me", json={"email": "new@example.com"}).status_code == 400  # needs password
    assert c.patch("/api/me", json={"email": "new@example.com", "current_password": "password1"}).json()["user"]["email"] == "new@example.com"
    assert c.post("/api/me/password", json={"current_password": "wrong-pass", "new_password": "newpass123"}).status_code == 400
    assert c.post("/api/me/password", json={"current_password": "password1", "new_password": "newpass123"}).status_code == 200
    login(TestClient(mod.app), "new@example.com", "newpass123")
    login(c, "new@example.com", "newpass123")
    # join the demo school after signup, then leave
    assert c.post("/api/me/join", json={"code": "meir-demo"}).json()["user"]["role"] == "student"
    assert c.post("/api/me/join", json={"code": "MEIR-DEMO"}).status_code == 400  # already in
    assert c.post("/api/me/leave").json()["user"]["role"] == "member"
    assert c.post("/api/me/join", json={"code": "MEIR-T-DEMO"}).json()["user"]["role"] == "teacher"
    c.post("/api/me/leave")
    pay(c, {"kind": "print", "product_id": next(p["id"] for p in c.get("/api/products").json() if p["print_price"]), "shipping": SHIP})
    assert len(c.get("/api/me/purchases").json()) == 1


def test_coordinator_settings_and_cancel(mod):
    co = client(mod)
    reg(co, "co@example.com")
    pay(co, {"kind": "subscription", "seats": 3, "school_name": "בית ספר"})
    old = co.get("/api/me").json()["school"]
    s = TestClient(mod.app)
    reg(s, "st@example.com", old["code"])
    members = co.get("/api/school/members").json()
    assert {m["email"] for m in members} == {"co@example.com", "st@example.com"}
    assert s.get("/api/school/members").status_code == 403  # students can't manage
    sid = next(m["id"] for m in members if m["email"] == "st@example.com")
    assert co.delete(f"/api/school/members/{sid}").status_code == 200
    assert co.get("/api/me").json()["school"]["used"] == 1
    new = co.post("/api/school/codes").json()["school"]
    assert new["code"] != old["code"] and new["teacher_code"] != old["teacher_code"]
    assert TestClient(mod.app).post("/api/register", json={"email": "x9@example.com", "name": "xx", "password": "password1",
                                                           "code": old["code"]}).status_code == 400  # old code dead
    assert co.post("/api/me/leave").status_code == 400  # coordinator can't just leave
    assert co.post("/api/school/cancel", json={"password": "wrong"}).status_code == 400
    me = co.post("/api/school/cancel", json={"password": "password1"}).json()
    assert me["school"] is None and me["user"]["role"] == "member"


def test_delete_account(mod):
    c = client(mod)
    reg(c, "bye@example.com")
    pay(c, {"kind": "print", "product_id": 1, "qty": 1, "shipping": {"name": "aa bb", "phone": "0501234567",
                                                                      "address": "הרצל 1", "city": "חיפה"}})
    assert c.request("DELETE", "/api/me", json={"password": "wrong"}).status_code == 400
    assert c.request("DELETE", "/api/me", json={"password": "password1"}).status_code == 200
    assert TestClient(mod.app).post("/api/login", json={"email": "bye@example.com", "password": "password1"}).status_code == 401
    a = TestClient(mod.app)
    login(a, "admin@example.com", "admin-pass-123")
    o = a.get("/api/admin/orders?kind=print").json()[0]
    assert o["payload"]["shipping"]["city"] == "חיפה"  # unshipped order keeps its address
    assert "bye@example.com" not in str(a.get("/api/admin/users").json())


def test_admin_delete_user_and_school(mod):
    a = client(mod)
    login(a, "admin@example.com", "admin-pass-123")
    u = TestClient(mod.app)
    reg(u, "spam@example.com", "MEIR-DEMO")
    uid = next(x["id"] for x in a.get("/api/admin/users").json() if x["email"] == "spam@example.com")
    sid = next(s["id"] for s in a.get("/api/admin/schools").json() if s["code"] == "MEIR-DEMO")
    assert a.delete(f"/api/admin/schools/{sid}").status_code == 200
    assert u.get("/api/me").json()["user"]["role"] == "member"
    assert a.delete(f"/api/admin/users/{uid}").status_code == 200
    assert all(x["email"] != "spam@example.com" for x in a.get("/api/admin/users").json())
    me = next(x["id"] for x in a.get("/api/admin/users").json() if x["email"] == "admin@example.com")
    assert a.delete(f"/api/admin/users/{me}").status_code == 400


def test_split_subscription_payment(mod):
    c = client(mod)
    reg(c, "split@example.com")
    a = admin(c)
    a.put("/api/admin/settings", json={"bank_account": "12345"})
    o = c.post("/api/checkout", json={"kind": "subscription", "seats": 10, "school_name": "בית ספר"}).json()
    oid = o["order_id"]
    sh = c.post(f"/api/orders/{oid}/split", json={"parts": 3}).json()["shares"]
    assert [s["amount"] for s in sh] == [334, 333, 333]  # 1000 split, remainder on the first part
    anon = TestClient(mod.app)  # payers need no account
    got = anon.get(f"/api/shares/{sh[1]['token']}").json()
    assert got["amount"] == 333 and got["parts"] == 3 and got["bank"]["bank_account"] == "12345"
    assert c.post(f"/api/orders/{oid}/transferred").status_code == 400  # split: pay per part
    for s in sh:
        assert anon.post(f"/api/shares/{s['token']}/transferred", json={"payer": "דנה"}).json()["status"] == "awaiting"
    assert c.post(f"/api/orders/{oid}/coupon", json={"code": "XYZW"}).status_code == 400  # locked once paying
    waiting = a.get("/api/admin/shares").json()
    assert len(waiting) == 3 and a.get("/api/admin/overview").json()["awaiting"] == 3
    a.post(f"/api/admin/shares/{waiting[0]['id']}/confirm")
    a.post(f"/api/admin/shares/{waiting[1]['id']}/reject")
    assert c.get("/api/me").json()["school"] is None  # not all parts paid
    assert c.get("/api/me/purchases").json()[0]["paid_parts"] == 1
    a.post(f"/api/admin/shares/{waiting[2]['id']}/confirm")
    anon.post(f"/api/shares/{sh[1]['token']}/transferred", json={"payer": "דנה"})
    assert a.post(f"/api/admin/shares/{waiting[1]['id']}/confirm").json()["left"] == 0
    me = c.get("/api/me").json()
    assert me["school"]["seats"] == 10 and me["user"]["role"] == "coordinator"
    assert anon.get("/api/shares/nope").status_code == 404
