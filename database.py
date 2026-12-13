# -*- coding: utf-8 -*-
"""ฐานข้อมูล: ใช้ Postgres (Supabase) เมื่อมี POSTGRES_URL (หรือ PGHOST + PGPASSWORD) ไม่งั้นใช้ SQLite ในเครื่อง"""
import os
import sqlite3
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

BASE = os.path.dirname(os.path.abspath(__file__))
SQLITE_FILE = os.path.join(BASE, "hrms_sim.db")
PG_URL = os.environ.get("POSTGRES_URL") or os.environ.get("DATABASE_URL") or ""
# หรือกรอกแยกช่อง (ไม่ต้องประกอบ URL เอง และรหัสผ่านมีอักขระพิเศษได้)
PG_PARTS = {key: os.environ.get(name, "").strip() for key, name in (
    ("host", "PGHOST"), ("port", "PGPORT"), ("dbname", "PGDATABASE"), ("user", "PGUSER"), ("password", "PGPASSWORD"))}
USE_PG = bool(PG_URL or (PG_PARTS["host"] and PG_PARTS["password"]))

TABLES = {
    "users": """id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT,
      fullname TEXT, unit TEXT, role TEXT DEFAULT 'user'""",
    "reports": """id INTEGER PRIMARY KEY, report_no TEXT UNIQUE, created_at TEXT, user_id INTEGER,
      unit TEXT, place_type TEXT, place TEXT, detail TEXT, detail_file TEXT,
      incident_code TEXT, sub_incident TEXT, severity TEXT, affected TEXT,
      sex TEXT, age_type TEXT, age_year INTEGER, occurred_date TEXT, found_date TEXT,
      shift TEXT, occurred_time TEXT, source TEXT, action TEXT, action_file TEXT,
      status INTEGER DEFAULT 1""",
    "sessions": "sid TEXT PRIMARY KEY, user_id INTEGER, expires TEXT",
}


class Row(dict):
    """อ่านได้ทั้งชื่อคอลัมน์และลำดับ เหมือน sqlite3.Row"""

    def __getitem__(self, key):
        return list(self.values())[key] if isinstance(key, int) else super().__getitem__(key)


def _row_factory(cursor):
    names = [c.name for c in cursor.description or []]
    return lambda values: Row(zip(names, values))


def _clean_url(url):
    # การเชื่อม Supabase เติมพารามิเตอร์ที่ libpq ไม่รู้จัก (เช่น supa=) จึงเก็บไว้แค่ sslmode
    p = urlsplit(url)
    q = {k: v for k, v in parse_qsl(p.query) if k == "sslmode"}
    if p.hostname not in ("localhost", "127.0.0.1"):
        q.setdefault("sslmode", "require")
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(q), ""))


class _Base:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, *_):
        try:
            self.con.rollback() if exc_type else self.con.commit()
        finally:
            self.con.close()


class Lite(_Base):
    def __init__(self):
        self.con = sqlite3.connect(SQLITE_FILE)
        self.con.row_factory = sqlite3.Row

    def execute(self, sql, args=()):
        return self.con.execute(sql, args)

    def lock(self):
        if not self.con.in_transaction:
            self.con.execute("BEGIN IMMEDIATE")

    def create_tables(self):
        for name, cols in TABLES.items():
            self.con.execute(f"CREATE TABLE IF NOT EXISTS {name}({cols})")


class Pg(_Base):
    def __init__(self):
        import psycopg
        # prepare_threshold=None: ตัวรวมการเชื่อมต่อของ Supabase (transaction mode) ใช้ prepared statement ไม่ได้
        opts = dict(row_factory=_row_factory, prepare_threshold=None, connect_timeout=10)
        if PG_URL:
            self.con = psycopg.connect(_clean_url(PG_URL), **opts)
        else:
            parts = {k: v for k, v in PG_PARTS.items() if v}
            if parts["host"] not in ("localhost", "127.0.0.1"):
                parts["sslmode"] = "require"
            self.con = psycopg.connect(**parts, **opts)

    def execute(self, sql, args=()):
        sql = sql.replace(" LIKE ?", " ILIKE ?").replace("?", "%s")
        return self.con.execute(sql, list(args))

    def lock(self):
        """กันเลขรายงานชนกันตอนหลายคนบันทึกพร้อมกัน (ปลดเองเมื่อจบ transaction)"""
        self.con.execute("SELECT pg_advisory_xact_lock(7001)")

    def create_tables(self):
        for name, cols in TABLES.items():
            cols = cols.replace("id INTEGER PRIMARY KEY", "id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY", 1) \
                if cols.startswith("id ") else cols
            if self.con.execute("SELECT to_regclass(%s)", (name,)).fetchone()[0] is not None:
                continue
            self.con.execute(f"CREATE TABLE IF NOT EXISTS {name}({cols})")
            # ปิดไม่ให้อ่านผ่าน API สาธารณะของ Supabase (ตัวเว็บต่อฐานข้อมูลตรง จึงไม่กระทบ)
            self.con.execute(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")


def db():
    return Pg() if USE_PG else Lite()
