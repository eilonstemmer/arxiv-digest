"""Demo content on first start, and the admin account from env."""
from __future__ import annotations

import datetime as dt
import os
import sqlite3
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from app.render import cover_of

SEED_PAGES = Path(__file__).parent / "seed_pages"

# title, subtitle, kind, grades, price, print_price, color, badge  (order matches seed_pages/<n>)
PRODUCTS = [
    ("אותיות", "ומילים", "booklet", "א׳–ב׳", 45, 60, "c1", "חדש"),
    ("חגי", "ישראל", "booklet", "ב׳–ד׳", 55, 70, "c2", "חדש"),
    ("סיפורי", "בראשית", "booklet", "ג׳–ה׳", 50, 65, "c3", ""),
    ("חשבון", "בכיף", "booklet", "א׳–ב׳", 45, 60, "c4", ""),
    ("ארץ ישראל", "שלי", "booklet", "ד׳–ו׳", 50, 65, "c5", ""),
    ("מועדי", "תשרי", "booklet", "א׳–ג׳", 35, 50, "c6", ""),
    ("ברכות", "ותפילה", "booklet", "א׳–ג׳", 40, 55, "c1", ""),
    ("פרשת השבוע", "דפי עבודה", "booklet", "ג׳–ו׳", 60, None, "c3", "שנתי"),
    ("מערך שיעור", "אותיות ומילים", "teacher", "א׳–ב׳", 0, None, "c2", ""),
    ("מדריך למורה", "חגי ישראל", "teacher", "ב׳–ד׳", 0, None, "c4", ""),
    ("כרטיסיות", "אותיות", "extra", "א׳–ב׳", 25, 40, "c5", ""),
    ("דפי צביעה", "תשרי", "extra", "א׳–ג׳", 20, 35, "c6", ""),
]

VIDEOS = [  # placeholder YouTube IDs: replace with Meir's unlisted videos in the admin area
    ("פרשת בראשית: שבעת ימי הבריאה", 8), ("פרשת נח: התיבה והקשת", 5),
    ("פרשת לך לך: המסע לארץ", 6), ("פרשת וירא: הכנסת אורחים", 7),
    ("פרשת חיי שרה: רבקה ליד הבאר", 5), ("פרשת תולדות: עשו ויעקב", 6),
    ("פרשת ויצא: הסולם של יעקב", 6),
]


def seed_if_empty(con: sqlite3.Connection, store) -> None:
    if con.execute("SELECT COUNT(*) FROM products").fetchone()[0]:
        return
    for i, (title, sub, kind, grades, price, pprice, color, badge) in enumerate(PRODUCTS, 1):
        src = SEED_PAGES / str(i)
        files = sorted(src.glob("*.jpg"), key=lambda p: int(p.stem))
        cur = con.execute(
            """INSERT INTO products(title, subtitle, kind, grades, price, print_price, color, badge,
               pages, published, in_sub) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1)""",
            (title, sub, kind, grades, price, pprice, color, badge, len(files)))
        for f in files:
            store.put(f"{cur.lastrowid}/{f.name}", f.read_bytes())
        if files:
            store.put(f"{cur.lastrowid}/cover.jpg", cover_of(Image.open(files[0])))
    for title, minutes in VIDEOS:
        con.execute("INSERT INTO videos(title, youtube_id, minutes) VALUES (?, ?, ?)",
                    (title, "M7lc1UVf-VE", minutes))
    # Demo subscription so Meir can try joining with a code.
    expires = (dt.date.today() + dt.timedelta(days=365)).isoformat()
    con.execute("INSERT INTO schools(name, code, teacher_code, seats, expires) VALUES (?, ?, ?, ?, ?)",
                ("בית ספר לדוגמה", "MEIR-DEMO", "MEIR-T-DEMO", 10, expires))


def ensure_admin(con: sqlite3.Connection, hash_pw: Callable[[str], str]) -> None:
    """Create or promote the admin from ADMIN_EMAIL / ADMIN_PASSWORD (never via public signup)."""
    email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    pw = os.environ.get("ADMIN_PASSWORD", "")
    if not email or not pw:
        return
    row = con.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if row:
        # env is the source of truth: changing ADMIN_PASSWORD + restart resets the password
        con.execute("UPDATE users SET role = 'admin', active = 1, pw = ? WHERE id = ?", (hash_pw(pw), row[0]))
    else:
        con.execute("INSERT INTO users(email, name, pw, role) VALUES (?, ?, ?, 'admin')",
                    (email, "מאיר", hash_pw(pw)))
