"""חומרים מאירים: backend. FastAPI + SQLite. Serves the static site and the /api routes."""
from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field

from app import mail, render
from app.storage import Store

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("DATA_DIR", ROOT / "data"))
PAGES = DATA / "pages"  # used only when Blob storage is not configured
STORE: Store | None = None
BACKUP_HOURS = 6
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"
SESSION_DAYS = 30
PUBLIC_URL = os.environ.get("PUBLIC_URL", "http://localhost:8000").rstrip("/")  # links in emails
RESET_MINUTES = 60

SCHEMA = """
CREATE TABLE IF NOT EXISTS schools(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, code TEXT UNIQUE NOT NULL,
  seats INTEGER NOT NULL, expires TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL, pw TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'member', school_id INTEGER REFERENCES schools(id),
  active INTEGER NOT NULL DEFAULT 1, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS sessions(
  token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS products(
  id INTEGER PRIMARY KEY, title TEXT NOT NULL, subtitle TEXT NOT NULL DEFAULT '',
  kind TEXT NOT NULL DEFAULT 'booklet', grades TEXT NOT NULL DEFAULT '',
  price INTEGER NOT NULL DEFAULT 0, print_price INTEGER, color TEXT NOT NULL DEFAULT 'c1',
  pages INTEGER NOT NULL DEFAULT 0, published INTEGER NOT NULL DEFAULT 0,
  in_sub INTEGER NOT NULL DEFAULT 1, badge TEXT NOT NULL DEFAULT '',
  created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS purchases(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
  product_id INTEGER NOT NULL REFERENCES products(id), amount INTEGER NOT NULL,
  created TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(user_id, product_id));
CREATE TABLE IF NOT EXISTS orders(
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id),
  payload TEXT NOT NULL, amount INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
  created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS videos(
  id INTEGER PRIMARY KEY, title TEXT NOT NULL, youtube_id TEXT NOT NULL,
  minutes INTEGER NOT NULL DEFAULT 0, published INTEGER NOT NULL DEFAULT 1,
  created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS coupons(
  id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, kind TEXT NOT NULL DEFAULT 'percent',
  value INTEGER NOT NULL, applies TEXT NOT NULL DEFAULT 'all', max_uses INTEGER, used INTEGER NOT NULL DEFAULT 0,
  expires TEXT, active INTEGER NOT NULL DEFAULT 1, note TEXT NOT NULL DEFAULT '',
  created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS resets(
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS shares(
  id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  n INTEGER NOT NULL, amount INTEGER NOT NULL, token TEXT UNIQUE NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending', payer TEXT NOT NULL DEFAULT '');
"""
DEFAULT_SETTINGS = {"seat_price": "100", "min_seats": "3"}
# Bank-transfer details shown at checkout (text, set by the admin).
BANK_FIELDS = ("bank_holder", "bank_name", "bank_branch", "bank_account", "bank_note")


# ---------- database ----------

def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DATA / "app.db", timeout=10, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def db():  # FastAPI dependency: one connection per request
    con = connect()
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db() -> None:
    global STORE
    DATA.mkdir(parents=True, exist_ok=True)
    STORE = Store(PAGES)
    con = connect()
    # No WAL: App Service /home is a network share, where WAL is unsafe. One app instance only.
    con.execute("PRAGMA journal_mode = DELETE")
    con.executescript(SCHEMA)
    if "teacher_code" not in [r[1] for r in con.execute("PRAGMA table_info(schools)")]:
        con.execute("ALTER TABLE schools ADD COLUMN teacher_code TEXT")
    order_cols = [r[1] for r in con.execute("PRAGMA table_info(orders)")]
    for col, decl in (("base", "INTEGER"), ("coupon", "TEXT"), ("discount", "INTEGER NOT NULL DEFAULT 0")):
        if col not in order_cols:
            con.execute(f"ALTER TABLE orders ADD COLUMN {col} {decl}")
    for k, v in DEFAULT_SETTINGS.items() | {k: "" for k in BANK_FIELDS}.items():
        con.execute("INSERT OR IGNORE INTO settings VALUES (?, ?)", (k, v))
    con.commit()
    from app.seed import ensure_admin, seed_if_empty
    seed_if_empty(con, STORE)
    ensure_admin(con, hash_pw)
    for (sid,) in con.execute("SELECT id FROM schools WHERE teacher_code IS NULL").fetchall():
        con.execute("UPDATE schools SET teacher_code = ? WHERE id = ?", (new_code(con, "MEIR-T-"), sid))
    con.commit()
    con.close()


def setting(con: sqlite3.Connection, key: str) -> int:
    return int(con.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()[0])


def bank(con: sqlite3.Connection) -> dict[str, str]:
    return {k: con.execute("SELECT value FROM settings WHERE key = ?", (k,)).fetchone()[0] for k in BANK_FIELDS}


def today() -> str:
    return dt.date.today().isoformat()


# ---------- auth ----------

