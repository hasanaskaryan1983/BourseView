#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""رادار بازار — اپ ساده و شخصی برای رصد لحظه‌ای TSETMC.

اجرا:
    python3 server.py            # حالت واقعی، پورت 8552
    python3 server.py --port 8551
    python3 server.py --demo     # فقط برای آزمایش رابط و هشدارها با داده ساختگی

داده‌ها دقیقاً از TSETMC خوانده می‌شوند و هر جا داده نبود «—» یا پیام صادقانه نمایش داده می‌شود.
"""
import argparse
import hashlib
import json
import math
import re
import sqlite3
import sys
import threading
import time
import unicodedata
import warnings
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

import httpx

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DATA.mkdir(parents=True, exist_ok=True)
INDEX_HTML = ROOT / "index.html"
ICONS_DIR = ROOT / "icons"
MANIFEST_FILE = ROOT / "manifest.webmanifest"
SW_FILE = ROOT / "sw.js"
FONT_PATH = ROOT.parent / "app" / "assets" / "fonts" / "Vazirmatn-Regular.ttf"

DEMO = False
DB_PATH = DATA / "radar.db"
DIAG_PATH = DATA / "diag.txt"
SERVER_LOG = DATA / "server.log"
APP_VER = "28"
LIVE_KEYS = ("status", "last_update", "market_open", "stocks", "counts",
             "sell_queues", "buy_queues", "smart_in", "smart_out", "big_in", "big_out", "big_edge", "volume",
             "blocks", "block_status", "big_done_ts", "big_diag", "source")

CDN = "https://cdn.tsetmc.com/api"
HDR = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Mobile Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.6",
    "Referer": "https://main.tsetmc.com/",
    "Origin": "https://main.tsetmc.com",
}
HAMT = 1e13          # ۱ همت = هزار میلیارد تومان = ۱۰^۱۳ ریال
BIG_ORDER_HAMT = 0.003   # پول هوشمند: سفارش دست‌کم ۳ میلیارد تومان (۳×۱۰^۱۰ ریال = ۰٫۰۰۳ همت)
WATCH_Q_ALL = ("/ClosingPrice/GetMarketWatch?market=0&industrialGroup=&showTraded=false"
               "&withBestLimits=true&hEven=0&RefID=0" +
               "".join(f"&paperTypes%5B{i}%5D={i + 1}" for i in range(9)))
# فقط سهام (paperTypes=1) تا حجم پاسخ کمتر شود؛ اگر کمتر از ۳۰ سهم برگشت، نسخهٔ کامل خوانده می‌شود.
WATCH_Q_STOCK = ("/ClosingPrice/GetMarketWatch?market=0&industrialGroup=&showTraded=false"
                 "&withBestLimits=true&hEven=0&RefID=0&paperTypes%5B0%5D=1")
# فهرست کامل و سبک (بدون بهترین خرید/فروش) برای دریافت نام همهٔ نمادها
# فهرست کامل سهام برای تاریخچه — همهٔ نوع‌های کاغذ مثل دیده‌بان زنده (بورس، فرابورس، پایه)
WATCH_Q_LIST = ("/ClosingPrice/GetMarketWatch?market=0&industrialGroup=&showTraded=false"
                "&withBestLimits=false&hEven=0&RefID=0" +
                "".join(f"&paperTypes%5B{i}%5D={i + 1}" for i in range(9)))
# فهرست کامل نمادهای TSETMC (شامل سهم‌های بسته/متوقف) و فهرست تعلیق‌شده‌ها
TSE_INSTR_URLS = [
    "https://service.tsetmc.com/tsev2/data/TseClient2.aspx?t=Instrument&a=0",
    "http://service.tsetmc.com/tsev2/data/TseClient2.aspx?t=Instrument&a=0",
]
SUP_URLS = [CDN + "/Supervision/GetSupervisionListBySourceID/1/3",
            CDN + "/Supervision/GetSupervisionListBySourceID/2/3"]
STOCK_VALID_DAYS = 365   # نمادی که بیش از یک سال معامله/قیمت ندارد، حذف‌شده حساب می‌شود
OLD_WATCH_URLS = [
    "https://old.tsetmc.com/tsev2/data/MarketWatchPlus.aspx?h=0",
    "http://old.tsetmc.com/tsev2/data/MarketWatchPlus.aspx?h=0",
]
OLD_WATCH_COLS = ["ins_code", "isin", "l18", "l30", "heven", "pf", "pc", "pl", "tno",
                  "tvol", "tval", "pmin", "pmax", "py", "eps", "bvol", "visitcount",
                  "flow", "cs", "tmax", "tmin", "z", "yval", "predtran", "buyop", "cgrvalcot"]
# معاملات بلوکی: GetTradeTop/Block/{flow} — flow 1 بورس، 2 فرابورس (BlockOTC)، 11/12 بازار اول و دوم
BLOCK_URLS = [
    CDN + "/ClosingPrice/GetTradeTop/Block/1/60",
    CDN + "/ClosingPrice/GetTradeTop/Block/12/60",
    CDN + "/ClosingPrice/GetTradeTop/Block/11/60",
    CDN + "/ClosingPrice/GetTradeTop/Block/2/60",
]
# بازه‌ها بر حسب روز تقویمی هستند (۱ روز = یک روز کاری قبل) تا با نمودارهای مرجع هم‌خوان باشند؛
# برای سهم‌های متوقف/کم‌معامله، شمردن «تعداد ردیف» بازه را اشتباه طولانی می‌کرد.
PERIODS = [("1d", 1), ("1w", 7), ("2w", 14), ("3w", 21), ("1m", 30),
           ("2m", 60), ("3m", 90), ("6m", 180), ("1y", 365)]
PERIOD_RET = {"1w": 7, "2w": 14, "1m": 30, "3m": 90, "6m": 180, "1y": 365}
DEFAULTS = {
    "alert_queue": True,
    "alert_smart": True,
    "alert_vol": True,
    "alert_block": True,
    "queue_drop_pct": 30.0,
    "queue_window": 30,
    "queue_min_hamt": 0.5,
    "smart_window": 180,
    "smart_min_hamt": 1.0,
    "vol_mult": 2.0,
    "vol_min_hamt": 2.0,
    "big_min_hamt": 0.003,
    "prefetch_auto": True,
    "poll_interval": 3,
}

TZ_TEHRAN = timezone(timedelta(hours=3, minutes=30))
try:
    from zoneinfo import ZoneInfo
    TZ_TEHRAN = ZoneInfo("Asia/Tehran")
except Exception:
    pass

LOCK = threading.RLock()
STATE = {
    "status": "در حال اتصال به TSETMC…",
    "last_update": None,
    "last_ts": 0,
    "market_open": False,
    "watch_rows": 0,
    "stocks": 0,
    "counts": {},
    "sell_queues": [],
    "buy_queues": [],
    "smart_in": [],
    "smart_out": [],
    "big_in": [],
    "big_out": [],
    "big_edge": [],
    "big_done": {},
    "big_done_ts": None,
    "big_diag": {},
    "volume": [],
    "blocks": [],
    "block_status": {"ok": False, "msg": "هنوز بررسی نشده", "ts": None},
    "alerts_recent": [],
    "day": {},
    "max_alert_id": 0,
    "phase": "",
    "source": "—",
}
LIVE_SNAP = [None]  # آخرین نسخهٔ آمادهٔ STATE برای وقتی قفل STATE آزاد نیست
TRADE_DAY = {"day": 0, "ts": 0.0}  # تاریخ واقعی روز معاملاتی از TSETMC (کش کوتاه)
QHIST = {}          # code -> deque[(ts, queue_vol, queue_price, kind)]
FLOWHIST = {}       # code -> deque[(ts, net_hamt)]
HIST_STATE = {"loaded": False, "saved": 0.0}
CT_MODES = {"live_all": False, "old_ok": False, "old_last": 0.0}   # وضعیت ClientTypeAll زنده (نسخهٔ قدیمی)
CT_TS = {}          # code -> زمان آخرین دریافت زندهٔ حقیقی/حقوقی همان نماد
COOL = {}           # (code, kind) -> ts
VOL_ALERTED = set() # (day_even, code)
FLOW_ALERTED_DAY = set()
UNIVERSE = {}       # code -> (sym, name)
PREP_VER = "v7"      # نسخهٔ کش آماده‌سازی تاریخچه؛ با فهرست تازهٔ سهم‌ها دوباره اجرا می‌شود (فقط نمادهای تازه گرفته می‌شوند)
HIST_VER = "v5"      # نسخهٔ خود تاریخچه؛ تغییرش همهٔ تاریخچه‌ها را از TSETMC دوباره می‌خواند
STOCK_ISIN_PREFIXES = ("IRO1", "IRO3", "IRO5", "IRO7")  # بورس، فرابورس، نوآفرین، بازار پایه
ALL_STOCKS = {"day": "", "ts": 0.0, "src": "", "items": {}}  # code -> [sym, name, last_price, last_deven]
ALL_STOCKS_LOCK = threading.Lock()
ALL_STOCKS_BUSY = [False]
PREP = {"status": "idle", "done": 0, "total": 0, "ok_hist": 0, "ok_ct": 0, "ok_adj": 0,
        "day": "", "msg": "", "started": None, "finished": None}
PREP_RUNNING = [False]
AVG_CACHE = {"day": "", "ver": None, "de": 0, "avg": {}}
DATA_VER = [0]       # با هر به‌روزرسانی پایگاه‌دادهٔ تاریخچه زیاد می‌شود
ROWS_CACHE = {"ver": -1, "hist": None, "names": None, "ct": None, "ctnames": None, "adj": None}
TOPS_CACHE = {}       # n -> (ver, ts, result)
TOPS_TTL = 30.0       # ثانیه؛ بعد از آن پاسخ کهنه فوری برمی‌گردد و تازه‌سازی در پس‌زمینه انجام می‌شود
TOPS_BUSY = set()
IND_CACHE = {"ver": -1, "ts": 0.0, "data": None}
IND_TTL = 60.0        # ثانیه؛ مثل بالا
IND_BUSY = [False]
CFG = dict(DEFAULTS)
SETTINGS_LOADED = [False]


# ---------------------------------------------------------------- utilities
def now_tehran():
    return datetime.now(TZ_TEHRAN)


def day_even(dt=None):
    return int((dt or now_tehran()).strftime("%Y%m%d"))


def day_str(dt=None):
    return (dt or now_tehran()).strftime("%Y-%m-%d")


def last_market_day(dt=None):
    """آخرین روز کاری (شنبه تا چهارشنبه) تا امروز؛ برای وقتی دیده‌بان تاریخ نمی‌دهد."""
    dt = dt or now_tehran()
    for _ in range(7):
        if dt.weekday() not in (3, 4):
            return int(dt.strftime("%Y%m%d"))
        dt = dt - timedelta(days=1)
    return int(dt.strftime("%Y%m%d"))


def num(x, default=0.0):
    try:
        v = float(str(x).replace(",", "").strip())
        return v if math.isfinite(v) else default
    except Exception:
        return default


DUP_MARKETS = ("G3", "B1", "B2", "O1", "1O")  # معاملات جبرانی، بلوکی، آد-لات


def is_dup_symbol(sym):
    """نسخهٔ تکراری همان سهم در بازار جبرانی/بلوکی/آد-لات (مثل قزوین3، سخوز3، سخوز4).
    این ابزارها همان ISIN شرکت اصلی را دارند ولی تاریخچه و قیمت جدا و کم‌رمق دارند؛
    اگر در تحلیل بیایند، RSI اشتباه به نام سهم اصلی ثبت می‌شود."""
    return bool(re.search(r"[0-9۰-۹]$", str(sym or "").strip()))


def bad_symbol(sym):
    """نماد تکراری (پسوند عددی مثل قزوین3/سخوز3) یا حق‌تقدم (پسوند ح) — در هیچ بخشی نمایش داده نمی‌شود."""
    s = str(sym or "").strip()
    return is_dup_symbol(s) or s.endswith("ح")


def is_stock(it):
    """فقط سهم عادی (بورس/فرابورس/نوآفرین/بازار پایه)؛ صندوق/آتی/اختیار/حق تقدم و
    نسخه‌های تکراری جبرانی/بلوکی/آد-لات کنار گذاشته می‌شود."""
    # کدهای yVal سهم عادی: ۳۰۰ = سهم بورس، ۳۰۳ = سهم فرابورس، ۳۰۹ = سهم بازار پایه، ۳۱۳ = شرکت‌های کوچک و متوسط
    yv = int(num(it.get("yVal") or it.get("yval")))
    sym = str(it.get("lva") or it.get("lVal18AFC") or "").strip()
    cg = str(it.get("cGrValCot") or it.get("cgrValCot") or it.get("cgrvalcot") or "").strip().upper()
    if cg in DUP_MARKETS or is_dup_symbol(sym):
        return False
    if yv in (300, 303, 309, 313):
        return True
    if yv in (301, 302, 304, 306, 307, 311, 312, 316, 317, 318, 319, 320, 321, 322, 323):
        return False
    isin = str(it.get("insID") or it.get("cIsin") or "").strip().upper()
    if isin.startswith(STOCK_ISIN_PREFIXES):
        return True
    if isin:
        return False
    return bool(sym) and len(sym) <= 8 and not any(c.isdigit() for c in sym) and not sym.endswith("ح")


FUND_NAME_WORDS = ("صندوق", "اوراق", "تسهیلات", "گواهی", "اختیار", "حق تقدم", "سلف")


def is_stock_symbol(sym, name=""):
    """تشخیص سهم عادی از نام/نماد (برای ردیف‌های بلوکی و هشدارهای قدیمی که yVal ندارند).
    نماد بلوکی سهم یک پسوند عددی دارد (مثل خساپا4)؛ پایهٔ آن باید در فهرست سهم‌های واقعی باشد."""
    s = str(sym or "").strip()
    n = str(name or "")
    if not s:
        return False
    if any(w in n for w in FUND_NAME_WORDS) or any(w in s for w in ("صندوق", "اوراق", "حق تقدم")):
        return False
    base = re.sub(r"\d+$", "", s).strip()
    try:
        syms = {v[0] for v in UNIVERSE.values()}
    except Exception:
        syms = set()
    if s in syms or base in syms:
        return True
    if not syms:
        # اگر فهرست سهم‌ها هنوز نیامده، فقط نماد بدون رقم/حق تقدم را بپذیر (صندوق‌ها از نام رد شدند)
        return bool(base) and len(base) <= 8 and not re.search(r"[A-Za-z0-9]", base)
    return False


def market_hours(dt=None):
    dt = dt or now_tehran()
    if dt.weekday() in (3, 4):  # پنجشنبه/جمعه
        return False
    mins = dt.hour * 60 + dt.minute
    return 8 * 60 + 50 <= mins <= 13 * 60 + 10


# ---------------------------------------------------------------- DB
def db():
    con = sqlite3.connect(DB_PATH, timeout=15)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=8000")
    return con


def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS hist(code TEXT PRIMARY KEY, sym TEXT, name TEXT, updated TEXT, rows TEXT);
        CREATE TABLE IF NOT EXISTS cthist(code TEXT PRIMARY KEY, sym TEXT, name TEXT, updated TEXT, rows TEXT);
        CREATE TABLE IF NOT EXISTS adjust(code TEXT PRIMARY KEY, updated TEXT, events TEXT);
        CREATE TABLE IF NOT EXISTS day(code TEXT PRIMARY KEY, dEven INTEGER, data TEXT);
        CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, day INTEGER,
            kind TEXT, sym TEXT, name TEXT, code TEXT, msg TEXT, data TEXT);
        CREATE TABLE IF NOT EXISTS blocks(h TEXT PRIMARY KEY, ts REAL, day INTEGER, data TEXT);
        CREATE TABLE IF NOT EXISTS signals(day INTEGER, kind TEXT, code TEXT, sym TEXT, name TEXT, ts REAL, score REAL, data TEXT,
            PRIMARY KEY(day, kind, code));
        CREATE TABLE IF NOT EXISTS livehist(code TEXT PRIMARY KEY, day INTEGER, flow TEXT, qhist TEXT, ts REAL);
        """)
    try:
        with db() as con:
            r = con.execute("SELECT COALESCE(MAX(id),0) FROM alerts").fetchone()
            STATE["max_alert_id"] = int(r[0] or 0)
    except Exception:
        pass
    purge_dup_data()


def purge_dup_data():
    """ردیف‌های ذخیره‌شدهٔ نسخه‌های تکراری (قزوین3، سخوز3، ...) و حق‌تقدم را یک بار برای همیشه از پایگاه‌داده پاک می‌کند.
    هشدارهای بلوکی دست نمی‌خورند چون نماد بازار بلوکی خودش پسوند ۴ دارد."""
    try:
        bad_codes = set()
        with db() as con:
            for t in ("hist", "cthist"):
                for code, sym in con.execute(f"SELECT code,sym FROM {t}").fetchall():
                    if bad_symbol(sym):
                        con.execute(f"DELETE FROM {t} WHERE code=?", (code,))
                        bad_codes.add(code)
            for (sym,) in con.execute("SELECT DISTINCT sym FROM signals").fetchall():
                if bad_symbol(sym):
                    con.execute("DELETE FROM signals WHERE sym=?", (sym,))
            for (sym,) in con.execute("SELECT DISTINCT sym FROM alerts").fetchall():
                if bad_symbol(sym):
                    con.execute("DELETE FROM alerts WHERE sym=? AND kind<>'block'", (sym,))
            for code in bad_codes:
                con.execute("DELETE FROM adjust WHERE code=?", (code,))
                con.execute("DELETE FROM livehist WHERE code=?", (code,))
                con.execute("DELETE FROM day WHERE code=?", (code,))
    except Exception:
        pass


def kv_get(k, default=None):
    try:
        with db() as con:
            r = con.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
        return json.loads(r[0]) if r else default
    except Exception:
        return default


