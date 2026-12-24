# ذخیره‌سازی محلی SQLite: تحلیل‌های ذخیره‌شده، اسنپ‌شات لحظه‌ای، سبد طلا، تاریخچهٔ حباب
import json
import sqlite3
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DB = DATA / "bourseview.db"
_LOCK = threading.RLock()


def _conn():
    DATA.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=15, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _LOCK, _conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS analyses (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              name TEXT NOT NULL,
              symbol TEXT NOT NULL,
              tf TEXT, adjust TEXT,
              indicators TEXT, drawings TEXT,
              created_at INTEGER
            );
            CREATE TABLE IF NOT EXISTS snapshots (
              sym TEXT NOT NULL, ts INTEGER NOT NULL,
              price REAL, vol REAL
            );
            CREATE INDEX IF NOT EXISTS ix_snap ON snapshots(sym, ts);
            CREATE TABLE IF NOT EXISTS gold_portfolio (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              asset TEXT NOT NULL, side TEXT NOT NULL DEFAULT 'buy',
              qty REAL NOT NULL, price REAL NOT NULL,
              ts INTEGER, note TEXT
            );
            CREATE TABLE IF NOT EXISTS gold_history (
              ts INTEGER PRIMARY KEY, data TEXT
            );
            CREATE TABLE IF NOT EXISTS stock_portfolio (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              sym TEXT NOT NULL, name TEXT,
              side TEXT NOT NULL DEFAULT 'buy',
              qty REAL NOT NULL, price REAL NOT NULL,
              ts INTEGER, note TEXT
            );
            """
        )


# ---------- تحلیل‌های ذخیره‌شده ----------
def save_analysis(name, symbol, tf, adjust, indicators, drawings=None):
    init()
    with _LOCK, _conn() as c:
        cur = c.execute(
            "INSERT INTO analyses(name,symbol,tf,adjust,indicators,drawings,created_at)"
            " VALUES(?,?,?,?,?,?,?)",
            (name, symbol, tf, adjust, json.dumps(indicators, ensure_ascii=False),
             json.dumps(drawings or [], ensure_ascii=False), int(time.time())),
        )
        return cur.lastrowid


def list_analyses(limit=200):
    init()
    with _LOCK, _conn() as c:
        rows = c.execute(
            "SELECT * FROM analyses ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["indicators"] = json.loads(d.get("indicators") or "[]")
        except Exception:
            d["indicators"] = []
        try:
            d["drawings"] = json.loads(d.get("drawings") or "[]")
        except Exception:
            d["drawings"] = []
        out.append(d)
    return out


def count_analyses():
    init()
    with _LOCK, _conn() as c:
        return c.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]


def delete_analysis(aid):
    init()
    with _LOCK, _conn() as c:
        c.execute("DELETE FROM analyses WHERE id=?", (aid,))


# ---------- اسنپ‌شات لحظه‌ای (برای کندل میان‌روز) ----------
def record_snapshots(items):
    """items: [(sym, price, vol)] — فقط تغییرات ذخیره می‌شود."""
    if not items:
        return
    init()
    ts = int(time.time())
    with _LOCK, _conn() as c:
        c.executemany(
            "INSERT INTO snapshots(sym,ts,price,vol) VALUES(?,?,?,?)",
            [(s, ts, float(p), float(v or 0)) for s, p, v in items if p],
        )


def snapshots(sym, since_ts=0):
    init()
    with _LOCK, _conn() as c:
        rows = c.execute(
            "SELECT ts, price, vol FROM snapshots WHERE sym=? AND ts>? ORDER BY ts",
            (sym, since_ts),
        ).fetchall()
    return [(r["ts"], r["price"], r["vol"]) for r in rows]


def prune_snapshots(keep_days=10):
    init()
    cut = int(time.time()) - keep_days * 86400
    with _LOCK, _conn() as c:
        c.execute("DELETE FROM snapshots WHERE ts<?", (cut,))


# ---------- سبد طلا ----------
def gold_add(asset, side, qty, price, note=""):
    init()
    with _LOCK, _conn() as c:
        cur = c.execute(
            "INSERT INTO gold_portfolio(asset,side,qty,price,ts,note) VALUES(?,?,?,?,?,?)",
            (asset, side, float(qty), float(price), int(time.time()), note),
        )
        return cur.lastrowid


def gold_rows():
    init()
    with _LOCK, _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM gold_portfolio ORDER BY id DESC")]


def gold_delete(rid):
    init()
    with _LOCK, _conn() as c:
        c.execute("DELETE FROM gold_portfolio WHERE id=?", (rid,))


def gold_clear():
    init()
    with _LOCK, _conn() as c:
        c.execute("DELETE FROM gold_portfolio")


# ---------- تاریخچهٔ حباب طلا ----------
def gold_history_save(data):
    init()
    with _LOCK, _conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO gold_history(ts,data) VALUES(?,?)",
            (int(time.time()), json.dumps(data, ensure_ascii=False)),
        )


def gold_history_list(limit=30):
    init()
    with _LOCK, _conn() as c:
        rows = c.execute(
            "SELECT ts,data FROM gold_history ORDER BY ts DESC LIMIT ?", (limit,)
        ).fetchall()
    out = []
    for r in rows:
        try:
            out.append((r["ts"], json.loads(r["data"])))
        except Exception:
            pass
    return out


# ---------- پرتفوی سهام (گزارش پلاتینیوم) ----------
def pf_add(sym, name, side, qty, price, note=""):
    init()
    with _LOCK, _conn() as c:
        cur = c.execute(
            "INSERT INTO stock_portfolio(sym,name,side,qty,price,ts,note) VALUES(?,?,?,?,?,?,?)",
            (sym, name or sym, side, float(qty), float(price), int(time.time()), note),
        )
        return cur.lastrowid


def pf_rows():
    init()
    with _LOCK, _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM stock_portfolio ORDER BY id DESC")]


def pf_delete(rid):
    init()
    with _LOCK, _conn() as c:
        c.execute("DELETE FROM stock_portfolio WHERE id=?", (rid,))


def pf_clear():
    init()
    with _LOCK, _conn() as c:
        c.execute("DELETE FROM stock_portfolio")