def hash_pw(pw: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + ":" + h.hex()


def check_pw(pw: str, stored: str) -> bool:
    salt, h = stored.split(":")
    test = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return hmac.compare_digest(test.hex(), h)


def start_session(con: sqlite3.Connection, resp: Response, user_id: int) -> None:
    # One active session per account: a new login signs out other devices (stops account sharing).
    con.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    token = secrets.token_urlsafe(32)
    exp = (dt.datetime.now(dt.UTC) + dt.timedelta(days=SESSION_DAYS)).isoformat()
    con.execute("INSERT INTO sessions VALUES (?, ?, ?)", (token, user_id, exp))
    resp.set_cookie("sid", token, max_age=SESSION_DAYS * 86400, httponly=True,
                    samesite="lax", secure=COOKIE_SECURE)


def current_user(request: Request, con: sqlite3.Connection = Depends(db)) -> sqlite3.Row | None:
    token = request.cookies.get("sid")
    if not token:
        return None
    return con.execute(
        """SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id
           WHERE s.token = ? AND s.expires > ? AND u.active = 1""",
        (token, dt.datetime.now(dt.UTC).isoformat()),
    ).fetchone()


def require_user(user: sqlite3.Row | None = Depends(current_user)) -> sqlite3.Row:
    if user is None:
        raise HTTPException(401, "יש להתחבר")
    return user


def require_admin(user: sqlite3.Row = Depends(require_user)) -> sqlite3.Row:
    if user["role"] != "admin":
        raise HTTPException(403, "אין הרשאה")
    return user


def school_of(con: sqlite3.Connection, user: sqlite3.Row | None) -> sqlite3.Row | None:
    if user is None or user["school_id"] is None:
        return None
    return con.execute("SELECT * FROM schools WHERE id = ?", (user["school_id"],)).fetchone()


def seats_used(con: sqlite3.Connection, school_id: int) -> int:
    return con.execute(
        "SELECT COUNT(*) FROM users WHERE school_id = ? AND active = 1", (school_id,)
    ).fetchone()[0]


def can_view(con: sqlite3.Connection, user: sqlite3.Row | None, p: sqlite3.Row) -> bool:
    if user is None:
        return False
    if user["role"] == "admin":
        return True
    if p["kind"] == "teacher" and user["role"] not in ("teacher", "coordinator"):
        return False
    if con.execute("SELECT 1 FROM purchases WHERE user_id = ? AND product_id = ?",
                   (user["id"], p["id"])).fetchone():
        return True
    school = school_of(con, user)
    return bool(p["in_sub"] and school and school["expires"] >= today())


def has_subscription(con: sqlite3.Connection, user: sqlite3.Row | None) -> bool:
    if user is None:
        return False
    if user["role"] == "admin":
        return True
    school = school_of(con, user)
    return bool(school and school["expires"] >= today())


# ---------- app ----------

def backup_db() -> None:
    """Copy the SQLite database to the private 'backups' Blob container (no-op without Blob)."""
    if STORE is None or STORE.blob is None:
        return
    src, tmp = connect(), sqlite3.connect(":memory:")
    src.backup(tmp)
    src.close()
    data = tmp.serialize()
    tmp.close()
    STORE.backup(f"app-{dt.date.today().isoformat()}.db", data)
    STORE.backup("app-latest.db", data)


async def backup_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(backup_db)
        except Exception as e:  # keep serving even if a backup fails
            print("backup failed:", type(e).__name__)
        await asyncio.sleep(BACKUP_HOURS * 3600)


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    task = asyncio.create_task(backup_loop())
    yield
    task.cancel()


app = FastAPI(title="חומרים מאירים", docs_url=None, redoc_url=None, lifespan=lifespan)

SECURITY_HEADERS = {
    "X-Frame-Options": "SAMEORIGIN",  # our own payment frame only; other sites cannot frame us
    "Content-Security-Policy": "frame-ancestors 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Strict-Transport-Security": "max-age=31536000",
}


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.update(SECURITY_HEADERS)
    return resp


class Register(BaseModel):
    email: EmailStr
    name: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=8, max_length=200)
    code: str | None = None  # school code: student code -> student, teacher code -> teacher


class Login(BaseModel):
    email: EmailStr
    password: str


def me_json(con: sqlite3.Connection, user: sqlite3.Row | None) -> dict[str, Any]:
    if user is None:
        return {"user": None}
    school = school_of(con, user)
    out: dict[str, Any] = {"user": {"id": user["id"], "name": user["name"], "email": user["email"],
                                    "role": user["role"]}, "school": None}
    if school:
        out["school"] = {"name": school["name"], "expires": school["expires"],
                         "active": school["expires"] >= today()}
        if user["role"] == "coordinator":
            out["school"].update(code=school["code"], teacher_code=school["teacher_code"], seats=school["seats"],
                                 used=seats_used(con, school["id"]))
    return out


@app.get("/api/me")
def me(con=Depends(db), user=Depends(current_user)):
    return me_json(con, user)


@app.post("/api/register")
def register(body: Register, resp: Response, con=Depends(db)):
    email = body.email.lower()
    if con.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        raise HTTPException(409, "כתובת הדוא״ל כבר רשומה")
    school_id = None
    role = "member"
    if body.code:
        code = body.code.strip().upper()
        school = con.execute("SELECT * FROM schools WHERE code = ? OR teacher_code = ?", (code, code)).fetchone()
        if not school or school["expires"] < today():
            raise HTTPException(400, "קוד בית ספר לא תקין או שפג תוקפו")
        if seats_used(con, school["id"]) >= school["seats"]:
            raise HTTPException(400, "כל המקומות במנוי תפוסים. יש לפנות לרכז בית הספר.")
        school_id = school["id"]
        role = "teacher" if code == school["teacher_code"] else "student"
    cur = con.execute("INSERT INTO users(email, name, pw, role, school_id) VALUES (?, ?, ?, ?, ?)",
                      (email, body.name.strip(), hash_pw(body.password), role, school_id))
    start_session(con, resp, cur.lastrowid)
    return me_json(con, con.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone())


FAILS: dict[str, list[float]] = {}  # in memory: fine for the single app instance
FAIL_WINDOW = 15 * 60


def too_many(key: str, limit: int) -> bool:
    now = time.time()
    FAILS[key] = [t for t in FAILS.get(key, []) if now - t < FAIL_WINDOW]
    return len(FAILS[key]) >= limit


@app.post("/api/login")
def login(body: Login, request: Request, resp: Response, con=Depends(db)):
    email = body.email.lower()
    keys = {"e:" + email: 5, "ip:" + (request.client.host if request.client else "?"): 20}
    if any(too_many(k, n) for k, n in keys.items()):
        raise HTTPException(429, "יותר מדי ניסיונות. נסו שוב בעוד 15 דקות.")
    user = con.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not user or not check_pw(body.password, user["pw"]):
        for k in keys:
            FAILS.setdefault(k, []).append(time.time())
        raise HTTPException(401, "דוא״ל או סיסמה שגויים")
    FAILS.pop("e:" + email, None)
    if not user["active"]:
        raise HTTPException(403, "החשבון מושהה")
    start_session(con, resp, user["id"])
    return me_json(con, user)


class Forgot(BaseModel):
    email: EmailStr