def kv_set(k, v):
    try:
        with db() as con:
            con.execute("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                        (k, json.dumps(v, ensure_ascii=False)))
    except Exception:
        pass


def load_cfg():
    raw = kv_get("settings", {})
    cfg = dict(DEFAULTS)
    if isinstance(raw, dict):
        for k, v in raw.items():
            if k in cfg:
                try:
                    cfg[k] = type(DEFAULTS[k])(v) if isinstance(DEFAULTS[k], (int, float)) and not isinstance(DEFAULTS[k], bool) else bool(v) if isinstance(DEFAULTS[k], bool) else v
                except Exception:
                    pass
    CFG.clear()
    CFG.update(cfg)
    SETTINGS_LOADED[0] = True
    return CFG


def save_cfg(new):
    cfg = dict(DEFAULTS)
    for k, dv in DEFAULTS.items():
        if k in new:
            try:
                cfg[k] = bool(new[k]) if isinstance(dv, bool) else (type(dv)(new[k]) if isinstance(dv, (int, float)) else new[k])
            except Exception:
                cfg[k] = dv
    cfg["queue_window"] = max(5, min(300, int(cfg["queue_window"])))
    cfg["smart_window"] = max(10, min(1800, int(cfg["smart_window"])))
    cfg["queue_drop_pct"] = max(1.0, min(95.0, float(cfg["queue_drop_pct"])))
    cfg["queue_min_hamt"] = max(0.0, float(cfg["queue_min_hamt"]))
    cfg["smart_min_hamt"] = max(0.0, float(cfg["smart_min_hamt"]))
    cfg["vol_mult"] = max(1.05, float(cfg["vol_mult"]))
    cfg["vol_min_hamt"] = max(0.0, float(cfg["vol_min_hamt"]))
    cfg["big_min_hamt"] = max(0.0001, min(100.0, float(cfg["big_min_hamt"])))
    cfg["poll_interval"] = max(2, min(15, int(cfg["poll_interval"])))
    kv_set("settings", cfg)
    CFG.clear()
    CFG.update(cfg)
    return cfg


def cfg_effective():
    c = dict(CFG if SETTINGS_LOADED[0] else load_cfg())
    if DEMO:
        c.update(queue_window=6, queue_min_hamt=0.05, smart_window=8, smart_min_hamt=0.05, vol_min_hamt=0.05)
    return c


# ---------------------------------------------------------------- HTTP fetch
def get_json(url, timeout=20, retries=2):
    last = None
    for a in range(retries + 1):
        try:
            with httpx.Client(headers=HDR, timeout=timeout, follow_redirects=True, verify=False) as c:
                r = c.get(url)
                r.raise_for_status()
                return r.json()
        except Exception as e:
            last = e
            if a < retries:
                time.sleep(0.6 * (2 ** a))
    raise last


RL_LOCK = threading.Lock()
RL_LAST = [0.0]


def rl_wait(gap=0.1):
    """فاصلهٔ حداقل بین درخواست‌های تاریخچه تا TSETMC محدودمان نکند."""
    with RL_LOCK:
        w = gap - (time.time() - RL_LAST[0])
        if w > 0:
            time.sleep(w)
        RL_LAST[0] = time.time()


def get_text(url, timeout=20, retries=1):
    last = None
    for a in range(retries + 1):
        try:
            with httpx.Client(headers=HDR, timeout=timeout, follow_redirects=True, verify=False) as c:
                r = c.get(url)
                r.raise_for_status()
                return r.text
        except Exception as e:
            last = e
            if a < retries:
                time.sleep(0.6)
    raise last


def _nz(it, *keys):
    """اولین کلید با مقدار غیرصفر؛ دیده‌بان CDN فیلدهای بلند را صفر و فیلدهای کوتاه (qtj/qtc/pdv/...) را پر می‌کند."""
    for k in keys:
        v = num(it.get(k))
        if v:
            return v
    return 0.0


def _pick_num(it, *keys):
    """اولین مقدار غیرصفر از کلیدهایی که همه یک معنی دارند (نه کلیدهایی با معنی متفاوت)."""
    for k in keys:
        v = num(it.get(k))
        if v:
            return v
    return 0.0


def norm_sym(s):
    """یکسان‌سازی نماد برای مقایسه: ی/ك عربی، نیم‌فاصله، فاصله و اعراب را نادیده می‌گیرد."""
    s = unicodedata.normalize("NFKC", str(s or "")).strip()
    for a, b in (("ي", "ی"), ("ك", "ک"), ("ة", "ه"), ("أ", "ا"), ("إ", "ا"), ("آ", "ا"),
                 ("ؤ", "و"), ("ئ", "ی"), ("\u200c", ""), ("\u200f", ""), ("\u200e", ""),
                 ("\u0640", ""), (" ", ""), ("\t", "")):
        s = s.replace(a, b)
    return s


def _pick_int(it, *keys):
    for k in keys:
        v = num(it.get(k))
        if v:
            return int(v)
    return 0


def _pick_str(it, *keys):
    for k in keys:
        v = it.get(k)
        if v not in (None, ""):
            return str(v).strip()
    return ""


def _norm_cdn_item(it):
    """نگاشت ردیف خام دیده‌بان CDN به کلیدهای استاندارد — همان نگاشت MWNewOldMigration خود TSETMC.
    کلیدهای کوتاه (lva, pdv, pcl, py, pmx, pmn, pMax, pMin, qtj, qtc, ztt) اولویت دارند و
    کلیدهای بلند فقط جایگزین هم‌معنی خودشان‌اند؛ مثلاً pc (مقدار تغییر) هرگز جای pcl نمی‌نشیند."""
    bl = it.get("blDs")
    return {
        "insCode": str(it.get("insCode") or "").strip(),
        "insID": _pick_str(it, "insID", "cIsin", "isin"),
        "lva": _pick_str(it, "lva", "l18", "lVal18AFC", "lVal18"),
        "lvc": _pick_str(it, "lvc", "l30", "lVal30"),
        "yVal": _pick_int(it, "yVal", "yval"),
        "cGrValCot": _pick_str(it, "cGrValCot", "cgrValCot", "cgrvalcot"),
        "pdv": _pick_num(it, "pdv", "pDrCotVal"),
        "pcl": _pick_num(it, "pcl", "pClosing"),
        "py": _pick_num(it, "py", "priceYesterday"),
        "pmx": _pick_num(it, "pmx", "priceMax", "pmax"),
        "pmn": _pick_num(it, "pmn", "priceMin", "pmin"),
        "pMax": _pick_num(it, "pMax", "tmax"),
        "pMin": _pick_num(it, "pMin", "tmin"),
        "qtj": _pick_num(it, "qtj", "tvol", "qTotTran5J"),
        "qtc": _pick_num(it, "qtc", "tval", "qTotCap"),
        "ztt": _pick_num(it, "ztt", "tno", "zTotTran"),
        "dEven": _pick_int(it, "dEven"),
        "hEven": _pick_int(it, "hEven", "heven"),
        "blDs": bl if isinstance(bl, list) else [],
    }


def merge_watch_items(primary, secondary):
    """ادغام دو فهرست استانداردشده بر اساس insCode: هر فیلد خالی با مقدار معتبر منبع دیگر پر می‌شود."""
    by, order = {}, []
    for it in list(primary or []) + list(secondary or []):
        code = it.get("insCode") if isinstance(it, dict) else ""
        if not code:
            continue
        if code not in by:
            by[code] = dict(it)
            order.append(code)
            continue
        cur = by[code]
        for k in ("lva", "lvc", "insID", "yVal", "pdv", "pcl", "py", "pmx", "pmn",
                  "pMax", "pMin", "qtj", "qtc", "ztt", "dEven", "hEven", "blDs"):
            if not cur.get(k) and it.get(k):
                cur[k] = it[k]
    return [by[c] for c in order]


def watch_quality(rows):
    """نسبت ردیف‌های دارای قیمت و نسبت ردیف‌های دارای حجم و ارزش معتبر."""
    if not rows:
        return 0.0, 0.0
    n = len(rows)
    priced = sum(1 for r in rows if num(r.get("last")) > 0 and num(r.get("close")) > 0)
    traded = sum(1 for r in rows if num(r.get("vol")) > 0 and num(r.get("val")) > 0)
    return priced / n, traded / n


def _pick_book_lv1(bl):
    """سطح ۱ دفتر سفارش از blDs یا bestLimits: ردیف n/number=1؛ ردیف n=0 یعنی دفتر خالی."""
    rows = [x for x in (bl or []) if isinstance(x, dict)]
    if not rows:
        return None
    numbered = any(x.get("n") is not None or x.get("N") is not None
                   or x.get("number") is not None or x.get("level") is not None for x in rows)
    if numbered:
        for x in rows:
            lvl = x.get("n", x.get("N", x.get("number", x.get("level"))))
            if int(num(lvl)) == 1:
                return x
        return None
    return rows[0]


def _book_from_lv(x):
    """قیمت/حجم بهترین خرید و فروش از یک ردیف دفتر (هر دو قالب TSETMC)."""
    if not x:
        return 0.0, 0.0, 0.0, 0.0
    bp = _pick_num(x, "pmd", "pMeDem", "pd", "bid_price")
    bq = _pick_num(x, "qmd", "qTitMeDem", "qd", "bid_volume")
    ap = _pick_num(x, "pmo", "pMeOf", "po", "ask_price")
    aq = _pick_num(x, "qmo", "qTitMeOf", "qo", "ask_volume")
    return bp, bq, ap, aq


def big_levels_from_bl(bl):
    """سفارش‌های بزرگ دفتر سفارش (پول هوشمند): همهٔ ردیف‌های موجود در blDs/BestLimits
    که ارزش هر ردیف (قیمت × حجم) دست‌کم ۳ میلیارد تومان است.
    خروجی: (سفارش‌های خرید، سفارش‌های فروش) — هر کدام [{"p": قیمت, "q": حجم, "hamt": ارزش همت}]،
    مرتب از سنگین‌ترین. TSETMC حجم هر قیمت را تجمیعی می‌دهد؛ پس «تعداد» یعنی تعداد قیمت‌هایی
    که سفارش بزرگ دارند، نه تعداد تک‌تک کدهای معاملاتی."""
    buys, sells, seen = [], [], set()
    for x in (bl or []):
        if not isinstance(x, dict):
            continue
        bp, bq, ap, aq = _book_from_lv(x)
        for side, p, q in (("b", bp, bq), ("s", ap, aq)):
            if p <= 0 or q <= 0:
                continue
            hamt = p * q / HAMT
            if hamt + 1e-12 < BIG_ORDER_HAMT:
                continue
            key = (side, round(p, 2), round(q, 2))
            if key in seen:
                continue
            seen.add(key)
            (buys if side == "b" else sells).append({"p": p, "q": q, "hamt": round(hamt, 4)})
    buys.sort(key=lambda z: -z["hamt"])
    sells.sort(key=lambda z: -z["hamt"])
    return buys, sells


def detect_queue(r):
    """صف واقعی: قیمت آخر روی کف/سقف مجاز، سفارش واقعی روی همان قیمت و نبودن سفارش قابل‌معاملهٔ طرف مقابل."""
    last = num(r.get("last")); yest = num(r.get("yest"))
    pmin = num(r.get("pmin")); pmax = num(r.get("pmax"))
    low = num(r.get("low")); high = num(r.get("high"))
    bid_p = num(r.get("bid_p")); bid_q = num(r.get("bid_q"))
    ask_p = num(r.get("ask_p")); ask_q = num(r.get("ask_q"))
    if last <= 0 or pmin <= 0 or pmax <= 0 or pmin >= pmax:
        return None, 0.0, 0.0
    # دامنهٔ مجاز همیشه حول قیمت دیروز نیست (بازار پایه، نوسان بیشتر، سهم تازه)؛
    # پس فقط کف و سقف خود TSETMC و بودن قیمت داخل آن‌ها مهم است.
    tol_edge = max(pmin, pmax) * 0.001
    if last < pmin - tol_edge or last > pmax + tol_edge:
        return None, 0.0, 0.0
    tol_lo = pmin * 0.0005
    if ask_p > 0 and ask_q >= 1 and abs(last - pmin) <= tol_lo and abs(ask_p - pmin) <= tol_lo:
        if (low <= 0 or low <= pmin + tol_lo) and (bid_p <= 0 or bid_p < pmin - tol_lo or bid_q <= 0):
            return "sell", ask_q, pmin
    tol_hi = pmax * 0.0005
    if bid_p > 0 and bid_q >= 1 and abs(last - pmax) <= tol_hi and abs(bid_p - pmax) <= tol_hi:
        if (high <= 0 or high >= pmax - tol_hi) and (ask_p <= 0 or ask_p > pmax + tol_hi or ask_q <= 0):
            return "buy", bid_q, pmax
    return None, 0.0, 0.0


def fetch_best_limits(code, timeout=4):
    """دفتر سفارش ۵ سطحی یک نماد از TSETMC."""
    j = get_json(f"{CDN}/BestLimits/{code}", timeout=timeout, retries=0)
    rows = None
    if isinstance(j, dict):
        rows = j.get("bestLimits") if j.get("bestLimits") is not None else j.get("bestLimitsHistory")
    return rows if isinstance(rows, list) else []


def fill_missing_books(rows, limit=30):
    """نمادهایی که روی کف/سقف مجاز هستند ولی دفتر سفارش‌شان از دیده‌بان نیامد را از BestLimits کامل می‌کند."""
    cand = []
    for r in rows or []:
        if r.get("queue"):
            continue
        last = num(r.get("last")); yest = num(r.get("yest"))
        pmin = num(r.get("pmin")); pmax = num(r.get("pmax"))
        if last <= 0 or pmin <= 0 or pmax <= 0 or pmin >= pmax:
            continue
        tol_lo = pmin * 0.0005; tol_hi = pmax * 0.0005
        if abs(last - pmin) <= tol_lo:
            if num(r.get("ask_p")) > 0 and num(r.get("ask_q")) >= 1:
                continue
        elif abs(last - pmax) <= tol_hi:
            if num(r.get("bid_p")) > 0 and num(r.get("bid_q")) >= 1:
                continue
        else:
            continue
        cand.append(r)
        if len(cand) >= limit:
            break
    if not cand:
        return 0

    def one(r):
        try:
            bls = fetch_best_limits(r["code"])
            lv = _pick_book_lv1(bls)
            bp, bq, ap, aq = _book_from_lv(lv)
            if lv and ((bp > 0 and bq > 0) or (ap > 0 and aq > 0)):
                r["bid_p"], r["bid_q"], r["ask_p"], r["ask_q"] = bp, bq, ap, aq
                r["has_book"] = True
                r["big_buy"], r["big_sell"] = big_levels_from_bl(bls)
                r["big_buy_hamt"] = round(sum(z["hamt"] for z in r["big_buy"]), 4)
                r["big_sell_hamt"] = round(sum(z["hamt"] for z in r["big_sell"]), 4)
                q, qv, qp = detect_queue(r)
                if q:
                    r["queue"], r["qvol"], r["qprice"] = q, qv, qp
                return 1
        except Exception:
            pass
        return 0

    n = 0
    try:
        with ThreadPoolExecutor(max_workers=4) as ex:
            for got in ex.map(one, cand):
                n += got
    except Exception:
        pass
    return n


def parse_watch(items, ct_map=None, de=None):
    """پارس دیده‌بان به ردیف‌های تمیز. ورودی از _norm_cdn_item یا fetch_watch_old رد شده است.
    صف از blDs سطح ۱ (ردیف n=1) خوانده می‌شود."""
    out = []
    ct_map = ct_map or {}
    base_de = int(num(de)) if de else 0
    for it in items or []:
        try:
            if not isinstance(it, dict):
                continue
            code = str(it.get("insCode") or "").strip()
            sym = str(it.get("lva") or "").strip()
            if not code or not sym or not is_stock(it):
                continue
            last = num(it.get("pdv"))
            close = num(it.get("pcl"))
            if close <= 0:
                close = last
            if last <= 0:
                last = close
            # سهم بسته (مجمع/توقف ناظر) امروز قیمت ندارد؛ در فهرست و شمارش سهم‌ها می‌ماند
            # ولی وارد صف، پول حقیقی، حجم و هشدار نمی‌شود (عدد ساختگی ساخته نمی‌شود).
            closed = last <= 0 or close <= 0
            if closed:
                last = 0.0
                close = 0.0
            yest = num(it.get("py"))
            # سقف/کف مجاز روز (دامنه نوسان) فقط از pMax/pMin؛ کف/سقف معامله‌شده از pmn/pmx
            pmax = num(it.get("pMax"))
            pmin = num(it.get("pMin"))
            high = num(it.get("pmx"))
            low = num(it.get("pmn"))
            vol = num(it.get("qtj"))
            val = num(it.get("qtc"))
            trades = num(it.get("ztt"))
            d_even = int(num(it.get("dEven")) or 0)
            if d_even <= 19000000:
                # دیده‌بان CDN معمولاً dEven را صفر می‌دهد؛ تاریخ واقعی از GetClosingPriceInfo می‌آید
                d_even = base_de if base_de > 19000000 else last_market_day()
            h_even = int(num(it.get("hEven")))
            # بهترین خرید/فروش سطح ۱ از blDs (مثل کد خود TSETMC: ردیف n=1؛ n=0 یعنی دفتر خالی)
            bl_raw = it.get("blDs") if isinstance(it.get("blDs"), list) else []
            lv1 = _pick_book_lv1(bl_raw)
            bid_p, bid_q, ask_p, ask_q = _book_from_lv(lv1)
            has_book = bool(lv1 and ((bid_p > 0 and bid_q > 0) or (ask_p > 0 and ask_q > 0)))
            big_buy, big_sell = big_levels_from_bl(bl_raw)
            big_buy_hamt = round(sum(z["hamt"] for z in big_buy), 4)
            big_sell_hamt = round(sum(z["hamt"] for z in big_sell), 4)
            c = ct_map.get(code) or {}
            bi = num(c.get("bi_v")); si = num(c.get("si_v"))
            bn = num(c.get("bn_v")); sn = num(c.get("sn_v"))
            net_i_vol = bi - si
            avg_p = (val / vol) if (vol > 0 and val > 0) else 0.0
            net_i_val = net_i_vol * (avg_p or last)
            rec = {
                "code": code, "sym": sym, "name": str(it.get("lvc") or sym).strip(),
                "last": last, "close": close, "yest": yest, "pmax": pmax, "pmin": pmin,
                "high": high, "low": low, "trades": trades,
                "d": round((last / yest - 1) * 100, 2) if (yest > 0 and last > 0) else None,
                "dc": round((close / yest - 1) * 100, 2) if (yest > 0 and close > 0) else None,
                "closed": closed,
                "vol": vol, "val": val, "dEven": d_even, "hEven": h_even,
                "bid_p": bid_p, "bid_q": bid_q, "ask_p": ask_p, "ask_q": ask_q,
                "has_book": has_book,
                "big_buy": big_buy, "big_sell": big_sell,
                "big_buy_hamt": big_buy_hamt, "big_sell_hamt": big_sell_hamt,
                "queue": None, "qvol": 0.0, "qprice": 0.0,
                "bi_v": bi, "si_v": si, "bn_v": bn, "sn_v": sn,
                "net_i_vol": net_i_vol, "net_i_val": net_i_val,
                "net_i_hamt": round(net_i_val / HAMT, 4),
                "ratio_i": round(bi / (bi + si), 3) if (bi + si) > 0 else None,
                "ct": bool(c),
            }
            q, qv, qp = detect_queue(rec)
            rec["queue"], rec["qvol"], rec["qprice"] = q, qv, qp
            out.append(rec)
        except Exception:
            continue
    return out


def fetch_watch():
    """دیده‌بان CDN با کلیدهای استانداردشده. فهرست باید تقریباً کل بازار را داشته باشد؛
    اگر نسخهٔ سبک (فقط سهام) کمتر از ۳۰۰ سهم برگرداند، نسخهٔ کامل خوانده و فهرست بزرگ‌تر انتخاب می‌شود."""
    items = []
    try:
        d = get_json(CDN + WATCH_Q_STOCK, timeout=10, retries=1)
        raw = d.get("marketwatch") or d.get("marketWatch") or []
        items = [_norm_cdn_item(it) for it in raw if isinstance(it, dict)]
        if sum(1 for it in items if is_stock(it)) >= 300:
            return items
    except Exception:
        items = []
    d = get_json(CDN + WATCH_Q_ALL, timeout=15, retries=1)
    raw = d.get("marketwatch") or d.get("marketWatch") or []
    full = [_norm_cdn_item(it) for it in raw if isinstance(it, dict)]
    if sum(1 for it in full if is_stock(it)) >= sum(1 for it in items if is_stock(it)):
        return full
    return items


def fetch_watch_list(timeout=25, retries=2):
    """فهرست کامل نمادها از دیده‌بان CDN (سبک، برای تاریخچه)."""
    d = get_json(CDN + WATCH_Q_LIST, timeout=timeout, retries=retries)
    raw = d.get("marketwatch") or d.get("marketWatch") or []
    return [_norm_cdn_item(it) for it in raw if isinstance(it, dict)]


def parse_tse_instruments(txt):
    """پارس فهرست رسمی نمادهای TSETMC (TseClient2 t=Instrument). هر ردیف ۱۸ تا ۱۹ ستون:
    InsCode, InstrumentID, LatinSymbol, LatinName, CompanyCode, Symbol, Name, CIsin, DEven, Flow,
    LSoc30, CGdSVal, CGrValCot, YMarNSC, CComVal, CSecVal, CSoSecVal, YVal, [SymbolOriginal].
    خروجی: [(code, sym, name, deven)] فقط برای سهم‌های عادی."""
    out = []
    seen = set()
    for row in re.split(r"[;\r\n]+", txt or ""):
        f = [x.strip() for x in row.split(",")]
        if len(f) < 18:
            continue
        code, sym, name = f[0], f[5], f[6]
        if not code or not sym or not code.isdigit() or code in seen:
            continue
        it = {"yVal": f[17], "lva": sym, "cGrValCot": f[12], "insID": f[7], "lvc": name}
        if not is_stock(it) or bad_symbol(sym):
            continue
        seen.add(code)
        deven = int(num(f[8]))
        out.append((code, sym, name or sym, deven if deven > 19000000 else 0))
    return out


def fetch_tse_instruments():
    """فهرست همهٔ سهم‌های پذیرفته‌شده (فعال و بسته/متوقف) از سرویس قدیمی TSETMC."""
    for u in TSE_INSTR_URLS:
        try:
            rows = parse_tse_instruments(get_text(u, timeout=25, retries=0))
            if len(rows) >= 200:
                return rows
        except Exception:
            continue
    return []


def fetch_suspended():
    """نمادهای تعلیق‌شدهٔ بورس و فرابورس (Supervision listType=3) — این‌ها در دیده‌بان زنده نیستند."""
    out = {}
    for u in SUP_URLS:
        try:
            d = get_json(u, timeout=12, retries=0)
        except Exception:
            continue
        rows = d.get("supervision") if isinstance(d, dict) else d
        for r in rows or []:
            if not isinstance(r, dict):
                continue
            ins = r.get("instrument") or {}
            code = str(r.get("insCode") or ins.get("insCode") or "").strip()
            sym = str(ins.get("lVal18AFC") or "").strip()
            name = str(ins.get("lVal30") or sym).strip()
            if not code or not sym or bad_symbol(sym):
                continue
            out[code] = (sym, name)
    return out


def load_all_stocks():
    """فهرست ذخیره‌شدهٔ همهٔ سهم‌ها را از پایگاه‌داده به حافظه می‌آورد."""
    d = kv_get("allstocks", {}) or {}
    items = {}
    for row in d.get("items") or []:
        try:
            code, sym, name = str(row[0]), str(row[1]), str(row[2] or row[1])
            if not code or not sym or bad_symbol(sym):
                continue
            items[code] = [sym, name, num(row[3]), int(num(row[4]))]
        except Exception:
            continue
    with ALL_STOCKS_LOCK:
        ALL_STOCKS.update({"day": d.get("day") or "", "ts": num(d.get("ts")),
                           "src": d.get("src") or "", "items": items})


def refresh_all_stocks(force=False):
    """فهرست یکجای همهٔ سهم‌ها (فعال + بسته/متوقف) را روزی یک بار می‌سازد و نگه می‌دارد.
    منبع ۱: فهرست رسمی نمادهای TSETMC (شامل متوقف‌ها). منبع ۲: نمادهای تعلیق‌شده. منبع ۳: تاریخچهٔ خود اپ.
    قیمت آخرین روز هم از تاریخچهٔ ذخیره‌شده خوانده می‌شود."""
    if DEMO or ALL_STOCKS_BUSY[0]:
        return
    today = day_str()
    if not force:
        with ALL_STOCKS_LOCK:
            if ALL_STOCKS.get("day") == today and ALL_STOCKS.get("items"):
                return
    ALL_STOCKS_BUSY[0] = True
    try:
        cutoff = int((now_tehran() - timedelta(days=STOCK_VALID_DAYS)).strftime("%Y%m%d"))
        items = {}
        src = ""
        raw = fetch_tse_instruments()
        if raw:
            for code, sym, name, deven in raw:
                if deven and deven < cutoff:
                    continue  # نماد قدیمی/حذف‌شده
                items[code] = [sym, name, 0.0, deven]
            src = "فهرست نمادها"
        sup = fetch_suspended()
        for code, (sym, name) in sup.items():
            if code not in items:
                items[code] = [sym, name, 0.0, 0]
        if sup:
            src = (src + " + تعلیق‌شده‌ها") if src else "تعلیق‌شده‌ها"
        # نمادهای شناخته‌شده در تاریخچهٔ اپ (اگر فهرست رسمی نیامد یا نمادی جا افتاد)
        try:
            with db() as con:
                for code, sym, name, rows in con.execute("SELECT code,sym,name,rows FROM hist"):
                    if bad_symbol(sym):
                        continue
                    try:
                        rr = json.loads(rows or "[]")
                    except Exception:
                        rr = []
                    if not rr:
                        continue
                    last = rr[-1]
                    ld = int(num(last[0]))
                    if ld < cutoff:
                        continue
                    it = items.get(code)
                    if it is None:
                        items[code] = [sym, name or sym, num(last[1]), ld]
                    elif it[2] <= 0:
                        it[2] = num(last[1])
        except Exception:
            pass
        if not items:
            return
        with ALL_STOCKS_LOCK:
            ALL_STOCKS.update({"day": today, "ts": time.time(), "src": src or "—", "items": items})
        kv_set("allstocks", {"day": today, "ts": time.time(), "src": src or "—",
                             "items": [[c] + v for c, v in items.items()]})
    except Exception:
        pass
    finally:
        ALL_STOCKS_BUSY[0] = False


def ensure_all_stocks_async():
    """اگر فهرست همهٔ سهم‌ها برای امروز آماده نیست، در پس‌زمینه بسازش (حداکثر هر ۵ دقیقه یک تلاش)."""
    if DEMO or ALL_STOCKS_BUSY[0]:
        return
    with ALL_STOCKS_LOCK:
        if ALL_STOCKS.get("day") == day_str() and ALL_STOCKS.get("items"):
            return
        if time.time() - num(ALL_STOCKS.get("ts")) < 300:
            return
        ALL_STOCKS["ts"] = time.time()
    threading.Thread(target=refresh_all_stocks, args=(False,), daemon=True).start()


def add_closed_rows(rows, td=None):
    """سهم‌های بسته (مجمع/توقف ناظر/تعلیق) که در دیده‌بان امروز نیستند را به ردیف‌های زنده اضافه می‌کند
    تا در «سهم رصدشده» و فهرست سهم‌ها با برچسب «بسته» و آخرین قیمت بیایند؛ صف/پول/حجم/هشدار برایشان ساخته نمی‌شود."""
    if not rows:
        return rows
    with ALL_STOCKS_LOCK:
        items = dict(ALL_STOCKS.get("items") or {})
    if not items:
        return rows
    have = {r.get("code") for r in rows}
    td = int(td or current_trade_day() or last_market_day() or 0)
    add = []
    for code, v in items.items():
        if code in have:
            continue
        sym, name, last_price = v[0], v[1], num(v[2])
        if not sym or bad_symbol(sym):
            continue
        add.append({
            "code": code, "sym": sym, "name": name or sym,
            "last": 0.0, "close": 0.0, "yest": last_price, "pmax": 0.0, "pmin": 0.0,
            "high": 0.0, "low": 0.0, "trades": 0.0, "d": None, "dc": None, "closed": True,
            "vol": 0.0, "val": 0.0, "dEven": td, "hEven": 0,
            "bid_p": 0.0, "bid_q": 0.0, "ask_p": 0.0, "ask_q": 0.0,
            "has_book": False, "queue": None, "qvol": 0.0, "qprice": 0.0,
            "bi_v": 0.0, "si_v": 0.0, "bn_v": 0.0, "sn_v": 0.0,
            "net_i_vol": 0.0, "net_i_val": 0.0, "net_i_hamt": 0.0, "ratio_i": None, "ct": False,
        })
    return rows + add if add else rows


def fetch_watch_old(with_prices=False):
    """دیده‌بان نسخهٔ قدیمی TSETMC (منبع جایگزین). خروجی با کلیدهای استانداردشده."""
    last = None
    for url in OLD_WATCH_URLS:
        try:
            txt = get_text(url, timeout=20, retries=0)
            parts = (txt or "").replace("\r", "").strip().split("@")
            if len(parts) < 3 or not parts[2].strip():
                continue
            out = []
            for r in parts[2].strip().split(";"):
                f = r.split(",")
                if len(f) < 14:
                    continue
                d = dict(zip(OLD_WATCH_COLS, f))
                sym = (d.get("l18") or "").strip()
                code = (d.get("ins_code") or "").strip()
                if not code or not sym:
                    continue
                item = {"insCode": code, "insID": (d.get("isin") or "").strip(),
                        "lva": sym, "lvc": (d.get("l30") or sym).strip(),
                        "yVal": _pick_int(d, "yval"),
                        "cGrValCot": str(d.get("cgrvalcot") or "").strip(), "dEven": 0,
                        "hEven": _pick_int(d, "heven"), "blDs": []}
                if with_prices:
                    # ستون‌های قدیمی: pmin/pmax کف و سقف معامله‌شده، tmin/tmax دامنهٔ مجاز
                    item.update({
                        "pdv": _pick_num(d, "pl"), "pcl": _pick_num(d, "pc"),
                        "py": _pick_num(d, "py"),
                        "pmn": _pick_num(d, "pmin"), "pmx": _pick_num(d, "pmax"),
                        "pMin": _pick_num(d, "tmin"), "pMax": _pick_num(d, "tmax"),
                        "qtj": _pick_num(d, "tvol"), "qtc": _pick_num(d, "tval"),
                        "ztt": _pick_num(d, "tno"),
                    })
                out.append(item)
            if len(out) >= 30:
                return out
        except Exception as e:
            last = e
    if last is not None:
        raise last
    return []


def _ct_rec(it):
    code = str(it.get("insCode") or "").strip()
    if not code:
        return None, None
    return code, {
        "bi_v": num(it.get("buy_I_Volume")), "si_v": num(it.get("sell_I_Volume")),
        "bn_v": num(it.get("buy_N_Volume")), "sn_v": num(it.get("sell_N_Volume")),
        "bi_c": num(it.get("buy_CountI")), "si_c": num(it.get("sell_CountI")),
        "bn_c": num(it.get("buy_CountN")), "sn_c": num(it.get("sell_CountN")),
    }


def parse_ct_all(d):
    if isinstance(d, list):
        items = d
    elif isinstance(d, dict):
        items = (d.get("clientTypeAllDto") or d.get("clientType") or d.get("clientTypeAll") or [])
        if isinstance(items, dict):
            items = [items]
    else:
        items = []
    if not isinstance(items, list):
        items = []
    out = {}
    for it in items:
        try:
            if not isinstance(it, dict):
                continue
            code, rec = _ct_rec(it)
            if code:
                out[code] = rec
        except Exception:
            continue
    return out


def parse_ct_old(txt):
    """ClientTypeAll نسخهٔ قدیمی (HTTP): ins_code,r_buy_c,l_buy_c,r_buy_v,l_buy_v,r_sell_c,l_sell_c,r_sell_v,l_sell_v;"""
    out = {}
    for row in (txt or "").replace("\r", "").strip().split(";"):
        f = [x.strip() for x in row.split(",")]
        if len(f) < 9 or not f[0]:
            continue
        code = f[0]
        out[code] = {"bi_v": num(f[3]), "si_v": num(f[7]), "bn_v": num(f[4]), "sn_v": num(f[8]),
                     "bi_c": num(f[1]), "si_c": num(f[5]), "bn_c": num(f[2]), "sn_c": num(f[6])}
    return out


def fetch_ct_all_old(timeout=6):
    txt = get_text("http://old.tsetmc.com/tsev2/data/ClientTypeAll.aspx", timeout=timeout, retries=0)
    return parse_ct_old(txt)


def fetch_ct_live_one(code, timeout=4):
    d = get_json(f"{CDN}/ClientType/GetClientType/{code}/1/0", timeout=timeout, retries=0)
    out = parse_ct_all(d)
    if not out and isinstance(d, dict):
        it = d.get("clientType")
        if isinstance(it, list):
            it = it[0] if it else None
        if isinstance(it, dict):
            c, rec = _ct_rec(it)
            if rec:
                out[str(c or code)] = rec
    return out


def fetch_ct_all():
    """حقیقی/حقوقی همهٔ نمادها. در ساعات بازار اگر منبع زندهٔ قدیمی جواب بدهد همان؛ وگرنه CDN."""
    now = time.time()
    try_old = bool(market_hours()) and (CT_MODES.get("old_ok") or now - CT_MODES.get("old_last", 0) > 180)
    if try_old:
        CT_MODES["old_last"] = now
        try:
            old = fetch_ct_all_old()
            if len(old) >= 30:
                CT_MODES["old_ok"] = True
                CT_MODES["live_all"] = True
                return old
        except Exception:
            pass
        CT_MODES["old_ok"] = False  # سه دقیقه دوباره امتحان نمی‌شود تا سرعت رادار کم نشود
    CT_MODES["live_all"] = False
    try:
        ct = parse_ct_all(get_json(CDN + "/ClientType/GetClientTypeAll", timeout=20))
        if ct:
            return ct
    except Exception:
        pass
    return {}


def enrich_ct_live(items, ct, max_n=10, ttl=20.0):
    """اگر منبع همهٔ نمادها زنده نبود، برای سهم‌های پرارزش همین لحظه GetClientType زنده بگیر."""
    if not market_hours() or CT_MODES.get("live_all"):
        return ct
    now = time.time()
    cand = []
    for it in items or []:
        try:
            code = str(it.get("insCode") or "").strip()
            if not code:
                continue
            cand.append((num(it.get("qtc") or it.get("tval")), code))
        except Exception:
            continue
    cand.sort(reverse=True)
    picked = []
    for val, code in cand[:160]:
        if now - CT_TS.get(code, 0) < ttl:
            continue
        picked.append(code)
        if len(picked) >= max_n:
            break
    if not picked:
        return ct

    def one(code):
        try:
            return code, fetch_ct_live_one(code)
        except Exception:
            return code, None

    try:
        with ThreadPoolExecutor(max_workers=5) as ex:
            for code, got in ex.map(one, picked):
                CT_TS[code] = time.time()
                if got:
                    cur = dict(ct.get(code) or {})
                    cur.update(got.get(code) or {})
                    ct[code] = cur
    except Exception:
        pass
    return ct


def universe_from_items(items):
    """فهرست همهٔ سهم‌ها از پاسخ دیدبان (بدون نیاز به قیمت)."""
    out = []
    seen = set()
    for it in items or []:
        try:
            if not isinstance(it, dict):
                continue
            sym = str(it.get("lva") or it.get("lVal18AFC") or "").strip()
            code = str(it.get("insCode") or "").strip()
            if not code or not sym or code in seen or not is_stock(it):
                continue
            seen.add(code)
            out.append((code, sym, str(it.get("lvc") or it.get("lVal30") or sym).strip()))
        except Exception:
            continue
    return out


def _dedup_rows(rows, days):
    rows.sort(key=lambda x: x[0])
    dedup = []
    for r in rows:
        if dedup and dedup[-1][0] == r[0]:
            dedup[-1] = r
        else:
            dedup.append(r)
    return dedup[-days:]


def _rows_from_old_hist(txt, days):
    """پارس CSV منبع قدیمی TSETMC: date@pmax@pmin@close@...@value@volume@trades
    ستون ۷ (index 6) قیمت مرجع دیروز (py) است — برای تعدیل افزایش سرمایه."""
    rows = []
    for row in (txt or "").replace("\r", "").split(";"):
        f = row.split("@" if "@" in row else ",")
        if len(f) < 8:
            continue
        try:
            d = int(f[0].strip())
        except Exception:
            continue
        c = num(f[3])
        val = num(f[7])
        v = num(f[8]) if len(f) > 8 else 0
        y = num(f[6]) if len(f) > 6 else 0
        hi = num(f[1]) if len(f) > 1 else 0
        lo = num(f[2]) if len(f) > 2 else 0
        if d > 19000000 and c > 0:
            rows.append([d, c, v, val, y, hi or c, lo or c])
    return _dedup_rows(rows, days)


def fetch_hist(code, days=520):
    err = None
    try:
        j = get_json(f"{CDN}/ClosingPrice/GetClosingPriceDailyList/{code}/{days}", timeout=18, retries=1)
        items = j.get("closingPriceDaily") or j.get("closingPriceDailyList") or []
        rows = []
        for it in items:
            try:
                d = int(num(it.get("dEven")))
                c = _nz(it, "pClosing", "pcl") or _nz(it, "pDrCotVal", "pdv")
                v = _nz(it, "qTotTran5J", "qtj")
                val = _nz(it, "qTotCap", "qtc")
                y = _nz(it, "priceYesterday", "py")
                hi = _nz(it, "priceMax", "pmx") or c
                lo = _nz(it, "priceMin", "pmn") or c
                if d > 19000000 and c > 0:
                    rows.append([d, c, v, val, y, hi, lo])
            except Exception:
                continue
        rows = _dedup_rows(rows, days)
        if rows:
            return rows
    except Exception as e:
        err = e
    # منبع جایگزین: نسخهٔ قدیمی TSETMC
    try:
        txt = get_text(f"https://old.tsetmc.com/tsev2/data/InstTradeHistory.aspx?i={code}&Top={days}&A=0",
                       timeout=18, retries=0)
        rows = _rows_from_old_hist(txt, days)
        if rows:
            return rows
    except Exception as e:
        if err is None:
            err = e
    if err is not None:
        raise err
    return []


def fetch_ct_hist(code):
    j = get_json(f"{CDN}/ClientType/GetClientTypeHistory/{code}", timeout=18, retries=1)
    items = j.get("clientType") or []
    rows = []
    for it in items:
        try:
            d = int(num(it.get("recDate") or it.get("dEven")))
            if d < 19000000:
                continue
            # فقط وقتی ارزش خرید و فروش حقیقی از خود TSETMC آمده باشد (ریال)؛ وگرنه صفر ساختگی نمی‌سازیم
            bi_v = num(it.get("buy_I_Volume")); si_v = num(it.get("sell_I_Volume"))
            bv = num(it.get("buy_I_Value")); sv = num(it.get("sell_I_Value"))
            if (bv + sv) > 0:
                net_val = bv - sv
            else:
                net_val = None
            net_vol = bi_v - si_v
            rows.append([d, net_val, net_vol])
        except Exception:
            continue
    rows.sort(key=lambda x: x[0])
    return rows[-520:]


def fetch_adjust_events(code):
    """رویدادهای رسمی تعدیل قیمت: سود نقدی (GetPriceAdjustList) + افزایش سرمایه (GetInstrumentShareChange).
    خروجی: [[dEven, ratio], ...] مرتب؛ ratio ضریبی است که قیمت‌های پیش از رویداد را تعدیل می‌کند.
    اگر هر دو مسیر خطا بدهند، استثنا برمی‌گردد تا دادهٔ قبلی در پایگاه‌داده پاک نشود."""
    cash = {}
    splits = {}
    err = None
    ok_any = False
    try:
        rl_wait(0.1)
        j = get_json(f"{CDN}/ClosingPrice/GetPriceAdjustList/{code}", timeout=12, retries=0)
        ok_any = True
        for a in (j.get("priceAdjust") or []):
            try:
                d = int(num(a.get("dEven")))
                adj = num(a.get("pClosing"))
                raw = num(a.get("pClosingNotAdjusted"))
                if d > 19000000 and adj > 0 and raw > 0:
                    ratio = adj / raw
                    if 0.01 < ratio < 100:
                        cash[d] = cash.get(d, 1.0) * ratio
            except Exception:
                continue
    except Exception as e:
        err = e
    try:
        rl_wait(0.1)
        j = get_json(f"{CDN}/Instrument/GetInstrumentShareChange/{code}", timeout=12, retries=0)
        ok_any = True
        cash_dates = sorted(cash)
        seen = set()
        for s in (j.get("instrumentShareChange") or []):
            try:
                d = int(num(s.get("dEven")))
                old = num(s.get("numberOfShareOld"))
                new = num(s.get("numberOfShareNew"))
                if d <= 19000000 or old <= 0 or new <= 0 or abs(new - old) < 1e-9:
                    continue
                key = (d, old, new)
                if key in seen:
                    continue
                seen.add(key)
                # اگر همین رویداد در قیمت تعدیل‌شدهٔ TSETMC هست، دوباره اعمال نشود
                if any(abs(d - t) <= 7 for t in cash_dates):
                    continue
                ratio = old / new
                if 0.01 < ratio < 100:
                    splits[d] = splits.get(d, 1.0) * ratio
            except Exception:
                continue
    except Exception as e:
        if err is None:
            err = e
    if not ok_any:
        raise err or RuntimeError("adjust fetch failed")
    total = dict(cash)
    for d, r in splits.items():
        total[d] = total.get(d, 1.0) * r
    return sorted([d, round(r, 8)] for d, r in total.items() if 0.01 < r < 100)


def fetch_blocks(timeout=6):
    """معاملات بلوکی فقط برای سهام عادی از TSETMC (GetTradeTop/Block/{flow})؛ صندوق/اوراق/حق تقدم حذف می‌شود.
    هر ردیف، جمع بلوکی همان نماد در روز است (نماد بلوکی با پسوند ۴)."""
    errors = []
    seen = set()
    rows = []
    got_any = False
    for url in BLOCK_URLS:
        try:
            txt = get_text(url, timeout=timeout, retries=0)
            if not txt or not txt.strip():
                errors.append("خالی")
                continue
            if txt.lstrip()[:1] not in "[{":
                errors.append("فرمت ناشناخته")
                continue
            j = json.loads(txt)
            lst = None
            if isinstance(j, list):
                lst = j
            elif isinstance(j, dict):
                for v in j.values():
                    if isinstance(v, list) and (not v or isinstance(v[0], dict)):
                        lst = v
                        break
            if lst is None:
                errors.append("ساختار نامعتبر")
                continue
            got_any = True
            for it in lst:
                if not isinstance(it, dict):
                    continue
                inst = it.get("instrument") if isinstance(it.get("instrument"), dict) else {}

                def g(*ks, _it=it, _inst=inst):
                    for src in (_it, _inst):
                        for k in ks:
                            if src.get(k) not in (None, ""):
                                return src.get(k)
                    return None

                sym = str(g("lVal18AFC", "symbol", "sym", "lVal18", "l18") or "").strip()
                name = str(g("lVal30", "name") or sym).strip()
                if not sym or not is_stock_symbol(sym, name):
                    continue  # فقط سهام؛ بلوکی صندوق‌ها نمایش داده نمی‌شود
                code = str(g("insCode") or "").strip()
                d_even = int(num(g("dEven")))
                qty = num(g("qTitTran", "qTotTran5J", "volume", "qty", "quantity", "tvol"))
                if qty <= 0:
                    continue
                price = num(g("pTran", "price", "pClosing", "pDrCotVal", "last", "pl", "pc"))
                val = num(g("value", "qTotCap", "tval", "val"))
                if val <= 0 and price > 0:
                    val = qty * price
                if val > 0 and price <= 0:
                    price = val / qty
                if price <= 0 or val <= 0:
                    continue  # ردیف بدون قیمت/ارزش معتبر نمایش داده نمی‌شود
                key = f"{code or sym}|{d_even}|{int(qty)}|{int(round(val))}"
                if key in seen:
                    continue
                seen.add(key)
                rows.append({"sym": sym, "name": name, "code": code, "dEven": d_even,
                             "qty": qty, "price": price, "val_rials": val,
                             "primary": key, "raw": it})
        except Exception as e:
            errors.append(f"net:{type(e).__name__}")
            continue
    if rows:
        return True, "ok", rows
    if got_any:
        return True, "در حال حاضر معامله بلوکی سهمی ثبت نشده", []
    return False, "منبع معاملات بلوکی در دسترس نیست (" + "، ".join(sorted(set(errors))[:3]) + ")", []


# ------------------------------------------------ پول هوشمند: معاملات بزرگ انجام‌شدهٔ امروز
BIG_DONE_TTL = 120          # کش هر نماد (ثانیه)
# یک معاملهٔ بزرگ = یک معاملهٔ تکی با ارزش ≥ آستانه، یا حداکثر ۵ معاملهٔ هم‌قیمت پشت‌سرهم
# در بازهٔ حداکثر ۲۰ ثانیه (فاصلهٔ هر دو معاملهٔ پشت‌سرهم حداکثر ۵ ثانیه) که جمعشان ≥ آستانه باشد.
# به این ترتیب معاملات پراکندهٔ روز با هم جمع نمی‌شوند.
BIG_GROUP_SEC = 5           # حداکثر فاصلهٔ زمانی (ثانیه) بین دو معاملهٔ پشت‌سرهم یک گروه
BIG_GROUP_SPAN = 20         # حداکثر فاصلهٔ اولین تا آخرین معاملهٔ یک گروه (ثانیه)
BIG_GROUP_PARTS = 5         # حداکثر تعداد رکورد معامله در یک گروه
BIG_DONE = {"day": 0, "items": {}, "lock": threading.Lock()}


def _trade_side(p, prev_p, prev_side, ref):
    """جهت تقریبی هر معامله از روی حرکت قیمت نسبت به معاملهٔ قبلی (معاملات TSETMC جهت خرید/فروش ندارند)."""
    if prev_p and p > prev_p:
        return "buy"
    if prev_p and p < prev_p:
        return "sell"
    if prev_side:
        return prev_side
    return "buy" if (ref <= 0 or p >= ref) else "sell"


def _hhmmss_sec(h):
    """hEven (مثل ۹۰۰۱۸ یعنی ۰۹:۰۰:۱۸) را به ثانیه از نیمه‌شب تبدیل می‌کند."""
    h = int(h or 0)
    if h <= 0:
        return 0
    return (h // 10000) * 3600 + ((h // 100) % 100) * 60 + (h % 100)


def fetch_today_trades(code, de=0):
    """فهرست معاملات امروز/آخرین روز یک نماد از TSETMC (اول GetTradeHistory همان روز، بعد GetTrade)."""
    rows = None
    if de and de > 19000000:
        try:
            j = get_json(f"{CDN}/Trade/GetTradeHistory/{code}/{de}/false", timeout=10, retries=0)
            if isinstance(j, dict):
                rows = j.get("tradeHistory")
        except Exception:
            rows = None
    if not isinstance(rows, list) or not rows:
        try:
            j = get_json(f"{CDN}/Trade/GetTrade/{code}", timeout=8, retries=0)
            if isinstance(j, dict):
                rows = j.get("trade")
        except Exception:
            rows = None
    return rows if isinstance(rows, list) else []


def big_done_from_trades(trades, ref_price=0.0, pmin=0.0, pmax=0.0, th_hamt=None):
    """معاملات بزرگ انجام‌شدهٔ امروز. هر معاملهٔ تکی با ارزش ≥ آستانه «بزرگ» است.
    گروه حداکثر ۵ معاملهٔ هم‌قیمت پشت‌سرهم در بازهٔ حداکثر BIG_GROUP_SPAN ثانیه
    (فاصلهٔ هر دو معاملهٔ پشت‌سرهم حداکثر BIG_GROUP_SEC ثانیه) هم اگر جمعشان ≥ آستانه باشد یک «معاملهٔ بزرگ» است.
    معاملات روی سقف/کف مجاز جهت ندارند (خنثی) و در ورود/خروج حساب نمی‌شوند."""
    th_h = BIG_ORDER_HAMT if th_hamt is None else float(th_hamt)
    th = th_h * HAMT
    tr = []
    rows_n = 0
    for t in trades or []:
        if not isinstance(t, dict):
            continue
        rows_n += 1
        if num(t.get("canceled")) > 0:
            continue
        q = num(t.get("qTitTran")); p = num(t.get("pTran"))
        if q <= 0 or p <= 0:
            continue
        tr.append((_hhmmss_sec(t.get("hEven")), num(t.get("nTran")), p, q))
    tr.sort(key=lambda x: (x[0], x[1]))
    max_single = max([p * q for _, _, p, q in tr] or [0.0])
    # گروه‌بندی رکوردهای هم‌قیمت و نزدیک به هم (تفکیک اجرای یک سفارش بزرگ به چند رکورد)
    groups = []
    for sec, _, p, q in tr:
        g = groups[-1] if groups else None
        if g and g["p"] == p and g["n"] < BIG_GROUP_PARTS \
                and (sec <= 0 or g["last"] <= 0 or sec - g["last"] <= BIG_GROUP_SEC) \
                and not (sec > 0 and g["first"] > 0 and sec - g["first"] > BIG_GROUP_SPAN) \
                and not (sec > 0 and g["last"] > 0 and sec < g["last"]):
            g["q"] += q; g["val"] += p * q; g["n"] += 1
            if sec > 0:
                g["last"] = sec
        else:
            groups.append({"p": p, "q": q, "val": p * q, "n": 1, "first": sec, "last": sec})
    prev_p = None; prev_side = None
    buys = {}; sells = {}; edges = {}
    max_group = max([g["val"] for g in groups] or [0.0])
    for g in groups:
        p = g["p"]
        eg = ""
        if pmax > 0 and abs(p - pmax) <= pmax * 0.0005:
            eg = "max"
        elif pmin > 0 and abs(p - pmin) <= pmin * 0.0005:
            eg = "min"
        if eg:
            # روی سقف/کف: قیمت بالا/پایین نمی‌رود، پس جهت حدس زده نمی‌شود و خنثی می‌ماند؛
            # جهت معاملهٔ بعدی هم به این گروه وابسته نمی‌شود.
            if g["val"] >= th:
                z = edges.setdefault(round(p, 2), {"p": p, "n": 0, "q": 0.0, "hamt": 0.0, "e": eg})
                z["n"] += 1; z["q"] += g["q"]; z["hamt"] += g["val"] / HAMT
            continue
        side = _trade_side(p, prev_p, prev_side, ref_price)
        prev_p, prev_side = p, side
        if g["val"] < th:
            continue
        bucket = buys if side == "buy" else sells
        z = bucket.setdefault(round(p, 2), {"p": p, "n": 0, "q": 0.0, "hamt": 0.0})
        z["n"] += 1; z["q"] += g["q"]; z["hamt"] += g["val"] / HAMT

    def pack(d):
        lv = sorted(d.values(), key=lambda z: -z["hamt"])
        for z in lv:
            z["q"] = round(z["q"], 1)
            z["hamt"] = round(z["hamt"], 4)
        return lv, sum(z["n"] for z in lv), round(sum(z["hamt"] for z in lv), 4)

    bl, bn, bh = pack(buys)
    sl, sn, sh = pack(sells)
    el, en, eh = pack(edges)
    return {"buy_levels": bl, "buy_n": bn, "buy_hamt": bh,
            "sell_levels": sl, "sell_n": sn, "sell_hamt": sh,
            "edge_levels": el, "edge_n": en, "edge_hamt": eh,
            "th_hamt": round(th_h, 6),
            "rows_n": rows_n, "raw_n": len(tr),
            "max_single_hamt": round(max_single / HAMT, 4),
            "max_group_hamt": round(max_group / HAMT, 4)}


def demo_big_done(items, th_hamt=None):
    th_h = BIG_ORDER_HAMT if th_hamt is None else float(th_hamt)
    th = th_h * HAMT
    out = {}
    for idx, it in enumerate(items or []):
        code = str(it.get("insCode") or "")
        p = num(it.get("pdv"))
        if not code or p <= 0:
            continue
        if idx in (2, 5):
            q = int(th * 1.3 / p)
            hamt = round(q * p / HAMT, 4)
            n = 1 + (idx % 2)
            out[code] = {"buy_levels": [], "buy_n": 0, "buy_hamt": 0.0,
                         "sell_levels": [], "sell_n": 0, "sell_hamt": 0.0,
                         "edge_levels": [{"p": p, "n": n, "q": q, "hamt": hamt, "e": "max"}],
                         "edge_n": n, "edge_hamt": hamt, "th_hamt": round(th_h, 6), "ts": time.time()}
        elif idx in (7, 8, 11):
            q = int(th * 1.5 / p)
            hamt = round(q * p / HAMT, 4)
            n = 1 + (idx % 3)
            out[code] = {"buy_levels": [{"p": p, "n": n, "q": q, "hamt": hamt}], "buy_n": n,
                         "buy_hamt": hamt, "sell_levels": [], "sell_n": 0, "sell_hamt": 0.0,
                         "th_hamt": round(th_h, 6), "ts": time.time()}
        elif idx in (9, 10, 12):
            q = int(th * 1.6 / p)
            hamt = round(q * p / HAMT, 4)
            n = 1 + (idx % 2)
            out[code] = {"buy_levels": [], "buy_n": 0, "buy_hamt": 0.0,
                         "sell_levels": [{"p": p, "n": n, "q": q, "hamt": hamt}], "sell_n": n,
                         "sell_hamt": hamt, "th_hamt": round(th_h, 6), "ts": time.time()}
    return out


def big_done_loop():
    """معاملات بزرگ انجام‌شدهٔ امروز را در پس‌زمینه برای نمادهای پرگردش می‌گیرد تا رادار زنده کند نشود."""
    time.sleep(12)
    while True:
        try:
            if DEMO:
                time.sleep(30)
                continue
            with LOCK:
                day = dict(STATE.get("day") or {})
            de = 0
            cand = []
            th = float(cfg_effective().get("big_min_hamt") or BIG_ORDER_HAMT)
            thval = th * HAMT
            for code, d in day.items():
                if not isinstance(d, dict):
                    continue
                dde = int(num(d.get("dEven")) or 0)
                if dde > de:
                    de = dde
                if d.get("closed"):
                    continue
                val = num(d.get("val"))
                if val >= thval:
                    cand.append((val, code, d))
            cand.sort(key=lambda x: -x[0])
            cand = cand[:250]
            with BIG_DONE["lock"]:
                if de > 19000000 and BIG_DONE["day"] != de:
                    BIG_DONE["day"] = de
                    BIG_DONE["items"] = {}
            now = time.time()
            with BIG_DONE["lock"]:
                items_now = dict(BIG_DONE["items"])
            todo = []
            for val, code, d in cand:
                rec = items_now.get(code)
                if (not rec or abs(num(rec.get("th_hamt")) - th) > 1e-12
                        or now - num(rec.get("ts")) >= BIG_DONE_TTL):
                    todo.append((code, d, num(rec.get("ts")) if rec else 0.0))
            todo.sort(key=lambda x: x[2])  # قدیمی‌ترها زودتر
            todo = todo[:80]

            def one(cd):
                code, d, _ = cd
                try:
                    tr = fetch_today_trades(code, int(num(d.get("dEven")) or 0))
                    if not tr:
                        return None
                    ref = num(d.get("yest")) or num(d.get("price"))
                    r = big_done_from_trades(tr, ref, num(d.get("pmin")), num(d.get("pmax")), th)
                    r["ts"] = time.time()
                    r["sym"] = str(d.get("sym") or "")
                    return code, r
                except Exception:
                    return None

            if todo:
                try:
                    with ThreadPoolExecutor(max_workers=4) as ex:
                        for res in ex.map(one, todo):
                            if res:
                                code, r = res
                                with BIG_DONE["lock"]:
                                    BIG_DONE["items"][code] = r
                except Exception:
                    pass
            with BIG_DONE["lock"]:
                snap = dict(BIG_DONE["items"])
            diag = {"ts": now_tehran().strftime("%H:%M:%S"), "cand": len(cand), "ok": 0, "rows": 0,
                    "max_single_hamt": 0.0, "max_single_sym": "",
                    "max_group_hamt": 0.0, "max_group_sym": "", "th_hamt": th}
            for _cd, _r in snap.items():
                _sy = str(_r.get("sym") or ((day.get(_cd) or {}).get("sym") or ""))
                if (_r.get("raw_n") or 0) > 0:
                    diag["ok"] += 1
                diag["rows"] += int(_r.get("rows_n") or 0)
                if num(_r.get("max_single_hamt")) > diag["max_single_hamt"]:
                    diag["max_single_hamt"] = num(_r.get("max_single_hamt")); diag["max_single_sym"] = _sy
                if num(_r.get("max_group_hamt")) > diag["max_group_hamt"]:
                    diag["max_group_hamt"] = num(_r.get("max_group_hamt")); diag["max_group_sym"] = _sy
            with LOCK:
                STATE["big_done"] = snap
                STATE["big_diag"] = diag
                if todo:
                    STATE["big_done_ts"] = now_tehran().strftime("%H:%M:%S")
            time.sleep(15 if market_hours() else 90)
        except Exception:
            time.sleep(30)


# ---------------------------------------------------------------- demo data
DEMO_SYMS = [
    ("خودرو", "ایران خودرو"), ("فولاد", "فولاد مبارکه"), ("فملی", "ملی صنایع مس"),
    ("وبملت", "بانک ملت"), ("شستا", "سرمایه‌گذاری تامین اجتماعی"), ("کگل", "گل گهر"),
    ("فخوز", "فولاد خوزستان"), ("خساپا", "سایپا"), ("فنرسا", "فنرسا"),
    ("وبصادر", "بانک صادرات"), ("کچاد", "چادرملو"), ("فایرا", "آلومینیوم ایران"),
    ("مبینا", "مبینا"), ("اخابر", "مخابرات ایران"), ("همراه", "همراه اول"),
    ("شپنا", "پالایش نفت اصفهان"), ("شتران", "پالایش نفت تهران"), ("کروی", "سرمایه‌گذاری توسعه روی"),
    ("فارس", "صنایع پتروشیمی خلیج فارس"), ("تاپیکو", "تامین سرمایه‌گذاری امید"),
    ("وغدیر", "سرمایه‌گذاری غدیر"), ("کرماشا", "پتروشیمی کرمانشاه"), ("بوعلی", "پتروشیمی بوعلی"),
    ("دسبحا", "سیمان سبزوار"), ("ستران", "سیمان تهران"), ("خودرو", "ایران خودرو"),
]
DEMO_STATE = {"tick": 0, "prices": {}, "base_vol": {}, "ct": {}, "queue": {}, "blocks": []}
DEMO_LOCK = threading.Lock()


def demo_init():
    with DEMO_LOCK:
        DEMO_STATE["tick"] = 0
        DEMO_STATE["prices"] = {}
        DEMO_STATE["base_vol"] = {}
        DEMO_STATE["ct"] = {}
        DEMO_STATE["queue"] = {}
        DEMO_STATE["blocks"] = []
    today = day_even()
    with db() as con:
        for i, (sym, name) in enumerate([(s, n) for s, n in DEMO_SYMS]):
            pass
        # تاریخچه ساختگی ۵۲۰ روزه
        base_syms = []
        seen = set()
        for sym, name in DEMO_SYMS:
            if sym in seen:
                continue
            seen.add(sym)
            base_syms.append((sym, name))
        with db() as con:
            for idx, (sym, name) in enumerate(base_syms):
                code = str(10000000000000000 + idx)
                seed = (idx + 3) * 7919
                price = 1500 + idx * 900
                rows = []
                ctrows = []
                cal = datetime(2024, 1, 1)
                cnt = 0
                start_ct = None
                while cnt < 520:
                    if cal.weekday() not in (3, 4):
                        seed = (seed * 1103515245 + 12345) % 2147483648
                        change = ((seed % 2001) - 950) / 10000.0
                        if idx % 5 == 0:
                            change = (change - 0.002)
                        prevp = price
                        price = max(100.0, price * (1 + change))
                        v = int((3_000_000 + (seed % 20_000_000)) * (1 + (idx % 4) * 0.3))
                        rows.append([int(cal.strftime("%Y%m%d")), round(price, 1), v, v * price,
                                     round(prevp, 1), round(price * 1.015, 1), round(price * 0.985, 1)])
                        if cnt >= 250:
                            nv = ((seed % 1000) - 450) * 500000.0
                            if idx % 3 == 0:
                                nv = abs(nv) + 800_000_000
                            elif idx % 3 == 1:
                                nv = -abs(nv) - 500_000_000
                            ctrows.append([int(cal.strftime("%Y%m%d")), nv, nv / max(price, 1)])
                        cnt += 1
                    cal += timedelta(days=1)
                con.execute("INSERT INTO hist(code,sym,name,updated,rows) VALUES(?,?,?,?,?) "
                            "ON CONFLICT(code) DO UPDATE SET sym=excluded.sym,name=excluded.name,updated=excluded.updated,rows=excluded.rows",
                            (code, sym, name, day_str(), json.dumps(rows)))
                con.execute("INSERT INTO cthist(code,sym,name,updated,rows) VALUES(?,?,?,?,?) "
                            "ON CONFLICT(code) DO UPDATE SET sym=excluded.sym,name=excluded.name,updated=excluded.updated,rows=excluded.rows",
                            (code, sym, name, day_str(), json.dumps(ctrows)))
                with DEMO_LOCK:
                    DEMO_STATE["prices"][code] = price
                    DEMO_STATE["base_vol"][code] = sum(r[2] for r in rows[-32:-2]) / 30.0
                    pmin = round(price * 0.95, 0)
                    pmax = round(price * 1.05, 0)
                    DEMO_STATE["queue"][code] = {"initial": None, "pmin": pmin, "pmax": pmax}
        kv_set("prep", {"status": "done", "done": len(base_syms), "total": len(base_syms),
                        "ok_hist": len(base_syms), "ok_ct": len(base_syms), "day": day_str(),
                        "msg": "داده آزمایشی", "started": time.time(), "finished": time.time()})
        kv_set("prep_day", day_str())
        with LOCK:
            PREP.update({"status": "done", "done": len(base_syms), "total": len(base_syms),
                         "ok_hist": len(base_syms), "ok_ct": len(base_syms), "day": day_str(),
                         "msg": "داده آزمایشی"})


def demo_tick():
    """یک اسنپ‌شات ساختگی می‌سازد و روند صف/پول/حجم را طوری تغییر می‌دهد که هشدارها تست شوند."""
    with DEMO_LOCK:
        DEMO_STATE["tick"] += 1
        tick = DEMO_STATE["tick"]
        base_syms = []
        seen = set()
        for sym, name in DEMO_SYMS:
            if sym in seen:
                continue
            seen.add(sym)
            base_syms.append((sym, name))
        items = []
        ct_map = {}
        today = day_even()
        blocks = []
        for idx, (sym, name) in enumerate(base_syms):
            code = str(10000000000000000 + idx)
            st = DEMO_STATE["queue"][code]
            seed = (idx + 5) * 104729 + tick * 7919
            seed = (seed * 1103515245 + 12345) % 2147483648
            price = DEMO_STATE["prices"].get(code, 5000)
            pmin, pmax = st["pmin"], st["pmax"]
            yest = round(price, 1)
            vol = int(DEMO_STATE["base_vol"][code] * (0.15 + 0.05 * tick + (idx % 3) * 0.1))
            last = round(price * (1 + (((seed % 400) - 195) / 10000.0)), 0)
            bid_p = last - 1; bid_q = 100000 + (seed % 900000)
            ask_p = last + 1; ask_q = 100000 + (seed % 800000)
            queue = None; qvol = 0; qp = 0
            pmin = round(price * 0.95); pmax = round(price * 1.05)
            if idx in (0, 1, 3):  # صف فروش در حال جمع شدن (چرخه‌ای برای نمایش)
                if st.get("initial") is None:
                    st["initial"] = int(20_000_000 + idx * 9_000_000)
                    st["start"] = tick
                age = tick - st.get("start", tick)
                left = max(0, int(st["initial"] * max(0.0, 1 - age * 0.11)))
                if left > 0:
                    last = pmin; ask_p = pmin; ask_q = left; queue = "sell"; qvol = left; qp = pmin
                    bid_p = max(1, pmin - 1); bid_q = 0
                else:
                    st["initial"] = None
            elif idx in (4, 5):  # صف خرید در حال ریختن (چرخه‌ای برای نمایش)
                if st.get("initial") is None:
                    st["initial"] = int(25_000_000 + idx * 6_000_000)
                    st["start"] = tick
                age = tick - st.get("start", tick)
                left = max(0, int(st["initial"] * max(0.0, 1 - age * 0.11)))
                if left > 0:
                    last = pmax; bid_p = pmax; bid_q = left; queue = "buy"; qvol = left; qp = pmax
                    ask_p = pmax + 1; ask_q = 0
                else:
                    st["initial"] = None
            # حجم جهشی برای نماد ۶
            if idx == 6:
                vol = int(DEMO_STATE["base_vol"][code] * (1.2 + tick * 0.5))
            # پول حقیقی
            bi = int(vol * (0.45 + 0.02 * (idx % 5)))
            si = int(vol * (0.45 - 0.02 * (idx % 5)))
            if idx in (7, 8):
                bi = int(vol * 0.72 + tick * 140_000_000)
                si = int(vol * 0.28)
            if idx in (9, 10):
                si = int(vol * 0.70 + tick * 120_000_000)
                bi = int(vol * 0.30)
            if queue == "sell":
                last = pmin
            if queue == "buy":
                last = pmax
            d = round((last / yest - 1) * 100, 2) if yest else 0
            bl_demo = [{"n": 1, "pmd": bid_p, "qmd": bid_q, "pmo": ask_p, "qmo": ask_q}]
            if idx in (7, 8, 11) and bid_p > 2:
                bl_demo.append({"n": 2, "pmd": bid_p - 1, "qmd": int(4.3e10 / max(1, bid_p - 1)), "pmo": 0, "qmo": 0})
                bl_demo.append({"n": 3, "pmd": bid_p - 2, "qmd": int(3.4e10 / max(1, bid_p - 2)), "pmo": 0, "qmo": 0})
            if idx in (9, 10, 12) and queue != "sell":
                bl_demo.append({"n": 2, "pmd": 0, "qmd": 0, "pmo": ask_p + 1, "qmo": int(5.2e10 / max(1, ask_p + 1))})
                bl_demo.append({"n": 3, "pmd": 0, "qmd": 0, "pmo": ask_p + 2, "qmo": int(3.1e10 / max(1, ask_p + 2))})
            items.append({
                "lva": sym, "lvc": name, "insCode": code,
                "insID": "IRO1DEMO" + str(idx).zfill(3), "yVal": 300, "dEven": today,
                "hEven": int(now_tehran().strftime("%H%M%S")),
                "pdv": last, "pcl": last, "py": yest,
                "pmx": pmax, "pmn": pmin, "pMax": pmax, "pMin": pmin,
                "qtj": vol, "qtc": vol * last, "ztt": int(vol / 2000) + 100,
                "blDs": bl_demo,
            })
            ct_map[code] = {"bi_v": bi, "si_v": si, "bn_v": int(vol * 0.1), "sn_v": int(vol * 0.12),
                            "bi_c": 100, "si_c": 90, "bn_c": 5, "sn_c": 4}
        if tick % 9 == 0:
            for j, (sym, name, idx) in enumerate([("فولاد", "فولاد مبارکه", 1), ("کگل", "گل گهر", 5)]):
                code = str(10000000000000000 + idx)
                qty = 8_000_000 + j * 3_000_000
                pr = round(DEMO_STATE["prices"].get(code, 5000) * 0.97)
                blocks.append({"sym": sym, "name": name, "code": code, "qty": qty, "price": pr,
                               "val_rials": qty * pr, "val_hamt": round(qty * pr / HAMT, 2),
                               "time": now_tehran().strftime("%H:%M:%S"),
                               "primary": f"demo-{tick}-{j}"})
        DEMO_STATE["blocks"].extend(blocks)
        DEMO_STATE["blocks"] = DEMO_STATE["blocks"][-40:]
        return items, ct_map


# ---------------------------------------------------------------- alert persistence
def add_alert(kind, sym, name, code, msg, extra=None, data=None, day=None):
    ts = time.time()
    de = int(day) if day and int(day) > 19000000 else day_even()
    with db() as con:
        cur = con.execute("INSERT INTO alerts(ts,day,kind,sym,name,code,msg,data) VALUES(?,?,?,?,?,?,?,?)",
                          (ts, de, kind, sym, name, code, msg, json.dumps(data or {}, ensure_ascii=False)))
        aid = cur.lastrowid
    alert = {"id": aid, "ts": ts, "time": datetime.fromtimestamp(ts, TZ_TEHRAN).strftime("%H:%M:%S"),
             "day": de, "kind": kind, "sym": sym, "name": name, "code": code, "msg": msg,
             "data": data or {}}
    with LOCK:
        STATE["alerts_recent"].insert(0, alert)
        STATE["alerts_recent"] = STATE["alerts_recent"][:150]
        STATE["max_alert_id"] = max(STATE["max_alert_id"], aid)
    return alert


def record_signal(kind, sym, name, code, data, score, day=None):
    """بهترین رویداد روز برای هر نماد را ذخیره می‌کند؛ کادرها با تنظیمات فعلی فیلتر می‌شوند."""
    ts = time.time()
    de = int(day) if day and int(day) > 19000000 else day_even()
    try:
        with db() as con:
            con.execute(
                "INSERT INTO signals(day,kind,code,sym,name,ts,score,data) VALUES(?,?,?,?,?,?,?,?) "
                "ON CONFLICT(day,kind,code) DO UPDATE SET ts=excluded.ts, sym=excluded.sym, name=excluded.name, "
                "score=excluded.score, data=excluded.data WHERE excluded.score >= signals.score",
                (de, kind, code, sym, name, ts, float(score), json.dumps(data, ensure_ascii=False)))
    except Exception:
        pass


def cooldown_ok(key, seconds):
    t = time.time()
    if t - COOL.get(key, 0) < seconds:
        return False
    COOL[key] = t
    return True


# ---------------------------------------------------------------- history prefetch
def prefetch_worker(force=False):
    if DEMO:
        return
    if PREP_RUNNING[0]:
        return
    PREP_RUNNING[0] = True
    started = time.time()
    try:
        today = day_str()
        hv = today + "|" + HIST_VER
        prev = kv_get("prep", {}) or {}
        fetch_err = ""
        items = []
        try:
            items = fetch_watch_list()
        except Exception as e:
            fetch_err = type(e).__name__
        univ = universe_from_items(items)
        if not univ:
            try:
                univ = universe_from_items(fetch_watch_old())
            except Exception as e:
                fetch_err = fetch_err or type(e).__name__
        if not univ:
            with ALL_STOCKS_LOCK:
                univ = [(c, v[0], v[1]) for c, v in (ALL_STOCKS.get("items") or {}).items()
                        if not bad_symbol(v[0])]
        if not univ:
            univ = [(c, s, n) for c, (s, n) in UNIVERSE.items()]
        if not univ:
            with LOCK:
                PREP.update({"status": "error", "done": 0, "total": 0, "complete": False, "day": today,
                             "ver": PREP_VER,
                             "msg": "فهرست نمادها خالی بود" + (f" (خطا: {fetch_err})" if fetch_err else "") +
                                    " — تلاش مجدد خودکار تا ۲ دقیقه",
                             "finished": time.time()})
            kv_set("prep", dict(PREP))
            return
        # اگر فهرست سهم‌ها عوض شده (نماد تازه/بازگشایی) تاریخچهٔ نمادهای تازه هم گرفته شود
        usig = hashlib.sha1("|".join(sorted(c for c, _, _ in univ)).encode()).hexdigest()[:12]
        if not force and prev.get("day") == today and prev.get("ver") == PREP_VER and prev.get("usig") == usig:
            pc = prev.get("complete")
            if pc is None:
                pc = prev.get("status") == "done"
            if prev.get("status") == "done" and pc:
                with LOCK:
                    PREP.update(prev)
                return
        with LOCK:
            PREP.update({"status": "running", "done": 0, "total": len(univ), "ok_hist": 0, "ok_ct": 0, "ok_adj": 0,
                         "complete": False, "day": today, "ver": PREP_VER, "usig": usig,
                         "msg": f"دریافت تاریخچه ۰ از {len(univ)}", "started": started, "finished": None})
            UNIVERSE.clear()
            UNIVERSE.update({c: (s, n) for c, s, n in univ})
        existing = {}
        with db() as con:
            for code, sym, name, upd in con.execute("SELECT code,sym,name,updated FROM hist"):
                existing.setdefault(code, {})["hist"] = upd
            for code, sym, name, upd in con.execute("SELECT code,sym,name,updated FROM cthist"):
                existing.setdefault(code, {})["ct"] = upd
            for code, upd in con.execute("SELECT code,updated FROM adjust"):
                existing.setdefault(code, {})["adj"] = upd
        done = ok_h = ok_c = ok_a = err_h = err_c = err_a = 0
        first_err = [""]

        def work(t):
            code, sym, name = t
            have = existing.get(code, {})
            h = have.get("hist") == hv
            c = have.get("ct") == today
            a = have.get("adj") == hv
            hrows = crows = None
            aev = None
            he = ce = ae = None
            if not h:
                try:
                    rl_wait(0.1)
                    hrows = fetch_hist(code, 520)
                except Exception as e:
                    he = f"{type(e).__name__}: {str(e)[:80]}"
            if not c:
                try:
                    rl_wait(0.1)
                    crows = fetch_ct_hist(code)
                except Exception as e:
                    ce = f"{type(e).__name__}: {str(e)[:80]}"
            if not a:
                try:
                    aev = fetch_adjust_events(code)
                except Exception as e:
                    ae = f"{type(e).__name__}: {str(e)[:80]}"
            return code, sym, name, h, c, a, hrows, crows, aev, he, ce, ae

        with ThreadPoolExecutor(max_workers=5) as ex:
            for code, sym, name, h, c, a, hrows, crows, aev, he, ce, ae in ex.map(work, univ):
                try:
                    with db() as con:
                        if hrows:
                            con.execute("INSERT INTO hist(code,sym,name,updated,rows) VALUES(?,?,?,?,?) "
                                        "ON CONFLICT(code) DO UPDATE SET sym=excluded.sym,name=excluded.name,updated=excluded.updated,rows=excluded.rows",
                                        (code, sym, name, hv, json.dumps(hrows)))
                        if crows:
                            con.execute("INSERT INTO cthist(code,sym,name,updated,rows) VALUES(?,?,?,?,?) "
                                        "ON CONFLICT(code) DO UPDATE SET sym=excluded.sym,name=excluded.name,updated=excluded.updated,rows=excluded.rows",
                                        (code, sym, name, today, json.dumps(crows)))
                        if aev is not None:
                            con.execute("INSERT INTO adjust(code,updated,events) VALUES(?,?,?) "
                                        "ON CONFLICT(code) DO UPDATE SET updated=excluded.updated,events=excluded.events",
                                        (code, hv, json.dumps(aev)))
                except Exception:
                    pass
                if h or hrows:
                    ok_h += 1
                elif he:
                    err_h += 1
                    if not first_err[0]:
                        first_err[0] = he
                if c or crows:
                    ok_c += 1
                elif ce:
                    err_c += 1
                    if not first_err[0]:
                        first_err[0] = ce
                if a or aev is not None:
                    ok_a += 1
                elif ae:
                    err_a += 1
                done += 1
                if done % 5 == 0 or done == len(univ):
                    with LOCK:
                        PREP.update({"done": done, "ok_hist": ok_h, "ok_ct": ok_c, "ok_adj": ok_a,
                                     "msg": f"تاریخچه {done} از {len(univ)} نماد"})
        total = len(univ)
        complete = ok_h >= max(1, int(math.ceil(total * 0.95)))
        if ok_h > 0:
            status = "done"
            msg = "آماده" if complete else f"{ok_h} از {total} نماد تاریخچه دارند"
        else:
            status = "error"
            msg = "هیچ تاریخی دریافت نشد" + (f" — خطا: {first_err[0]}" if first_err[0] else " — پاسخ خالی بود") + " — تلاش مجدد خودکار تا ۲ دقیقه"
        with LOCK:
            PREP.update({"status": status, "complete": complete, "done": done, "total": total,
                         "ok_hist": ok_h, "ok_ct": ok_c, "ok_adj": ok_a,
                         "err_hist": err_h, "err_ct": err_c, "err_adj": err_a,
                         "day": today, "ver": PREP_VER, "usig": usig, "msg": msg,
                         "started": started, "finished": time.time()})
        invalidate_analysis(db_changed=True)
        kv_set("prep", dict(PREP))
        kv_set("prep_day", today)
        UNIVERSE_SAVE(univ)
    except Exception as e:
        with LOCK:
            PREP.update({"status": "error", "msg": f"خطای تاریخچه: {type(e).__name__}", "finished": time.time()})
        kv_set("prep", dict(PREP))
    finally:
        PREP_RUNNING[0] = False


def UNIVERSE_SAVE(univ):
    try:
        kv_set("universe", [[c, s, n] for c, s, n in univ])
    except Exception:
        pass
        pass


def load_universe():
    u = kv_get("universe", []) or []
    for c, s, n in u:
        if bad_symbol(s):
            continue
        UNIVERSE[c] = (s, n)


def maybe_start_prefetch(force=False, auto=False):
    if DEMO:
        return
    if PREP_RUNNING[0]:
        return
    today = day_str()
    prev = kv_get("prep", {}) or {}
    fresh = prev.get("day") == today and prev.get("ver") == PREP_VER
    if not force and fresh:
        pc = prev.get("complete")
        if pc is None:
            pc = prev.get("status") == "done"
        if prev.get("status") == "done" and pc:
            with LOCK:
                if PREP.get("status") != "done":
                    PREP.update(prev)
            return
        # اگر تلاش قبلی ناقص/ناموفق بود، فقط خودکار و هر ۱۵ دقیقه یک بار دوباره تلاش کن
        wait_s = 90 if prev.get("status") == "error" else 900
        if auto and fresh and prev.get("status") in ("done", "error") and \
                time.time() - (prev.get("finished") or 0) < wait_s:
            with LOCK:
                if PREP.get("status") in ("idle", "error"):
                    PREP.update(prev)
            return
    threading.Thread(target=prefetch_worker, args=(force,), daemon=True).start()


# ---------------------------------------------------------------- monitor
def load_livehist(trade_day):
    """تاریخچهٔ کوتاه پول حقیقی و صف را از پایگاه‌داده برمی‌گرداند تا با ری‌استارت سرور از دست نرود."""
    if HIST_STATE["loaded"]:
        return
    HIST_STATE["loaded"] = True
    now = time.time()
    try:
        with db() as con:
            for code, day, flow, qh, ts in con.execute("SELECT code,day,flow,qhist,ts FROM livehist"):
                if trade_day and int(day or 0) != int(trade_day):
                    continue
                age = now - (ts or 0)
                if flow and age < 4 * 3600:
                    try:
                        for item in json.loads(flow):
                            t0, v0 = float(item[0]), float(item[1])
                            if now - t0 < 3 * 3600:
                                FLOWHIST.setdefault(code, deque(maxlen=400)).append((t0, v0))
                    except Exception:
                        pass
                if qh and age < 900:
                    try:
                        for item in json.loads(qh):
                            if now - float(item[0]) < 900:
                                QHIST.setdefault(code, deque(maxlen=160)).append(
                                    (float(item[0]), float(item[1]), float(item[2]), item[3],
                                     float(item[4]), float(item[5])))
                    except Exception:
                        pass
    except Exception:
        pass


def save_livehist(trade_day, force=False):
    now = time.time()
    if not force and now - HIST_STATE["saved"] < 20:
        return
    HIST_STATE["saved"] = now
    try:
        with LOCK:
            flow = {c: list(v)[-80:] for c, v in FLOWHIST.items() if v}
            qh = {c: list(v)[-60:] for c, v in QHIST.items() if v}
        codes = set(flow) | set(qh)
        if not codes:
            return
        with db() as con:
            for code in codes:
                con.execute(
                    "INSERT INTO livehist(code,day,flow,qhist,ts) VALUES(?,?,?,?,?) "
                    "ON CONFLICT(code) DO UPDATE SET day=excluded.day, flow=excluded.flow, qhist=excluded.qhist, ts=excluded.ts",
                    (code, int(trade_day or 0), json.dumps(flow.get(code) or []),
                     json.dumps(qh.get(code) or []), now))
    except Exception:
        pass


def process_snapshot(rows, ct_map, blocks=None):
    t = time.time()
    cfg = cfg_effective()
    de = day_even()
    if not rows:
        return
    with LOCK:
        old_day = dict(STATE.get("day") or {})
        big_done = dict(STATE.get("big_done") or {})
    cur_de = max([int(r.get("dEven") or 0) for r in rows] or [0])
    if cur_de > 19000000:
        load_livehist(cur_de)
    # دادهٔ بعد از بازار ممکن است صفر/ناقص شود؛ مقدار معتبر همان روز را نگه دار
    for r in rows:
        prev = old_day.get(r["code"])
        if not isinstance(prev, dict) or int(prev.get("dEven") or 0) != int(r.get("dEven") or 0):
            continue
        if r.get("vol", 0) <= 0:
            r["vol"] = num(prev.get("vol"))
        if r.get("val", 0) <= 0:
            r["val"] = num(prev.get("val"))
        if r.get("last", 0) <= 0:
            r["last"] = num(prev.get("price"))
        if r.get("close", 0) <= 0:
            r["close"] = num(prev.get("close")) or r["last"]
        if r.get("yest", 0) <= 0:
            r["yest"] = num(prev.get("yest"))
        if r.get("pmax", 0) <= 0:
            r["pmax"] = num(prev.get("pmax"))
        if r.get("pmin", 0) <= 0:
            r["pmin"] = num(prev.get("pmin"))
        if r.get("yest", 0) > 0:
            r["d"] = round((r["last"] / r["yest"] - 1) * 100, 2)
            r["dc"] = round((r["close"] / r["yest"] - 1) * 100, 2)
    for r in rows:
        if r.get("closed") and num(r.get("last")) > 0:
            r["closed"] = False  # قبلاً امروز معامله کرده و بعداً بسته شده
    # ادغام ct در ردیف‌ها
    for r in rows:
        prev = old_day.get(r["code"])
        c = ct_map.get(r["code"])
        if c and (num(c.get("bi_v")) + num(c.get("si_v"))) > 0:
            bi, si = num(c.get("bi_v")), num(c.get("si_v"))
            avg = (r["val"] / r["vol"]) if (r["vol"] > 0 and r["val"] > 0) else r["last"]
            r.update(bi_v=bi, si_v=si, bn_v=num(c.get("bn_v")), sn_v=num(c.get("sn_v")),
                     net_i_vol=bi - si, net_i_val=(bi - si) * avg,
                     net_i_hamt=round((bi - si) * avg / HAMT, 4),
                     ratio_i=round(bi / (bi + si), 3) if (bi + si) > 0 else None, ct=True)
        elif isinstance(prev, dict) and prev.get("ct") and int(prev.get("dEven") or 0) == int(r.get("dEven") or 0):
            # دادهٔ حقیقی/حقوقی هنوز نرسیده یا صفر شده؛ مقدار معتبر قبلی را نگه دار
            for k in ("bi_v", "si_v", "bn_v", "sn_v", "net_i_vol", "net_i_val", "net_i_hamt", "ratio_i"):
                r[k] = prev.get(k)
            r["ct"] = True
        else:
            avg = (r["val"] / r["vol"]) if (r["vol"] > 0 and r["val"] > 0) else r["last"]
            r.update(net_i_vol=r.get("net_i_vol", 0.0), net_i_val=(r.get("net_i_vol", 0.0) * avg),
                     net_i_hamt=round((r.get("net_i_vol", 0.0) * avg) / HAMT, 4), ct=False)
    big_th = float(cfg.get("big_min_hamt") or BIG_ORDER_HAMT)
    # آستانه حجم از تاریخچه
    avgs = get_avg30(cur_de)
    sell_list, buy_list, smart_rows, vol_rows, smart_in, smart_out = [], [], [], [], [], []
    big_buy_rows, big_sell_rows, big_edge_rows = [], [], []
    day_snap = {}
    for r in rows:
        code, sym, name = r["code"], r["sym"], r["name"]
        UNIVERSE[code] = (sym, name)
        if r.get("closed"):
            # سهم بسته امروز: در «سهم رصدشده» و فهرست می‌ماند، ولی صف/پول/حجم/هشدار برایش ساخته نمی‌شود
            day_snap[code] = {
                "code": code, "sym": sym, "name": name, "dEven": r["dEven"], "price": 0.0,
                "close": 0.0, "yest": r["yest"], "d": None, "dc": None, "vol": 0.0, "val": 0.0,
                "net_i_hamt": 0.0, "net_i_val": 0.0, "net_i_vol": 0.0,
                "bi_v": 0.0, "si_v": 0.0, "bn_v": 0.0, "sn_v": 0.0,
                "yest": r.get("yest", 0), "ratio_i": None, "ct": False,
                "pmin": r["pmin"], "pmax": r["pmax"], "high": 0.0, "low": 0.0, "trades": 0.0,
                "queue": None, "qvol": 0.0, "qprice": 0.0,
                "bid_p": r["bid_p"], "bid_q": r["bid_q"], "ask_p": r["ask_p"], "ask_q": r["ask_q"],
                "big_buy": [], "big_sell": [], "big_buy_hamt": 0.0, "big_sell_hamt": 0.0,
                "closed": True,
            }
            continue
        q = r["queue"]
        qv = r["qvol"]
        # نگهداری تاریخچهٔ صف
        if q and qv > 0:
            # نمونه: (زمان، حجم صف، قیمت صف، نوع، آخرین قیمت، حجم معاملات روز)
            dq = QHIST.setdefault(code, deque(maxlen=160))
            dq.append((t, qv, r["qprice"], q, r["last"], r["vol"]))
            win = max(5.0, float(cfg["queue_window"]))
            # مبنای پنجرهٔ لغزان: بیشترین حجم صف در همان نوع در بازهٔ پنجره
            base = None
            for item in dq:
                if t - item[0] <= win * 1.25 and item[3] == q:
                    if base is None or item[1] > base[1]:
                        base = item
            drop = None
            absorbed = 0.0
            ev_day = r.get("dEven") or de
            if base and base[1] > qv > 0 and base[2] > 0:
                drop = 1 - qv / base[1]
                absorbed = (base[1] - qv) * r["qprice"]
                if drop > 0 and absorbed > 0:
                    kind0 = "sell_collect" if q == "sell" else "buy_collapse"
                    record_signal(kind0, sym, name, code,
                                  {"drop_pct": round(drop * 100, 1), "absorbed_hamt": round(absorbed / HAMT, 4),
                                   "queue_left_m": round(qv / 1e6, 1), "price": r["last"],
                                   "val_hamt": round(r["val"] / HAMT, 2), "d": r["d"],
                                   "window_s": int(win)}, absorbed / HAMT, day=ev_day)
                if (cfg["alert_queue"] and drop * 100 >= cfg["queue_drop_pct"]
                        and absorbed / HAMT >= cfg["queue_min_hamt"]):
                    kind = "sell_collect" if q == "sell" else "buy_collapse"
                    if cooldown_ok((code, kind), 480):
                        if q == "sell":
                            msg = f"صف فروش {sym} در حال جمع شدن است؛ {round(drop * 100)}٪ از صف در {int(win)} ثانیه جمع شد ({absorbed / HAMT:.2f} همت)"
                        else:
                            msg = f"صف خرید {sym} در حال ریختن است؛ {round(drop * 100)}٪ از صف در {int(win)} ثانیه کم شد ({absorbed / HAMT:.2f} همت)"
                        add_alert(kind, sym, name, code, msg,
                                  data={"drop_pct": round(drop * 100, 1), "absorbed_hamt": round(absorbed / HAMT, 2),
                                        "queue_left_m": round(qv / 1e6, 1), "price": r["last"],
                                        "val_hamt": round(r["val"] / HAMT, 2), "d": r["d"],
                                        "window_s": int(win)}, day=ev_day)
            dropping = bool(drop is not None and drop * 100 >= cfg["queue_drop_pct"]
                            and absorbed / HAMT >= cfg["queue_min_hamt"])
            rec = {"code": code, "sym": sym, "name": name, "price": r["last"], "d": r["d"],
                   "qvol_m": round(qv / 1e6, 2), "qval_hamt": round(qv * r["qprice"] / HAMT, 3),
                   "drop": round(drop * 100, 1) if drop is not None else None,
                   "dropping": dropping, "qprice": r["qprice"]}
            (sell_list if q == "sell" else buy_list).append(rec)
        else:
            # اگر قبلاً صف بود و الان نیست: فقط وقتی «جمع شد» اعلام می‌شود که واقعاً معامله انجام شده باشد
            # (حجم روز بالا رفته و دفتر سفارش هم موجود است) تا قطعی داده هشدار الکی نسازد.
            dq = QHIST.get(code)
            if dq:
                last_q = None
                for item in reversed(dq):
                    if t - item[0] <= 300:
                        last_q = item
                        break
                if last_q and last_q[1] > 0 and r.get("has_book"):
                    absorbed = last_q[1] * last_q[2]
                    vol_added = r["vol"] - last_q[5]
                    kind = "sell_collect" if last_q[3] == "sell" else "buy_collapse"
                    real_trade = vol_added >= max(last_q[1] * 0.05, 1)
                    ev_day = r.get("dEven") or de
                    if real_trade and absorbed > 0:
                        record_signal(kind, sym, name, code,
                                      {"drop_pct": 100.0, "absorbed_hamt": round(absorbed / HAMT, 4),
                                       "price": last_q[2], "last_queue_m": round(last_q[1] / 1e6, 1),
                                       "vol_added_m": round(vol_added / 1e6, 1),
                                       "val_hamt": round(r["val"] / HAMT, 2), "d": r["d"]}, absorbed / HAMT, day=ev_day)
                    if (cfg["alert_queue"] and absorbed / HAMT >= cfg["queue_min_hamt"] and real_trade):
                        if cooldown_ok((code, kind), 480):
                            if last_q[3] == "sell":
                                msg = f"صف فروش {sym} جمع شد؛ حدود {absorbed / HAMT:.2f} همت صف برداشته شد (آخرین صف: {last_q[1] / 1e6:.1f} م سهم)"
                            else:
                                msg = f"صف خرید {sym} ریخت؛ حدود {absorbed / HAMT:.2f} همت صف برداشته شد (آخرین صف: {last_q[1] / 1e6:.1f} م سهم)"
                            add_alert(kind, sym, name, code, msg,
                                      data={"absorbed_hamt": round(absorbed / HAMT, 2), "price": last_q[2],
                                            "last_queue_m": round(last_q[1] / 1e6, 1),
                                            "vol_added_m": round(vol_added / 1e6, 1),
                                            "val_hamt": round(r["val"] / HAMT, 2), "d": r["d"]}, day=ev_day)
                dq.clear()
        # پول حقیقی
        net_h = r["net_i_hamt"]
        if r["ct"]:
            fh = FLOWHIST.setdefault(code, deque(maxlen=400))
            fh.append((t, net_h))
            delta = None
            oldf = None
            for item in fh:
                if t - item[0] >= cfg["smart_window"]:
                    oldf = item
                else:
                    break
            if oldf:
                delta = net_h - oldf[1]
                ev_day = r.get("dEven") or de
                # تغییر پول حقیقی در پنجره؛ علامت خالص امروز شرط نیست (ورود در روز منفی هم ورود است)
                if delta > 0.0001:
                    record_signal("smart_in", sym, name, code,
                                  {"delta_hamt": round(delta, 3), "net_hamt": round(net_h, 3), "price": r["last"],
                                   "val_hamt": round(r["val"] / HAMT, 2), "d": r["d"]}, delta, day=ev_day)
                elif delta < -0.0001:
                    record_signal("smart_out", sym, name, code,
                                  {"delta_hamt": round(delta, 3), "net_hamt": round(net_h, 3), "price": r["last"],
                                   "val_hamt": round(r["val"] / HAMT, 2), "d": r["d"]}, abs(delta), day=ev_day)
                th = float(cfg["smart_min_hamt"])
                hit = ((abs(delta) > 0 and th <= 0) or (th > 0 and abs(delta) >= th))
                if cfg["alert_smart"] and hit:
                    if delta > 0:
                        if cooldown_ok((code, "smart_in"), 900):
                            msg = f"ورود پول حقیقی به {sym}: {delta:.2f} همت در {cfg['smart_window']} ثانیه (خالص امروز {net_h:.2f} همت)"
                            add_alert("smart_in", sym, name, code, msg,
                                      data={"delta_hamt": round(delta, 2), "net_hamt": round(net_h, 2), "price": r["last"],
                                            "val_hamt": round(r["val"] / HAMT, 2), "d": r["d"]}, day=ev_day)
                    elif delta < 0:
                        if cooldown_ok((code, "smart_out"), 900):
                            msg = f"خروج پول حقیقی از {sym}: {abs(delta):.2f} همت در {cfg['smart_window']} ثانیه (خالص امروز {net_h:.2f} همت)"
                            add_alert("smart_out", sym, name, code, msg,
                                      data={"delta_hamt": round(delta, 2), "net_hamt": round(net_h, 2), "price": r["last"],
                                            "val_hamt": round(r["val"] / HAMT, 2), "d": r["d"]}, day=ev_day)
            srec = {"code": code, "sym": sym, "name": name, "price": r["last"], "d": r["d"],
                    "net_hamt": net_h, "delta_hamt": round(delta, 2) if delta is not None else None,
                    "ratio": r["ratio_i"], "bi_v": r["bi_v"], "si_v": r["si_v"]}
            smart_rows.append(srec)
            if net_h > 0:
                smart_in.append(srec)
            elif net_h < 0:
                smart_out.append(srec)
        # پول هوشمند — معاملات انجام‌شدهٔ امروز با ارزش هر رکورد دست‌کم ۳ میلیارد تومان، جدا از پول حقیقی
        bd = big_done.get(code)
        if bd and abs(num(bd.get("th_hamt")) - big_th) > 1e-12:
            bd = None  # نتیجه با آستانهٔ فعلی محاسبه نشده؛ تا دور بعدی صبر می‌کنیم
        if bd and ((bd.get("buy_n") or 0) > 0 or (bd.get("sell_n") or 0) > 0 or (bd.get("edge_n") or 0) > 0):
            brec = {"code": code, "sym": sym, "name": name, "price": r["last"], "d": r["d"],
                    "buy_n": bd.get("buy_n", 0), "buy_levels": bd.get("buy_levels") or [],
                    "buy_hamt": bd.get("buy_hamt", 0.0),
                    "sell_n": bd.get("sell_n", 0), "sell_levels": bd.get("sell_levels") or [],
                    "sell_hamt": bd.get("sell_hamt", 0.0),
                    "edge_n": bd.get("edge_n", 0), "edge_levels": bd.get("edge_levels") or [],
                    "edge_hamt": bd.get("edge_hamt", 0.0),
                    "net_i_hamt": net_h,
                    "net_hamt": round((bd.get("buy_hamt") or 0.0) - (bd.get("sell_hamt") or 0.0), 4)}
            if brec["buy_n"] > 0:
                big_buy_rows.append(brec)
            if brec["sell_n"] > 0:
                big_sell_rows.append(brec)
            if brec["edge_n"] > 0:
                big_edge_rows.append(dict(brec))
        # جهش حجم — مستقل از دادهٔ حقیقی/حقوقی (فقط به حجم روز و تاریخچه نیاز دارد)
        avg = avgs.get(code)
        ratio = (r["vol"] / avg) if avg and avg > 0 else None
        if ratio is not None:
            vrec = {"code": code, "sym": sym, "name": name, "price": r["last"], "d": r["d"],
                    "vol_m": round(r["vol"] / 1e6, 2), "avg_m": round(avg / 1e6, 2),
                    "ratio": round(ratio, 2), "val_hamt": round(r["val"] / HAMT, 2)}
            vol_rows.append(vrec)
            if (cfg["alert_vol"] and ratio >= cfg["vol_mult"]
                    and r["val"] / HAMT >= cfg["vol_min_hamt"]):
                ev_day = r.get("dEven") or de
                if (ev_day, code) not in VOL_ALERTED:
                    VOL_ALERTED.add((ev_day, code))
                    msg = f"حجم {sym} به {ratio:.1f} برابر میانگین ۳۰ روزه رسید ({r['vol'] / 1e6:.1f} م سهم در برابر میانگین {avg / 1e6:.1f} م)"
                    add_alert("volume", sym, name, code, msg,
                              data={"ratio": round(ratio, 2), "vol_m": round(r["vol"] / 1e6, 1),
                                    "avg_m": round(avg / 1e6, 1), "price": r["last"],
                                    "val_hamt": round(r["val"] / HAMT, 2), "d": r["d"]}, day=ev_day)
        day_snap[code] = {
            "code": code, "sym": sym, "name": name, "dEven": r["dEven"], "price": r["last"],
            "close": r["close"], "yest": r["yest"], "d": r["d"], "dc": r["dc"],
            "vol": r["vol"], "val": r["val"], "dEven": r["dEven"],
            "net_i_hamt": net_h, "net_i_val": r["net_i_val"], "net_i_vol": r["net_i_vol"],
            "bi_v": r.get("bi_v", 0.0), "si_v": r.get("si_v", 0.0), "bn_v": r.get("bn_v", 0.0),
            "sn_v": r.get("sn_v", 0.0),
            "yest": r.get("yest", 0),
            "ratio_i": r["ratio_i"], "ct": r["ct"], "pmin": r["pmin"], "pmax": r["pmax"],
            "high": r.get("high", 0.0), "low": r.get("low", 0.0), "trades": r.get("trades", 0.0),
            "queue": q, "qvol": qv, "qprice": r["qprice"],
            "bid_p": r["bid_p"], "bid_q": r["bid_q"], "ask_p": r["ask_p"], "ask_q": r["ask_q"],
        }
    # ذخیره روز
    try:
        with db() as con:
            con.executemany("INSERT INTO day(code,dEven,data) VALUES(?,?,?) ON CONFLICT(code) DO UPDATE SET dEven=excluded.dEven,data=excluded.data",
                            [(k, v["dEven"], json.dumps(v, ensure_ascii=False)) for k, v in day_snap.items()])
    except Exception:
        pass
    try:
        save_livehist(cur_de)
    except Exception:
        pass
    sell_list.sort(key=lambda x: -x["qval_hamt"])
    buy_list.sort(key=lambda x: -x["qval_hamt"])
    smart_in.sort(key=lambda x: -x["net_hamt"])
    smart_out.sort(key=lambda x: x["net_hamt"])
    big_buy_rows.sort(key=lambda x: (-x["buy_hamt"], -x["buy_n"]))
    big_sell_rows.sort(key=lambda x: (-x["sell_hamt"], -x["sell_n"]))
    big_edge_rows.sort(key=lambda x: (-x["edge_hamt"], -x["edge_n"]))
    vol_rows.sort(key=lambda x: -x["ratio"])
    pos_changes = [num(r.get("d")) for r in rows if r.get("d") is not None and num(r.get("d")) > 0]
    neg_changes = [num(r.get("d")) for r in rows if r.get("d") is not None and num(r.get("d")) < 0]
    pos_avg = round(sum(pos_changes) / len(pos_changes), 2) if pos_changes else None
    neg_avg = round(sum(neg_changes) / len(neg_changes), 2) if neg_changes else None
    cur_de = max([int(r.get("dEven") or 0) for r in rows] or [0])
    merged_day = dict(day_snap)
    for code, prev in old_day.items():
        if code in merged_day or not isinstance(prev, dict):
            continue
        if cur_de > 0 and int(prev.get("dEven") or 0) == cur_de and num(prev.get("vol")) > 0:
            merged_day[code] = prev
    with LOCK:
        STATE.update({
            "last_update": now_tehran().strftime("%H:%M:%S"),
            "last_ts": t,
            "market_open": market_hours(),
            "watch_rows": len(rows),
            "stocks": len(rows),
            "sell_queues": sell_list[:80],
            "buy_queues": buy_list[:80],
            "smart_in": smart_in[:60],
            "smart_out": smart_out[:60],
            "big_in": big_buy_rows[:100],
            "big_out": big_sell_rows[:100],
            "big_edge": big_edge_rows[:100],
            "smart_rows": smart_rows,
            "volume": vol_rows[:80],
            "day": merged_day,
            "counts": {"stocks": len(rows), "closed": sum(1 for r in rows if r.get("closed")),
                       "sell_queue": len(sell_list), "buy_queue": len(buy_list),
                       "smart_in": sum(1 for s in smart_rows if s["net_hamt"] > 0),
                       "smart_out": sum(1 for s in smart_rows if s["net_hamt"] < 0),
                       "big_in": len(big_buy_rows), "big_out": len(big_sell_rows),
                       "big_edge": len(big_edge_rows),
                       "big_done": len(big_done),
                       "vol_spike": sum(1 for v in vol_rows if v["ratio"] >= cfg_effective()["vol_mult"]),
                       "pos": len(pos_changes), "neg": len(neg_changes),
                       "pos_avg": pos_avg, "neg_avg": neg_avg,
                       "ct": sum(1 for s in smart_rows),
                       "book": sum(1 for r in rows if r.get("has_book")),
                       "limit_locked": sum(1 for r in rows if r.get("last", 0) > 0 and (
                           (r.get("pmin", 0) > 0 and abs(r["last"] - r["pmin"]) <= r["pmin"] * 0.0005) or
                           (r.get("pmax", 0) > 0 and abs(r["last"] - r["pmax"]) <= r["pmax"] * 0.0005)))}, 
        })
        LIVE_SNAP[0] = _state_snapshot()
    if blocks is not None:
        with LOCK:
            b = STATE.get("blocks") or []
            b.extend(blocks)
            STATE["blocks"] = b[-60:]


def save_blocks(rows):
    if not rows:
        return []
    new = []
    de = day_even()
    with db() as con:
        for r in rows:
            sym = str(r.get("sym") or "").strip()
            name = str(r.get("name") or sym).strip()
            if not is_stock_symbol(sym, name):
                continue  # فقط معاملات بلوکی سهام
            key = r.get("primary") or hashlib.sha1(
                (str(sym) + str(r.get("qty")) + str(r.get("price")) + str(r.get("time", ""))).encode()).hexdigest()
            cur = con.execute("SELECT 1 FROM blocks WHERE h=?", (key,)).fetchone()
            if cur:
                continue
            val = num(r.get("val_rials"))
            if val <= 0 and num(r.get("price")) > 0:
                val = num(r.get("qty")) * num(r.get("price"))
            pr = num(r.get("price"))
            if val > 0 and pr <= 0 and num(r.get("qty")) > 0:
                pr = val / num(r.get("qty"))
            if val <= 0 or pr <= 0:
                continue  # عدد ناقص/صفر در جدول بلوکی نمایش داده نمی‌شود
            rec = {"sym": sym, "name": name, "code": r.get("code", ""), "qty": num(r.get("qty")),
                   "price": pr, "val_hamt": round(val / HAMT, 3), "dEven": r.get("dEven", 0),
                   "time": datetime.now(TZ_TEHRAN).strftime("%H:%M:%S"), "ts": time.time()}
            con.execute("INSERT INTO blocks(h,ts,day,data) VALUES(?,?,?,?)",
                        (key, time.time(), de, json.dumps({"primary": key, "raw": r.get("raw")}, ensure_ascii=False)))
            new.append(rec)
    return new


def refresh_blocks():
    ok, msg, rows = fetch_blocks()
    with LOCK:
        STATE["block_status"] = {"ok": ok, "msg": msg, "ts": now_tehran().strftime("%H:%M:%S")}
        if ok:
            existing = {b["sym"] + str(b["qty"]) + str(b["price"]) for b in STATE.get("blocks") or []}
            add = [r for r in rows if (r["sym"] + str(r["qty"]) + str(r["price"])) not in existing]
            if add:
                STATE["blocks"] = ((STATE.get("blocks") or []) + add)[-60:]
    if ok and rows and CFG.get("alert_block", True):
        # هشدار برای ردیف‌های جدید دفعهٔ بعد از طریق save
        pass


def block_loop():
    """بررسی معاملات بلوکی در نخست جداگانه تا سرعت رادار زنده کم نشود."""
    time.sleep(8)
    while True:
        try:
            if DEMO:
                time.sleep(30)
                continue
            b_ok, b_msg, b_rows = fetch_blocks(timeout=6)
            with LOCK:
                STATE["block_status"] = {"ok": b_ok, "msg": b_msg, "ts": now_tehran().strftime("%H:%M:%S")}
            if b_ok and b_rows:
                new_b = save_blocks(b_rows)
                if new_b:
                    for nb in new_b:
                        if CFG.get("alert_block", True) and cooldown_ok(("block", nb["sym"] + str(nb.get("dEven", ""))), 300):
                            add_alert("block", nb["sym"], nb["name"], nb.get("code", ""),
                                      f"معامله بلوکی {nb['sym']}: {nb['qty'] / 1e6:.2f} م سهم به قیمت {nb['price']:,.0f} ریال به ارزش {nb['val_hamt']:.2f} همت",
                                      data={"qty": nb["qty"], "price": nb["price"], "val_hamt": nb["val_hamt"],
                                            "sym": nb["sym"], "name": nb["name"], "code": nb.get("code", "")})
                    with db() as con:
                        rws = con.execute("SELECT data FROM blocks ORDER BY ts DESC LIMIT 60").fetchall()
                    parsed = []
                    for (dj,) in rws:
                        try:
                            dd = json.loads(dj)
                            raw = dd.get("raw") or {}
                            if raw:
                                val = num(raw.get("val_rials")) or num(raw.get("qty")) * num(raw.get("price"))
                                pr = num(raw.get("price"))
                                if val > 0 and pr <= 0 and num(raw.get("qty")) > 0:
                                    pr = val / num(raw.get("qty"))
                                if val <= 0 or pr <= 0:
                                    continue
                                rsym = raw.get("sym", ""); rname = raw.get("name", "")
                                if not is_stock_symbol(rsym, rname):
                                    continue
                                parsed.append({"sym": rsym, "name": rname,
                                               "code": raw.get("code", ""),
                                               "qty": num(raw.get("qty")), "price": pr,
                                               "val_hamt": round(val / HAMT, 3),
                                               "time": "", "ts": 0})
                        except Exception:
                            pass
                    if parsed:
                        with LOCK:
                            STATE["blocks"] = parsed
                            STATE["block_status"]["msg"] = "ok"
            time.sleep(45 if market_hours() else 120)
        except Exception as e:
            with LOCK:
                STATE["block_status"] = {"ok": False, "msg": f"خطا: {type(e).__name__}",
                                         "ts": now_tehran().strftime("%H:%M:%S")}
            time.sleep(60)


def current_trade_day():
    """تاریخ واقعی آخرین روز معاملاتی از TSETMC (GetClosingPriceInfo)، کش ۶۰ ثانیه‌ای.
    اگر در دسترس نبود ۰ برمی‌گردد تا last_market_day جای آن بنشیند."""
    now = time.time()
    if now - TRADE_DAY["ts"] < 60:
        return TRADE_DAY["day"]
    codes = ["46348559193224090"]
    u = next(iter(UNIVERSE), "")
    if u and u not in codes:
        codes.append(u)
    day = 0
    for code in codes:
        q = fetch_closing_info(code)
        if q and int(num(q.get("de"))) > 19000000:
            day = int(num(q.get("de")))
            break
    TRADE_DAY.update(day=day, ts=now)
    return day


def monitor_loop():
    while True:
        try:
            if not SETTINGS_LOADED[0]:
                load_cfg()
            ensure_all_stocks_async()
            de = day_even()
            market = market_hours()
            if DEMO:
                items, ct = demo_tick()
                rows = parse_watch(items, ct)
                dth = float(cfg_effective().get("big_min_hamt") or BIG_ORDER_HAMT)
                with LOCK:
                    STATE["big_done"] = demo_big_done(items, dth)
                    STATE["big_diag"] = {"ts": now_tehran().strftime("%H:%M:%S"), "cand": len(items),
                                         "ok": len(STATE["big_done"]), "rows": len(items) * 12,
                                         "max_single_hamt": round(dth * 0.6, 4), "max_single_sym": "خودرو",
                                         "max_group_hamt": round(dth * 1.6, 4), "max_group_sym": "فنرسا", "th_hamt": dth}
                process_snapshot(rows, ct)
                with DEMO_LOCK:
                    bl = list(DEMO_STATE["blocks"][-6:])
                with LOCK:
                    STATE["block_status"] = {"ok": True, "msg": "داده آزمایشی", "ts": now_tehran().strftime("%H:%M:%S")}
                    STATE["blocks"] = bl
                with LOCK:
                    STATE["phase"] = "live"
                time.sleep(1.3)
                continue
            items = fetch_watch()
            try:
                ct = fetch_ct_all()
            except Exception as e:
                ct = {}
                with LOCK:
                    STATE["status"] = f"دیده‌بان رسید ولی حقیقی/حقوقی خطا داد ({type(e).__name__})"
            if items:
                try:
                    ct = enrich_ct_live(items, ct)
                except Exception:
                    pass
            td = current_trade_day()
            rows = parse_watch(items, ct, de=td)
            src = "CDN"
            # کنترل کیفیت: اگر ردیف کم آمد یا حجم/ارزش صفر بود، منبع قدیمی TSETMC هم خوانده و ادغام می‌شود
            _qp, q_traded = watch_quality(rows)
            if len(rows) < 30 or (rows and q_traded < 0.2):
                try:
                    old_items = fetch_watch_old(with_prices=True)
                    if old_items:
                        merged = parse_watch(merge_watch_items(items, old_items), ct, de=td)
                        if len(merged) > len(rows) or (merged and watch_quality(merged)[1] > q_traded):
                            rows = merged
                            src = "CDN+قدیمی" if items else "قدیمی"
                except Exception:
                    pass
            rows = add_closed_rows(rows, td)
            if market and rows:
                try:
                    fill_missing_books(rows)
                except Exception:
                    pass
            process_snapshot(rows, ct)
            _qp, q_traded = watch_quality(rows)
            with LOCK:
                if rows:
                    note = "" if q_traded >= 0.2 else " — حجم/ارزش در دسترس نیست"
                    STATE["status"] = f"داده زنده TSETMC ({src}){note}"
                    STATE["source"] = src
                else:
                    STATE["status"] = "دیده‌بان خالی بود"
                    STATE["source"] = "—"
                STATE["phase"] = "live"
            # پیش‌بارگذاری تاریخچه در روز جدید یا اگر انجام نشده
            maybe_start_prefetch(auto=True)
            interval = max(2.0, min(15.0, float(cfg_effective().get("poll_interval", 3))))
            time.sleep(interval if market else 25)
        except Exception as e:
            with LOCK:
                STATE["status"] = f"خطای اتصال به TSETMC: {type(e).__name__}"
            if DEMO:
                time.sleep(1)
            else:
                time.sleep(3)


# ---------------------------------------------------------------- history queries / analysis
def _rows_cache_valid():
    return ROWS_CACHE["hist"] is not None and ROWS_CACHE["ver"] == DATA_VER[0]


def invalidate_analysis(db_changed=False):
    """کش محاسبه‌ها را پاک می‌کند؛ db_changed یعنی ردیف‌های پایگاه‌داده هم عوض شده‌اند."""
    with LOCK:
        if db_changed:
            DATA_VER[0] += 1
            ROWS_CACHE["hist"] = None
        TOPS_CACHE.clear()
        IND_CACHE["data"] = None
        IND_CACHE["ver"] = -1
        AVG_CACHE["day"] = ""
        AVG_CACHE["ver"] = -1


def _load_rows_all():
    if _rows_cache_valid():
        return ROWS_CACHE
    hist, names, ct, ctnames, adj = {}, {}, {}, {}, {}
    try:
        with db() as con:
            bad_codes = set()
            for code, sym, name, rows in con.execute("SELECT code,sym,name,rows FROM hist"):
                if bad_symbol(sym):
                    bad_codes.add(code)
                    continue
                try:
                    hist[code] = json.loads(rows)
                except Exception:
                    hist[code] = []
                names[code] = (sym, name)
            for code, sym, name, rows in con.execute("SELECT code,sym,name,rows FROM cthist"):
                if bad_symbol(sym):
                    bad_codes.add(code)
                    continue
                try:
                    ct[code] = json.loads(rows)
                except Exception:
                    ct[code] = []
                ctnames[code] = (sym, name)
            for code, ev in con.execute("SELECT code,events FROM adjust"):
                if code in bad_codes:
                    continue
                try:
                    adj[code] = json.loads(ev)
                except Exception:
                    adj[code] = []
    except Exception:
        pass
    ROWS_CACHE.update(ver=DATA_VER[0], hist=hist, names=names, ct=ct, ctnames=ctnames, adj=adj)
    return ROWS_CACHE


def load_hist_all():
    c = _load_rows_all()
    return dict(c["hist"]), dict(c["names"])


def load_ct_all():
    c = _load_rows_all()
    return dict(c["ct"]), dict(c["ctnames"])


def load_adj_all():
    c = _load_rows_all()
    return dict(c["adj"])


def get_avg30(today_even=0):
    """میانگین حجم ۳۰ روز اخیر هر نماد (بدون روز جاری) از کش؛ با تغییر روز/تاریخچه/روز معاملاتی دوباره حساب می‌شود."""
    de = int(today_even or 0)
    if de <= 19000000:
        with LOCK:
            days = [int(num(d.get("dEven"))) for d in (STATE.get("day") or {}).values() if isinstance(d, dict)]
        de = max(days or [0])
    if de <= 19000000:
        de = last_market_day()
    if (AVG_CACHE.get("avg") and AVG_CACHE.get("ver") == DATA_VER[0]
            and AVG_CACHE.get("day") == str(day_even()) and AVG_CACHE.get("de") == de):
        return AVG_CACHE["avg"]
    hist, _ = load_hist_all()
    avgs = {}
    for code, rows in hist.items():
        try:
            rws = sorted([r for r in (rows or []) if isinstance(r, list) and len(r) > 2],
                         key=lambda r: int(num(r[0])))
        except Exception:
            rws = rows or []
        use = [r for r in rws if 19000000 < int(num(r[0])) < de]
        use = use[-30:]
        vols = [num(r[2]) for r in use if num(r[2]) > 0]
        if len(vols) >= 5:
            avgs[code] = sum(vols) / len(vols)
    AVG_CACHE["avg"] = avgs
    AVG_CACHE["day"] = str(day_even())
    AVG_CACHE["ver"] = DATA_VER[0]
    AVG_CACHE["de"] = de
    return avgs


def merged_series():
    """تاریخچه + اسنپ‌شات روز جاری؛ خروجی: hist dict، cthist dict، names dict."""
    hist, names = load_hist_all()
    cth, cnames = load_ct_all()
    names.update(cnames)
    with LOCK:
        day = dict(STATE.get("day") or {})
    for code, d in day.items():
        if not isinstance(d, dict):
            continue
        if bad_symbol(d.get("sym")):
            continue
        de = int(num(d.get("dEven")))
        if de <= 19000000:
            de = last_market_day()
        if de <= 19000000:
            continue
        names[code] = (d.get("sym", ""), d.get("name", ""))
        rows = list(hist.get(code) or [])
        hist[code] = rows
        vol = num(d.get("vol"))
        val = num(d.get("val"))
        close = num(d.get("close")) or num(d.get("price"))
        yest = num(d.get("yest"))
        hi = num(d.get("high")) or num(d.get("pmax"))
        lo = num(d.get("low")) or num(d.get("pmin"))
        live_today = False
        if close > 0 and vol > 0:
            if rows and int(num(rows[-1][0])) == de:
                old = rows[-1]
                old_hi = num(old[5]) if len(old) > 5 else 0
                old_lo = num(old[6]) if len(old) > 6 and num(old[6]) > 0 else 0
                new_lo = min([x for x in (lo, old_lo) if x > 0] or [close])
                rows[-1] = [de, close, max(vol, num(old[2])), max(val, num(old[3])),
                            yest or (num(old[4]) if len(old) > 4 else 0),
                            max(hi, old_hi) or close, new_lo]
                live_today = True
            elif not rows or int(num(rows[-1][0])) < de:
                lr = rows[-1] if rows else None
                # روز تعطیل: دیده‌بان همان دادهٔ آخرین روز معاملاتی را تکرار می‌کند → کندل تکراری نساز
                if lr and num(lr[1]) == close and num(lr[2]) == vol and num(lr[3]) == val:
                    pass
                else:
                    rows.append([de, close, vol, val, yest, hi or close, lo or close])
                    live_today = True
    # تاریخچهٔ حقیقی/حقوقی دست‌نخورده می‌ماند؛ امروز فقط در _tops_compute و symbol_detail
    # با پرچم «تخمینی» از اسنپ‌شات زنده اضافه می‌شود تا با مقدار رسمی TSETMC قاطی نشود.
    return hist, cth, names


def adj_bars(rows, events=None):
    """کندل‌های تعدیل‌شده: [تاریخ، پایانی، سقف، کف، حجم، ارزش].
    تعدیل با رویدادهای رسمی TSETMC (افزایش سرمایه/سود نقدی) روی هر گام انجام می‌شود؛
    اگر رویدادی در فهرست رسمی نبود و TSETMC قیمت مرجع priceYesterday را تعدیل کرده بود، همان نسبت به کار می‌رود.
    آخرین کندل به آخرین قیمت واقعی نرمال می‌شود."""
    ev_map = {}
    for e in events or []:
        try:
            de = int(num(e[0]))
            rr = num(e[1])
            if de > 19000000 and 0.01 < rr < 100:
                ev_map[de] = ev_map.get(de, 1.0) * rr
        except Exception:
            continue
    ev_dates = sorted(ev_map)
    out = []
    lvl = None
    prev_c = None
    prev_d = None
    for r in rows:
        try:
            d = int(num(r[0]))
            c = num(r[1])
        except Exception:
            continue
        if d <= 0 or c <= 0:
            continue
        y = num(r[4]) if len(r) > 4 else 0.0
        if lvl is None:
            lvl = c
        else:
            F = 1.0
            if prev_d is not None:
                for ed in ev_dates:
                    if prev_d < ed <= d:
                        F *= ev_map[ed]
            if abs(F - 1.0) < 1e-9 and y > 0 and prev_c > 0:
                yr = y / prev_c
                if 0.02 <= yr <= 25 and abs(yr - 1.0) > 0.001:
                    F = yr
            if prev_c > 0 and F > 0:
                lvl *= (c / prev_c) / F
        hi = num(r[5]) if len(r) > 5 else 0.0
        lo = num(r[6]) if len(r) > 6 else 0.0
        hi = hi if hi > 0 else c
        lo = lo if lo > 0 else c
        hi = max(hi, c)
        lo = min(lo, c)
        sc = lvl / c
        out.append([d, lvl, hi * sc, lo * sc, num(r[2]), num(r[3])])
        prev_c = c
        prev_d = d
    last_real = 0.0
    for r in reversed(rows):
        if num(r[1]) > 0:
            last_real = num(r[1])
            break
    if out and last_real > 0 and out[-1][1] > 0:
        k = last_real / out[-1][1]
        for b in out:
            b[1] *= k; b[2] *= k; b[3] *= k
    return out


def adj_closes(rows, events=None):
    return [b[1] for b in adj_bars(rows, events)]


def _date_minus(de, days):
    try:
        dt = datetime.strptime(str(int(de)), "%Y%m%d").date() - timedelta(days=int(days))
        return int(dt.strftime("%Y%m%d"))
    except Exception:
        return None


def pct_return_bars(bars, days):
    """بازده ٪ در بازهٔ days روز تقویمی (days<=1 یعنی یک روز کاری قبل)."""
    if len(bars) < 2:
        return None
    if days <= 1:
        base = bars[-2]
    else:
        target = _date_minus(bars[-1][0], days)
        if target is None:
            return None
        base = None
        for b in bars:
            if int(num(b[0])) <= target:
                base = b
            else:
                break
        if base is None:
            return None
    if base[1] <= 0 or bars[-1][1] <= 0:
        return None
    r = (bars[-1][1] / base[1] - 1) * 100
    return r if abs(r) <= 20000 else None


def window_slice(bars, days):
    """ردیف‌های درون بازهٔ days روز تقویمی منتهی به آخرین ردیف."""
    if not bars:
        return []
    if days <= 1:
        return bars[-1:]
    target = _date_minus(bars[-1][0], days)
    if target is None:
        return []
    return [b for b in bars if int(num(b[0])) > target]


def _tops_refresh(n, ver):
    try:
        res = _tops_compute(n)
        with LOCK:
            if DATA_VER[0] == ver:
                TOPS_CACHE[n] = (ver, time.time(), res)
    except Exception:
        pass
    finally:
        with LOCK:
            TOPS_BUSY.discard(n)


def tops_for(n):
    # نتیجهٔ هر بازه در حافظه می‌ماند؛ اگر کهنه شد، همان فوری برمی‌گردد و در پس‌زمینه تازه می‌شود
    with LOCK:
        ver = DATA_VER[0]
        hit = TOPS_CACHE.get(n)
        if hit and hit[0] != ver:
            TOPS_CACHE.pop(n, None)
            hit = None
        if hit is not None:
            if time.time() - hit[1] >= TOPS_TTL and n not in TOPS_BUSY:
                TOPS_BUSY.add(n)
                threading.Thread(target=_tops_refresh, args=(n, ver), daemon=True).start()
            return hit[2]
    res = _tops_compute(n)
    with LOCK:
        if DATA_VER[0] == ver:
            TOPS_CACHE[n] = (ver, time.time(), res)
    return res


def _tops_compute(n):
    hist, cth, names = merged_series()
    adjs = load_adj_all()
    out = {"volume": [], "inflow": [], "outflow": [], "gainers": [], "losers": []}
    for code, rows in hist.items():
        try:
            if not rows:
                continue
            rows = rows[-520:]
            bars = adj_bars(rows, adjs.get(code))
            if not bars:
                continue
            ret = pct_return_bars(bars, n)
            win = window_slice(bars, n)
            sum_vol = sum(b[4] for b in win)
            sum_val = sum(b[5] for b in win)
            last = rows[-1]
            sym, name = names.get(code, (code, code))
            out["volume"].append({"code": code, "sym": sym, "name": name,
                                  "vol_m": round(sum_vol / 1e6, 1), "val_hamt": round(sum_val / HAMT, 3),
                                  "ret": round(ret, 2) if ret is not None else None,
                                  "price": num(last[1])})
            if ret is not None:
                rec = {"code": code, "sym": sym, "name": name, "ret": round(ret, 2), "price": num(last[1]),
                       "vol_m": round(sum_vol / 1e6, 1)}
                if ret >= 0:
                    out["gainers"].append(rec)
                else:
                    out["losers"].append(rec)
            crows = cth.get(code) or []
            last_de = int(num(bars[-1][0]))
            win_ct = []
            covered = False
            if n <= 1:
                win_ct = [c for c in crows if int(num(c[0])) == last_de]
                covered = bool(win_ct)
            else:
                target = _date_minus(last_de, n)
                if target is not None:
                    for c in crows:
                        cd = int(num(c[0]))
                        if target < cd <= last_de:
                            win_ct.append(c)
                        if cd <= target:
                            covered = True
            # ارزش پول حقیقی فقط از ردیف‌های دارای ارزش ریالی واقعی TSETMC؛ صفر جای عدد ساختگی نمی‌نشیند.
            vals = [num(c[1]) for c in win_ct if c[1] is not None]
            estimated = False
            with LOCK:
                dd = (STATE.get("day") or {}).get(code) or {}
            live_ok = bool(dd and dd.get("ct") and dd.get("net_i_val") is not None
                           and int(num(dd.get("dEven"))) == last_de and num(dd.get("vol")) > 0)
            has_exact_last = any(int(num(c[0])) == last_de and c[1] is not None for c in win_ct)
            if live_ok and not has_exact_last:
                # امروز هنوز در تاریخچهٔ رسمی نیامده؛ از حجم حقیقی × میانگین قیمت روز (تخمینی و علامت‌دار)
                vals.append(num(dd.get("net_i_val")))
                estimated = True
                covered = True
            if covered and vals:
                net = sum(vals) / HAMT
                rec = {"code": code, "sym": sym, "name": name, "net_hamt": round(net, 3),
                       "price": num(last[1]), "ret": round(ret, 2) if ret is not None else None,
                       "estimated": estimated}
                if net >= 0:
                    out["inflow"].append(rec)
                else:
                    out["outflow"].append(rec)
        except Exception:
            continue
    for k in out:
        if k in ("outflow", "losers"):
            out[k].sort(key=lambda x: x.get("net_hamt", x.get("ret", 0)))
        elif k == "gainers":
            out[k].sort(key=lambda x: -x["ret"])
        elif k == "inflow":
            out[k].sort(key=lambda x: -x["net_hamt"])
        elif k == "volume":
            out[k].sort(key=lambda x: -x["vol_m"])
    for k in out:
        out[k] = out[k][:30]
    return out


# ---------------------------------------------------------------- indicators
def ema_series(vals, n):
    """EMA با شروع از میانگین n مقدار اول (None تا قبل از گرم شدن)."""
    if n <= 0 or len(vals) < n:
        return [None] * len(vals)
    k = 2.0 / (n + 1)
    out = [None] * (n - 1) + [sum(vals[:n]) / n]
    for v in vals[n:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def rsi_calc(closes, n=14):
    if len(closes) < n + 2:
        return None
    gains, losses = [], []
    for i in range(1, len(closes)):
        ch = closes[i] - closes[i - 1]
        gains.append(max(ch, 0.0)); losses.append(max(-ch, 0.0))
    ag = sum(gains[:n]) / n
    al = sum(losses[:n]) / n
    for i in range(n, len(gains)):
        ag = (ag * (n - 1) + gains[i]) / n
        al = (al * (n - 1) + losses[i]) / n
    if al == 0:
        return 100.0 if ag > 0 else 50.0
    rs = ag / al
    return 100.0 - 100.0 / (1.0 + rs)


def macd_calc(closes):
    if len(closes) < 35:
        return None
    e12 = ema_series(closes, 12)
    e26 = ema_series(closes, 26)
    valid = [a - b for a, b in zip(e12, e26) if a is not None and b is not None]
    if len(valid) < 10:
        return None
    sig = ema_series(valid, 9)
    if sig[-1] is None:
        return None
    hist = [l - s for l, s in zip(valid, sig) if s is not None]
    if len(hist) < 2:
        return None
    cross = None
    if hist[-2] <= 0 < hist[-1]:
        cross = "up"
    elif hist[-2] >= 0 > hist[-1]:
        cross = "down"
    return {"macd": valid[-1], "signal": sig[-1], "hist": hist[-1], "prev_hist": hist[-2],
            "cross": cross, "turn_up": hist[-1] > hist[-2], "turn_down": hist[-1] < hist[-2]}


def adx_calc(bars, n=14):
    """ADX و +DI/-DI به روش وایلدر. bars: [تاریخ، پایانی، سقف، کف، حجم، ارزش]."""
    if len(bars) < 2 * n + 2:
        return None
    trs, plus, minus = [], [], []
    for i in range(1, len(bars)):
        h = bars[i][2]; l = bars[i][3]; pc = bars[i - 1][1]
        ph = bars[i - 1][2]; pl = bars[i - 1][3]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
        up = h - ph
        dn = pl - l
        plus.append(up if (up > dn and up > 0) else 0.0)
        minus.append(dn if (dn > up and dn > 0) else 0.0)

    def smooth(vals):
        if len(vals) < n:
            return []
        out = [sum(vals[:n])]
        for v in vals[n:]:
            out.append(out[-1] - out[-1] / n + v)
        return out

    atr = smooth(trs); sp = smooth(plus); sm = smooth(minus)
    dxs = []
    for a, p, m in zip(atr, sp, sm):
        if a <= 0:
            continue
        pdi = 100 * p / a; mdi = 100 * m / a
        den = pdi + mdi
        dxs.append(100 * abs(pdi - mdi) / den if den > 0 else 0.0)
    if len(dxs) < n:
        return None
    adx = sum(dxs[:n]) / n
    for v in dxs[n:]:
        adx = (adx * (n - 1) + v) / n
    a = atr[-1]
    pdi = 100 * sp[-1] / a if a > 0 else 0.0
    mdi = 100 * sm[-1] / a if a > 0 else 0.0
    return {"adx": adx, "plus": pdi, "minus": mdi}


def mfi_calc(bars, n=14):
    """شاخص جریان پول (حجم‌وزنی) با قیمت معمول (H+L+C)/3."""
    if len(bars) < n + 1:
        return None
    tp = [(b[2] + b[3] + b[1]) / 3.0 for b in bars]
    pos = neg = 0.0
    start = max(1, len(bars) - n)
    for i in range(start, len(bars)):
        mf = tp[i] * max(bars[i][4], 0.0)
        if tp[i] > tp[i - 1]:
            pos += mf
        elif tp[i] < tp[i - 1]:
            neg += mf
    if pos + neg <= 0:
        return 50.0
    return 100.0 * pos / (pos + neg)


def bollinger_calc(closes, n=20, k=2.0):
    if len(closes) < n:
        return None
    w = closes[-n:]
    mid = sum(w) / n
    var = sum((x - mid) ** 2 for x in w) / n
    sd = math.sqrt(max(var, 0.0))
    up = mid + k * sd; lo = mid - k * sd
    bw = ((up - lo) / mid * 100.0) if mid > 0 else 0.0
    pct = ((closes[-1] - lo) / (up - lo)) if up > lo else 0.5
    bw_hist = []
    cs = [0.0]; cs2 = [0.0]
    for x in closes:
        cs.append(cs[-1] + x); cs2.append(cs2[-1] + x * x)
    for end in range(n, len(closes) + 1):
        m = (cs[end] - cs[end - n]) / n
        v = max((cs2[end] - cs2[end - n]) / n - m * m, 0.0)
        bw_hist.append(2 * k * math.sqrt(v) / m * 100.0 if m > 0 else 0.0)
    squeeze = False
    if len(bw_hist) >= 60:
        recent = sorted(bw_hist[-120:])
        squeeze = bw_hist[-1] <= recent[max(0, int(len(recent) * 0.2) - 1)]
    return {"up": up, "mid": mid, "lo": lo, "pct": pct, "width": bw, "squeeze": squeeze}


def atr_calc(bars, n=14):
    if len(bars) < n + 1:
        return None
    trs = []
    for i in range(1, len(bars)):
        h = bars[i][2]; l = bars[i][3]; pc = bars[i - 1][1]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    atr = sum(trs[:n]) / n
    for v in trs[n:]:
        atr = (atr * (n - 1) + v) / n
    return atr


def ichimoku_calc(bars):
    if len(bars) < 52:
        return None
    def hl(w):
        return (max(b[2] for b in w) + min(b[3] for b in w)) / 2.0
    tenkan = hl(bars[-9:])
    kijun = hl(bars[-26:])
    res = {"tenkan": tenkan, "kijun": kijun, "spanA": None, "spanB": None,
           "pos": "—", "tk": "صعودی" if tenkan > kijun else "نزولی"}
    if len(bars) >= 78:
        past = bars[:-26]
        spanA = (hl(past[-9:]) + hl(past[-26:])) / 2.0
        spanB = hl(past[-52:])
        top = max(spanA, spanB); bot = min(spanA, spanB)
        c = bars[-1][1]
        pos = "بالای ابر" if c > top else ("زیر ابر" if c < bot else "داخل ابر")
        res.update(spanA=spanA, spanB=spanB, pos=pos)
    return res


def zone_of(rsi, macd):
    if rsi is None:
        return "—"
    if rsi <= 30:
        return "اشباع فروش"
    if rsi < 45:
        return "کم‌فشار"
    if rsi < 55:
        return "خنثی"
    if rsi < 70:
        return "صعودی"
    return "اشباع خرید"


def ind_record(bars, price):
    closes = [b[1] for b in bars]
    n = len(closes)
    r = rsi_calc(closes, 14)
    r_prev = rsi_calc(closes[:-1], 14) if len(closes) > 16 else None
    m = macd_calc(closes)
    adx = adx_calc(bars, 14)
    mfi = mfi_calc(bars, 14)
    bb = bollinger_calc(closes, 20, 2.0)
    atr = atr_calc(bars, 14)
    ichi = ichimoku_calc(bars)
    e20s = ema_series(closes, 20)
    e50s = ema_series(closes, 50)
    e200s = ema_series(closes, 200)
    e20 = e20s[-1] if e20s else None
    e50 = e50s[-1] if e50s else None
    e200 = e200s[-1] if e200s else None
    c = closes[-1] if closes else 0.0
    # EMA ۹/۲۱: جفت رایج کراس کوتاه‌مدت/سوئینگ؛ EMA ۵۰ فیلتر روند میان‌مدت
    e9s = ema_series(closes, 9)
    e21s = ema_series(closes, 21)
    e9 = e9s[-1] if e9s else None
    e21 = e21s[-1] if e21s else None
    ema_turn = None
    if n >= 22 and None not in (e9s[-1], e9s[-2], e21s[-1], e21s[-2]):
        if e9s[-2] <= e21s[-2] and e9s[-1] > e21s[-1]:
            ema_turn = "up"
        elif e9s[-2] >= e21s[-2] and e9s[-1] < e21s[-1]:
            ema_turn = "down"
    ema_gap = round((e9 / e21 - 1) * 100, 2) if (e9 and e21) else None
    ema_trend = ("بالای EMA۵۰" if c > e50 else "زیر EMA۵۰") if e50 else None
    ema_cross = None
    if n >= 52 and None not in (e20s[-1], e20s[-2], e50s[-1], e50s[-2]):
        if e20s[-2] <= e50s[-2] and e20s[-1] > e50s[-1]:
            ema_cross = "up"
        elif e20s[-2] >= e50s[-2] and e20s[-1] < e50s[-1]:
            ema_cross = "down"
    if e20 and e50:
        if e200:
            ema_align = "صعودی" if c > e20 > e50 > e200 else ("نزولی" if c < e20 < e50 < e200 else "مختلط")
        else:
            ema_align = "صعودی" if c > e20 > e50 else ("نزولی" if c < e20 < e50 else "مختلط")
    else:
        ema_align = "—"
    # امتیاز روند متقارن: هر نشانه صعودی وزن مثبت و همان نشانه نزولی وزن منفی دارد.
    # (قبلاً «نبود نشانهٔ نزولی» مثبت حساب می‌شد و تقریباً همهٔ سهم‌ها صعودی می‌شدند.)
    raw = 0; maxv = 0
    # ۱) جایگاه قیمت نسبت به میانگین بلندمدت (وزن ۲)
    ref_long = e200 if e200 else e50
    if ref_long:
        maxv += 2
        raw += 2 if c > ref_long else -2
    # ۲) ساختار میانگین‌های متحرک
    if e20 and e50:
        maxv += 1; raw += 1 if e20 > e50 else -1
    if e50 and e200:
        maxv += 1; raw += 1 if e50 > e200 else -1
    if e20:
        maxv += 1; raw += 1 if c > e20 else -1
    # ۳) مکدی: جهت هیستوگرام و شتاب آن
    if m:
        maxv += 2
        raw += 1 if m["hist"] > 0 else -1
        raw += 1 if m["turn_up"] else -1
    # ۴) قدرت روند (ADX): بدون روند فعال، امتیاز صفر (نه مثبت نه منفی)
    if adx:
        maxv += 2
        if adx["adx"] >= 20:
            raw += 2 if adx["plus"] > adx["minus"] else -2
    # ۵) RSI فقط در جهت روند (اشباع خرید نشانهٔ صعود اضافه نیست)
    if r is not None:
        maxv += 1
        if 55 <= r <= 80:
            raw += 1
        elif r > 80:
            raw += 0
        elif r <= 45:
            raw -= 1
    score = int(round(50 + (raw / maxv * 50))) if maxv else 50
    adx_strong = bool(adx and adx["adx"] >= 25)
    if score >= 72 and adx_strong and adx["plus"] > adx["minus"]:
        trend = "صعودی قوی"
    elif score >= 60:
        trend = "صعودی"
    elif score <= 28 and adx_strong and adx["minus"] > adx["plus"]:
        trend = "نزولی قوی"
    elif score <= 40:
        trend = "نزولی"
    else:
        trend = "خنثی"
    return {
        "rsi": round(r, 1) if r is not None else None,
        "rsi_prev": round(r_prev, 1) if r_prev is not None else None,
        "zone": zone_of(r, m),
        "macd": round(m["macd"], 2) if m else None,
        "signal": round(m["signal"], 2) if m else None,
        "hist": round(m["hist"], 2) if m else None,
        "cross": m["cross"] if m else None,
        "turn_up": bool(m["turn_up"]) if m else False,
        "turn_down": bool(m["turn_down"]) if m else False,
        "adx": round(adx["adx"], 1) if adx else None,
        "di_plus": round(adx["plus"], 1) if adx else None,
        "di_minus": round(adx["minus"], 1) if adx else None,
        "mfi": round(mfi, 1) if mfi is not None else None,
        "bb_up": round(bb["up"], 2) if bb else None,
        "bb_mid": round(bb["mid"], 2) if bb else None,
        "bb_lo": round(bb["lo"], 2) if bb else None,
        "bb_pct": round(bb["pct"], 2) if bb else None,
        "bb_width": round(bb["width"], 2) if bb else None,
        "bb_squeeze": bool(bb["squeeze"]) if bb else False,
        "ema9": round(e9, 2) if e9 else None,
        "ema21": round(e21, 2) if e21 else None,
        "ema_gap": ema_gap, "ema_turn": ema_turn, "ema_trend": ema_trend,
        "ema20": round(e20, 2) if e20 else None,
        "ema50": round(e50, 2) if e50 else None,
        "ema200": round(e200, 2) if e200 else None,
        "ema_cross": ema_cross, "ema_align": ema_align,
        "atr": round(atr, 2) if atr else None,
        "atr_pct": round(atr / c * 100, 2) if (atr and c > 0) else None,
        "ichi_pos": ichi["pos"] if ichi else None,
        "ichi_tk": ichi["tk"] if ichi else None,
        "trend": trend, "score": score,
        "price": price,
    }


def _week_start(dt):
    """شنبهٔ همان هفتهٔ معاملاتی ایران."""
    return dt - timedelta(days=(dt.weekday() - 5) % 7)


def weekly_bars(rows, events=None):
    bars = adj_bars(rows, events)
    out = []
    cur_key = None
    cur = None
    for b in bars:
        try:
            de = int(b[0])
            dt = datetime.strptime(str(de), "%Y%m%d").date()
        except Exception:
            continue
        key = _week_start(dt)
        if key != cur_key:
            if cur is not None:
                out.append(cur)
            cur = [int(key.strftime("%Y%m%d")), b[1], b[2], b[3], b[4], b[5]]
            cur_key = key
        else:
            cur[1] = b[1]
            cur[2] = max(cur[2], b[2])
            cur[3] = min(cur[3], b[3])
            cur[4] += b[4]
            cur[5] += b[5]
    if cur is not None:
        out.append(cur)
    return out


def weekly_closes(rows, events=None):
    return [b[1] for b in weekly_bars(rows, events)]


def _greg_to_jalali(gy, gm, gd):
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + (365 * gy) + ((gy2 + 3) // 4) - ((gy2 + 99) // 100) + ((gy2 + 399) // 400) + gd + g_d_m[gm - 1]
    jy = -1595 + (33 * (days // 12053))
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm = 1 + (days // 31)
    else:
        jm = 7 + ((days - 186) // 30)
    return jy, jm


def monthly_bars(rows, events=None):
    """کندل‌های ماهانه بر اساس ماه تقویمی ایران (جلالی)."""
    bars = adj_bars(rows, events)
    out = []
    cur_key = None
    cur = None
    for b in bars:
        try:
            de = int(b[0])
            dt = datetime.strptime(str(de), "%Y%m%d").date()
            jy, jm = _greg_to_jalali(dt.year, dt.month, dt.day)
        except Exception:
            continue
        key = (jy, jm)
        if key != cur_key:
            if cur is not None:
                out.append(cur)
            cur = [de, b[1], b[2], b[3], b[4], b[5]]
            cur_key = key
        else:
            cur[0] = de
            cur[1] = b[1]
            cur[2] = max(cur[2], b[2])
            cur[3] = min(cur[3], b[3])
            cur[4] += b[4]
            cur[5] += b[5]
    if cur is not None:
        out.append(cur)
    return out


def _ind_refresh(ver):
    try:
        res = _indicators_compute()
        with LOCK:
            if DATA_VER[0] == ver:
                IND_CACHE.update(ver=ver, ts=time.time(), data=res)
    except Exception:
        pass
    finally:
        with LOCK:
            IND_BUSY[0] = False


def indicators_all():
    # مثل tops: نتیجه در حافظه می‌ماند و تازه‌سازی کهنه‌شده در پس‌زمینه است
    with LOCK:
        ver = DATA_VER[0]
        hit = IND_CACHE["data"]
        if hit is not None and IND_CACHE["ver"] != ver:
            IND_CACHE["data"] = None
            IND_CACHE["ver"] = -1
            hit = None
        if hit is not None:
            if time.time() - IND_CACHE["ts"] >= IND_TTL and not IND_BUSY[0]:
                IND_BUSY[0] = True
                threading.Thread(target=_ind_refresh, args=(ver,), daemon=True).start()
            return hit
    res = _indicators_compute()
    with LOCK:
        if DATA_VER[0] == ver:
            IND_CACHE.update(ver=ver, ts=time.time(), data=res)
    return res


def _slim(r):
    return {"code": r["code"], "sym": r["sym"], "name": r["name"], "price": r["price"],
            "chg": r.get("chg"), "rsi": r.get("rsi"), "rsi_prev": r.get("rsi_prev"),
            "zone": r.get("zone"), "trend": r.get("trend"), "score": r.get("score"),
            "ema9": r.get("ema9"), "ema21": r.get("ema21"), "ema_gap": r.get("ema_gap"),
            "ema_turn": r.get("ema_turn"), "ema50": r.get("ema50"), "ema_trend": r.get("ema_trend")}


# تنظیمات اندیکاتورها (استاندارد و رایج میان معامله‌گران):
# EMA: جفت ۹ و ۲۱ برای کراس ورود/خروج کوتاه‌مدت؛ EMA ۵۰ فیلتر روند میان‌مدت.
# RSI: دورهٔ ۱۴ وایلدر، ۳۰/۷۰ و خط میانی ۵۰؛ سیگنال برگشت با شرط «بالاتر از کندل قبل».
IND_SETTINGS = {"ema_fast": 9, "ema_slow": 21, "rsi_n": 14,
                "rsi_daily_max": 35, "rsi_weekly_max": 40, "rsi_monthly_max": 45,
                "rsi_oversold": 30, "rsi_overbought": 70}


def _rsi_turn(rec, limit):
    """سیگنال RSI: در ناحیهٔ کم‌فشار (≤ حد) و بالاتر از کندل قبل (رو به برگشت)."""
    r = rec.get("rsi"); rp = rec.get("rsi_prev")
    return r is not None and rp is not None and r <= limit and r > rp


def _indicators_compute():
    hist, cth, names = merged_series()
    adjs = load_adj_all()
    daily, weekly = [], []
    ema_lists = {"daily": [], "weekly": [], "monthly": []}
    ema_pos = {"daily": 0, "weekly": 0, "monthly": 0}
    rsi_lists = {"daily": [], "weekly": [], "monthly": []}
    rsi_lowest = {"daily": [], "weekly": [], "monthly": []}
    rsi50 = {"daily": [], "weekly": [], "monthly": []}
    rsi_sig_counts = {"daily": 0, "weekly": 0, "monthly": 0}
    common = {"daily": [], "weekly": [], "monthly": []}
    rsi_counts = {"oversold": 0, "low": 0, "neutral": 0, "up": 0, "overbought": 0}
    m_low = 0

    def _slim50(rec):
        return {"code": rec["code"], "sym": rec["sym"], "name": rec["name"], "price": rec["price"],
                "chg": rec.get("chg"), "rsi": rec.get("rsi"), "rsi_prev": rec.get("rsi_prev"),
                "zone": rec.get("zone")}

    def collect(rec, tf, rsi_max):
        s = _slim(rec)
        r = rec.get("rsi")
        if r is not None:
            rsi_lowest[tf].append(s)
            if r <= 50:
                rsi50[tf].append(_slim50(rec))
        e9 = rec.get("ema9"); e21 = rec.get("ema21")
        pos = e9 is not None and e21 is not None and e9 > e21
        if pos:
            ema_pos[tf] += 1
        ema_sig = rec.get("ema_turn") == "up"
        rsi_sig = _rsi_turn(rec, rsi_max)
        if ema_sig:
            ema_lists[tf].append(s)
        if rsi_sig:
            rsi_lists[tf].append(s)
            rsi_sig_counts[tf] += 1
        if ema_sig and rsi_sig:
            common[tf].append(s)

    for code, rows in hist.items():
        if not rows or len(rows) < 20:
            continue
        ev = adjs.get(code)
        bars = adj_bars(rows, ev)
        if len(bars) < 20:
            continue
        sym, name = names.get(code, (code, code))
        # نسخه‌های تکراری (جبرانی/بلوکی/آد-لات) که از قبل در پایگاه‌داده تاریخچه مانده‌اند در تحلیل نیایند
        if is_dup_symbol(sym) or str(sym or "").strip().endswith("ح"):
            continue
        price = bars[-1][1]
        chg = round((bars[-1][1] / bars[-2][1] - 1) * 100, 2) if (len(bars) >= 2 and bars[-2][1] > 0) else None
        rec = ind_record(bars, price)
        rec.update(code=code, sym=sym, name=name, chg=chg)
        daily.append(rec)
        r = rec.get("rsi")
        if r is not None:
            if r <= 30:
                rsi_counts["oversold"] += 1
            elif r < 45:
                rsi_counts["low"] += 1
            elif r < 55:
                rsi_counts["neutral"] += 1
            elif r < 70:
                rsi_counts["up"] += 1
            else:
                rsi_counts["overbought"] += 1
        collect(rec, "daily", IND_SETTINGS["rsi_daily_max"])
        wb = weekly_bars(rows, ev)
        if len(wb) >= 20:
            wrec = ind_record(wb, price)
            wrec.update(code=code, sym=sym, name=name, chg=chg)
            weekly.append(wrec)
            collect(wrec, "weekly", IND_SETTINGS["rsi_weekly_max"])
        mb = monthly_bars(rows, ev)
        if len(mb) >= 16:
            mrec = ind_record(mb, price)
            mrec.update(code=code, sym=sym, name=name, chg=chg)
            mr = mrec.get("rsi")
            if mr is not None and mr <= 35:
                m_low += 1
            collect(mrec, "monthly", IND_SETTINGS["rsi_monthly_max"])
    daily.sort(key=lambda x: (-x["score"], -(x["rsi"] if x["rsi"] is not None else -1)))
    weekly.sort(key=lambda x: (-x["score"], -(x["rsi"] if x["rsi"] is not None else -1)))
    def _gap_key(x):
        g = x.get("ema_gap")
        return -(g if g is not None else -999)
    for tf in ("daily", "weekly", "monthly"):
        ema_lists[tf].sort(key=lambda x: (-(x.get("score") or 0), _gap_key(x)))
        rsi_lists[tf].sort(key=lambda x: (x.get("rsi") if x.get("rsi") is not None else 999))
        rsi50[tf].sort(key=lambda x: (x.get("rsi") if x.get("rsi") is not None else 999))
        rsi_lowest[tf].sort(key=lambda x: (x.get("rsi") if x.get("rsi") is not None else 999))
        rsi_lowest[tf] = rsi_lowest[tf][:15]
        common[tf].sort(key=lambda x: (-(x.get("score") or 0), _gap_key(x)))
    trend_counts = {}
    for t in ("صعودی قوی", "صعودی", "خنثی", "نزولی", "نزولی قوی"):
        trend_counts[t] = sum(1 for x in daily if x.get("trend") == t)
    return {"daily": daily, "weekly": weekly, "updated": now_tehran().strftime("%H:%M:%S"),
            "hist_count": len(hist), "prep": prep_public(),
            "settings": IND_SETTINGS, "trend_counts": trend_counts, "rsi_counts": rsi_counts,
            "rsi": {"daily": rsi_lists["daily"][:80], "daily_lowest": rsi_lowest["daily"],
                    "weekly": rsi_lists["weekly"][:80], "weekly_lowest": rsi_lowest["weekly"],
                    "monthly": rsi_lists["monthly"][:80], "monthly_lowest": rsi_lowest["monthly"],
                    "monthly_low": m_low, "counts": rsi_sig_counts},
            "rsi50": {"daily": rsi50["daily"], "weekly": rsi50["weekly"], "monthly": rsi50["monthly"],
                      "counts": {k: len(v) for k, v in rsi50.items()}},
            "ema": {"daily": ema_lists["daily"][:80], "weekly": ema_lists["weekly"][:80],
                    "monthly": ema_lists["monthly"][:80],
                    "counts": {k: len(v) for k, v in ema_lists.items()}, "positive": ema_pos},
            "common": {"daily": common["daily"][:80], "weekly": common["weekly"][:80],
                       "monthly": common["monthly"][:80],
                       "counts": {k: len(v) for k, v in common.items()}}}


def fetch_closing_info(code):
    """خلاصهٔ رسمی و به‌روز امروز یک نماد از TSETMC (حجم/ارزش/قیمت/کف و سقف معامله)."""
    try:
        j = get_json(f"{CDN}/ClosingPrice/GetClosingPriceInfo/{code}", timeout=8, retries=0)
        it = j.get("closingPriceInfo") or {}
        if not isinstance(it, dict):
            return None
        return {
            "de": int(_nz(it, "dEven")),
            "last": _nz(it, "pDrCotVal", "pdv"), "close": _nz(it, "pClosing", "pcl"),
            "yest": _nz(it, "priceYesterday", "py"),
            "high": _nz(it, "priceMax", "pmx"), "low": _nz(it, "priceMin", "pmn"),
            "vol": _nz(it, "qTotTran5J", "qtj"), "val": _nz(it, "qTotCap", "qtc"),
            "trades": _nz(it, "zTotTran", "ztt"),
        }
    except Exception:
        return None


def symbol_detail(code):
    hist, cth, names = merged_series()
    adjs = load_adj_all()
    rows = hist.get(code) or []
    crows = cth.get(code) or []
    if not rows and code not in names:
        return None
    if bad_symbol((names.get(code) or ("", ""))[0]):
        return None
    with LOCK:
        d = (STATE.get("day") or {}).get(code) or {}
    sym, name = names.get(code, (d.get("sym", ""), d.get("name", "")))
    ev = adjs.get(code)
    bars = adj_bars(rows, ev)
    closes = [b[1] for b in bars]
    q = None if DEMO else fetch_closing_info(code)
    live_vol = num(d.get("vol"))
    live_val = num(d.get("val"))
    live_price = num(d.get("price"))
    live_yest = num(d.get("yest"))
    live_high = num(d.get("high"))
    live_low = num(d.get("low"))
    live_trades = num(d.get("trades"))
    live_has = bool(d)
    if q and num(q.get("vol")) > live_vol:
        # قیمت/حجم رسمی امروز از GetClosingPriceInfo (دقیق‌تر و به‌روزتر از دیده‌بان)
        live_vol = num(q.get("vol"))
        live_val = num(q.get("val")) or live_val
        live_price = num(q.get("last")) or num(q.get("close")) or live_price
        live_yest = num(q.get("yest")) or live_yest
        live_high = num(q.get("high")) or live_high
        live_low = num(q.get("low")) or live_low
        live_trades = num(q.get("trades")) or live_trades
        live_has = True
    price = live_price or (closes[-1] if closes else 0)
    live_d = round((live_price / live_yest - 1) * 100, 2) if (live_price > 0 and live_yest > 0) else d.get("d")
    ind_d = ind_record(bars, price) if len(closes) >= 20 else None
    wb = weekly_bars(rows, ev)
    ind_w = ind_record(wb, price) if len(wb) >= 20 else None
    def ret(days):
        r = pct_return_bars(bars, days)
        return round(r, 2) if r is not None else None
    net_today = None
    with LOCK:
        dd = (STATE.get("day") or {}).get(code)
        if dd and dd.get("ct"):
            net_today = dd.get("net_i_hamt")
    ct_by_day = {int(r[0]): num(r[1]) for r in crows if r[1] is not None}
    with LOCK:
        dd = (STATE.get("day") or {}).get(code) or {}
    if dd.get("ct") and dd.get("net_i_val") is not None and int(num(dd.get("dEven"))) > 0:
        ct_by_day[int(num(dd.get("dEven")))] = num(dd.get("net_i_val"))
    last_rows = []
    for r in rows[-12:]:
        last_rows.append({"d": int(r[0]), "close": num(r[1]), "vol_m": round(num(r[2]) / 1e6, 2),
                          "val_hamt": round(num(r[3]) / HAMT, 2),
                          "net_hamt": round(ct_by_day.get(int(r[0]), 0) / HAMT, 2) if int(r[0]) in ct_by_day else None})
    last_rows.reverse()
    limit_min = num(d.get("pmin"))
    limit_max = num(d.get("pmax"))
    return {"code": code, "sym": sym, "name": name, "price": price, "has_live": live_has,
            "d": live_d, "yest": live_yest, "high": live_high, "low": live_low,
            "limit_min": limit_min, "limit_max": limit_max, "trades": live_trades,
            "vol_m": round(live_vol / 1e6, 2) if live_has and live_vol > 0 else None,
            "val_hamt": round(live_val / HAMT, 2) if live_has and live_val > 0 else None,
            "net_today_hamt": net_today, "ratio_i": d.get("ratio_i"),
            "queue": d.get("queue"), "qvol_m": round(num(d.get("qvol")) / 1e6, 2) if d and d.get("qvol") else None,
            "ind_daily": ind_d, "ind_weekly": ind_w,
            "returns": {k: ret(v) for k, v in PERIOD_RET.items()},
            "history": last_rows, "hist_days": len(rows), "ct_days": len(crows)}


# ---------------------------------------------------------------- async helpers for API
def prep_public():
    with LOCK:
        p = dict(PREP)
    p.pop("started", None); p.pop("finished", None)
    return p


def alerts_from_db(limit=200):
    out = []
    try:
        with db() as con:
            rows = con.execute("SELECT id,ts,day,kind,sym,name,code,msg,data FROM alerts ORDER BY id DESC LIMIT ?",
                               (max(1, min(500, limit)),)).fetchall()
        for aid, ts, de, kind, sym, name, code, msg, data in rows:
            try:
                dd = json.loads(data) if data else {}
            except Exception:
                dd = {}
            if kind == "block" and not is_stock_symbol(sym, name):
                continue  # هشدار بلوکی صندوق/اوراق نمایش داده نمی‌شود
            if kind != "block" and bad_symbol(sym):
                continue  # نسخهٔ تکراری (قزوین3، سخوز3، ...) نمایش داده نمی‌شود
            out.append({"id": aid, "ts": ts,
                        "time": datetime.fromtimestamp(ts, TZ_TEHRAN).strftime("%H:%M:%S"),
                        "day": de, "kind": kind, "sym": sym, "name": name, "code": code,
                        "msg": msg, "data": dd})
    except Exception:
        pass
    return out


def compute_board():
    """کادرهای چهارگانه بر اساس تنظیمات فعلی؛ حجم از آخرین داده زنده و بقیه از بهترین رویداد روز."""
    cfg = cfg_effective()
    vm = float(cfg["vol_mult"]); vmin = float(cfg["vol_min_hamt"])
    smin = float(cfg["smart_min_hamt"]); qmin = float(cfg["queue_min_hamt"]); qdrop = float(cfg["queue_drop_pct"])
    with LOCK:
        vol_live = list(STATE.get("volume") or [])
        day_map = dict(STATE.get("day") or {})
        last_upd = STATE.get("last_update") or ""
    today = day_even()
    alerts_src, sig_src = [], []
    day = today
    try:
        with db() as con:
            r = con.execute("SELECT MAX(day) FROM alerts WHERE kind IN ('volume','sell_collect','smart_in','smart_out')").fetchone()
            r2 = con.execute("SELECT MAX(day) FROM signals").fetchone()
            all_days = set()
            if r and r[0]:
                all_days.add(int(r[0]))
            if r2 and r2[0]:
                all_days.add(int(r2[0]))
            live_day = 0
            for d in day_map.values():
                if isinstance(d, dict):
                    de = int(num(d.get("dEven")))
                    if de > live_day:
                        live_day = de
            if vol_live:
                all_days.add(live_day if live_day > 19000000 else today)
            if all_days:
                day = max(all_days)
            for kind, sym, name, code, ts, data in con.execute(
                    "SELECT kind,sym,name,code,ts,data FROM alerts WHERE day=? AND kind IN ('volume','sell_collect','smart_in','smart_out')", (day,)):
                if bad_symbol(sym):
                    continue
                try:
                    dd = json.loads(data) if data else {}
                except Exception:
                    dd = {}
                alerts_src.append({"ts": ts, "day": day, "kind": kind, "sym": sym, "name": name, "code": code, "msg": "", "data": dd})
            for kind, code, sym, name, ts, data in con.execute(
                    "SELECT kind,code,sym,name,ts,data FROM signals WHERE day=?", (day,)):
                if bad_symbol(sym):
                    continue
                try:
                    dd = json.loads(data) if data else {}
                except Exception:
                    dd = {}
                sig_src.append({"ts": ts, "day": day, "kind": kind, "sym": sym, "name": name, "code": code, "msg": "", "data": dd})
    except Exception:
        pass

    def val_of(it):
        dd = it.get("data") or {}
        v = dd.get("val_hamt")
        if v is not None and v != "":
            return num(v)
        d = day_map.get(it.get("code") or {})
        return (num(d.get("val")) / HAMT) if isinstance(d, dict) else 0.0

    def merge_best(items, keyfn, better):
        out = {}
        for it in items:
            k = it.get("code") or it.get("sym") or ""
            if not k:
                continue
            if k not in out or better(keyfn(it), keyfn(out[k])):
                out[k] = it
        res = list(out.values())
        for it in res:
            it["time"] = datetime.fromtimestamp(it["ts"], TZ_TEHRAN).strftime("%H:%M:%S") if it.get("ts") else last_upd
            it["id"] = it.get("id") or ("b-" + str(it.get("kind")) + "-" + str(it.get("code")))
        return res

    # جهش حجم: فقط از آخرین داده زندهٔ دیده‌بان (نه هشدارهای ذخیره‌شدهٔ قبلی روز) تا
    # نمادی که الان نسبتش زیر آستانه است یا حجمش اصلاح شده، در کادر نماند.
    vol_items = []
    if cfg.get("alert_vol", True):
        for v in vol_live:
            ratio, val = num(v.get("ratio")), num(v.get("val_hamt"))
            if ratio < vm or val < vmin:
                continue
            vol_items.append({"ts": None, "day": day, "kind": "volume", "sym": v.get("sym", ""), "name": v.get("name", ""),
                              "code": v.get("code", ""), "msg": "",
                              "data": {"ratio": ratio, "vol_m": v.get("vol_m"), "avg_m": v.get("avg_m"),
                                       "price": v.get("price"), "d": v.get("d"), "val_hamt": val}})
    volume = merge_best(vol_items, lambda it: num((it.get("data") or {}).get("ratio")), lambda a, b: a > b)
    volume.sort(key=lambda it: -num((it.get("data") or {}).get("ratio")))

    # قیمت و تغییر هر مورد از آخرین وضعیت زندهٔ همان نماد می‌آید تا عدد کهنهٔ لحظهٔ هشدار نمایش داده نشود.
    def overlay_live(it):
        d = day_map.get(it.get("code") or "")
        dd = it.setdefault("data", {})
        if isinstance(d, dict):
            p = num(d.get("price")) or num(d.get("close"))
            if p > 0:
                dd["price"] = p
            if d.get("d") is not None:
                dd["d"] = d.get("d")
            if num(d.get("val")) > 0:
                dd["val_hamt"] = round(num(d.get("val")) / HAMT, 2)
            if num(d.get("net_i_hamt")) != 0 and d.get("ct"):
                dd["net_hamt"] = round(num(d.get("net_i_hamt")), 3)
        return it

    for it in alerts_src + sig_src:
        overlay_live(it)
    # خالص پول حقیقی امروز هم منبع کادر است؛ ورود/خروج تدریجی (مثل سامان) که در یک پنجرهٔ کوتاه
    # جهش بزرگ ندارد ولی خالص امروزش از حد کاربر بیشتر است، جا نمی‌ماند.
    smart_live = {}
    for code, d in day_map.items():
        if not isinstance(d, dict) or not d.get("ct"):
            continue
        net = num(d.get("net_i_hamt"))
        if abs(net) <= 0:
            continue
        smart_live[code] = net
    sell_src = []
    smart_in_src, smart_out_src = [], []
    smart_seen = set()
    qon = bool(cfg.get("alert_queue", True))
    smon = bool(cfg.get("alert_smart", True))
    for it in alerts_src + sig_src:
        kind = it["kind"]
        dd = it["data"]
        if kind == "sell_collect":
            dr = 100.0 if dd.get("drop_pct") is None else num(dd.get("drop_pct"))
            if qon and num(dd.get("absorbed_hamt")) >= qmin and dr >= qdrop:
                sell_src.append(it)
        elif kind in ("smart_in", "smart_out"):
            dl_raw = dd.get("delta_hamt")
            dl = abs(num(dl_raw)) if dl_raw is not None else abs(num(dd.get("net_hamt")))
            if smon and ((smin > 0 and dl >= smin) or (smin <= 0 and dl > 0)):
                smart_seen.add(it.get("code") or "")
                (smart_in_src if kind == "smart_in" else smart_out_src).append(it)
    if smon:
        for code, net in smart_live.items():
            if code in smart_seen:
                continue
            if not ((smin > 0 and abs(net) >= smin) or (smin <= 0 and abs(net) > 0)):
                continue
            d = day_map.get(code) or {}
            (smart_in_src if net > 0 else smart_out_src).append({
                "ts": None, "day": day, "kind": "smart_in" if net > 0 else "smart_out",
                "sym": d.get("sym", ""), "name": d.get("name", ""), "code": code, "msg": "",
                "data": {"delta_hamt": None, "net_hamt": round(net, 3),
                         "price": num(d.get("price")) or num(d.get("close")), "d": d.get("d"),
                         "val_hamt": round(num(d.get("val")) / HAMT, 2)}})
    sell = merge_best(sell_src, lambda it: num((it.get("data") or {}).get("absorbed_hamt")), lambda a, b: a > b)
    sell.sort(key=lambda it: -num((it.get("data") or {}).get("absorbed_hamt")))
    def sm_amt(it):
        dd = it.get("data") or {}
        v = dd.get("delta_hamt")
        return abs(num(v)) if v is not None else abs(num(dd.get("net_hamt")))
    def sm_key(it):
        dl, v = sm_amt(it), val_of(it)
        return (dl / v * 100.0) if v > 0 else 0.0
    sin = merge_best(smart_in_src, sm_amt, lambda a, b: a > b)
    sout = merge_best(smart_out_src, sm_amt, lambda a, b: a > b)
    # ترتیب کادر پول: ابتدا بیشترین مقدار (همت)؛ نسبت ارزش فقط برای تساوی
    sin.sort(key=lambda it: (-sm_amt(it), -sm_key(it)))
    sout.sort(key=lambda it: (-sm_amt(it), -sm_key(it)))
    return {"day": day, "items": {"volume": volume[:300], "sell_collect": sell[:300],
                                "smart_in": sin[:300], "smart_out": sout[:300]}}


def _state_snapshot():
    """کپی سبک از STATE (داخل LOCK صدا زده شود)."""
    out = {}
    for k in LIVE_KEYS:
        v = STATE.get(k)
        out[k] = list(v) if isinstance(v, list) else (dict(v) if isinstance(v, dict) else v)
    rec = [a for a in STATE.get("alerts_recent", [])
           if a.get("kind") != "block" or is_stock_symbol(a.get("sym"), a.get("name"))]
    out["alerts_recent"] = list(rec[:50])
    out["max_alert_id"] = STATE.get("max_alert_id", 0)
    out["day_ready"] = len(STATE.get("day") or {})
    return out


def live_payload(since=0):
    # هرگز روی قفل STATE بی‌نهایت منتظر نمی‌مانیم؛ اگر قفل آزاد نشد آخرین نسخهٔ آماده را می‌دهیم.
    got = LOCK.acquire(timeout=2)
    if got:
        try:
            st = _state_snapshot()
        finally:
            LOCK.release()
    else:
        src = LIVE_SNAP[0] or {}
        st = {k: src.get(k) for k in LIVE_KEYS}
        rec = src.get("alerts_recent") or []
        st["alerts_recent"] = rec[:50]
        st["max_alert_id"] = src.get("max_alert_id", 0)
        st["day_ready"] = src.get("day_ready", 0)
        st["status"] = (st.get("status") or "") + " — سرور مشغول است؛ آخرین وضعیت"
    rec = st.get("alerts_recent") or []
    st["alerts_recent"] = [a for a in rec if a.get("id", 0) > since][:30] if since else rec[:50]
    st["now"] = now_tehran().strftime("%H:%M:%S")
    st["today"] = day_str()
    st["demo"] = DEMO
    st["app_ver"] = APP_VER
    st["prep"] = prep_public()
    st["cfg"] = cfg_effective()
    st["band"] = "باز" if st["market_open"] else "بسته"
    return st


def scan_list(kind):
    """فهرست کامل نمادها برای کادرهای صفحهٔ زنده (کلیک روی هر کادر)."""
    with LOCK:
        day = list((STATE.get("day") or {}).values())
        st = {k: list(STATE.get(k) or []) for k in ("sell_queues", "buy_queues", "smart_in", "smart_out", "big_in", "big_out", "big_edge", "volume")}
        blocks_now = list(STATE.get("blocks") or [])
    if kind == "block":
        out = []
        for b in reversed(blocks_now):
            sym = str(b.get("sym") or "").strip()
            if not sym or not is_stock_symbol(sym, b.get("name") or sym):
                continue
            qty = num(b.get("qty")); pr = num(b.get("price")); vh = num(b.get("val_hamt"))
            if qty <= 0 or pr <= 0 or vh <= 0:
                continue
            out.append({"code": b.get("code", ""), "sym": sym, "name": b.get("name") or sym,
                        "qty_m": round(qty / 1e6, 2), "price": pr, "val_hamt": vh,
                        "time": b.get("time") or "—"})
        return out[:60]
    if kind in ("big_in", "big_out", "big_edge"):
        return st[kind]
    def base(d):
        cl = bool(d.get("closed")) or num(d.get("price")) <= 0
        return {"code": d.get("code", ""), "sym": d.get("sym", ""), "name": d.get("name", ""),
                "price": num(d.get("price")) or num(d.get("yest")), "d": d.get("d"),
                "vol_m": round(num(d.get("vol")) / 1e6, 1), "val_hamt": round(num(d.get("val")) / HAMT, 2),
                "closed": cl}
    if kind in ("sell", "buy"):
        return st["sell_queues" if kind == "sell" else "buy_queues"]
    if kind in ("smart_in", "smart_out", "vol"):
        key = {"smart_in": "smart_in", "smart_out": "smart_out", "vol": "volume"}[kind]
        if kind == "vol":
            c = cfg_effective()
            vm = float(c["vol_mult"]); vmin = float(c["vol_min_hamt"])
            return [r for r in st[key] if num(r.get("ratio")) >= vm and num(r.get("val_hamt")) >= vmin]
        return st[key]
    rows = [base(d) for d in day if isinstance(d, dict) and d.get("sym")]
    rows.sort(key=lambda r: (1 if r.get("closed") else 0, -num(r.get("val_hamt"))))
    if kind == "pos":
        rows = [r for r in rows if r["d"] is not None and num(r["d"]) > 0]
        rows.sort(key=lambda x: -num(x["d"]))
    elif kind == "neg":
        rows = [r for r in rows if r["d"] is not None and num(r["d"]) < 0]
        rows.sort(key=lambda x: num(x["d"]))
    else:
        rows.sort(key=lambda x: -num(x["val_hamt"]))
    return rows


def peek_symbol(q):
    """وضعیت کامل یک نماد (یا نام) در داده زنده، تاریخچه و حقیقی/حقوقی — برای عیب‌یابی."""
    q = str(q or "").strip()
    with LOCK:
        rows = dict(STATE.get("day") or {})
    avgs = get_avg30()
    hist, _ = load_hist_all()
    out = []
    nq = norm_sym(q)
    cand = [(code, d) for code, d in rows.items() if isinstance(d, dict)]
    if q:
        exact = [(c, d) for c, d in cand if nq == norm_sym(d.get("sym", "")) or q == c]
        if not exact:
            exact = [(c, d) for c, d in cand
                     if nq in norm_sym(d.get("sym", "")) or nq in norm_sym(d.get("name", ""))]
        cand = exact
    for code, d in cand:
        avg = avgs.get(code)
        vol = num(d.get("vol"))
        hrows = hist.get(code) or []
        out.append({
            "sym": d.get("sym"), "name": d.get("name"), "code": code,
            "price": d.get("price"), "close": d.get("close"), "d": d.get("d"), "yest": d.get("yest"),
            "vol_m": round(vol / 1e6, 2), "avg30_m": round(avg / 1e6, 2) if avg else None,
            "ratio": round(vol / avg, 2) if avg else None,
            "val_hamt": round(num(d.get("val")) / HAMT, 2),
            "ct": bool(d.get("ct")), "net_hamt": d.get("net_i_hamt"), "ratio_i": d.get("ratio_i"),
            "queue": d.get("queue"), "qvol_m": round(num(d.get("qvol")) / 1e6, 1),
            "has_book": bool(num(d.get("bid_p")) or num(d.get("ask_p"))),
            "hist_days": len(hrows), "hist_last3_day": [int(num(r[0])) for r in hrows[-3:]],
            "hist_last3_vol_m": [round(num(r[2]) / 1e6, 2) for r in hrows[-3:]],
        })
    return {"q": q, "count": len(out), "watch_rows": len(rows), "items": out[:20]}


def run_diag():
    res = []
    test_code = next(iter(UNIVERSE), "46348559193224090")

    def avg_diag():
        hist, names = load_hist_all()
        rows = hist.get(test_code) or []
        avgs = get_avg30()
        last_d = int(num(rows[-1][0])) if rows else 0
        av = avgs.get(test_code)
        nm = names.get(test_code) or UNIVERSE.get(test_code) or ""
        if isinstance(nm, (tuple, list)):
            nm = nm[0] if nm else ""
        return (1 if av else 0,
                f"{test_code} ({nm}): آخرین روز تاریخچه {last_d}، {len(rows)} روز، میانگین ۳۰ روزه {((av or 0) / 1e6):.2f} م")

    def coverage_diag():
        items = fetch_watch()
        stocks = [it for it in items if is_stock(it)]
        syms = {norm_sym(it.get("lva")) for it in stocks}
        names = ("سامان", "امین", "زشک")
        got = [s for s in names if norm_sym(s) in syms]
        return (len(stocks), f"{len(stocks)} سهم (کل ردیف‌ها {len(items)})؛ از نمونه‌ها: {'، '.join(got) if got else 'هیچ‌کدام'}")

    def raw_diag():
        d = get_json(CDN + WATCH_Q_ALL, timeout=15, retries=0)
        raw = d.get("marketwatch") or d.get("marketWatch") or []
        raw = [it for it in raw if isinstance(it, dict)]
        nstock = sum(1 for it in raw if is_stock(_norm_cdn_item(it)))
        parts = []
        for q in ("سامان", "وطوبی", "امین", "زشک"):
            nq = norm_sym(q)
            hits = [it for it in raw if nq in norm_sym(it.get("lva") or it.get("lVal18AFC") or "") or nq in norm_sym(it.get("lvc") or it.get("lVal30") or "")]
            if not hits:
                parts.append(q + ": در ردیف‌های خام نیست")
                continue
            for it in hits[:2]:
                itn = _norm_cdn_item(it)
                parts.append(f"{q}: sym={itn.get('lva')} name={itn.get('lvc')} yVal={it.get('yVal', it.get('yval'))} paperType={it.get('paperType')} flow={it.get('flow')} isin={itn.get('insID')} stock={is_stock(itn)}")
        return (nstock, f"{nstock} سهم از {len(raw)} ردیف خام؛ " + " | ".join(parts))

    def sample_diag():
        with LOCK:
            rows = dict(STATE.get("day") or {})
        avgs = get_avg30()
        parts = []
        for nm in ("سامان", "امین", "زشک", "وطوبی"):
            want = norm_sym(nm)
            hit = [(c, d) for c, d in rows.items() if isinstance(d, dict) and norm_sym(d.get("sym")) == want]
            if not hit:
                hit = [(c, d) for c, d in rows.items() if isinstance(d, dict) and norm_sym(d.get("sym")).startswith(want)]
            if not hit:
                parts.append(nm + ": در داده زنده نیست")
                continue
            c, d = hit[0]
            av = avgs.get(c)
            parts.append(f"{nm} [{d.get('sym')}]: حجم {num(d.get('vol')) / 1e6:.1f} م، میانگین {((av or 0) / 1e6):.1f} م، نسبت {((num(d.get('vol')) / av) if av else 0):.1f}، حقیقی/حقوقی {'دارد' if d.get('ct') else 'ندارد'}، خالص {num(d.get('net_i_hamt')):.2f} همت، قیمت {num(d.get('price')):,.0f}")
        return (len(rows), " | ".join(parts)) if rows else (0, "داده زنده هنوز نرسیده")

    def closed_diag():
        rows = add_closed_rows(parse_watch(fetch_watch()))
        cl = [r for r in rows if r.get("closed")]
        with ALL_STOCKS_LOCK:
            n_all = len(ALL_STOCKS.get("items") or {})
            src_all = ALL_STOCKS.get("src") or "—"
        head = f"کل سهم‌ها {n_all} (منبع: {src_all})؛ امروز رصدشده {len(rows)}؛ بسته {len(cl)}"
        if cl:
            head += "؛ نمونه: " + "، ".join(f"{r['sym']} ({num(r.get('yest')):,.0f})" for r in cl[:5])
        return (len(cl), head)

    tests = [
        ("تاریخچهٔ ذخیره‌شده و میانگین ۳۰ روزه", avg_diag),
        ("فهرست کامل سهام (TseClient2)", lambda: (lambda rows: (len(rows), f"{len(rows)} سهم؛ {sum(1 for r in rows if r[3] >= int((now_tehran() - timedelta(days=STOCK_VALID_DAYS)).strftime('%Y%m%d')))} سهم با معامله در یک سال اخیر"))(fetch_tse_instruments())),
        ("نمادهای تعلیق‌شده (Supervision)", lambda: (lambda d: (len(d), f"{len(d)} نماد" + ((": " + "، ".join(v[0] for v in list(d.values())[:8])) if d else "")))(fetch_suspended())),
        ("سهم‌های بسته در فهرست زنده", closed_diag),
        ("پوشش کل بازار و نمادهای نمونه", coverage_diag),
        ("جست‌وجوی خام دیده‌بان (چرا سهم حذف شد)", raw_diag),
        ("سامان/امین/زشک/وطوبی در داده زنده", sample_diag),
        ("دیده‌بان بازار (GetMarketWatch)", lambda: (lambda rows: (len(rows), f"{len(rows)} سهم، {sum(1 for r in rows if r['vol'] > 0 and r['val'] > 0)} با حجم/ارزش، {sum(1 for r in rows if r.get('has_book'))} با دفتر سفارش، {sum(1 for r in rows if r.get('queue'))} صف"))(parse_watch(fetch_watch()))),
        ("دفتر سفارش نماد نمونه (BestLimits)", lambda: (lambda bl: (len(bl), f"{len(bl)} سطح"))(fetch_best_limits(test_code))),
        ("دیده‌بان نسخهٔ قدیمی (MarketWatchPlus)", lambda: (lambda rows: (len(rows), f"{len(rows)} سهم، {sum(1 for r in rows if r['vol'] > 0 and r['val'] > 0)} با حجم/ارزش"))(parse_watch(fetch_watch_old(with_prices=True)))),
        ("قیمت امروز نماد (GetClosingPriceInfo)", lambda: (lambda q: (1 if q else 0, f"حجم {int(num((q or {}).get('vol'))):,}"))(fetch_closing_info(test_code))),
        ("حقیقی/حقوقی همه (GetClientTypeAll)", lambda: (lambda d: (len(d), "ok"))(parse_ct_all(get_json(CDN + "/ClientType/GetClientTypeAll", timeout=20, retries=0)))),
        ("حقیقی/حقوقی زندهٔ قدیمی (ClientTypeAll)", lambda: (lambda d: (len(d), f"{len(d)} نماد"))(fetch_ct_all_old())),
        ("تاریخچه روزانه (GetClosingPriceDailyList)", lambda: (lambda j: (len(j.get('closingPriceDaily') or []), "ok"))(get_json(f"{CDN}/ClosingPrice/GetClosingPriceDailyList/{test_code}/5", timeout=15, retries=0))),
        ("تاریخچه حقیقی/حقوقی (GetClientTypeHistory)", lambda: (lambda j: (len(j.get('clientType') or []), "ok"))(get_json(f"{CDN}/ClientType/GetClientTypeHistory/{test_code}", timeout=15, retries=0))),
    ]
    for name, fn in tests:
        t0 = time.time()
        try:
            n, det = fn()
            res.append({"name": name, "ok": True, "detail": f"{det} ({n})", "ms": int((time.time() - t0) * 1000)})
        except Exception as e:
            res.append({"name": name, "ok": False, "detail": f"{type(e).__name__}: {str(e)[:100]}", "ms": int((time.time() - t0) * 1000)})
    ok, msg, rows = fetch_blocks()
    res.append({"name": "معاملات بلوکی", "ok": bool(ok), "detail": (f"{len(rows)} ردیف" if ok else msg), "ms": 0})
    txt = "\n".join(f"{'OK' if r['ok'] else 'FAIL'}\t{r['name']}\t{r['detail']}\t{r['ms']}ms" for r in res)
    try:
        DIAG_PATH.write_text(txt, encoding="utf-8")
    except Exception:
        pass
    return {"ts": now_tehran().strftime("%Y-%m-%d %H:%M:%S"), "tests": res, "file": str(DIAG_PATH)}


# ---------------------------------------------------------------- HTTP server
class Handler(BaseHTTPRequestHandler):
    server_version = "BourseRadar/1.0"

    def log_message(self, fmt, *args):
        try:
            with open(SERVER_LOG, "a", encoding="utf-8") as f:
                f.write(now_tehran().strftime("%H:%M:%S") + " " + self.client_address[0] + " " +
                        (fmt % args) + "\n")
        except Exception:
            pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        try:
            if isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
        except Exception:
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False, default=str))

    def do_GET(self):
        try:
            u = urlparse(self.path)
            path = u.path
            qs = parse_qs(u.query)
            if path in ("/", "/index.html"):
                html = INDEX_HTML.read_text(encoding="utf-8") if INDEX_HTML.exists() else "<h1>index.html missing</h1>"
                self._send(200, html, "text/html; charset=utf-8")
            elif path in ("/font", "/font-med", "/font-semi", "/font-bold"):
                names = {"/font": "Vazirmatn-Regular.ttf", "/font-med": "Vazirmatn-Medium.ttf",
                         "/font-semi": "Vazirmatn-SemiBold.ttf", "/font-bold": "Vazirmatn-Bold.ttf"}
                fp = FONT_PATH.parent / names[path]
                if fp.exists():
                    self._send(200, fp.read_bytes(), "font/ttf")
                else:
                    self._send(404, "no font", "text/plain")
            elif path == "/favicon.ico":
                fp = ICONS_DIR / "favicon.ico"
                if fp.exists():
                    self._send(200, fp.read_bytes(), "image/x-icon")
                else:
                    self._send(204, "", "image/x-icon")
            elif path == "/manifest.webmanifest":
                if MANIFEST_FILE.exists():
                    self._send(200, MANIFEST_FILE.read_bytes(), "application/manifest+json; charset=utf-8")
                else:
                    self._json({"error": "manifest missing"}, 404)
            elif path == "/sw.js":
                if SW_FILE.exists():
                    self._send(200, SW_FILE.read_bytes(), "application/javascript; charset=utf-8")
                else:
                    self._json({"error": "sw missing"}, 404)
            elif path.startswith("/icons/"):
                name = path[len("/icons/"):]
                ctypes = {".png": "image/png", ".ico": "image/x-icon", ".svg": "image/svg+xml"}
                fp = (ICONS_DIR / name) if re.fullmatch(r"[A-Za-z0-9._-]+", name or "") else None
                if fp and fp.exists() and fp.suffix.lower() in ctypes:
                    self._send(200, fp.read_bytes(), ctypes[fp.suffix.lower()])
                else:
                    self._json({"error": "icon not found"}, 404)
            elif path == "/api/live":
                since = int(num((qs.get("since") or ["0"])[0]))
                self._json(live_payload(since))
            elif path == "/api/tops":
                n = int(num((qs.get("n") or ["5"])[0]))
                n = max(1, min(400, n))
                self._json({"n": n, "lists": tops_for(n), "updated": now_tehran().strftime("%H:%M:%S"),
                            "prep": prep_public(), "day_ready": live_payload(0).get("day_ready", 0)})
            elif path == "/api/indicators":
                self._json(indicators_all())
            elif path == "/api/alerts":
                limit = int(num((qs.get("limit") or ["200"])[0]))
                self._json({"alerts": alerts_from_db(limit), "board": compute_board()})
            elif path.startswith("/api/symbol/"):
                code = path.rsplit("/", 1)[-1]
                det = symbol_detail(code)
                if det:
                    self._json(det)
                else:
                    self._json({"error": "نماد پیدا نشد یا تاریخچه‌اش آماده نیست"}, 404)
            elif path.startswith("/api/scan/"):
                kind = path.rsplit("/", 1)[-1]
                if kind not in ("stocks", "pos", "neg", "sell", "buy", "smart_in", "smart_out", "big_in", "big_out", "big_edge", "block", "vol"):
                    self._json({"error": "not found"}, 404)
                else:
                    self._json({"kind": kind, "items": scan_list(kind)})
            elif path == "/api/diag":
                self._json(run_diag())
            elif path == "/api/peek":
                self._json(peek_symbol((qs.get("q") or [""])[0]))
            else:
                self._json({"error": "not found"}, 404)
        except Exception as e:
            self._json({"error": f"{type(e).__name__}: {e}"}, 500)

    def do_POST(self):
        try:
            u = urlparse(self.path)
            ln = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(ln) if ln else b"{}"
            try:
                body = json.loads(raw.decode("utf-8") or "{}")
            except Exception:
                body = {}
            if u.path == "/api/settings":
                cfg = save_cfg(body if isinstance(body, dict) else {})
                AVG_CACHE["day"] = ""
                AVG_CACHE["ver"] = -1
                self._json({"ok": True, "cfg": cfg_effective()})
            elif u.path == "/api/prefetch":
                if not DEMO:
                    maybe_start_prefetch(force=True)
                self._json({"ok": True, "prep": prep_public()})
            else:
                self._json({"error": "not found"}, 404)
        except Exception as e:
            self._json({"error": f"{type(e).__name__}: {e}"}, 500)


def main():
    global DEMO, DB_PATH
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8552)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--demo", action="store_true", help="فقط برای آزمایش با داده ساختگی")
    ap.add_argument("--no-prefetch", action="store_true")
    args = ap.parse_args()
    DEMO = bool(args.demo)
    if DEMO:
        DB_PATH = DATA / "demo.db"
        try:
            if DB_PATH.exists():
                DB_PATH.unlink()
            for suf in ("-wal", "-shm"):
                p = Path(str(DB_PATH) + suf)
                if p.exists():
                    p.unlink()
        except Exception:
            pass
    try:
        SERVER_LOG.write_text(now_tehran().strftime("%Y-%m-%d %H:%M:%S") + f" START ver={APP_VER} demo={DEMO} port={args.port}\n",
                              encoding="utf-8")
    except Exception:
        pass
    init_db()
    load_cfg()
    load_universe()
    load_all_stocks()
    if DEMO:
        demo_init()
    else:
        maybe_start_prefetch(force=False)
    threading.Thread(target=monitor_loop, daemon=True).start()
    threading.Thread(target=block_loop, daemon=True).start()
    threading.Thread(target=big_done_loop, daemon=True).start()
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    srv.daemon_threads = True
    print(f"Bourse Radar on http://{args.host}:{args.port}" + ("  [DEMO]" if DEMO else ""), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