class Reset(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(min_length=8, max_length=200)


def sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@app.post("/api/forgot")
def forgot(body: Forgot, request: Request, con=Depends(db)):
    """Email a one-time reset link. Same answer whether or not the address exists."""
    email = body.email.lower()
    keys = {"f:" + email: 3, "fip:" + (request.client.host if request.client else "?"): 10}
    if any(too_many(k, n) for k, n in keys.items()):
        raise HTTPException(429, "יותר מדי בקשות. נסו שוב בעוד 15 דקות.")
    for k in keys:
        FAILS.setdefault(k, []).append(time.time())
    user = con.execute("SELECT * FROM users WHERE email = ? AND active = 1", (email,)).fetchone()
    if user:
        token = secrets.token_urlsafe(32)
        expires = (dt.datetime.now(dt.UTC) + dt.timedelta(minutes=RESET_MINUTES)).isoformat()
        con.execute("DELETE FROM resets WHERE user_id = ?", (user["id"],))
        con.execute("INSERT INTO resets VALUES (?, ?, ?)", (sha(token), user["id"], expires))
        con.commit()
        mail.send(email, "איפוס סיסמה · חומרים מאירים",
                  f"שלום {user['name']},\n\nלבחירת סיסמה חדשה לחצו על הקישור (בתוקף לשעה):\n"
                  f"{PUBLIC_URL}/reset.html?t={token}\n\nאם לא ביקשתם איפוס, אפשר להתעלם מההודעה.\n\nחומרים מאירים")
    return {"ok": True}


@app.post("/api/reset")
def reset(body: Reset, resp: Response, con=Depends(db)):
    row = con.execute("SELECT * FROM resets WHERE token_hash = ?", (sha(body.token),)).fetchone()
    if not row or row["expires"] < dt.datetime.now(dt.UTC).isoformat():
        raise HTTPException(400, "הקישור לא תקין או שפג תוקפו. בקשו קישור חדש.")
    uid = row["user_id"]
    con.execute("UPDATE users SET pw = ? WHERE id = ?", (hash_pw(body.password), uid))
    con.execute("DELETE FROM resets WHERE user_id = ?", (uid,))
    con.execute("DELETE FROM sessions WHERE user_id = ?", (uid,))  # log out everywhere
    user = con.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if not user["active"]:
        raise HTTPException(403, "החשבון מושהה")
    FAILS.pop("e:" + user["email"], None)
    start_session(con, resp, uid)
    return me_json(con, user)


@app.post("/api/logout")
def logout(request: Request, resp: Response, con=Depends(db)):
    con.execute("DELETE FROM sessions WHERE token = ?", (request.cookies.get("sid", ""),))
    resp.delete_cookie("sid")
    return {"ok": True}


# ---------- account settings ----------

class ProfileIn(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=80)
    email: EmailStr | None = None
    current_password: str | None = None  # required to change the email


class PasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=200)


class ConfirmIn(BaseModel):
    password: str


class CodeIn(BaseModel):
    code: str = Field(min_length=3, max_length=40)


def check_password(user: sqlite3.Row, pw: str | None) -> None:
    if not pw or not check_pw(pw, user["pw"]):
        raise HTTPException(400, "הסיסמה הנוכחית שגויה")


def reload_user(con: sqlite3.Connection, uid: int) -> sqlite3.Row:
    return con.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()


def require_coordinator(user: sqlite3.Row = Depends(require_user), con=Depends(db)) -> sqlite3.Row:
    if user["role"] != "coordinator" or user["school_id"] is None:
        raise HTTPException(403, "רק רכז המנוי יכול לבצע פעולה זו")
    return user


@app.patch("/api/me")
def update_me(body: ProfileIn, con=Depends(db), user=Depends(require_user)):
    if body.name is not None:
        con.execute("UPDATE users SET name = ? WHERE id = ?", (body.name.strip(), user["id"]))
    if body.email is not None and body.email.lower() != user["email"]:
        check_password(user, body.current_password)
        email = body.email.lower()
        if con.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            raise HTTPException(409, "כתובת הדוא״ל כבר רשומה")
        con.execute("UPDATE users SET email = ? WHERE id = ?", (email, user["id"]))
    return me_json(con, reload_user(con, user["id"]))


@app.post("/api/me/password")
def change_password(body: PasswordIn, request: Request, resp: Response, con=Depends(db), user=Depends(require_user)):
    check_password(user, body.current_password)
    con.execute("UPDATE users SET pw = ? WHERE id = ?", (hash_pw(body.new_password), user["id"]))
    con.execute("DELETE FROM resets WHERE user_id = ?", (user["id"],))
    start_session(con, resp, user["id"])  # new session; any other device is logged out
    return {"ok": True}


@app.get("/api/me/purchases")
def my_purchases(con=Depends(db), user=Depends(require_user)):
    orders = con.execute(
        """SELECT o.*, (SELECT COUNT(*) FROM shares s WHERE s.order_id = o.id) AS parts,
                  (SELECT COUNT(*) FROM shares s WHERE s.order_id = o.id AND s.status = 'paid') AS paid_parts
           FROM orders o WHERE o.user_id = ?
             AND (o.status != 'pending' OR EXISTS (SELECT 1 FROM shares s WHERE s.order_id = o.id))
           ORDER BY o.id DESC""", (user["id"],)).fetchall()
    return [{"id": o["id"], "kind": o["kind"], "status": o["status"], "amount": o["amount"],
             "parts": o["parts"], "paid_parts": o["paid_parts"],
             "coupon": o["coupon"], "created": o["created"], "payload": json.loads(o["payload"])} for o in orders]


@app.post("/api/me/join")
def join_school(body: CodeIn, con=Depends(db), user=Depends(require_user)):
    """Join a school subscription after signup, with the student or teacher code."""
    if user["school_id"] is not None:
        raise HTTPException(400, "החשבון כבר משויך למנוי")
    if user["role"] == "admin":
        raise HTTPException(400, "חשבון ניהול לא מצטרף למנוי")
    code = body.code.strip().upper()
    school = con.execute("SELECT * FROM schools WHERE code = ? OR teacher_code = ?", (code, code)).fetchone()
    if not school or school["expires"] < today():
        raise HTTPException(400, "קוד בית ספר לא תקין או שפג תוקפו")
    if seats_used(con, school["id"]) >= school["seats"]:
        raise HTTPException(400, "כל המקומות במנוי תפוסים. יש לפנות לרכז בית הספר.")
    role = "teacher" if code == school["teacher_code"] else "student"
    con.execute("UPDATE users SET school_id = ?, role = ? WHERE id = ?", (school["id"], role, user["id"]))
    return me_json(con, reload_user(con, user["id"]))


@app.post("/api/me/leave")
def leave_school(con=Depends(db), user=Depends(require_user)):
    if user["school_id"] is None:
        raise HTTPException(400, "החשבון לא משויך למנוי")
    if user["role"] == "coordinator":
        raise HTTPException(400, "רכז המנוי לא יכול לעזוב. אפשר לבטל את המנוי.")
    con.execute("UPDATE users SET school_id = NULL, role = 'member' WHERE id = ?", (user["id"],))
    return me_json(con, reload_user(con, user["id"]))


@app.get("/api/school/members")
def school_members(con=Depends(db), user=Depends(require_coordinator)):
    rows = con.execute("SELECT id, name, email, role, created FROM users WHERE school_id = ? ORDER BY role, name",
                       (user["school_id"],)).fetchall()
    return [dict(r) for r in rows]


@app.delete("/api/school/members/{uid}")
def remove_member(uid: int, con=Depends(db), user=Depends(require_coordinator)):
    if uid == user["id"]:
        raise HTTPException(400, "אי אפשר להסיר את עצמך")
    cur = con.execute("UPDATE users SET school_id = NULL, role = 'member' WHERE id = ? AND school_id = ?",
                      (uid, user["school_id"]))
    if not cur.rowcount:
        raise HTTPException(404, "המשתמש לא נמצא במנוי")
    return {"ok": True}  # access is checked per request, so it ends right away; the account stays logged in


@app.post("/api/school/codes")
def regenerate_codes(con=Depends(db), user=Depends(require_coordinator)):
    """New join codes (e.g. a code leaked). Members already in keep their access."""
    con.execute("UPDATE schools SET code = ?, teacher_code = ? WHERE id = ?",
                (new_code(con), new_code(con, "MEIR-T-"), user["school_id"]))
    return me_json(con, reload_user(con, user["id"]))


def end_school(con: sqlite3.Connection, school_id: int) -> None:
    """Cancel a subscription now: everyone leaves it, the record stays for the books."""
    yesterday = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    con.execute("UPDATE schools SET expires = ? WHERE id = ?", (yesterday, school_id))
    con.execute("""UPDATE users SET school_id = NULL,
                   role = CASE WHEN role = 'admin' THEN role ELSE 'member' END WHERE school_id = ?""", (school_id,))


@app.post("/api/school/cancel")
def cancel_school(body: ConfirmIn, con=Depends(db), user=Depends(require_coordinator)):
    check_password(user, body.password)
    end_school(con, user["school_id"])
    return me_json(con, reload_user(con, user["id"]))


@app.delete("/api/me")
def delete_me(body: ConfirmIn, resp: Response, con=Depends(db), user=Depends(require_user)):
    """Delete the account. Personal details are erased; paid orders stay, anonymised, for the books."""
    if user["role"] == "admin":
        raise HTTPException(400, "אי אפשר למחוק את חשבון הניהול")
    check_password(user, body.password)
    if user["role"] == "coordinator" and user["school_id"] is not None:
        if seats_used(con, user["school_id"]) > 1:
            raise HTTPException(400, "יש משתמשים במנוי. בטלו קודם את המנוי, או פנו אלינו להעברת הניהול.")
        end_school(con, user["school_id"])
    uid = user["id"]
    for table in ("sessions", "resets", "purchases"):
        con.execute(f"DELETE FROM {table} WHERE user_id = ?", (uid,))
    con.execute("""UPDATE users SET email = ?, name = 'חשבון שנמחק', pw = ?, active = 0, school_id = NULL,
                   role = 'member' WHERE id = ?""", (f"deleted-{uid}@deleted.invalid", hash_pw(secrets.token_hex(16)), uid))
    # Shipping details are erased once shipped; an unshipped paid print order still needs the address.
    for o in con.execute("SELECT id, payload FROM orders WHERE user_id = ? AND status != 'paid'", (uid,)).fetchall():
        data = json.loads(o["payload"])
        if data.pop("shipping", None) is not None:
            con.execute("UPDATE orders SET payload = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), o["id"]))
    resp.delete_cookie("sid")
    return {"ok": True}


@app.get("/api/settings")
def public_settings(con=Depends(db)):
    return {"seat_price": setting(con, "seat_price"), "min_seats": setting(con, "min_seats")}


def product_json(con: sqlite3.Connection, user: sqlite3.Row | None, p: sqlite3.Row) -> dict[str, Any]:
    return {k: p[k] for k in ("id", "title", "subtitle", "kind", "grades", "price", "print_price",
                              "color", "pages", "badge", "in_sub", "published")} | {
        "access": can_view(con, user, p)}


@app.get("/api/products")
def products(kind: str | None = None, con=Depends(db), user=Depends(current_user)):
    q, args = "SELECT * FROM products WHERE published = 1", []
    if kind:
        q += " AND kind = ?"
        args.append(kind)
    rows = con.execute(q + " ORDER BY id", args).fetchall()
    return [product_json(con, user, p) for p in rows]


def get_product(con: sqlite3.Connection, pid: int, user: sqlite3.Row | None) -> sqlite3.Row:
    p = con.execute("SELECT * FROM products WHERE id = ?", (pid,)).fetchone()
    if not p or (not p["published"] and (user is None or user["role"] != "admin")):
        raise HTTPException(404, "לא נמצא")
    return p


@app.get("/api/products/{pid}")
def product(pid: int, con=Depends(db), user=Depends(current_user)):
    return product_json(con, user, get_product(con, pid, user))


@app.get("/api/cover/{pid}")
def cover(pid: int, con=Depends(db), user=Depends(current_user)):
    get_product(con, pid, user)
    data = STORE.get(f"{pid}/cover.jpg")
    if data is None:
        raise HTTPException(404)
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/api/view/{pid}/{n}")
def view_page(pid: int, n: int, con=Depends(db), user=Depends(require_user)):
    p = get_product(con, pid, user)
    if not can_view(con, user, p):
        raise HTTPException(403, "אין גישה לחוברת זו")
    data = STORE.get(f"{pid}/{n}.jpg") if 1 <= n <= p["pages"] else None
    if data is None:
        raise HTTPException(404)
    school = school_of(con, user)
    label = f"{user['email']} · {school['code'] if school else 'personal'} · {today()}"
    return Response(render.watermarked(data, label), media_type="image/jpeg",
                    headers={"Cache-Control": "no-store, private", "X-Robots-Tag": "noindex"})


@app.get("/api/videos")
def videos(con=Depends(db), user=Depends(current_user)):
    ok = has_subscription(con, user)
    rows = con.execute("SELECT * FROM videos WHERE published = 1 ORDER BY id DESC").fetchall()
    return {"access": ok, "videos": [{"id": v["id"], "title": v["title"], "minutes": v["minutes"],
                                      "youtube_id": v["youtube_id"] if ok else None} for v in rows]}


# ---------- checkout ----------

class Shipping(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str = Field(min_length=7, max_length=20)
    address: str = Field(min_length=3, max_length=200)
    city: str = Field(min_length=2, max_length=60)


class Checkout(BaseModel):
    kind: str  # print | subscription | seats
    product_id: int | None = None
    qty: int = Field(1, ge=1, le=500)
    seats: int = Field(0, ge=0, le=5000)
    school_name: str | None = Field(None, max_length=120)
    shipping: Shipping | None = None


@app.post("/api/checkout")
def checkout(body: Checkout, con=Depends(db), user=Depends(require_user)):
    payload: dict[str, Any] = {}
    if body.kind == "print":  # a printed copy also gives its digital version (for projecting)
        p = get_product(con, body.product_id or 0, user)
        if p["print_price"] is None:
            raise HTTPException(400, "אין גרסה מודפסת לחוברת זו")
        if body.shipping is None:
            raise HTTPException(400, "חסרים פרטי משלוח")
        amount = p["print_price"] * body.qty
        payload.update(qty=body.qty, shipping=body.shipping.model_dump())
        payload.update(product_id=p["id"], title=f"{p['title']} {p['subtitle']}".strip())
    elif body.kind == "subscription":
        if user["school_id"] is not None:
            raise HTTPException(400, "החשבון כבר משויך למנוי")
        if body.seats < setting(con, "min_seats"):
            raise HTTPException(400, f"מינימום {setting(con, 'min_seats')} מקומות")
        if not body.school_name:
            raise HTTPException(400, "חסר שם המוסד")
        amount = body.seats * setting(con, "seat_price")
        payload.update(seats=body.seats, school_name=body.school_name.strip())
    elif body.kind == "seats":
        if user["role"] != "coordinator":
            raise HTTPException(403, "רק רכז המנוי יכול להוסיף מקומות")
        if body.seats < 1:
            raise HTTPException(400, "יש לבחור מספר מקומות")
        amount = body.seats * setting(con, "seat_price")
        payload.update(seats=body.seats)
    else:
        raise HTTPException(400, "סוג הזמנה לא מוכר")
    cur = con.execute("INSERT INTO orders(kind, user_id, payload, amount, base) VALUES (?, ?, ?, ?, ?)",
                      (body.kind, user["id"], json.dumps(payload, ensure_ascii=False), amount, amount))
    return {"order_id": cur.lastrowid, "amount": amount, "redirect": f"/pay.html?order={cur.lastrowid}"}


def own_order(con: sqlite3.Connection, oid: int, user: sqlite3.Row) -> sqlite3.Row:
    o = con.execute("SELECT * FROM orders WHERE id = ? AND user_id = ?", (oid, user["id"])).fetchone()
    if not o:
        raise HTTPException(404, "הזמנה לא נמצאה")
    return o


@app.get("/api/orders/{oid}")
def order(oid: int, con=Depends(db), user=Depends(require_user)):
    return order_json(own_order(con, oid, user)) | {"bank": bank(con), "shares": shares_of(con, oid)}


@app.post("/api/orders/{oid}/transferred")
def order_transferred(oid: int, con=Depends(db), user=Depends(require_user)):
    """The buyer reports a bank transfer; the admin confirms it when the money arrives."""
    o = own_order(con, oid, user)
    if o["status"] == "pending":
        if o["amount"] == 0:
            raise HTTPException(400, "אין צורך בהעברה")
        if con.execute("SELECT 1 FROM shares WHERE order_id = ?", (oid,)).fetchone():
            raise HTTPException(400, "ההזמנה מחולקת. כל משלם מדווח מהקישור שלו.")
        con.execute("UPDATE orders SET status = 'awaiting' WHERE id = ?", (oid,))
    return order_json(con.execute("SELECT * FROM orders WHERE id = ?", (oid,)).fetchone())


def order_json(o: sqlite3.Row) -> dict[str, Any]:
    return {"id": o["id"], "kind": o["kind"], "amount": o["amount"], "status": o["status"],
            "base": o["base"] if o["base"] is not None else o["amount"], "coupon": o["coupon"],
            "discount": o["discount"], "payload": json.loads(o["payload"])}


# ---------- split payment: several people each pay their part of one order ----------

def shares_of(con: sqlite3.Connection, oid: int) -> list[dict[str, Any]]:
    return [dict(r) for r in con.execute(
        "SELECT n, amount, token, status, payer FROM shares WHERE order_id = ? ORDER BY n", (oid,))]


def drop_shares(con: sqlite3.Connection, oid: int) -> None:
    if con.execute("SELECT 1 FROM shares WHERE order_id = ? AND status != 'pending'", (oid,)).fetchone():
        raise HTTPException(400, "כבר דווח תשלום על חלק מההזמנה. אי אפשר לשנות אותה.")
    con.execute("DELETE FROM shares WHERE order_id = ?", (oid,))


class SplitIn(BaseModel):
    parts: int = Field(ge=1, le=20)  # 1 = no split


@app.post("/api/orders/{oid}/split")
def split_order(oid: int, body: SplitIn, con=Depends(db), user=Depends(require_user)):
    """Split a subscription order into equal parts; each part gets its own payment link."""
    o = own_order(con, oid, user)
    if o["status"] != "pending" or o["kind"] not in ("subscription", "seats"):
        raise HTTPException(400, "אפשר לחלק רק מנוי שעוד לא שולם")
    drop_shares(con, oid)
    if body.parts > 1:
        each, rest = divmod(o["amount"], body.parts)
        for n in range(1, body.parts + 1):
            con.execute("INSERT INTO shares(order_id, n, amount, token) VALUES (?, ?, ?, ?)",
                        (oid, n, each + (rest if n == 1 else 0), secrets.token_urlsafe(12)))
    return {"shares": shares_of(con, oid)}


def share_row(con: sqlite3.Connection, token: str) -> sqlite3.Row:
    r = con.execute("""SELECT s.*, o.kind, o.payload, o.status AS order_status, u.name AS owner
                       FROM shares s JOIN orders o ON o.id = s.order_id JOIN users u ON u.id = o.user_id
                       WHERE s.token = ?""", (token,)).fetchone()
    if not r:
        raise HTTPException(404, "קישור התשלום לא נמצא")
    return r


def share_json(con: sqlite3.Connection, r: sqlite3.Row) -> dict[str, Any]:
    parts = con.execute("SELECT COUNT(*) FROM shares WHERE order_id = ?", (r["order_id"],)).fetchone()[0]
    return {"order_id": r["order_id"], "n": r["n"], "parts": parts, "amount": r["amount"], "status": r["status"],
            "kind": r["kind"], "payload": json.loads(r["payload"]), "owner": r["owner"], "bank": bank(con)}


@app.get("/api/shares/{token}")
def get_share(token: str, con=Depends(db)):
    """Public: whoever has the link can see their part and pay it (no account needed)."""
    return share_json(con, share_row(con, token))


class PayerIn(BaseModel):
    payer: str = Field(min_length=2, max_length=80)


@app.post("/api/shares/{token}/transferred")
def share_transferred(token: str, body: PayerIn, con=Depends(db)):
    r = share_row(con, token)
    if r["status"] == "pending":
        con.execute("UPDATE shares SET status = 'awaiting', payer = ? WHERE id = ?", (body.payer.strip(), r["id"]))
    return share_json(con, share_row(con, token))


@app.get("/api/admin/shares")
def admin_shares(con=Depends(db), _=Depends(require_admin)):
    rows = con.execute("""SELECT s.id, s.order_id, s.n, s.amount, s.status, s.payer, o.kind, o.payload, o.created,
                                 u.name, u.email, (SELECT COUNT(*) FROM shares x WHERE x.order_id = s.order_id) AS parts
                          FROM shares s JOIN orders o ON o.id = s.order_id JOIN users u ON u.id = o.user_id
                          WHERE s.status = 'awaiting' ORDER BY s.order_id, s.n""").fetchall()
    return [dict(r) | {"payload": json.loads(r["payload"])} for r in rows]


@app.post("/api/admin/shares/{sid}/confirm")
def admin_confirm_share(sid: int, con=Depends(db), _=Depends(require_admin)):
    """One part arrived. When every part is paid, the subscription opens."""
    s = con.execute("SELECT * FROM shares WHERE id = ?", (sid,)).fetchone()
    if not s:
        raise HTTPException(404)
    con.execute("UPDATE shares SET status = 'paid' WHERE id = ?", (sid,))
    left = con.execute("SELECT COUNT(*) FROM shares WHERE order_id = ? AND status != 'paid'", (s["order_id"],)).fetchone()[0]
    o = con.execute("SELECT * FROM orders WHERE id = ?", (s["order_id"],)).fetchone()
    if left == 0 and o["status"] in ("pending", "awaiting"):
        fulfill(con, o)
    return {"ok": True, "left": left}


@app.post("/api/admin/shares/{sid}/reject")
def admin_reject_share(sid: int, con=Depends(db), _=Depends(require_admin)):
    con.execute("UPDATE shares SET status = 'pending', payer = '' WHERE id = ? AND status = 'awaiting'", (sid,))
    return {"ok": True}


# ---------- coupons ----------

COUPON_APPLIES = {"all", "print", "subscription"}  # subscription covers added seats too


def coupon_discount(c: sqlite3.Row, kind: str, base: int) -> int:
    """Discount in ₪ for an order, or raise with the reason the coupon can't be used."""
    if not c or not c["active"]:
        raise HTTPException(400, "קוד הקופון לא תקין")
    if c["expires"] and c["expires"] < today():
        raise HTTPException(400, "תוקף הקופון פג")
    if c["max_uses"] is not None and c["used"] >= c["max_uses"]:
        raise HTTPException(400, "הקופון כבר נוצל")
    group = "subscription" if kind in ("subscription", "seats") else kind
    if c["applies"] not in ("all", group):
        raise HTTPException(400, "הקופון לא תקף לסוג רכישה זה")
    off = base * c["value"] // 100 if c["kind"] == "percent" else c["value"]
    return max(0, min(base, off))


class CouponIn(BaseModel):
    code: str = Field(min_length=3, max_length=40)


@app.post("/api/orders/{oid}/coupon")
def apply_coupon(oid: int, body: CouponIn, con=Depends(db), user=Depends(require_user)):
    o = own_order(con, oid, user)
    if o["status"] != "pending":
        raise HTTPException(400, "ההזמנה כבר שולמה")
    drop_shares(con, oid)
    code = body.code.strip().upper()
    base = o["base"] if o["base"] is not None else o["amount"]
    c = con.execute("SELECT * FROM coupons WHERE code = ?", (code,)).fetchone()
    off = coupon_discount(c, o["kind"], base)
    con.execute("UPDATE orders SET coupon = ?, discount = ?, amount = ?, base = ? WHERE id = ?",
                (code, off, base - off, base, oid))
    return order_json(con.execute("SELECT * FROM orders WHERE id = ?", (oid,)).fetchone())


@app.delete("/api/orders/{oid}/coupon")
def remove_coupon(oid: int, con=Depends(db), user=Depends(require_user)):
    o = own_order(con, oid, user)
    if o["status"] != "pending":
        raise HTTPException(400, "ההזמנה כבר שולמה")
    drop_shares(con, oid)
    base = o["base"] if o["base"] is not None else o["amount"]
    con.execute("UPDATE orders SET coupon = NULL, discount = 0, amount = ? WHERE id = ?", (base, oid))
    return order_json(con.execute("SELECT * FROM orders WHERE id = ?", (oid,)).fetchone())


@app.post("/api/pay/free/{oid}")
def pay_free(oid: int, con=Depends(db), user=Depends(require_user)):
    """A coupon that covers the whole price: nothing to charge, confirm directly (works in production)."""
    o = own_order(con, oid, user)
    if o["status"] == "pending":
        if o["amount"] != 0:
            raise HTTPException(400, "להזמנה זו נדרש תשלום")
        fulfill(con, o)
    return me_json(con, con.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone())


CODE_CHARS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def new_code(con: sqlite3.Connection, prefix: str = "MEIR-") -> str:
    """Unguessable join code (31^8 combinations); students and teachers get different codes."""
    while True:
        code = prefix + "".join(secrets.choice(CODE_CHARS) for _ in range(8))
        if not con.execute("SELECT 1 FROM schools WHERE code = ? OR teacher_code = ?", (code, code)).fetchone():
            return code


def fulfill(con: sqlite3.Connection, o: sqlite3.Row) -> None:
    """Apply a paid order: the admin confirms the bank transfer (or a coupon made it free)."""
    data = json.loads(o["payload"])
    if o["kind"] in ("digital", "print"):  # print: also the digital copy; shipping is done by hand
        con.execute("INSERT OR IGNORE INTO purchases(user_id, product_id, amount) VALUES (?, ?, ?)",
                    (o["user_id"], data["product_id"], o["amount"]))
    elif o["kind"] == "subscription":
        expires = (dt.date.today() + dt.timedelta(days=365)).isoformat()
        cur = con.execute("INSERT INTO schools(name, code, teacher_code, seats, expires) VALUES (?, ?, ?, ?, ?)",
                          (data["school_name"], new_code(con), new_code(con, "MEIR-T-"), data["seats"], expires))
        con.execute("UPDATE users SET school_id = ?, role = CASE WHEN role = 'admin' THEN role ELSE 'coordinator' END WHERE id = ?",
                    (cur.lastrowid, o["user_id"]))
    elif o["kind"] == "seats":
        user = con.execute("SELECT * FROM users WHERE id = ?", (o["user_id"],)).fetchone()
        con.execute("UPDATE schools SET seats = seats + ? WHERE id = ?", (data["seats"], user["school_id"]))
    if o["coupon"]:
        con.execute("UPDATE coupons SET used = used + 1 WHERE code = ?", (o["coupon"],))
    con.execute("UPDATE orders SET status = 'paid' WHERE id = ?", (o["id"],))


@app.post("/api/admin/orders/{oid}/confirm")
def admin_confirm_order(oid: int, con=Depends(db), _=Depends(require_admin)):
    """The transfer arrived: open the subscription / digital copy."""
    o = con.execute("SELECT * FROM orders WHERE id = ?", (oid,)).fetchone()
    if not o:
        raise HTTPException(404)
    if o["status"] in ("pending", "awaiting"):
        fulfill(con, o)
    return {"ok": True}


@app.post("/api/admin/orders/{oid}/reject")
def admin_reject_order(oid: int, con=Depends(db), _=Depends(require_admin)):
    """No transfer arrived: drop the order back to unpaid."""
    con.execute("UPDATE orders SET status = 'pending' WHERE id = ? AND status = 'awaiting'", (oid,))
    return {"ok": True}


# ---------- admin ----------

@app.get("/api/admin/overview")
def admin_overview(con=Depends(db), _=Depends(require_admin)):
    month = dt.date.today().strftime("%Y-%m")
    one = lambda q, *a: con.execute(q, a).fetchone()[0]  # noqa: E731
    recent = con.execute(
        """SELECT o.id, o.kind, o.amount, o.status, o.created, o.payload, u.name, u.email
           FROM orders o JOIN users u ON u.id = o.user_id WHERE o.status != 'pending'
           ORDER BY o.id DESC LIMIT 20""").fetchall()
    return {
        "revenue_month": one("SELECT COALESCE(SUM(amount), 0) FROM orders WHERE status IN ('paid', 'shipped') AND created LIKE ?", month + "%"),
        "awaiting": one("SELECT COUNT(*) FROM orders WHERE status = 'awaiting'")
                    + one("SELECT COUNT(*) FROM shares WHERE status = 'awaiting'"),
        "users": one("SELECT COUNT(*) FROM users"),
        "schools": one("SELECT COUNT(*) FROM schools WHERE expires >= ?", today()),
        "print_open": one("SELECT COUNT(*) FROM orders WHERE kind = 'print' AND status = 'paid'"),
        "recent": [dict(r) | {"payload": json.loads(r["payload"])} for r in recent],
    }


@app.get("/api/admin/products")
def admin_products(con=Depends(db), user=Depends(require_admin)):
    buyers = dict(con.execute("SELECT product_id, COUNT(*) FROM purchases GROUP BY product_id").fetchall())
    return [product_json(con, user, p) | {"buyers": buyers.get(p["id"], 0)}
            for p in con.execute("SELECT * FROM products ORDER BY id DESC")]


@app.delete("/api/admin/products/{pid}")
def admin_delete_product(pid: int, con=Depends(db), _=Depends(require_admin)):
    """Remove a product for good: its page images, and the access of anyone who bought it.
    Paid orders keep the title in their record, so sales history stays intact."""
    if not con.execute("SELECT 1 FROM products WHERE id = ?", (pid,)).fetchone():
        raise HTTPException(404)
    con.execute("DELETE FROM purchases WHERE product_id = ?", (pid,))
    con.execute("DELETE FROM products WHERE id = ?", (pid,))
    con.commit()
    STORE.delete_prefix(f"{pid}/")
    return {"ok": True}


def save_pages(pid: int, data: bytes, filename: str) -> int:
    try:
        files = render.render_upload(data, filename)
    except Exception:
        raise HTTPException(400, "לא ניתן לקרוא את הקובץ. יש להעלות PDF או תמונה.")
    STORE.delete_prefix(f"{pid}/")
    for name, blob in files.items():
        STORE.put(f"{pid}/{name}", blob)
    return len(files) - 1  # minus cover


def _opt_int(v: str | None) -> int | None:
    return int(v) if v not in (None, "") else None


@app.post("/api/admin/products")
async def admin_create_product(
    title: str = Form(...), subtitle: str = Form(""), kind: str = Form("booklet"),
    grades: str = Form(""), price: int = Form(0), print_price: str | None = Form(None),
    color: str = Form("c1"), in_sub: bool = Form(True), published: bool = Form(False),
    file: UploadFile | None = File(None), con=Depends(db), _=Depends(require_admin),
):
    cur = con.execute(
        """INSERT INTO products(title, subtitle, kind, grades, price, print_price, color, in_sub, published)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (title, subtitle, kind, grades, price, _opt_int(print_price), color, int(in_sub), int(published)))
    pid = cur.lastrowid
    if file is not None and file.filename:
        con.execute("UPDATE products SET pages = ? WHERE id = ?", (save_pages(pid, await file.read(), file.filename), pid))
    return {"id": pid}


@app.post("/api/admin/products/{pid}/file")
async def admin_upload(pid: int, file: UploadFile = File(...), con=Depends(db), _=Depends(require_admin)):
    if not con.execute("SELECT 1 FROM products WHERE id = ?", (pid,)).fetchone():
        raise HTTPException(404)
    n = save_pages(pid, await file.read(), file.filename or "")
    con.execute("UPDATE products SET pages = ? WHERE id = ?", (n, pid))
    return {"pages": n}


PRODUCT_FIELDS = {"title", "subtitle", "kind", "grades", "price", "print_price", "color", "published", "in_sub", "badge"}


@app.patch("/api/admin/products/{pid}")
def admin_update_product(pid: int, body: dict[str, Any], con=Depends(db), _=Depends(require_admin)):
    fields = {k: v for k, v in body.items() if k in PRODUCT_FIELDS}
    if fields:
        con.execute(f"UPDATE products SET {', '.join(f'{k} = ?' for k in fields)} WHERE id = ?",
                    (*fields.values(), pid))
    return {"ok": True}


@app.get("/api/admin/orders")
def admin_orders(kind: str | None = None, con=Depends(db), _=Depends(require_admin)):
    q = """SELECT o.*, u.name, u.email FROM orders o JOIN users u ON u.id = o.user_id
           WHERE o.status != 'pending'"""
    args: list[Any] = []
    if kind:
        q += " AND o.kind = ?"
        args.append(kind)
    rows = con.execute(q + " ORDER BY o.id DESC", args).fetchall()
    return [dict(r) | {"payload": json.loads(r["payload"])} for r in rows]


@app.patch("/api/admin/orders/{oid}")
def admin_update_order(oid: int, body: dict[str, Any], con=Depends(db), _=Depends(require_admin)):
    if body.get("status") not in ("paid", "shipped"):
        raise HTTPException(400)
    con.execute("UPDATE orders SET status = ? WHERE id = ? AND status IN ('paid', 'shipped')", (body["status"], oid))
    return {"ok": True}


@app.get("/api/admin/users")
def admin_users(con=Depends(db), _=Depends(require_admin)):
    rows = con.execute(
        """SELECT u.id, u.email, u.name, u.role, u.active, u.created, s.name AS school, s.code
           FROM users u LEFT JOIN schools s ON s.id = u.school_id ORDER BY u.id DESC""").fetchall()
    return [dict(r) for r in rows]


@app.patch("/api/admin/users/{uid}")
def admin_update_user(uid: int, body: dict[str, Any], con=Depends(db), admin=Depends(require_admin)):
    if "active" in body:
        if uid == admin["id"]:
            raise HTTPException(400, "אי אפשר להשהות את עצמך")
        con.execute("UPDATE users SET active = ? WHERE id = ?", (int(bool(body["active"])), uid))
        con.execute("DELETE FROM sessions WHERE user_id = ?", (uid,))
    return {"ok": True}


@app.delete("/api/admin/users/{uid}")
def admin_delete_user(uid: int, con=Depends(db), admin=Depends(require_admin)):
    """Remove a user completely, with their orders (for test and spam accounts)."""
    if uid == admin["id"]:
        raise HTTPException(400, "אי אפשר למחוק את עצמך")
    if not con.execute("SELECT 1 FROM users WHERE id = ?", (uid,)).fetchone():
        raise HTTPException(404)
    for table in ("sessions", "resets", "purchases", "orders"):
        con.execute(f"DELETE FROM {table} WHERE user_id = ?", (uid,))
    con.execute("DELETE FROM users WHERE id = ?", (uid,))
    return {"ok": True}


@app.delete("/api/admin/schools/{sid}")
def admin_delete_school(sid: int, con=Depends(db), _=Depends(require_admin)):
    """Remove a school subscription; its members stay as personal accounts."""
    con.execute("""UPDATE users SET school_id = NULL,
                   role = CASE WHEN role = 'admin' THEN role ELSE 'member' END WHERE school_id = ?""", (sid,))
    con.execute("DELETE FROM schools WHERE id = ?", (sid,))
    return {"ok": True}


@app.get("/api/admin/schools")
def admin_schools(con=Depends(db), _=Depends(require_admin)):
    rows = con.execute("SELECT * FROM schools ORDER BY id DESC").fetchall()
    return [dict(r) | {"used": seats_used(con, r["id"])} for r in rows]


@app.patch("/api/admin/schools/{sid}")
def admin_update_school(sid: int, body: dict[str, Any], con=Depends(db), _=Depends(require_admin)):
    if "seats" in body:
        con.execute("UPDATE schools SET seats = ? WHERE id = ?", (max(0, int(body["seats"])), sid))
    if "expires" in body:
        dt.date.fromisoformat(body["expires"])
        con.execute("UPDATE schools SET expires = ? WHERE id = ?", (body["expires"], sid))
    return {"ok": True}


class CouponGen(BaseModel):
    code: str | None = Field(None, max_length=40)  # a chosen code (count must be 1)
    prefix: str = Field("", max_length=12)          # or random codes: PREFIX-XXXXXX
    count: int = Field(1, ge=1, le=200)
    kind: str = "percent"                           # percent | fixed (₪)
    value: int = Field(ge=1, le=100000)
    applies: str = "all"
    max_uses: int | None = Field(None, ge=1)        # per code; None = unlimited
    expires: str | None = None
    note: str = Field("", max_length=120)


@app.get("/api/admin/coupons")
def admin_coupons(con=Depends(db), _=Depends(require_admin)):
    return [dict(r) for r in con.execute("SELECT * FROM coupons ORDER BY id DESC")]


@app.post("/api/admin/coupons")
def admin_create_coupons(body: CouponGen, con=Depends(db), _=Depends(require_admin)):
    if body.kind not in ("percent", "fixed") or (body.kind == "percent" and body.value > 100):
        raise HTTPException(400, "הנחה באחוזים: 1 עד 100")
    if body.applies not in COUPON_APPLIES:
        raise HTTPException(400, "סוג רכישה לא מוכר")
    if body.expires:
        dt.date.fromisoformat(body.expires)
    clean = lambda s: "".join(ch for ch in s.upper() if ch.isalnum() or ch == "-")  # noqa: E731
    if body.code:
        if body.count != 1:
            raise HTTPException(400, "קוד מותאם אישית: כמות 1 בלבד")
        codes = [clean(body.code)]
        if len(codes[0]) < 3 or con.execute("SELECT 1 FROM coupons WHERE code = ?", (codes[0],)).fetchone():
            raise HTTPException(400, "הקוד קצר מדי או כבר קיים")
    else:
        prefix = clean(body.prefix).strip("-")
        codes = []
        while len(codes) < body.count:
            c = (prefix + "-" if prefix else "") + "".join(secrets.choice(CODE_CHARS) for _ in range(6))
            if c not in codes and not con.execute("SELECT 1 FROM coupons WHERE code = ?", (c,)).fetchone():
                codes.append(c)
    for c in codes:
        con.execute("""INSERT INTO coupons(code, kind, value, applies, max_uses, expires, note)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (c, body.kind, body.value, body.applies, body.max_uses, body.expires or None, body.note.strip()))
    return {"codes": codes}


@app.patch("/api/admin/coupons/{cid}")
def admin_update_coupon(cid: int, body: dict[str, Any], con=Depends(db), _=Depends(require_admin)):
    if "active" in body:
        con.execute("UPDATE coupons SET active = ? WHERE id = ?", (1 if body["active"] else 0, cid))
    return {"ok": True}


@app.delete("/api/admin/coupons/{cid}")
def admin_delete_coupon(cid: int, con=Depends(db), _=Depends(require_admin)):
    con.execute("DELETE FROM coupons WHERE id = ?", (cid,))
    return {"ok": True}


@app.put("/api/admin/settings")
def admin_settings(body: dict[str, Any], con=Depends(db), _=Depends(require_admin)):
    for k in DEFAULT_SETTINGS:
        if k in body:
            con.execute("UPDATE settings SET value = ? WHERE key = ?", (str(max(1, int(body[k]))), k))
    for k in BANK_FIELDS:
        if k in body:
            con.execute("UPDATE settings SET value = ? WHERE key = ?", (str(body[k]).strip()[:200], k))
    return public_settings(con) | bank(con)


@app.get("/api/admin/settings")
def admin_get_settings(con=Depends(db), _=Depends(require_admin)):
    return public_settings(con) | bank(con)


@app.get("/api/admin/videos")
def admin_videos(con=Depends(db), _=Depends(require_admin)):
    return [dict(r) for r in con.execute("SELECT * FROM videos ORDER BY id DESC")]


@app.post("/api/admin/videos")
def admin_add_video(body: dict[str, Any], con=Depends(db), _=Depends(require_admin)):
    yid = str(body.get("youtube_id", "")).strip()
    if "v=" in yid:
        yid = yid.split("v=")[1].split("&")[0]
    yid = yid.rsplit("/", 1)[-1]
    if not body.get("title") or not yid:
        raise HTTPException(400, "חסרים שם וקישור")
    con.execute("INSERT INTO videos(title, youtube_id, minutes) VALUES (?, ?, ?)",
                (body["title"], yid, int(body.get("minutes") or 0)))
    return {"ok": True}


@app.delete("/api/admin/videos/{vid}")
def admin_delete_video(vid: int, con=Depends(db), _=Depends(require_admin)):
    con.execute("DELETE FROM videos WHERE id = ?", (vid,))
    return {"ok": True}


# Static site last, so /api wins.
app.mount("/", StaticFiles(directory=ROOT / "site", html=True), name="site")
