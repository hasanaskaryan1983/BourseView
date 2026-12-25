# BourseView v8 — بازطراحی کامل: دادهٔ واقعی TSETMC، رابط تمیز و سریع، دیده‌بان حرفه‌ای، هشدار واقعی
import asyncio, json, os, threading, time
from datetime import datetime, timezone, timedelta, date as _date
from pathlib import Path
import flet as ft
try:
    from services import tsetmc as TS
except Exception:
    TS = None
try:
    from services import plans as PL
    from services import store as DB
    from services import crypto as XC
    from services import notify as NOTIFY
    import ui_advanced as ADV
except Exception as _ex:
    PL = DB = XC = NOTIFY = ADV = None
    Path("data").mkdir(exist_ok=True)
    try:
        Path("data/crash.log").write_text("import: " + repr(_ex), encoding="utf-8")
    except Exception:
        pass

TZT = timezone(timedelta(hours=3, minutes=30))
try:
    from services.universe import UNIVERSE as _UNI_RAW
except Exception:
    _UNI_RAW = []
UNIV = {}
try:
    for _u in _UNI_RAW:
        if len(_u) >= 3:
            UNIV[str(_u[0]).strip()] = (str(_u[1]).strip(), str(_u[2]).strip())
except Exception:
    pass


def _normz(s):
    s = str(s or "").replace("\u200c", "").replace("\u200f", "").replace("\u200e", "")
    s = s.replace("\u0643", "\u06a9").replace("\u064a", "\u06cc").replace("\u0649", "\u06cc").replace("\u0629", "\u0647")
    return "".join(s.split()).lower()


def _ini(s):
    parts = [w for w in str(s or "").replace("\u200c", " ").split() if w]
    return "".join(w[0] for w in parts)


def _match_score(sym, name, qn):
    """امتیاز تطابق جستجو: ۰ نماد دقیق، ۱ شروع نماد، ۲ داخل نماد، ۳ سرواژه‌ها («کب» برای «کی بی سی»)، ۴ نام شرکت."""
    ns = _normz(sym); nn = _normz(name)
    if not ns and not nn:
        return 99
    if ns == qn:
        return 0
    if ns.startswith(qn):
        return 1
    if qn in ns:
        return 2
    ini = _normz(_ini(sym) + _ini(name))
    if len(qn) >= 2 and qn in ini:
        return 3
    if qn in nn:
        return 4
    return 99



# ---------- پوستهٔ تازه: گرافیت شب + سبزآبی ----------
BG = "#0A101C"; BG2 = "#0E1726"; BG3 = "#142033"
CARD = "#111B2C"; CARD2 = "#18273D"; LINE = "#22334C"
TXT = "#EDF3FB"; TXT2 = "#8C9DB5"; DIM = "#64768F"
GREEN = "#2BC48A"; RED = "#F25F7A"; ORANGE = "#F5A45B"; GOLD = "#F2C14E"
BLUE = "#5AA9F8"; ACC = "#36D1BC"; PURPLE = "#A78BFA"
W = ft.Colors.WHITE
SURF = CARD
def op(a, c): return ft.Colors.with_opacity(a, c)
def _ic(n, fb=None):
    ic = getattr(ft, "Icons", None) or getattr(ft, "icons")
    return getattr(ic, n, fb if fb is not None else getattr(ic, "APPS"))
IC = getattr(ft, "Icons", None) or getattr(ft, "icons")
try:
    BB = ft.Border.only(bottom=ft.BorderSide(1, LINE))
except Exception:
    BB = ft.Border.all(1, LINE)

FA = "۰۱۲۳۴۵۶۷۸۹"
def fa(x): return str(x).translate(str.maketrans("0123456789.,", FA + "٫٬"))
def money(n):
    try: return fa(f"{int(round(float(n or 0))):,}")
    except Exception: return "—"
def dec(n, d=1):
    try: return fa(f"{(float(n) or 0):.{d}f}")
    except Exception: return "—"
def now_t(): return fa(datetime.now(TZT).strftime("%H:%M"))
def jfmt(ds):
    try:
        ds = str(ds)
        if len(ds) == 8 and ds.isdigit():
            gy, gm, gd = int(ds[:4]), int(ds[4:6]), int(ds[6:8])
            g_dm = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
            gy2 = gy + 1 if gm > 2 else gy
            days = 355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100 + (gy2 + 399) // 400 + g_dm[gm - 1] + gd
            jy = -1595 + 33 * (days // 12053); days %= 12053
            jy += 4 * (days // 1461); days %= 1461
            if days > 365:
                jy += (days - 1) // 365; days = (days - 1) % 365
            if days < 186: jm = 1 + days // 31; jd = 1 + days % 31
            else: jm = 7 + (days - 186) // 30; jd = 1 + (days - 186) % 30
            return fa(f"{jy}/{jm:02d}/{jd:02d}")
    except Exception:
        pass
    return str(ds)
def norm_fa(t):
    return str(t or "").replace("ك", "ک").replace("ي", "ی").replace("ى", "ی")


def pnum(t):
    """تبدیل عدد فارسی/عربی به عدد انگلیسی برای ورودی‌های کاربر."""
    try:
        x = str(t or "")
        for a, b in zip("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"):
            x = x.replace(a, b)
        return x.replace("٫", ".").replace("٬", "").replace(",", "").strip()
    except Exception:
        return ""
def market():
    n = datetime.now(TZT); t = n.hour * 60 + n.minute
    o = n.weekday() in {5, 6, 0, 1, 2} and 540 <= t < 750
    return ("بازار باز", GREEN) if o else ("بازار بسته", TXT2)
WD = {5: "شنبه", 6: "یکشنبه", 0: "دوشنبه", 1: "سه‌شنبه", 2: "چهارشنبه", 3: "پنجشنبه", 4: "جمعه"}

# ---------- بازدهٔ واقعی بازه از تاریخچهٔ روزانه ----------
_SPAN = {"1w": 7, "2w": 14, "3w": 21, "1m": 30, "2m": 60, "3m": 90, "6m": 180, "1y": 365}
_MAXR = {"1w": 60, "2w": 100, "3w": 130, "1m": 160, "2m": 260, "3m": 380, "6m": 650, "1y": 1300}
def _clean_hist(sym):
    h = (S.get("ph") or {}).get(sym) or []
    rows = []
    for e in h:
        try:
            de = str(e[0])
            if len(de) != 8 or not de.isdigit(): continue
            cl = float(e[1]); vo = float(e[2] or 0)
            if cl <= 0: continue
            dv = _date(int(de[:4]), int(de[4:6]), int(de[6:8]))
            rows.append((dv, dv.toordinal(), cl, vo, de))
        except Exception:
            continue
    rows.sort(key=lambda x: x[1])
    out = []
    for r in rows:
        if out and r[1] == out[-1][1]:
            out[-1] = r; continue
        out.append(r)
    return out
def ret_info(sym, k):
    days = _SPAN.get(k)
    if not days: return None
    rows = _clean_hist(sym)
    if len(rows) < 3: return None
    # اگر جهش غیرعادی (بیش از ۳۵٪ در یک روز) در تاریخچه باشد، داده برای بازده معتبر نیست
    for i in range(1, len(rows)):
        rt = rows[i][2] / rows[i - 1][2]
        if rt > 1.35 or rt < 0.65:
            return None
    last = rows[-1]
    tgt = last[1] - days
    base = None
    for r in rows:
        if r[1] <= tgt: base = r
    if base is None: return None
    if tgt - base[1] > 10: return None
    if base[1] >= last[1]: return None
    rr = round((last[2] / base[2] - 1) * 100, 2)
    if abs(rr) > _MAXR.get(k, 200): return None
    return (rr, base[4], last[4])
def real_ret(sym, k):
    i = ret_info(sym, k)
    return i[0] if i else None
def is_main(s):
    sym = s.get("sym") or ""
    return bool(sym) and not any(ch.isdigit() or (ch.isascii() and ch.isalpha()) for ch in sym) \
        and not sym.endswith("ح")


# ---------- صندوق‌های قابل معامله: تشخیص و دسته‌بندی ----------
GOLD_FUND_SYMS = {"عیار", "طلا", "کهربا", "مثقال", "گنج", "گوهر", "جواهر", "زروان", "تابش",
                  "گلدا", "قیراط", "زر", "درخشان", "آتش", "ریتون", "رز ترنج", "رزگلد", "امرالد",
                  "ناب", "سینرژی", "درنا", "میراث", "مهرگلد", "زریران", "قلک گلد", "دفینه",
                  "گلدیس", "زرفام", "زمرد", "پلاتین"}
SILVER_FUND_SYMS = {"نقرابی", "نقران", "سیمین", "سیلور", "نقرین", "یاس", "نقرسا", "نقراط",
                    "نقرفام", "پلاتا", "سیگلو", "سیلوا", "نقرآمد", "آرژان", "نقرا", "نقراتی",
                    "سیان", "نقره"}


def _fn(s):
    s = norm_fa(str(s or "")).replace("\u200c", " ").replace("\u200f", "").replace("\u200e", "")
    return " ".join(s.replace(".", ". ").split())


def is_fund(s):
    sym = _fn(s.get("sym")); nm = _fn(s.get("name")); sec = _fn(s.get("sector"))
    if sym in GOLD_FUND_SYMS or sym in SILVER_FUND_SYMS:
        return True
    if "صندوق" in nm or "صندوق" in sec:
        return True
    if "س." in nm or "س ." in nm:
        return True
    return False


def fund_cat(s):
    sym = _fn(s.get("sym")); nm = _fn(s.get("name")); sec = _fn(s.get("sector"))
    if sym in SILVER_FUND_SYMS or any(k in nm for k in ("نقر", "نقره", "سیلو", "سیمین", "آرژان", "پلاتا", "سیگلو")):
        return "نقره"
    if sym in GOLD_FUND_SYMS or any(k in nm for k in ("طلا", "سکه", "پشتوانه طلا", "طلای")) or "طلا" in sec:
        return "طلا"
    if "درآمد ثابت" in nm or "ثابت" in nm:
        return "درآمد ثابت"
    if any(k in nm for k in ("اهرم", "لوریج")):
        return "اهرمی"
    if any(k in nm for k in ("پوشش", "ریسک")):
        return "پوشش ریسک"
    if any(k in nm for k in ("شاخص", "ایندکس")):
        return "شاخصی"
    if "سهام" in nm:
        return "سهامی"
    if any(k in nm for k in ("ارز", "دلار", "یورو")):
        return "ارزی"
    if any(k in nm for k in ("کالا", "نفت", "مس ", "زعفران", "زغال", "فولاد", "انرژی", "پترو")):
        return "کالایی"
    if is_fund(s):
        return "سایر"
    return ""
def chg(s, k):
    try:
        if k == "1d": return s.get("d") or 0
        rr = real_ret(s["sym"], k)
        return rr
    except Exception:
        return None
def ratio(s):
    try: return (s.get("vol") or 0) / (s.get("avg") or 0) if s.get("avg") else 0
    except Exception: return 0
def rsi_real(s):
    h = (S.get("ph") or {}).get(s.get("sym")) or []
    if len(h) < 16: return False
    v = [q[1] for q in h]
    n = 14
    g = l = 0.0
    for i in range(-n, 0):
        dd = v[i] - v[i - 1]
        g += max(dd, 0.0); l += max(-dd, 0.0)
    if l == 0: return False
    return (100 - 100 / (1 + (g / n) / (l / n))) < 30

def blank_stock(sym, name="", code="", sector=""):
    return dict(sym=sym, name=name or sym, price=None, d=0, last=None, last_d=0, vol=0, avg=0,
                value_b=0, trades=0, flow=0, power=0, q=None, qvol=0, qprice=0, qcount=0,
                ev=None, log=[], verified=False, live=False, code=code, sector=sector, src_tag="none",
                eps=0, pe=0, cap_b=0, nav=0, mflow=0, yval=0, oi=0, bi_v=0, si_v=0, bi_c=0, si_c=0,
                bn_v=0, sn_v=0, buy_pc=0, shares=0, base=0, base_vol=0, float_pct=0, thr=None,
                high=0, low=0, open=0, wflow=0, wnote="", hist=None)

INDUSTRIES = ["شیمیایی", "خودرویی", "فلزات", "فرآورده نفتی", "سیمان", "بانکی", "ساختمان",
              "استخراج فلزات", "سرمایه‌گذاری", "دارویی", "بیمه", "کانی غیرفلزی", "زراعت", "قند",
              "غذایی", "پیمانکاری", "حمل‌ونقل", "رایانه", "لاستیک", "ساخت فلزی", "کاشی",
              "تجهیزات مسکن", "تولید برق", "دستگاه‌های برقی", "صندوق ETF"]
GRP = {}

OLD_DEFAULT_LISTS = {"دیده‌بان من": ["خودرو", "فولاد", "فملی", "وبملت", "شپنا", "کگل", "کچاد", "خساپا"]}
RULES = [
    ("vol", "حجم معاملات ≥ ۲ برابر میانگین ۳۰ روز", lambda s: ratio(s) >= 2.0),
    ("power", "قدرت خریدار ≥ ۲ برابر", lambda s: (s.get("power") or 0) >= 2.0),
    ("qbuy", "قفل صف خرید", lambda s: s.get("q") == "buy"),
    ("qsell", "قفل صف فروش", lambda s: s.get("q") == "sell"),
    ("rsi", "RSI روزانه زیر ۳۰ (اشباع فروش)", lambda s: rsi_real(s)),
    ("surge", "رشد روز بیش از ۴٪", lambda s: (s.get("d") or 0) >= 4.0),
    ("drop", "افت روز بیش از ۴٪", lambda s: (s.get("d") or 0) <= -4.0),
]
FPREDS = [
    ("smart_in", "ورود پول هوشمند", lambda s: (s.get("bi_v") or 0) > 0 and (s.get("flow") or 0) > 0 and (s.get("power") or 0) >= 1.5),
    ("smart_out", "خروج پول", lambda s: (s.get("si_v") or 0) > 0 and (s.get("flow") or 0) < 0 and 0 < (s.get("power") or 0) <= 0.8),
    ("vol_hi", "حجم بیشتر از میانگین", lambda s: ratio(s) >= S["fvol"]),
    ("q_buy", "صف خرید", lambda s: s.get("q") == "buy"),
    ("q_sell", "صف فروش", lambda s: s.get("q") == "sell"),
    ("rng_pos", "رنج مثبت", lambda s: 0 < (s.get("d") or 0) < 1.5),
    ("rng_neg", "رنج منفی", lambda s: -1.5 < (s.get("d") or 0) < 0),
]
SORTS = [("ins", "ترتیب"), ("chg", "تغییر"), ("vol", "حجم"), ("value", "ارزش")]
TF_M = [("1w", "۱ هفته"), ("2w", "۲ هفته"), ("3w", "۳ هفته"), ("1m", "۱ ماه"), ("3m", "۳ ماه")]

# ---------- state ----------
S = dict(
    tab=0, prev_tab=0, sym_view=None, q="", qres=[], qbusy=False, qgen=0,
    stocks=[], ph={}, histp={}, indexes=[], idx_hist={}, idx_ts=0, idx_busy=False, idx_err=False,
    lists={}, lorder=[], pins=set(), lactive="", sort="ins", desc=True,
    wl_new=False, wl_edit=False, wl_add=False, wl_q="", edit_name=None, pkbusy=False, pksgen=0,
    recent=[], favs=set(), notes={}, mtf="2w",
    live=False, fetching=False, src="none", lastf=0, srcerr=None,
    rules={}, alerts=[], rule_state={}, palerts=[], pa_state={}, pa_sym=None, pa_op=">", pa_val="",
    pa_q="", pa_res=[], pa_busy=False, notify={}, notify_open=False,
    q2="", grp=None, sbusy=False, sgen=0, filters=set(), price=0, fvol=2.0, fconds=[], fcomb="and",
    ff="chg", fo=">=", fv="", f_ind=None, saved_filters=[], plan_open=False, diag_open=False,
    diag_res=None, diag_busy=False, imp=False, audit=False,
    hjob=False, hb=set(), hfail=set(), coins={}, usd_irt=0, crypto={}, adj_busy=set(), adjust_ev={},
    plan_key="platinum", first_seen=None, caps=None, user=[], map_on=False, map_layer="value",
    fund_cat="all", fund_sort="value",
    sel=None, chooser=None, add=False, map_x=None,
)

def new_stock_from_row(r):
    st = blank_stock(r["sym"], r.get("name") or r["sym"], r.get("code", ""), r.get("sector", ""))
    st.update(price=r.get("price"), last=r.get("last") or r.get("price"), d=r.get("d") or 0,
              last_d=r.get("last_d", r.get("d") or 0), vol=max(0.0, r.get("vol") or 0),
              value_b=r.get("value_b") or 0, trades=r.get("trades") or 0, q=r.get("q"),
              live=True, src_tag="live", avg=r.get("avg") or 0,
              eps=r.get("eps") or 0, pe=r.get("pe") or 0, nav=r.get("nav") or 0,
              mflow=r.get("mflow") or 0, yval=r.get("yval") or 0, oi=r.get("oi") or 0,
              base_vol=r.get("base_vol") or 0, high=r.get("high") or 0, low=r.get("low") or 0,
              open=r.get("open") or 0)
    for k in ("bi_v", "si_v", "bi_c", "si_c", "bn_v", "sn_v"):
        st[k] = r.get(k) or 0
    if st["bi_v"] or st["si_v"]:
        st["power"] = round(st["bi_v"] / st["si_v"], 2) if st["si_v"] > 0 else (9.99 if st["bi_v"] > 0 else 0)
    elif st["bi_c"] and st["si_c"]:
        st["power"] = round(st["bi_c"] / st["si_c"], 2)
    if st["bi_c"]:
        st["buy_pc"] = round(st["bi_v"] * (st["price"] or 0) / st["bi_c"])
    st["flow"] = round((st.get("bi_v", 0) - st.get("si_v", 0)) * (st["price"] or 0) / 1e7, 1)
    return st


async def main(page: ft.Page):
    page.title = "BourseView"
    page.bgcolor = BG
    page.padding = 0
    page.theme_mode = ft.ThemeMode.DARK
    try:
        page.fonts = {"Vazir": "fonts/Vazirmatn-Regular.ttf"}
    except Exception:
        pass
    try:
        page.theme = ft.Theme(font_family="Vazir", scrollbar_theme=ft.ScrollbarTheme(
            thickness=4, radius=8, thumb_color=op(0.35, ACC), track_color=op(0.04, W)))
    except Exception:
        pass

    _sp = ft.SharedPreferences()
    try:
        page.services.append(_sp)
    except Exception:
        pass
    _sp_ok = True
    async def _pget(k):
        nonlocal _sp_ok
        if not _sp_ok: return None
        try: return await asyncio.wait_for(_sp.get("bv_" + k), 2.5)
        except Exception:
            _sp_ok = False; return None
    async def _pset(k, v):
        if not _sp_ok: return
        try: await asyncio.wait_for(_sp.set("bv_" + k, v), 2.5)
        except Exception: pass
    def _jget(raw, default):
        try: return json.loads(raw) if raw else default
        except Exception: return default

    # reset session state
    S.update(stocks=[], ph={}, histp={}, indexes=[], idx_hist={}, idx_ts=0, idx_err=False,
             alerts=[], rule_state={}, pa_state={}, pa_sym=None, pa_q="", pa_res=[],
             q="", qres=[], sym_view=None, tab=0, recent=[], live=False, fetching=False, src="none",
             lastf=0, srcerr=None, hjob=False, hb=set(), hfail=set(), wl_new=False, wl_edit=False,
             wl_add=False, wl_q="", edit_name=None, q2="", grp=None, filters=set(), price=0,
             map_on=False, plan_open=False, diag_open=False, imp=False, notify_open=False,
             map_layer="value", fund_cat="all", fund_sort="value")
    try:
        S["favs"] = set(_jget(await _pget("favs"), []))
        S["recent"] = _jget(await _pget("recent"), [])
        S["rules"] = _jget(await _pget("rules"), {}) or {}
        for k, _l, _p in RULES: S["rules"].setdefault(k, False)
        st_lists = _jget(await _pget("lists"), {})
        S["lists"] = dict(st_lists) if isinstance(st_lists, dict) else {}
        if S["lists"] == OLD_DEFAULT_LISTS:
            S["lists"] = {}
            try: await _pset("lists", "{}")
            except Exception: pass
        S["palerts"] = _jget(await _pget("palerts"), []) or []
        S["saved_filters"] = _jget(await _pget("saved_filters"), []) or []
        _nt = _jget(await _pget("notify"), {})
        if isinstance(_nt, dict): S["notify"] = _nt
        _mt = _jget(await _pget("meta"), {}) or {}
        S["pins"] = set(_mt.get("pins", []) or [])
        S["lorder"] = _mt.get("lorder", []) or []
        S["lorder"] = [nm for nm in S["lorder"] if nm in S["lists"]]
        S["pins"] = {p for p in S["pins"] if p in S["lists"]}
        S["lactive"] = S["lorder"][0] if S["lorder"] else ""
        S["notes"] = _mt.get("notes", {}) or {}
        S["pa_state"] = _mt.get("pa_state", {}) or {}
        if _mt.get("mtf") in dict(TF_M): S["mtf"] = _mt["mtf"]
    except Exception:
        S["lists"] = {}; S["lactive"] = ""
    try:
        if DB: DB.init()
        S["plan_key"] = (await _pget("plan")) or "platinum"
        if not await _pget("platinum_on"):
            S["plan_key"] = "platinum"
            await _pset("platinum_on", "1"); await _pset("plan", "platinum")
        _fs = await _pget("first_seen")
        if _fs is None:
            S["first_seen"] = datetime.now(timezone.utc).isoformat()
            await _pset("first_seen", S["first_seen"])
        else:
            S["first_seen"] = _fs or None
        S["caps"] = PL.effective(S["plan_key"], None)
    except Exception:
        S["plan_key"] = "platinum"; S["first_seen"] = None
        S["caps"] = PL.effective("platinum") if PL else None

    async def _persist_async():
        try:
            vals = (json.dumps(list(S["favs"])), json.dumps(S["recent"]), json.dumps(S["rules"]),
                    json.dumps(S["lists"], ensure_ascii=False), json.dumps(S["palerts"], ensure_ascii=False),
                    json.dumps({"pins": list(S["pins"]), "lorder": S["lorder"], "notes": S["notes"],
                                "pa_state": S.get("pa_state") or {}, "mtf": S.get("mtf")}, ensure_ascii=False),
                    S.get("plan_key") or "free", S.get("first_seen") or "",
                    json.dumps(S.get("saved_filters") or [], ensure_ascii=False),
                    json.dumps(S.get("notify") or {}, ensure_ascii=False))
            for k, v in zip(("favs", "recent", "rules", "lists", "palerts", "meta", "plan", "first_seen",
                             "saved_filters", "notify"), vals):
                await _pset(k, v)
        except Exception:
            pass
    def persist():
        try: page.run_task(_persist_async)
        except Exception: pass

    def toast(msg, undo=None):
        S["toast"] = msg; S["undo"] = undo
        render()
        def gone():
            if S.get("toast") == msg:
                S["toast"] = None; S["undo"] = None
                try: render()
                except Exception: pass
        threading.Timer(4.5, gone).start()

    def sync_order():
        for n2 in list(S["lists"]):
            if n2 not in S["lorder"]: S["lorder"].append(n2)
        S["lorder"] = [n2 for n2 in S["lorder"] if n2 in S["lists"]]
        if not S["lists"]:
            S["lorder"] = []; S["lactive"] = ""
        elif S["lactive"] not in S["lists"]:
            S["lactive"] = S["lorder"][0] if S["lorder"] else ""
        known = {x["sym"] for x in S["stocks"]}
        for L in S["lists"].values():
            for m in L:
                if m not in known:
                    S["stocks"].append(blank_stock(m)); known.add(m)

    def find_stock(sym):
        return next((x for x in S["stocks"] if x["sym"] == sym), None)

    def ensure_stock(sym):
        """نماد را از فهرست محلی (شناسنامهٔ نمادها) به حافظه اضافه می‌کند و کد/قیمت/تاریخچه را می‌گیرد."""
        sym = (sym or "").strip()
        if not sym:
            return None
        st = find_stock(sym)
        if st:
            return st
        nm, sec = UNIV.get(sym, ("", ""))
        st = blank_stock(sym, nm or sym, "", sec or "")
        S["stocks"].append(st)
        if sec:
            GRP[sym] = sec
        if TS is not None:
            def w():
                try:
                    for r in TS.fetch_search(sym, 8):
                        if r.get("sym") == sym:
                            st["code"] = r.get("code") or st.get("code")
                            if not nm:
                                st["name"] = r.get("name") or st["name"]
                            if r.get("sector"):
                                st["sector"] = r["sector"]; GRP[sym] = r["sector"]
                            break
                except Exception:
                    pass
                if st.get("code") and not st.get("price"):
                    try:
                        ensure_quote(sym)
                    except Exception:
                        pass
                try:
                    S["order_rev"] = S.get("order_rev", 0) + 1
                    render()
                except Exception:
                    pass
            threading.Thread(target=w, daemon=True).start()
        return st

    def match_symbols(qq, limit=25):
        """جستجوی محلی روی همهٔ دیده‌بان + شناسنامهٔ نمادها (بدون نیاز به اینترنت)."""
        qn = _normz(qq)
        if not qn:
            return []
        out, seen = [], set()
        for s in S["stocks"]:
            sc = _match_score(s["sym"], s.get("name", ""), qn)
            if sc < 99:
                out.append((sc, s)); seen.add(s["sym"])
        for sym, (nm, sec) in UNIV.items():
            if sym in seen:
                continue
            sc = _match_score(sym, nm, qn)
            if sc < 99:
                out.append((sc, dict(sym=sym, name=nm, price=None, d=0, code="")))
        out.sort(key=lambda z: z[0])
        return [z[1] for z in out[:limit]]

    # ---------- alerts ----------
    def send_notify(subject, body):
        cfg = S.get("notify") or {}
        if NOTIFY is None: return
        em = cfg.get("email") or {}; sm = cfg.get("sms") or {}
        use_e = bool(em.get("use", True)) and bool(em.get("host"))
        use_s = bool(sm.get("use", True)) and bool(sm.get("key"))
        if not (use_e or use_s):
            return
        def w():
            try:
                res = NOTIFY.notify_all(cfg, subject, body)
                bad = [m for _c, ok, m in res if not ok]
                if bad:
                    try: toast("اعلان بیرونی ناموفق: " + bad[0][:50])
                    except Exception: pass
            except Exception:
                pass
        threading.Thread(target=w, daemon=True).start()

    def push_alert(sym, label, notify=True):
        S["alerts"].insert(0, dict(t=now_t(), sym=sym, label=label))
        S["alerts"] = S["alerts"][:60]
        if (S.get("notify") or {}).get("use_app", True):
            toast(f"🔔 {sym}: {label}")
        if notify:
            send_notify(f"هشدار {sym}", f"{sym}: {label} — {now_t()}")

    def _alert_cap():
        return int((S.get("caps") or {}).get("alerts", 3))

    def fire_price_alerts():
        state = S.setdefault("pa_state", {})
        changed = False
        for a in list(S.get("palerts") or []):
            if not a.get("on", True): continue
            st = find_stock(a.get("sym"))
            if not st: continue
            v = st.get("last") or st.get("price")
            if not v: continue
            o = a.get("op", ">"); tgt = a.get("val") or 0
            hit = (v > tgt) if o == ">" else (v < tgt) if o == "<" else (v >= tgt) if o == "≥" else (v <= tgt)
            key = f"{a['sym']}|{o}|{tgt}"
            was = state.get(key)
            if hit and was is not True:
                state[key] = True; changed = True
                lbl = a.get("title") or f"قیمت {o} {money(tgt)} شد"
                push_alert(a["sym"], lbl)
            elif not hit and was:
                state[key] = False; changed = True
        if changed: persist()

    def check_rules():
        state = S.setdefault("rule_state", {})
        for key, label, pred in RULES:
            if not S["rules"].get(key): continue
            for s in S["stocks"]:
                if not s.get("live") or not s.get("price"): continue
                k2 = key + "|" + s["sym"]
                try: hit = bool(pred(s))
                except Exception: hit = False
                if hit and not state.get(k2):
                    state[k2] = True
                    push_alert(s["sym"], label)
                elif not hit and state.get(k2):
                    state[k2] = False

    def check_alerts():
        try:
            fire_price_alerts()
            check_rules()
        except Exception:
            pass

    def ensure_monitor():
        has = any(a.get("on", True) for a in (S.get("palerts") or [])) or any(S["rules"].values())
        if has and not S["live"]:
            S["live"] = True
            threading.Thread(target=live_loop, daemon=True).start()

    def live_loop():
        if S.get("lt_alive"): return
        S["lt_alive"] = True
        try:
            while S["live"]:
                time.sleep(15 if market()[0] == "بازار باز" else 30)
                if not S["live"]: break
                do_fetch(silent=True)
        finally:
            S["lt_alive"] = False

    def toggle_live(_=None):
        S["live"] = not S["live"]
        if S["live"]:
            threading.Thread(target=live_loop, daemon=True).start()
        render()

    # ---------- data ----------
    def _fnum(x):
        try: return float(str(x).replace(",", ""))
        except Exception: return 0.0

    def apply_rows(rows):
        by = {r["sym"]: r for r in rows}
        hit = 0
        for s in S["stocks"]:
            r = by.get(s["sym"])
            if not r: continue
            ns = new_stock_from_row(r)
            log = s.get("log") or []
            s.update(ns)
            s["avg"] = s.get("avg") or r.get("avg") or 0
            s["log"] = (log + [f"{now_t()} دریافت زنده TSETMC"])[-3:]
            if r.get("sector"): GRP[s["sym"]] = r["sector"]
            hit += 1
        known = {s["sym"] for s in S["stocks"]}
        for r in rows:
            if r["sym"] in known: continue
            if not is_main(r): continue
            st = new_stock_from_row(r)
            S["stocks"].append(st); known.add(st["sym"])
            GRP[st["sym"]] = st.get("sector") or "سایر"
            hit += 1
        S["lastf"] = time.time(); S["order_rev"] = S.get("order_rev", 0) + 1
        try:
            _watch = set()
            for L in S["lists"].values(): _watch.update(L)
            if S.get("sym_view"): _watch.add(S["sym_view"])
            cs = (S.get("chart") or {}).get("sym")
            if cs: _watch.add(cs)
            if DB and _watch:
                DB.record_snapshots([(s["sym"], s.get("last") or s.get("price"), s.get("vol", 0))
                                     for s in S["stocks"] if s["sym"] in _watch and s.get("price")])
        except Exception:
            pass
        check_alerts()
        return hit

    def do_fetch(silent=False):
        if TS is None or S["fetching"]: return
        S["fetching"] = True; S["srcerr"] = None; render()
        def work():
            try:
                rows = None; last = None
                for _t in range(2):
                    try:
                        rows = TS.fetch_market(); break
                    except Exception as e2:
                        last = e2; time.sleep(1.5)
                if rows is None: raise last
                n = apply_rows(rows)
                S["srcerr"] = None; S["src"] = "live"
                try: S["histp"] = json.loads(TS.HIST.read_text())
                except Exception: pass
                threading.Thread(target=hist_job, daemon=True).start()
                threading.Thread(target=indexes_job, daemon=True).start()
                threading.Thread(target=_crypto, daemon=True).start()
                if not silent: toast(f"TSETMC: {fa(n)} نماد به‌روز شد ✅")
            except Exception as ex:
                S["srcerr"] = str(ex)[:110]
                try:
                    rows, ts = TS.cached()
                    if rows:
                        apply_rows(rows); S["lastf"] = ts; S["src"] = "live"
                except Exception:
                    pass
                if not silent: toast("دریافت از TSETMC ناموفق بود ⚠")
            finally:
                S["fetching"] = False
                try: render()
                except Exception: pass
        threading.Thread(target=work, daemon=True).start()

    def indexes_job():
        if TS is None or S.get("idx_busy"): return
        S["idx_busy"] = True
        def w():
            ok = False
            try:
                ix = TS.fetch_indexes()
                if ix:
                    S["indexes"] = ix; S["idx_ts"] = time.time(); ok = True
            except Exception:
                pass
            try:
                for code in ("32097828799138957", "67130298613737946"):
                    hh = TS.fetch_index_history(code)
                    if hh:
                        S.setdefault("idx_hist", {})[code] = hh[-40:]
                        ok = True
            except Exception:
                pass
            S["idx_err"] = not ok
            S["idx_busy"] = False
            S["order_rev"] = S.get("order_rev", 0) + 1
            try: render()
            except Exception: pass
        threading.Thread(target=w, daemon=True).start()

    def _crypto():
        try:
            if XC is not None:
                coins, rate = XC.fetch_coins()
                S["coins"] = coins; S["usd_irt"] = rate
                S["crypto"] = {c["name"]: (c["usd"], c["pct"]) for c in coins.values()}
                S["order_rev"] = S.get("order_rev", 0) + 1
                render(); return
            if TS is None: return
            S["crypto"] = TS.fetch_crypto()
            S["order_rev"] = S.get("order_rev", 0) + 1
            render()
        except Exception:
            pass

    def refresh_crypto():
        if XC is None: return
        def _w():
            try:
                coins, rate = XC.fetch_coins(force=True)
                S["coins"] = coins; S["usd_irt"] = rate
                S["crypto"] = {c["name"]: (c["usd"], c["pct"]) for c in coins.values()}
                S["order_rev"] = S.get("order_rev", 0) + 1
                render()
            except Exception:
                pass
        threading.Thread(target=_w, daemon=True).start()

    def hist_job():
        if TS is None or S.get("hjob"): return
        S["hjob"] = True
        def finish():
            for st in S["stocks"]:
                h = (S.get("ph") or {}).get(st["sym"])
                if h:
                    vs = [q[2] for q in h[-30:] if len(q) > 2 and q[2] > 0]
                    if vs: st["avg"] = round(sum(vs) / len(vs) / 1e6, 2)
            S["order_rev"] = S.get("order_rev", 0) + 1
            try: render()
            except Exception: pass
        try:
            ph = S.setdefault("ph", {})
            prio = set()
            for _L in S["lists"].values(): prio.update(_L)
            if S.get("sym_view"): prio.add(S["sym_view"])
            cs = (S.get("chart") or {}).get("sym")
            if cs: prio.add(cs)
            top = sorted([s for s in S["stocks"] if s.get("code") and s.get("price")],
                         key=lambda x: (x.get("value_b") or 0), reverse=True)[:60]
            pr = prio | {x["sym"] for x in top}
            allp = [(s["sym"], s.get("code", "")) for s in S["stocks"] if s.get("code") and s["sym"] not in ph]
            allp.sort(key=lambda p2: 0 if p2[0] in pr else 1)
            if not allp: return
            S["ph"].update(TS.fetch_histories(allp[:90], workers=4))
            finish()
            rest = allp[90:]
            if rest:
                S["ph"].update(TS.fetch_histories(rest, workers=3))
                finish()
        except Exception:
            pass
        finally:
            S["hjob"] = False

    def ensure_hist(sym):
        if TS is None: return
        st = find_stock(sym)
        if not st or not st.get("code") or (S.get("ph") or {}).get(sym): return
        busy = S.setdefault("hb", set())
        if sym in busy: return
        busy.add(sym)
        S.setdefault("hfail", set()).discard(sym)
        def w():
            ok = False
            try:
                h = TS.fetch_history(st["code"])
                if h:
                    S.setdefault("ph", {})[sym] = h[-1200:]
                    S["order_rev"] = S.get("order_rev", 0) + 1
                    ok = True
                    try: TS.PH.write_text(json.dumps(S["ph"], ensure_ascii=False))
                    except Exception: pass
                    render()
            except Exception:
                pass
            finally:
                if not ok: S.setdefault("hfail", set()).add(sym)
                busy.discard(sym)
                try: render()
                except Exception: pass
        threading.Thread(target=w, daemon=True).start()

    def ensure_quote(sym):
        if TS is None: return
        st = find_stock(sym)
        if not st or not st.get("code") or st.get("price"): return
        if sym in S.setdefault("qb", set()): return
        S["qb"].add(sym)
        def w():
            try:
                info = TS.fetch_price_info(st["code"]) or {}
                close = _fnum(info.get("pClosing")); last = _fnum(info.get("pDrCotVal")) or close
                yest = _fnum(info.get("priceYesterday")) or close
                if close > 0:
                    pmax = _fnum(info.get("priceMax")); pmin = _fnum(info.get("priceMin"))
                    q = "buy" if (pmax and last >= pmax) else ("sell" if (pmin and last <= pmin) else None)
                    st.update(price=close, last=last, d=round((close / yest - 1) * 100, 2) if yest else 0,
                              last_d=round((last / yest - 1) * 100, 2) if yest else 0,
                              vol=round(_fnum(info.get("qTotTran5J")) / 1e6, 2),
                              value_b=round(_fnum(info.get("qTotCap")) / 1e9, 2),
                              trades=_fnum(info.get("zTotTran")), q=q,
                              high=pmax, low=pmin, open=_fnum(info.get("priceFirst")),
                              eps=_fnum(info.get("eps")), pe=_fnum(info.get("pe")),
                              live=True, src_tag="live")
            except Exception:
                pass
            finally:
                S["qb"].discard(sym)
                if not (S.get("ph") or {}).get(sym):
                    ensure_hist(sym)
                S["order_rev"] = S.get("order_rev", 0) + 1
                try: render()
                except Exception: pass
        threading.Thread(target=w, daemon=True).start()

    def refresh(_=None):
        S["order_rev"] = S.get("order_rev", 0) + 1
        do_fetch(silent=True)
        indexes_job()
        threading.Thread(target=_crypto, daemon=True).start()
        toast(f"به‌روزرسانی شد • {now_t()}")

    def open_source(_):
        try: page.launch_url("http://old.tsetmc.com/tsev2/data/MarketWatchPlus.aspx?h=0")
        except Exception: toast("مرورگر باز نشد — آدرس را دستی باز کن")

    def parse_imp():
        t = imp_tf.value or ""
        rows = TS._rows(t) if TS else []
        if len(rows) >= 5:
            n = apply_rows(rows); S["src"] = "live"; S["srcerr"] = None; S["imp"] = False
            imp_tf.value = ""; imp_err.visible = False
            threading.Thread(target=hist_job, daemon=True).start()
            threading.Thread(target=indexes_job, daemon=True).start()
            toast(f"واردات دستی: {fa(n)} نماد اعمال شد ✅")
        else:
            imp_err.value = f"متن قابل تفسیر نبود ({fa(len(rows))} ردیف)."
            imp_err.visible = True; render()

    def add_remote(q, gen_key, gen):
        if TS is None: return
        def w():
            try: rs = TS.fetch_search(q, 8)
            except Exception: rs = []
            for r in rs:
                if r["sym"] and not find_stock(r["sym"]):
                    S["stocks"].append(blank_stock(r["sym"], r.get("name") or r["sym"],
                                                   r.get("code", ""), r.get("sector", "")))
                    GRP[r["sym"]] = r.get("sector") or "سایر"
            if S.get(gen_key) == gen:
                S["order_rev"] = S.get("order_rev", 0) + 1
                try: render()
                except Exception: pass
        threading.Thread(target=w, daemon=True).start()

    # ---------- watchlist helpers ----------
    def name_err(name):
        if not name: return "نام دیده‌بان را وارد کن."
        if len(name) < 2: return "نام دیده‌بان باید حداقل دو حرف باشد."
        if len(name) > 50: return "نام دیده‌بان باید حداکثر ۵۰ حرف باشد."
        if name in S["lists"]: return "این نام تکراری است."
        return None

    def create_list_submit():
        err = name_err((nc_tf.value or "").strip())
        if err:
            nc_err.value = err; nc_err.visible = True; render(); return
        name = nc_tf.value.strip()
        _lcap = int((S.get("caps") or {}).get("lists", 2))
        if len(S["lists"]) >= _lcap:
            nc_err.value = f"سقف تعداد دیده‌بان در این پلن {fa(_lcap)} است."
            nc_err.visible = True; render(); return
        S["lists"][name] = []; sync_order()
        if nc_pin.value: S["pins"].add(name)
        S["lactive"] = name; S["wl_new"] = False
        nc_tf.value = ""; nc_pin.value = False; nc_err.visible = False
        persist(); toast(f"دیده‌بان «{name}» ساخته شد ✅")

    def add_to_list(sym, name=None):
        name = name or S["lactive"]
        if not name:
            name = "دیده‌بان من"
            if name not in S["lists"]:
                _lcap0 = int((S.get("caps") or {}).get("lists", 1))
                if len(S["lists"]) >= _lcap0:
                    toast(f"سقف تعداد دیده‌بان در این پلن {fa(_lcap0)} است ⚠"); return
                S["lists"][name] = []
                if name not in S["lorder"]: S["lorder"].append(name)
            S["lactive"] = name
        L = S["lists"].setdefault(name, [])
        if sym in L: return
        _caps = S.get("caps") or {}
        _cap = int(_caps.get("symbols", 20))
        if len(L) >= _cap:
            toast(f"سقف هر دیده‌بان در این پلن {fa(_cap)} نماد است ⚠"); return
        L.append(sym); sync_order(); persist(); render()
        st = find_stock(sym)
        if st and st.get("code") and not st.get("price"):
            ensure_quote(sym)
        elif st and st.get("code") and not (S.get("ph") or {}).get(sym):
            ensure_hist(sym)

    def del_from_list(sym, name=None):
        name = name or S["lactive"]
        L = S["lists"].get(name, [])
        if sym in L:
            L.remove(sym); persist()
            if S.get("sym_view") == sym and S.get("pa_sym") == sym:
                S["pa_sym"] = None
            toast(f"«{sym}» از «{name}» حذف شد")
            render()

    def toggle_in_list(sym, name=None):
        name = name or S["lactive"]
        if sym in S["lists"].get(name, []): del_from_list(sym, name)
        else: add_to_list(sym, name)

    def delete_list(name):
        S["lists"].pop(name, None); S["pins"].discard(name); sync_order()
        if S.get("lactive") not in S["lists"]: S["lactive"] = (S["lorder"][0] if S["lorder"] else "")
        S["edit_name"] = None; persist(); toast(f"دیده‌بان «{name}» حذف شد"); render()

    def rename_list(old, new):
        new = (new or "").strip()
        if new == old:
            S["edit_name"] = None; render(); return
        err = name_err(new)
        if err: toast(err); return
        S["lists"][new] = S["lists"].pop(old)
        S["lorder"] = [new if x == old else x for x in S["lorder"]]
        if S["lactive"] == old: S["lactive"] = new
        if old in S["pins"]:
            S["pins"].discard(old); S["pins"].add(new)
        S["edit_name"] = None; persist(); toast(f"نام به «{new}» تغییر کرد"); render()

    def toggle_pin(name):
        if name in S["pins"]: S["pins"].discard(name)
        else: S["pins"].add(name)
        persist(); render()

    def move_list(name, d):
        i = S["lorder"].index(name)
        j = max(0, min(len(S["lorder"]) - 1, i + d))
        if i == j: return
        S["lorder"][i], S["lorder"][j] = S["lorder"][j], S["lorder"][i]
        persist(); render()

    def open_symbol(sym):
        if not sym: return
        if sym not in S["recent"]:
            S["recent"].insert(0, sym)
        S["recent"] = S["recent"][:10]
        S["sym_view"] = sym
        S["pa_sym"] = None; S["pa_val"] = ""
        if "pa_tf" in globals() or True:
            try: pa_tf.value = ""
            except Exception: pass
        S["q"] = ""; S["qres"] = []; S["qbusy"] = False
        try: home_tf.value = ""
        except Exception: pass
        persist()
        st = find_stock(sym)
        if st and st.get("code"):
            if not st.get("price"): ensure_quote(sym)
            elif not (S.get("ph") or {}).get(sym): ensure_hist(sym)
        render()

    # ---------- watchlist state helpers ----------
    def wl_filtered():
        members = S["lists"].get(S["lactive"], [])
        by = {s["sym"]: s for s in S["stocks"]}
        base = [by[m] for m in members if m in by]
        if S["sort"] == "ins": return base
        key = {"chg": lambda s: s.get("d") or 0, "vol": lambda s: s.get("vol") or 0,
               "value": lambda s: s.get("value_b") or 0}.get(S["sort"])
        if not key: return base
        return sorted(base, key=key, reverse=S["desc"])

    def pk_search(qq):
        S["wl_q"] = qq or ""
        S["pksgen"] = S.get("pksgen", 0) + 1
        gen = S["pksgen"]
        q = S["wl_q"].strip()
        S["pkbusy"] = TS is not None and bool(q)
        render()
        if TS is None or not q: return
        def w():
            time.sleep(0.3)
            if S.get("pksgen") != gen: return
            try: rs = TS.fetch_search(q, 8)
            except Exception: rs = []
            for r in rs:
                if r["sym"] and not find_stock(r["sym"]):
                    S["stocks"].append(blank_stock(r["sym"], r.get("name") or r["sym"],
                                                   r.get("code", ""), r.get("sector", "")))
                    GRP[r["sym"]] = r.get("sector") or "سایر"
            if S.get("pksgen") == gen:
                S["pkbusy"] = False
                S["order_rev"] = S.get("order_rev", 0) + 1
                try: render()
                except Exception: pass
        threading.Thread(target=w, daemon=True).start()

    def submit_pa():
        sym = S.get("pa_sym")
        try: val = float(pnum(pa_tf.value))
        except ValueError: val = -1
        if not sym or val <= 0:
            toast("قیمت معتبر وارد کن ⚠"); return
        cur = len([a for a in S["palerts"] if a.get("on", True)]) + sum(1 for k in S["rules"] if S["rules"].get(k))
        if cur >= _alert_cap():
            toast(f"سقف هشدارهای هم‌زمان در این پلن {fa(_alert_cap())} است ⚠"); return
        S["palerts"].append(dict(sym=sym, op=S["pa_op"], val=val, title="", on=True))
        S["pa_sym"] = None; S["pa_val"] = ""
        pa_tf.value = ""
        persist(); ensure_monitor(); check_alerts()
        toast(f"هشدار قیمتی «{sym}» ثبت شد 🔔"); render()

    def toggle_rule(k, val):
        if val:
            cur = len([a for a in S["palerts"] if a.get("on", True)]) + sum(1 for x in S["rules"] if S["rules"].get(x))
            if cur >= _alert_cap():
                toast(f"سقف هشدارهای هم‌زمان در این پلن {fa(_alert_cap())} است ⚠")
                S["rules"][k] = False; render(); return
        S["rules"][k] = bool(val)
        if not val:
            for kk in [x for x in S.get("rule_state", {}) if x.startswith(k + "|")]:
                S["rule_state"].pop(kk, None)
        persist(); ensure_monitor()
        if val: check_alerts()
        render()

    # ---------- small UI helpers ----------
    def pill(label, active, color, click, tip=None):
        return ft.Container(content=ft.Text(label, size=11, color=color if active else TXT2,
                                            weight=ft.FontWeight.BOLD if active else None),
                            padding=ft.Padding(11, 6, 11, 6), border_radius=999, on_click=click, tooltip=tip,
                            bgcolor=op(0.15, color) if active else op(0.04, W),
                            border=ft.Border.all(1, op(0.55, color) if active else LINE))
    def chip(txt, color, bold=False):
        return ft.Container(content=ft.Text(txt, size=10, color=color, weight=ft.FontWeight.BOLD if bold else None),
                            padding=ft.Padding(7, 3, 7, 3), border_radius=8, bgcolor=op(0.13, color))
    def stat(label, val, color=TXT):
        return ft.Container(expand=True, content=ft.Column(spacing=2, controls=[
            ft.Text(label, size=9, color=TXT2), ft.Text(val, size=12, color=color, weight=ft.FontWeight.BOLD)]),
            padding=9, border_radius=12, bgcolor=op(0.035, W))
    def sec_title(t, sub=None):
        c = [ft.Container(width=3, height=16, border_radius=2, bgcolor=ACC),
             ft.Text(t, size=14, color=TXT, weight=ft.FontWeight.BOLD)]
        if sub:
            c.append(ft.Text(sub, size=9, color=TXT2, expand=True))
        return ft.Row(rtl=True, spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=c)
    def icon_btn(icon, tip, click, color=TXT2, bg=None):
        return ft.Container(content=ft.Icon(icon, size=18, color=color), padding=8, border_radius=12,
                            bgcolor=bg or op(0.045, W), border=ft.Border.all(1, LINE), on_click=click, tooltip=tip)
    def bar_row(vals, h=40, color=None):
        vals = [v for v in vals if v]
        if len(vals) < 2: return ft.Container(height=h)
        lo, hi = min(vals), max(vals); rg = (hi - lo) or 1
        col = color or (GREEN if vals[-1] >= vals[0] else RED)
        bars = []
        for v in vals[-36:]:
            bh = max(3, int((v - lo) / rg * (h - 4)) + 3)
            bars.append(ft.Container(expand=True, height=bh, border_radius=2, bgcolor=op(0.75, col)))
        return ft.Row(spacing=2, height=h, vertical_alignment=ft.CrossAxisAlignment.END, controls=bars)
    def stat_http(cond):
        return {"buy": "صف خرید", "sell": "صف فروش"}.get(cond, "عادی")

    # persistent inputs
    home_tf = ft.TextField(hint_text="جستجوی نماد… مثلاً فولاد یا خودرو", value="", expand=True,
                           border_radius=14, filled=True, fill_color=SURF, border_color=LINE,
                           focused_border_color=ACC, text_size=13, color=TXT, content_padding=12,
                           hint_style=ft.TextStyle(color=TXT2), prefix_icon=IC.SEARCH,
                           on_change=lambda e: home_search(e.control.value or ""))
    search2 = ft.TextField(hint_text="جستجوی نماد یا شرکت…", prefix_icon=IC.SEARCH, expand=True,
                           border_radius=14, filled=True, fill_color=SURF, border_color=LINE,
                           focused_border_color=ACC, text_size=13, color=TXT, content_padding=12,
                           hint_style=ft.TextStyle(color=TXT2),
                           on_change=lambda e: search2_change(e.control.value or ""))
    pk_tf = ft.TextField(hint_text="نام نماد را بنویس…", border_radius=12, filled=True, fill_color=SURF,
                         border_color=LINE, focused_border_color=ACC, text_size=12, color=TXT, expand=True,
                         content_padding=10, hint_style=ft.TextStyle(color=TXT2), prefix_icon=IC.SEARCH,
                         on_change=lambda e: pk_search(e.control.value or ""))
    nc_tf = ft.TextField(hint_text="نام دیده‌بان (مثلاً سبد من)", border_radius=12, filled=True, fill_color=SURF,
                         border_color=LINE, text_size=12, color=TXT, expand=True, content_padding=10,
                         hint_style=ft.TextStyle(color=TXT2))
    nc_pin = ft.Switch(value=False, active_color=ACC)
    nc_err = ft.Text("", size=10, color=RED, visible=False)
    pa_tf = ft.TextField(hint_text="قیمت (ریال)", value="", expand=True, border_radius=12, filled=True,
                         fill_color=SURF, border_color=LINE, focused_border_color=ACC, text_size=13,
                         color=TXT, content_padding=10, hint_style=ft.TextStyle(color=TXT2),
                         keyboard_type=ft.KeyboardType.NUMBER)
    pa_q_tf = ft.TextField(hint_text="جستجوی نماد برای هشدار…", value="", expand=True, border_radius=12,
                           filled=True, fill_color=SURF, border_color=LINE, focused_border_color=ACC,
                           text_size=12, color=TXT, content_padding=10, hint_style=ft.TextStyle(color=TXT2),
                           prefix_icon=IC.SEARCH, on_change=lambda e: pa_search(e.control.value or ""))
    imp_tf = ft.TextField(hint_text="متن خام MarketWatchPlus را اینجا پیست کن…", multiline=True, min_lines=3,
                          max_lines=6, border_radius=12, filled=True, fill_color=SURF, border_color=LINE,
                          text_size=11, color=TXT, content_padding=10, hint_style=ft.TextStyle(color=TXT2))
    imp_err = ft.Text("", size=11, color=RED, visible=False)
    imp_form = ft.Container(visible=False, padding=12, border_radius=16, bgcolor=SURF,
                            border=ft.Border.all(1, op(0.4, BLUE)),
                            content=ft.Column(spacing=8, controls=[
                                ft.Text("واردات داده از مرورگر", size=13, color=TXT, weight=ft.FontWeight.BOLD),
                                ft.Text("۱) «منبع در مرورگر» را بزن ۲) در Chrome کل متن صفحه را کپی کن "
                                        "۳) اینجا پیست کن و «اعمال» را بزن.", size=10, color=TXT2),
                                imp_tf, imp_err,
                                ft.Row(rtl=True, spacing=6, controls=[
                                    pill("اعمال", True, ACC, lambda e: parse_imp()),
                                    pill("بازکردن منبع", False, GOLD, open_source),
                                    pill("بستن", False, TXT2, lambda e: (S.update(imp=False), render()))])]))

    home_search_col = ft.Column(spacing=8, visible=False)
    home_body = ft.Column(spacing=10)
    search2_col = ft.Column(spacing=8, visible=False)
    search2_body = ft.Column(spacing=8)
    pk_list = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO)
    pa_row = ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True)
    pa_msg = ft.Text("", size=10, color=TXT2, visible=False)

    def _home_result_rows():
        q = (S.get("q") or "").strip()
        rows = list(S.get("qres") or [])
        out = []
        if S.get("qbusy") and len(rows) < 3:
            out.append(ft.Row(rtl=True, spacing=8, controls=[
                ft.ProgressRing(width=16, height=16, stroke_width=2),
                ft.Text("در حال جستجو در TSETMC…", size=11, color=TXT2)]))
        for x in rows:
            out.append(stock_row(x))
        if not rows and not S.get("qbusy") and q:
            out.append(ft.Container(padding=14, border_radius=14, bgcolor=SURF, border=ft.Border.all(1, LINE),
                                    content=ft.Text("نمادی با این نام پیدا نشد. املای نماد را بررسی کن.",
                                                    size=12, color=TXT2)))
        return out

    def _home_ui():
        q = (S.get("q") or "").strip()
        try:
            home_search_col.visible = bool(q)
            home_body.visible = not bool(q)
            if q:
                home_search_col.controls = _home_result_rows()
            home_search_col.update(); home_body.update()
        except Exception:
            render()

    def home_search(q):
        S["q"] = q or ""
        qq = S["q"].strip()
        g = S.get("qgen", 0) + 1; S["qgen"] = g
        if not qq:
            S["qres"] = []; S["qbusy"] = False
            _home_ui(); return
        S["qres"] = match_symbols(qq, 25)
        S["qbusy"] = TS is not None and len(S["qres"]) < 4
        _home_ui()
        if TS is None or len(S["qres"]) >= 10:
            return
        def w():
            time.sleep(0.3)
            if S.get("qgen") != g: return
            try: rs = TS.fetch_search(qq, 8)
            except Exception: rs = []
            for r in rs:
                if r.get("sym") and not find_stock(r["sym"]):
                    S["stocks"].append(blank_stock(r["sym"], r.get("name") or r["sym"],
                                                   r.get("code", ""), r.get("sector", "")))
                    GRP[r["sym"]] = r.get("sector") or GRP.get(r["sym"]) or "سایر"
            if S.get("qgen") == g:
                S["qres"] = match_symbols((S.get("q") or "").strip(), 25)
                S["qbusy"] = False
                S["order_rev"] = S.get("order_rev", 0) + 1
                _home_ui()
        threading.Thread(target=w, daemon=True).start()

    def _s2_rows():
        q = (S.get("q2") or "").strip()
        grp = S.get("grp")
        if grp:
            res = [x for x in S["stocks"] if (GRP.get(x["sym"]) or x.get("sector") or "سایر") == grp]
            have = {x["sym"] for x in res}
            for sym, (nm, sec) in UNIV.items():
                if sym not in have and ((grp in (sec or "")) or (grp in (nm or ""))):
                    res.append(dict(sym=sym, name=nm, price=None, d=0, code=""))
        else:
            res = match_symbols(q, 120) if q else []
        out = [ft.Row(rtl=True, spacing=6, controls=[
            pill("✕ بازگشت", False, TXT2,
                 lambda e: (S.update(grp=None, q2=""), setattr(search2, "value", ""), render())),
            ft.Text(f"{grp or q} • {fa(len(res))} نماد", size=11, color=TXT2, expand=True)])]
        if S.get("sbusy") and not res:
            out.append(ft.Row(rtl=True, spacing=8, controls=[
                ft.ProgressRing(width=16, height=16, stroke_width=2),
                ft.Text("در حال جستجو در TSETMC…", size=10, color=TXT2)]))
        if res:
            out += [stock_row(x) for x in res[:120]]
        elif not S.get("sbusy"):
            out.append(ft.Text("نتیجه‌ای نیست. نام یا نماد را کامل‌تر بنویس.", size=11, color=TXT2))
        return out

    def _s2_ui():
        q = (S.get("q2") or "").strip(); grp = S.get("grp")
        try:
            search2_col.visible = bool(q or grp)
            search2_body.visible = not bool(q or grp)
            if q or grp:
                search2_col.controls = _s2_rows()
            search2_col.update(); search2_body.update()
        except Exception:
            render()

    def search2_change(q):
        S["q2"] = q or ""; S["grp"] = None
        g = S.get("sgen", 0) + 1; S["sgen"] = g
        qq = S["q2"].strip()
        if not qq:
            S["sbusy"] = False
            _s2_ui(); return
        S["sbusy"] = TS is not None and len(match_symbols(qq, 3)) < 3
        _s2_ui()
        if TS is None:
            return
        def w():
            time.sleep(0.3)
            if S.get("sgen") != g: return
            try: rs = TS.fetch_search(qq, 8)
            except Exception: rs = []
            for r in rs:
                if r.get("sym") and not find_stock(r["sym"]):
                    S["stocks"].append(blank_stock(r["sym"], r.get("name") or r["sym"],
                                                   r.get("code", ""), r.get("sector", "")))
                    GRP[r["sym"]] = r.get("sector") or GRP.get(r["sym"]) or "سایر"
            if S.get("sgen") == g:
                S["sbusy"] = False
                S["order_rev"] = S.get("order_rev", 0) + 1
                _s2_ui()
        threading.Thread(target=w, daemon=True).start()

    def _pk_rows():
        cur = set(S["lists"].get(S["lactive"], []))
        qq = (S.get("wl_q") or "").strip()
        if S.get("pkbusy"):
            return [ft.Row(alignment=ft.MainAxisAlignment.CENTER,
                           controls=[ft.ProgressRing(width=18, height=18, stroke_width=2)]),
                    ft.Text("در حال جستجو در TSETMC…", size=10, color=TXT2)]
        if qq:
            src = match_symbols(qq, 40)
        else:
            src = sorted([x for x in S["stocks"] if x.get("live") and x.get("price")],
                         key=lambda x: x.get("value_b") or 0, reverse=True)[:20]
        prows = []
        for x in src[:40]:
            inc = x["sym"] in cur
            prows.append(ft.Container(padding=ft.Padding(10, 8, 10, 8), border_radius=11,
                                      bgcolor=op(0.035, W), border=ft.Border.all(1, LINE),
                                      on_click=lambda e, s=x["sym"]: (ensure_stock(s), toggle_in_list(s, S["lactive"])),
                                      content=ft.Row(rtl=True, spacing=8, controls=[
                                          ft.Icon(IC.CHECK_CIRCLE if inc else IC.ADD_CIRCLE_OUTLINE, size=19,
                                                  color=GREEN if inc else TXT2),
                                          ft.Column(expand=True, spacing=0, controls=[
                                              ft.Text(x["sym"], size=12, color=TXT, weight=ft.FontWeight.BOLD),
                                              ft.Text(x.get("name") or "", size=8, color=TXT2, max_lines=1)]),
                                          ft.Text(money(x.get("last") or x.get("price")) if x.get("price") else "",
                                                  size=10, color=TXT2)])))
        return prows or [ft.Text("نتیجه‌ای نیست. نام نماد را کامل‌تر بنویس.", size=11, color=TXT2)]

    def _pk_ui():
        try:
            pk_list.controls = _pk_rows()
            pk_list.update()
        except Exception:
            render()

    def pk_search(qq):
        S["wl_q"] = qq or ""
        S["pksgen"] = S.get("pksgen", 0) + 1
        gen = S["pksgen"]
        q = (S["wl_q"] or "").strip()
        S["pkbusy"] = TS is not None and bool(q) and len(match_symbols(q, 3)) < 3
        if not q:
            _pk_ui(); return
        _pk_ui()
        if TS is None:
            S["pkbusy"] = False
            return
        def w():
            time.sleep(0.3)
            if S.get("pksgen") != gen: return
            try: rs = TS.fetch_search(q, 8)
            except Exception: rs = []
            for r in rs:
                if r.get("sym") and not find_stock(r["sym"]):
                    S["stocks"].append(blank_stock(r["sym"], r.get("name") or r["sym"],
                                                   r.get("code", ""), r.get("sector", "")))
                    GRP[r["sym"]] = r.get("sector") or GRP.get(r["sym"]) or "سایر"
            if S.get("pksgen") == gen:
                S["pkbusy"] = False
                S["order_rev"] = S.get("order_rev", 0) + 1
                _pk_ui()
        threading.Thread(target=w, daemon=True).start()

    def _pa_rows():
        qq = (S.get("pa_q") or "").strip()
        if qq:
            res = match_symbols(qq, 16)
        else:
            res = [find_stock(m) for m in S["lists"].get(S["lactive"], []) if find_stock(m)][:12]
        ctrls = [pill(x["sym"], S.get("pa_sym") == x["sym"], ACC,
                      lambda e, s=x["sym"]: (ensure_stock(s), S.update(pa_sym=s, pa_op=">"), render()))
                 for x in res if x]
        if qq and not ctrls:
            msg = "در حال جستجو در TSETMC…" if S.get("pa_busy") else "نمادی پیدا نشد."
        elif not qq:
            msg = "یا نماد را جستجو کن؛ می‌توانی از دیده‌بان فعال هم انتخاب کنی."
        else:
            msg = ""
        return ctrls, msg

    def _pa_ui():
        try:
            ctrls, msg = _pa_rows()
            pa_row.controls = ctrls
            pa_msg.value = msg; pa_msg.visible = bool(msg)
            pa_row.update(); pa_msg.update()
        except Exception:
            render()

    def pa_search(q):
        S["pa_q"] = q or ""
        qq = S["pa_q"].strip()
        if not qq:
            S["pa_res"] = []; S["pa_busy"] = False
            _pa_ui(); return
        S["pa_busy"] = TS is not None and len(match_symbols(qq, 3)) < 3
        S["pa_res"] = [x["sym"] for x in match_symbols(qq, 16)]
        _pa_ui()
        if TS is None:
            return
        g = S.get("pagen", 0) + 1; S["pagen"] = g
        def w():
            time.sleep(0.3)
            if S.get("pagen") != g: return
            try: rs = TS.fetch_search(qq, 8)
            except Exception: rs = []
            for r in rs:
                if r.get("sym") and not find_stock(r["sym"]):
                    S["stocks"].append(blank_stock(r["sym"], r.get("name") or r["sym"],
                                                   r.get("code", ""), r.get("sector", "")))
                    GRP[r["sym"]] = r.get("sector") or GRP.get(r["sym"]) or "سایر"
            if S.get("pagen") == g:
                S["pa_busy"] = False
                S["order_rev"] = S.get("order_rev", 0) + 1
                _pa_ui()
        threading.Thread(target=w, daemon=True).start()

    # ---------- symbol rows ----------
    def stock_row(x, sub=None, right=None):
        c = x.get("d") or 0
        has = bool(x.get("price") or x.get("last"))
        left = [ft.Container(width=6, height=6, border_radius=99,
                             bgcolor=GREEN if (has and c >= 0) else (RED if has else DIM)),
                ft.Column(expand=True, spacing=0, controls=[
                    ft.Text(x["sym"], size=13, color=TXT, weight=ft.FontWeight.BOLD),
                    ft.Text(sub or x.get("name") or "", size=9, color=TXT2, max_lines=1)])]
        right_col = right
        if right_col is None:
            if has:
                right_col = ft.Column(spacing=0, horizontal_alignment=ft.CrossAxisAlignment.END, controls=[
                    ft.Text(money(x.get("last") or x.get("price")), size=12, color=TXT, weight=ft.FontWeight.BOLD),
                    ft.Text(("▲ " if c >= 0 else "▼ ") + dec(abs(c), 2) + "٪", size=10,
                            color=GREEN if c >= 0 else RED)])
            else:
                right_col = ft.Text("بدون داده", size=9, color=DIM)
        return ft.Container(padding=ft.Padding(12, 9, 12, 9), border_radius=13, bgcolor=op(0.035, W),
                            border=ft.Border.all(1, LINE), on_click=lambda e, s=x["sym"]: (ensure_stock(s), open_symbol(s)),
                            content=ft.Row(rtl=True, spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                           controls=left + [right_col]))

    # ---------- home ----------
    def hero_index():
        ix = S.get("indexes") or []
        def pick(code, market_id=None):
            for x in ix:
                if x.get("code") == code: return x
            if market_id:
                for x in ix:
                    if x.get("market") == market_id and "شاخص" in x.get("name", "") and ("كل" in x["name"] or "کل" in x["name"]):
                        return x
            return None
        tse = pick("32097828799138957", 1)
        hm = pick("67130298613737946")
        ifx = pick("43685683301327984", 2)
        if not (tse or hm or ifx):
            loading = S.get("idx_busy") and not S.get("idx_err")
            return ft.Container(padding=16, border_radius=18, bgcolor=SURF, border=ft.Border.all(1, LINE),
                                content=ft.Row(rtl=True, spacing=10, controls=[
                                    ft.ProgressRing(width=18, height=18, stroke_width=2) if loading else
                                    ft.Icon(IC.PIE_CHART, size=22, color=GOLD),
                                    ft.Column(expand=True, spacing=1, controls=[
                                        ft.Text("شاخص کل بورس", size=12, color=TXT2),
                                        ft.Text("در حال دریافت شاخص از TSETMC…" if loading else
                                                "شاخص دریافت نشد — «به‌روزرسانی» را بزن",
                                                size=12, color=TXT, weight=ft.FontWeight.BOLD)])]))
        def big(x, label, code):
            c = x.get("pct") or 0; col = GREEN if c >= 0 else RED
            hist = [v for _d, v in (S.get("idx_hist", {}).get(code) or [])]
            t = x.get("t") or 0
            try: tt = f"{int(t)//10000:02d}:{int(t)//100%100:02d}"
            except Exception: tt = ""
            body = [ft.Row(rtl=True, controls=[
                        ft.Text(label, size=12, color=TXT2, expand=True),
                        ft.Text(tt or now_t(), size=9, color=DIM)]),
                    ft.Row(rtl=True, vertical_alignment=ft.CrossAxisAlignment.END, spacing=8, controls=[
                        ft.Text(fa(f"{x['value']:,.0f}"), size=25, color=TXT, weight=ft.FontWeight.BOLD, expand=True),
                        ft.Column(spacing=0, horizontal_alignment=ft.CrossAxisAlignment.END, controls=[
                            chip(("▲ " if c >= 0 else "▼ ") + dec(abs(c), 2) + "٪", col, True),
                            ft.Text(("+" if (x.get("change") or 0) >= 0 else "−") + fa(f"{abs(x.get('change') or 0):,.0f}"),
                                    size=9, color=col)])]),
                    bar_row(hist, 38, col),
                    ft.Text("شاخص کل بورس تهران • TSETMC" if code == "32097828799138957" else "شاخص هم‌وزن • TSETMC",
                            size=8, color=DIM)]
            return ft.Container(expand=True, padding=14, border_radius=18, bgcolor=SURF,
                                border=ft.Border.all(1, LINE), content=ft.Column(spacing=7, controls=body))
        out = []
        if tse: out.append(big(tse, norm_fa(tse.get("name") or "شاخص کل"), tse.get("code")))
        small = []
        if hm:
            c = hm.get("pct") or 0
            small.append(ft.Container(expand=True, padding=11, border_radius=14, bgcolor=op(0.035, W),
                                      border=ft.Border.all(1, LINE), content=ft.Column(spacing=2, controls=[
                                          ft.Text("شاخص هم‌وزن", size=10, color=TXT2),
                                          ft.Text(fa(f"{hm['value']:,.0f}"), size=14, color=TXT,
                                                  weight=ft.FontWeight.BOLD),
                                          ft.Text(("▲ " if c >= 0 else "▼ ") + dec(abs(c), 2) + "٪", size=10,
                                                  color=GREEN if c >= 0 else RED)])))
        if ifx:
            c = ifx.get("pct") or 0
            small.append(ft.Container(expand=True, padding=11, border_radius=14, bgcolor=op(0.035, W),
                                      border=ft.Border.all(1, LINE), content=ft.Column(spacing=2, controls=[
                                          ft.Text("شاخص فرابورس", size=10, color=TXT2),
                                          ft.Text(fa(f"{ifx['value']:,.0f}"), size=14, color=TXT,
                                                  weight=ft.FontWeight.BOLD),
                                          ft.Text(("▲ " if c >= 0 else "▼ ") + dec(abs(c), 2) + "٪", size=10,
                                                  color=GREEN if c >= 0 else RED)])))
        if small: out.append(ft.Row(rtl=True, spacing=8, controls=small))
        return ft.Column(spacing=8, controls=out)

    def breadth_card():
        live = [x for x in S["stocks"] if x.get("live") and x.get("price")]
        if not live:
            msg = ("در حال دریافت دادهٔ زنده از TSETMC…" if S.get("fetching") else
                   ("دادهٔ زنده دریافت نشد" + (f" — {S['srcerr'][:50]}" if S.get("srcerr") else "")))
            return ft.Container(padding=14, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE),
                                content=ft.Row(rtl=True, spacing=10, controls=[
                                    ft.ProgressRing(width=16, height=16, stroke_width=2) if S.get("fetching")
                                    else ft.Icon(IC.INFO_OUTLINE, size=20, color=GOLD),
                                    ft.Text(msg, size=11, color=TXT2, expand=True),
                                    pill("تلاش دوباره", True, ACC, refresh)]))
        pos = sum(1 for x in live if (x.get("d") or 0) > 0)
        neg = sum(1 for x in live if (x.get("d") or 0) < 0)
        val = sum((x.get("value_b") or 0) for x in live) / 10.0
        tot = len(live)
        return ft.Container(padding=13, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE),
                            content=ft.Column(spacing=9, controls=[
                                ft.Row(rtl=True, controls=[
                                    ft.Text("نبض بازار سهام", size=12, color=TXT, weight=ft.FontWeight.BOLD, expand=True),
                                    ft.Text(f"{fa(tot)} نماد • {now_t()}", size=9, color=DIM)]),
                                ft.Row(rtl=True, spacing=6, controls=[
                                    stat("مثبت", fa(pos), GREEN), stat("منفی", fa(neg), RED),
                                    stat("ارزش معاملات", (dec(val, 1) + " همت") if val > 0 else "—", TXT)])]))

    def movers_section():
        out = []
        row = [pill(lab, S["mtf"] == k, ACC, lambda e, k=k: (S.update(mtf=k), persist(), render()))
               for k, lab in TF_M]
        out.append(ft.Row(rtl=True, spacing=6, controls=[
            ft.Text("بازدهٔ واقعی:", size=10, color=TXT2), ft.Row(spacing=5, controls=row, scroll=ft.ScrollMode.AUTO)]))
        st = [x for x in S["stocks"] if x.get("price") and is_main(x)
              and "صندوق" not in (x.get("sector") or "") and "صندوق" not in (x.get("name") or "")]
        items = []
        for x in st:
            i = ret_info(x["sym"], S["mtf"])
            if i: items.append((i[0], i[1], i[2], x))
        if not items:
            ph_n = len(S.get("ph") or {})
            if TS and not S.get("hjob") and st and ph_n < len(st):
                threading.Thread(target=hist_job, daemon=True).start()
            down = (not ph_n) and (not S.get("hjob")) and (not S.get("fetching")) and bool(S.get("srcerr"))
            txt = ("اتصال TSETMC برقرار نیست — تاریخچه در دسترس نیست" if down else
                   ("تاریخچهٔ روزانه در حال دریافت است" if (S.get("hjob") or not ph_n) else
                    "برای این بازه تاریخچهٔ معتبری موجود نیست"))
            sub = ("چند لحظه بعد دوباره تلاش کن." if down else
                   f"{fa(ph_n)} نماد تاریخچه دارند. چند لحظه بعد دوباره نگاه کن.")
            return ft.Column(spacing=8, controls=out + [
                ft.Container(padding=16, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE),
                             content=ft.Row(rtl=True, spacing=10, controls=[
                                 (ft.Icon(IC.INFO_OUTLINE, size=20, color=GOLD) if down else
                                  ft.ProgressRing(width=18, height=18, stroke_width=2)),
                                 ft.Column(expand=True, spacing=1, controls=[
                                     ft.Text(txt, size=12, color=TXT), ft.Text(sub, size=9, color=TXT2)]),
                                 (pill("تلاش دوباره", True, ACC, refresh) if down else ft.Container())]))])
        items.sort(key=lambda z: z[0], reverse=True)
        gain = [z for z in items if z[0] > 0][:5]
        lose = sorted([z for z in items if z[0] < 0], key=lambda z: z[0])[:5]
        lab = dict(TF_M).get(S["mtf"], "")
        def mrow(z):
            r, d0, d1, x = z
            col = GREEN if r >= 0 else RED
            sub = f"{jfmt(d0)} تا {jfmt(d1)}"
            return ft.Container(padding=ft.Padding(12, 8, 12, 8), border_radius=12, bgcolor=op(0.035, W),
                                border=ft.Border.all(1, LINE), on_click=lambda e, s=x["sym"]: (ensure_stock(s), open_symbol(s)),
                                content=ft.Row(rtl=True, spacing=8, controls=[
                                    ft.Column(expand=True, spacing=0, controls=[
                                        ft.Text(x["sym"], size=13, color=TXT, weight=ft.FontWeight.BOLD),
                                        ft.Text(sub, size=8, color=DIM)]),
                                    ft.Text(money(x.get("last") or x.get("price")), size=11, color=TXT2),
                                    chip(("▲ " if r >= 0 else "▼ ") + dec(abs(r), 1) + "٪", col, True)]))
        card_body = []
        if gain:
            card_body.append(ft.Row(rtl=True, controls=[ft.Text("بیشترین رشد", size=12, color=GREEN,
                                                               weight=ft.FontWeight.BOLD, expand=True),
                                                       ft.Text(f"بازه {lab}", size=9, color=DIM)]))
            card_body += [mrow(z) for z in gain]
        if lose:
            if gain: card_body.append(ft.Container(height=1, bgcolor=LINE))
            card_body.append(ft.Row(rtl=True, controls=[ft.Text("بیشترین افت", size=12, color=RED,
                                                               weight=ft.FontWeight.BOLD, expand=True),
                                                       ft.Text(f"بازه {lab}", size=9, color=DIM)]))
            card_body += [mrow(z) for z in lose]
        card_body.append(ft.Text("درصد تغییر از قیمت پایانی روزانهٔ TSETMC و بدون تعدیل رویدادهای سرمایه‌ای است.",
                                 size=8, color=DIM))
        return ft.Column(spacing=8, controls=out + [ft.Container(padding=12, border_radius=16, bgcolor=SURF,
                                                                  border=ft.Border.all(1, LINE),
                                                                  content=ft.Column(spacing=7, controls=card_body))])

    def most_traded():
        top = sorted([x for x in S["stocks"] if x.get("live") and x.get("price") and is_main(x)],
                     key=lambda x: x.get("value_b") or 0, reverse=True)[:10]
        if not top: return ft.Container()
        if not any((x.get("value_b") or 0) > 0 for x in top):
            zrows = [ft.Row(rtl=True, spacing=6, controls=[
                ft.Container(width=3, height=16, border_radius=2, bgcolor=ACC),
                ft.Text("پرمعامله‌ترین سهام", size=14, color=TXT, weight=ft.FontWeight.BOLD)])]
            zrows.append(ft.Text("در این لحظه معامله‌ای ثبت نشده است؛ حجم، ارزش و تغییر امروز در دسترس نیست. "
                                 "با باز شدن بازار یا به‌روزرسانی، جدول واقعی نمایش داده می‌شود.",
                                 size=10, color=TXT2))
            return ft.Container(padding=14, border_radius=16, bgcolor=CARD, border=ft.Border.all(1, LINE),
                                content=ft.Column(spacing=6, controls=zrows))
        rows = [ft.Row(rtl=True, spacing=4, controls=[
                    ft.Text("نماد", size=9, color=DIM, expand=4),
                    ft.Text("آخرین", size=9, color=DIM, expand=3, text_align=ft.TextAlign.LEFT),
                    ft.Text("تغییر", size=9, color=DIM, expand=3, text_align=ft.TextAlign.LEFT),
                    ft.Text("حجم (م سهم)", size=9, color=DIM, expand=3, text_align=ft.TextAlign.LEFT),
                    ft.Text("ارزش (همت)", size=9, color=DIM, expand=3, text_align=ft.TextAlign.LEFT)])]
        for x in top:
            c = x.get("d") or 0
            vol = x.get("vol") or 0
            val = (x.get("value_b") or 0) / 10.0
            rows.append(ft.Container(padding=ft.Padding(8, 8, 8, 8), border_radius=11, bgcolor=op(0.03, W),
                                     on_click=lambda e, s=x["sym"]: (ensure_stock(s), open_symbol(s)),
                                     content=ft.Row(rtl=True, spacing=4, controls=[
                                         ft.Container(expand=4, content=ft.Column(spacing=0, controls=[
                                             ft.Text(x["sym"], size=12, color=TXT, weight=ft.FontWeight.BOLD),
                                             ft.Text(x.get("name") or "", size=8, color=TXT2, max_lines=1)])),
                                         ft.Text(money(x.get("last") or x.get("price")), size=10, color=TXT,
                                                 expand=3, text_align=ft.TextAlign.LEFT),
                                         ft.Text(("▲" if c >= 0 else "▼") + dec(abs(c), 2) + "٪", size=10,
                                                 color=GREEN if c >= 0 else RED, expand=3, text_align=ft.TextAlign.LEFT),
                                         ft.Text(fa(f"{vol:,.1f}") if vol else "—", size=10, color=TXT2,
                                                 expand=3, text_align=ft.TextAlign.LEFT),
                                         ft.Text(fa(f"{val:,.1f}") if val else "—", size=10, color=TXT2,
                                                 expand=3, text_align=ft.TextAlign.LEFT)])))
        return ft.Container(padding=12, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE),
                            content=ft.Column(spacing=6, controls=[
                                sec_title("پرمعامله‌ترین سهام", "ارزش و حجم واقعی امروز")] + rows +
                                [ft.Text("حجم به میلیون سهم و ارزش به همت (هزار میلیارد تومان) است؛ دادهٔ زندهٔ TSETMC.",
                                         size=8, color=DIM)]))

    def funds_section():
        allf = [x for x in S["stocks"] if x.get("live") and x.get("price") and is_fund(x)]
        if not allf:
            return ft.Container()
        cats = ["all", "طلا", "نقره", "درآمد ثابت", "اهرمی", "شاخصی", "سهامی", "کالایی", "پوشش ریسک", "ارزی", "سایر"]
        labmap = {"all": "همه", "طلا": "طلا", "نقره": "نقره", "درآمد ثابت": "درآمد ثابت", "اهرمی": "اهرمی",
                  "شاخصی": "شاخصی", "سهامی": "سهامی", "کالایی": "کالایی", "پوشش ریسک": "پوشش ریسک",
                  "ارزی": "ارزی", "سایر": "سایر"}
        counts = {}
        for x in allf:
            c = fund_cat(x) or "سایر"
            counts[c] = counts.get(c, 0) + 1
        counts["all"] = len(allf)
        sel = S.get("fund_cat") or "all"
        mode = S.get("fund_sort") or "value"
        chips = []
        for c in cats:
            if c != "all" and not counts.get(c):
                continue
            chips.append(pill(labmap[c] + " " + fa(counts.get(c, 0)), sel == c, ACC,
                              lambda e, c=c: (S.update(fund_cat=c), render())))
        modes_row = [pill(lab, mode == k, GOLD, lambda e, k=k: (S.update(fund_sort=k), render()))
                     for k, lab in (("value", "ارزش معاملات"), ("vol", "حجم معاملات"), ("chg", "بازدهی روز"))]
        items = [x for x in allf if sel == "all" or (fund_cat(x) or "سایر") == sel]
        if mode == "vol":
            items.sort(key=lambda x: x.get("vol") or 0, reverse=True)
        elif mode == "chg":
            items.sort(key=lambda x: x.get("d") or 0, reverse=True)
        else:
            items.sort(key=lambda x: x.get("value_b") or 0, reverse=True)
        rows = [ft.Row(rtl=True, spacing=4, controls=[
            ft.Text("نماد / دسته", size=9, color=DIM, expand=4),
            ft.Text("آخرین / تغییر", size=9, color=DIM, expand=3, text_align=ft.TextAlign.LEFT),
            ft.Text("ارزش / حجم", size=9, color=DIM, expand=3, text_align=ft.TextAlign.LEFT)])]
        for x in items[:24]:
            cc = x.get("d") or 0
            val = (x.get("value_b") or 0) / 10.0
            vol = x.get("vol") or 0
            cat = fund_cat(x) or "سایر"
            c1 = ft.Container(expand=4, content=ft.Column(spacing=0, controls=[
                ft.Row(rtl=True, spacing=4, controls=[
                    ft.Text(x["sym"], size=12, color=TXT, weight=ft.FontWeight.BOLD),
                    chip(cat, BLUE)]),
                ft.Text(x.get("name") or "", size=8, color=TXT2, max_lines=1)]))
            c2 = ft.Container(expand=3, content=ft.Column(spacing=0, controls=[
                ft.Text(money(x.get("last") or x.get("price")), size=10, color=TXT),
                ft.Text(("▲ " if cc >= 0 else "▼ ") + dec(abs(cc), 2) + "٪", size=9,
                        color=GREEN if cc >= 0 else RED)]))
            c3 = ft.Container(expand=3, content=ft.Column(spacing=0, controls=[
                ft.Text((dec(val, 1) + " همت") if val else "—", size=10, color=TXT2),
                ft.Text((dec(vol, 1) + " م سهم") if vol else "—", size=8, color=DIM)]))
            rows.append(ft.Container(padding=ft.Padding(8, 7, 8, 7), border_radius=11, bgcolor=op(0.03, W),
                                     on_click=lambda e, sy=x["sym"]: (ensure_stock(sy), open_symbol(sy)),
                                     content=ft.Row(rtl=True, spacing=4, controls=[c1, c2, c3])))
        return ft.Container(padding=12, border_radius=16, bgcolor=CARD, border=ft.Border.all(1, LINE),
                            content=ft.Column(spacing=7, controls=[
                                sec_title("صندوق‌های بورسی", f"{fa(len(allf))} صندوق — دسته‌بندی‌شده"),
                                ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=chips),
                                ft.Row(rtl=True, spacing=5, controls=[ft.Text("مرتب‌سازی:", size=9, color=TXT2)] + modes_row),
                            ] + rows + [ft.Text("داده از دیده‌بان زندهٔ TSETMC؛ با لمس هر صندوق صفحهٔ آن باز می‌شود.", size=8, color=DIM)]))

    def day_movers():
        live = [x for x in S["stocks"] if x.get("live") and x.get("price") and is_main(x)
                and (x.get("value_b") or 0) > 0]
        if len(live) < 4:
            return ft.Container()
        up = sorted([x for x in live if (x.get("d") or 0) > 0], key=lambda x: x["d"], reverse=True)[:5]
        dn = sorted([x for x in live if (x.get("d") or 0) < 0], key=lambda x: x["d"])[:5]
        if not up and not dn:
            return ft.Container()
        def mrow(x):
            c = x.get("d") or 0
            return ft.Container(padding=ft.Padding(10, 7, 10, 7), border_radius=11, bgcolor=op(0.03, W),
                                on_click=lambda e, s=x["sym"]: (ensure_stock(s), open_symbol(s)),
                                content=ft.Row(rtl=True, spacing=6, controls=[
                                    ft.Column(expand=True, spacing=0, controls=[
                                        ft.Text(x["sym"], size=12, color=TXT, weight=ft.FontWeight.BOLD),
                                        ft.Text(x.get("name") or "", size=8, color=TXT2, max_lines=1)]),
                                    ft.Text(money(x.get("last") or x.get("price")), size=10, color=TXT2),
                                    chip(("▲ " if c >= 0 else "▼ ") + dec(abs(c), 2) + "٪",
                                         GREEN if c >= 0 else RED, True)]))
        col = []
        if up:
            col.append(ft.Row(rtl=True, controls=[
                ft.Text("بیشترین رشد امروز", size=12, color=GREEN, weight=ft.FontWeight.BOLD, expand=True),
                ft.Text("تغییر قیمت پایانی", size=8, color=DIM)]))
            col += [mrow(x) for x in up]
        if dn:
            if up:
                col.append(ft.Container(height=1, bgcolor=LINE))
            col.append(ft.Row(rtl=True, controls=[
                ft.Text("بیشترین افت امروز", size=12, color=RED, weight=ft.FontWeight.BOLD, expand=True),
                ft.Text("تغییر قیمت پایانی", size=8, color=DIM)]))
            col += [mrow(x) for x in dn]
        return ft.Container(padding=12, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE),
                            content=ft.Column(spacing=6, controls=col))

    def home_view():
        q = (S.get("q") or "").strip()
        home_tf.value = S.get("q", "")
        home_search_col.visible = bool(q)
        home_body.visible = not bool(q)
        if q:
            home_search_col.controls = _home_result_rows()
        else:
            out = []
            if S["fetching"]: stxt, scol = "در حال دریافت دادهٔ زنده…", BLUE
            elif S["src"] == "live" and S.get("srcerr"): stxt, scol = "اتصال TSETMC قطع است — دادهٔ ذخیره‌شده", GOLD
            elif S["src"] == "live": stxt, scol = f"دادهٔ زندهٔ TSETMC • {now_t()}", GREEN
            else: stxt, scol = "هنوز داده‌ای دریافت نشده", GOLD
            out.append(ft.Row(rtl=True, spacing=6, controls=[
                ft.Container(width=7, height=7, border_radius=99, bgcolor=scol),
                ft.Text(stxt, size=10, color=TXT2, expand=True),
                pill("به‌روزرسانی", False, ACC, refresh)]))
            out.append(hero_index())
            out.append(breadth_card())
            out.append(day_movers())
            out.append(movers_section())
            out.append(most_traded())
            out.append(funds_section())
            home_body.controls = out
        lv = ft.ListView(expand=True, spacing=10, padding=ft.Padding(2, 2, 2, 6), controls=[
            ft.Container(padding=4, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE),
                         content=ft.Row(rtl=True, spacing=6, controls=[
                             home_tf,
                             (pill("✕", False, TXT2, lambda e: (setattr(home_tf, "value", ""), home_search("")))
                              if q else ft.Container())])),
            home_search_col, home_body])
        S["home_list"] = lv
        return lv

    # ---------- symbol page ----------
    def pa_form(sym):
        ops = [(">", "بالاتر از"), ("<", "پایین‌تر از"), ("≥", "رسیدن به"), ("≤", "افت به")]
        rows = [ft.Row(rtl=True, spacing=5, run_spacing=5, wrap=True, controls=[
            pill(lab, S["pa_op"] == o, ACC, lambda e, o=o: (S.update(pa_op=o), render())) for o, lab in ops])]
        rows.append(ft.Row(rtl=True, spacing=6, controls=[
            pa_tf, pill("ثبت هشدار", True, GREEN, lambda e: submit_pa()),
            pill("انصراف", False, TXT2, lambda e: (S.update(pa_sym=None), render()))]))
        mine = [a for a in (S.get("palerts") or []) if a.get("sym") == sym]
        for a in mine:
            rows.append(ft.Row(rtl=True, spacing=6, controls=[
                ft.Text(f"{dict(ops).get(a['op'], a['op'])} {money(a['val'])} ریال", size=11, color=TXT, expand=True),
                chip("فعال", GREEN),
                ft.Container(content=ft.Icon(IC.DELETE_OUTLINE, size=15, color=RED), padding=4,
                             on_click=lambda e, a=a: (S["palerts"].remove(a), persist(), render()))]))
        return ft.Container(padding=12, border_radius=14, bgcolor=op(0.05, GOLD), border=ft.Border.all(1, op(0.35, GOLD)),
                            content=ft.Column(spacing=7, controls=[
                                ft.Text(f"هشدار قیمتی {sym} — وقتی قیمت به این عدد رسید خبر بده",
                                        size=11, color=TXT2)] + rows))

    def sym_page():
        sym = S.get("sym_view")
        st = find_stock(sym) if sym else None
        if not sym:
            S["sym_view"] = None; return home_view()
        if not st:
            st = blank_stock(sym); S["stocks"].append(st)
        if st.get("code"):
            if not st.get("price"): ensure_quote(sym)
            elif not (S.get("ph") or {}).get(sym): ensure_hist(sym)
        out = []
        in_active = sym in S["lists"].get(S["lactive"], [])
        in_any = any(sym in L for L in S["lists"].values())
        out.append(ft.Row(rtl=True, spacing=6, controls=[
            pill("→ بازگشت", False, TXT2, lambda e: (S.update(sym_view=None, pa_sym=None), render())),
            ft.Container(expand=True),
            pill(("★ در دیده‌بان" if in_active else "☆ افزودن به دیده‌بان"), in_active, GOLD,
                 lambda e: toggle_in_list(sym)),
            pill("🔔 هشدار", S.get("pa_sym") == sym, ORANGE,
                 lambda e: (S.update(pa_sym=None if S.get("pa_sym") == sym else sym,
                                     pa_op=S.get("pa_op") or ">"), render()))]))
        price = st.get("last") or st.get("price")
        d = st.get("d") or 0
        has = bool(st.get("price") or price)
        tag = "دادهٔ زنده" if st.get("live") else ("از دیده‌بان" if not has else "ذخیره‌شده")
        pbtns = [pill("📈 نمودار", False, ACC, lambda e: open_chart(sym))]
        if in_active:
            pbtns.append(pill("حذف از این دیده‌بان", False, RED, lambda e: del_from_list(sym)))
        pchg = chip(("▲ " if d >= 0 else "▼ ") + dec(abs(d), 2) + "٪", GREEN if d >= 0 else RED, True) \
            if has else ft.Container()
        card = ft.Container(padding=14, border_radius=18, bgcolor=SURF, border=ft.Border.all(1, LINE))
        card.content = ft.Column(spacing=8, controls=[
            ft.Row(rtl=True, spacing=8, controls=[
                ft.Container(width=44, height=44, border_radius=13, bgcolor=op(0.12, ACC),
                             alignment=ft.Alignment(0, 0),
                             content=ft.Text("ب", size=19, color=ACC, weight=ft.FontWeight.BOLD)),
                ft.Column(expand=True, spacing=0, controls=[
                    ft.Text(sym, size=18, color=TXT, weight=ft.FontWeight.BOLD),
                    ft.Text(norm_fa(st.get("name") or ""), size=10, color=TXT2, max_lines=1)]),
                chip(tag, ACC if st.get("live") else TXT2)]),
            ft.Row(rtl=True, vertical_alignment=ft.CrossAxisAlignment.END, spacing=8, controls=[
                ft.Text(money(price) + " ریال" if price else "—", size=24, color=TXT,
                        weight=ft.FontWeight.BOLD, expand=True),
                pchg]),
            ft.Row(spacing=6, run_spacing=6, wrap=True, rtl=True, controls=pbtns)])
        out.append(card)
        if S.get("pa_sym") == sym:
            out.append(pa_form(sym))
        hist = _clean_hist(sym)
        if len(hist) >= 2:
            out.append(ft.Container(padding=12, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE),
                                    content=ft.Column(spacing=6, controls=[
                                        ft.Row(rtl=True, controls=[
                                            ft.Text("روند ۳۰ روز اخیر", size=11, color=TXT2, expand=True),
                                            ft.Text(f"{jfmt(hist[-30][4])} تا {jfmt(hist[-1][4])}",
                                                    size=8, color=DIM)]),
                                        bar_row([r[2] for r in hist[-30:]], 52,
                                                GREEN if hist[-1][2] >= hist[-30][2] else RED)])))
        elif st.get("code"):
            out.append(ft.Container(padding=12, border_radius=14, bgcolor=op(0.03, W), border=ft.Border.all(1, LINE),
                                    content=ft.Row(rtl=True, spacing=8, controls=[
                                        ft.ProgressRing(width=15, height=15, stroke_width=2),
                                        ft.Text("در حال دریافت تاریخچهٔ روزانه…", size=10, color=TXT2)])))
        if has:
            q_txt = stat_http(st.get("q"))
            q_col = {"buy": GREEN, "sell": RED}.get(st.get("q"), TXT2)
            flow = st.get("flow") or 0
            rows = [
                [stat("آخرین معامله", money(st.get("last") or price) + " ریال"),
                 stat("قیمت پایانی", money(price) + " ریال"),
                 stat("تغییر روز", (("▲ " if d >= 0 else "▼ ") + dec(abs(d), 2) + "٪"), GREEN if d >= 0 else RED)],
                [stat("حجم معاملات", dec(st.get("vol") or 0, 1) + " م سهم"),
                 stat("ارزش معاملات", dec((st.get("value_b") or 0) / 10.0, 1) + " همت"),
                 stat("تعداد معاملات", money(st.get("trades") or 0))],
                [stat("قدرت خریدار", dec(st.get("power") or 0, 2) if st.get("power") else "—",
                                         GREEN if (st.get("power") or 0) >= 1.3 else TXT),
                 stat("پول حقیقی", (("+" if flow >= 0 else "−") + dec(abs(flow), 0) + " م.ت") if st.get("bi_c") else "—",
                      GREEN if flow >= 0 else RED),
                 stat("وضعیت صف", q_txt, q_col)],
            ]
            fin = []
            if st.get("pe"): fin.append(stat("P/E", dec(st["pe"], 2), BLUE))
            if st.get("eps"): fin.append(stat("EPS", money(st["eps"]) + " ریال", BLUE))
            if st.get("buy_pc"): fin.append(stat("سرانه خرید", money(st["buy_pc"]) + " ریال", GREEN))
            if st.get("high") or st.get("low"):
                fin.append(stat("کمترین / بیشترین", money(st.get("low")) + " – " + money(st.get("high"))))
            if fin:
                for i in range(0, len(fin), 3):
                    rows.append(fin[i:i + 3])
            out.append(ft.Container(padding=10, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE),
                                    content=ft.Column(spacing=6, controls=[
                                        ft.Row(rtl=True, spacing=6, controls=r) for r in rows])))
        else:
            out.append(ft.Container(padding=16, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE),
                                    content=ft.Column(spacing=6, controls=[
                                        ft.Text("قیمت این نماد هنوز دریافت نشده است", size=12, color=TXT),
                                        ft.Text("یا نماد در دیده‌بان است و بازار باز نشده، یا اتصال TSETMC برقرار نیست. "
                                                "با «به‌روزرسانی» دوباره تلاش کن.", size=10, color=TXT2)])))
        if adv:
            try:
                fb = adv.fundamental_block(st)
                if fb is not None: out.append(fb)
            except Exception:
                pass
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)

    def open_chart(sym):
        if adv is not None:
            try:
                adv.open_chart(sym); return
            except Exception as ex:
                S["ch_force"] = ex
        S["chart"] = S.get("chart") or {}
        S["chart"].update(sym=sym, pick=False)
        S.update(tab=1, sym_view=None)
        if adv is None:
            toast("ماژول نمودار بارگذاری نشد")
        render()

    # ---------- watchlist ----------
    def watchlist_view():
        sync_order()
        out = []
        lst = S["lists"].get(S["lactive"], [])
        rows = wl_filtered()
        out.append(ft.Row(rtl=True, spacing=6, controls=[
            ft.Column(expand=True, spacing=0, controls=[
                ft.Text("دیده‌بان", size=18, color=TXT, weight=ft.FontWeight.BOLD),
                ft.Text(f"{S['lactive']} • {fa(len(lst))} نماد" if S.get("lactive") else "دیده‌بانی نداری — یکی بساز یا نماد اضافه کن", size=10, color=TXT2)]),
            icon_btn(IC.SEARCH, "افزودن نماد", lambda e: (S.update(wl_add=not S.get("wl_add")), render()), ACC),
            icon_btn(IC.ADD, "دیده‌بان جدید", lambda e: (S.update(wl_new=not S.get("wl_new")), render()), GREEN),
            icon_btn(IC.EDIT, "ویرایش دیده‌بان‌ها", lambda e: (S.update(wl_edit=not S.get("wl_edit")), render()), BLUE)]))
        chips = [pill(("📌 " if nm in S["pins"] else "") + nm, S["lactive"] == nm, ACC,
                      lambda e, nm=nm: (S.update(lactive=nm, edit_name=None), render()))
                 for nm in S["lorder"]]
        if len(S["lorder"]) > 1 or S["lorder"]:
            out.append(ft.Row(spacing=6, rtl=True, scroll=ft.ScrollMode.AUTO, controls=chips))
        # sheets
        if S.get("wl_add"):
            pk_tf.value = S.get("wl_q", "")
            pk_list.controls = _pk_rows()
            out.append(ft.Container(padding=12, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, op(0.4, ACC)),
                                    content=ft.Column(spacing=8, controls=[
                                        ft.Row(rtl=True, controls=[
                                            ft.Text("افزودن نماد به دیده‌بان", size=12, color=TXT,
                                                    weight=ft.FontWeight.BOLD, expand=True),
                                            icon_btn(IC.CLOSE, "بستن", lambda e: (S.update(wl_add=False, wl_q=""), render()))]),
                                        pk_tf,
                                        ft.Container(height=280, content=pk_list)])))
        if S.get("wl_new"):
            out.append(ft.Container(padding=12, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, op(0.4, GREEN)),
                                    content=ft.Column(spacing=8, controls=[
                                        ft.Text("دیده‌بان جدید", size=12, color=TXT, weight=ft.FontWeight.BOLD),
                                        nc_tf, nc_err,
                                        ft.Row(rtl=True, spacing=6, controls=[
                                            ft.Text("پین در بالا", size=11, color=TXT2, expand=True), nc_pin]),
                                        ft.Row(rtl=True, spacing=6, controls=[
                                            pill("ثبت", True, GREEN, lambda e: create_list_submit()),
                                            pill("انصراف", False, TXT2, lambda e: (S.update(wl_new=False), render()))])])))
        if S.get("wl_edit"):
            ed = []
            for nm in S["lorder"]:
                if S.get("edit_name") == nm:
                    rtf = ft.TextField(value=nm, border_radius=10, filled=True, fill_color=SURF, border_color=LINE,
                                       text_size=12, color=TXT, expand=True, content_padding=8)
                    ed.append(ft.Row(rtl=True, spacing=6, controls=[
                        rtf,
                        ft.Container(content=ft.Icon(IC.CHECK, size=18, color=GREEN), padding=6,
                                     on_click=lambda e, nm=nm, rtf=rtf: rename_list(nm, rtf.value)),
                        ft.Container(content=ft.Icon(IC.CLOSE, size=18, color=RED), padding=6,
                                     on_click=lambda e: (S.update(edit_name=None), render()))]))
                else:
                    ed.append(ft.Row(rtl=True, spacing=4, controls=[
                        ft.Text(("📌 " if nm in S["pins"] else "") + nm, size=12, color=TXT, expand=True),
                        ft.Container(content=ft.Icon(IC.EDIT, size=16, color=BLUE), padding=5,
                                     on_click=lambda e, nm=nm: (S.update(edit_name=nm), render())),
                        ft.Container(content=ft.Icon(IC.PUSH_PIN if hasattr(IC, "PUSH_PIN") else IC.BOOKMARK,
                                                     size=16, color=GOLD if nm in S["pins"] else TXT2), padding=5,
                                     on_click=lambda e, nm=nm: toggle_pin(nm)),
                        ft.Container(content=ft.Icon(IC.ARROW_UPWARD, size=14, color=TXT2), padding=5,
                                     on_click=lambda e, nm=nm: move_list(nm, -1)),
                        ft.Container(content=ft.Icon(IC.ARROW_DOWNWARD, size=14, color=TXT2), padding=5,
                                     on_click=lambda e, nm=nm: move_list(nm, 1)),
                        ft.Container(content=ft.Icon(IC.DELETE_OUTLINE, size=16, color=RED), padding=5,
                                     on_click=lambda e, nm=nm: delete_list(nm))]))
            out.append(ft.Container(padding=12, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, op(0.4, BLUE)),
                                    content=ft.Column(spacing=7, controls=[
                                        ft.Row(rtl=True, controls=[
                                            ft.Text("ویرایش دیده‌بان‌ها", size=12, color=TXT,
                                                    weight=ft.FontWeight.BOLD, expand=True),
                                            icon_btn(IC.CLOSE, "بستن", lambda e: (S.update(wl_edit=False, edit_name=None), render()))])] + ed)))
        if not S["lists"] and not (S.get("wl_add") or S.get("wl_new")):
            def mk_list(_):
                S["lists"].setdefault("دیده‌بان من", [])
                if "دیده‌بان من" not in S["lorder"]: S["lorder"].append("دیده‌بان من")
                S["lactive"] = "دیده‌بان من"; S["wl_new"] = False; S["wl_add"] = True
                sync_order(); persist(); render()
            out.append(ft.Container(padding=24, border_radius=18, bgcolor=CARD, border=ft.Border.all(1, LINE),
                                    content=ft.Column(spacing=10, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                                        ft.Container(width=56, height=56, border_radius=18, bgcolor=op(0.10, ACC),
                                                     alignment=ft.Alignment(0, 0),
                                                     content=ft.Icon(IC.STAR_BORDER, size=28, color=ACC)),
                                        ft.Text("هنوز دیده‌بانی نساخته‌ای", size=14, color=TXT, weight=ft.FontWeight.BOLD),
                                        ft.Text("دیده‌بان را خودت بساز و نمادهایت را اضافه کن. هیچ فهرست پیش‌فرضی وجود ندارد.",
                                                size=10, color=TXT2, text_align=ft.TextAlign.CENTER),
                                        pill("＋ ساخت دیده‌بان و افزودن نماد", True, ACC, mk_list)])))
            return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)
        # table header
        def hcell(label, key, ex):
            act = S["sort"] == key
            def click(e, key=key):
                if S["sort"] == key: S["desc"] = not S["desc"]
                else: S["sort"] = key; S["desc"] = True
                render()
            return ft.Container(expand=ex, on_click=click, alignment=ft.Alignment(-1, 0),
                                content=ft.Row(spacing=2, controls=[
                                    ft.Text(label, size=9, color=TXT if act else DIM, weight=ft.FontWeight.BOLD),
                                    ft.Text("▾" if (act and S["desc"]) else ("▴" if act else ""), size=8, color=ACC)]))
        out.append(ft.Container(padding=ft.Padding(10, 6, 10, 6), border_radius=10, bgcolor=op(0.03, W),
                                content=ft.Row(rtl=True, spacing=6, controls=[
                                    ft.Text("نماد", size=9, color=DIM, weight=ft.FontWeight.BOLD, expand=5),
                                    hcell("آخرین", "chg", 3), hcell("حجم (م)", "vol", 3),
                                    hcell("ارزش (همت)", "value", 3),
                                    ft.Text("صف", size=9, color=DIM, expand=2, text_align=ft.TextAlign.LEFT)])))
        if not rows:
            out.append(ft.Container(padding=26, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE),
                                    content=ft.Column(spacing=10, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                                      controls=[
                                                          ft.Icon(IC.STAR_BORDER, size=36, color=op(0.35, TXT2)),
                                                          ft.Text("این دیده‌بان خالی است", size=13, color=TXT),
                                                          ft.Text("نمادها را جستجو و اضافه کن تا قیمت، تغییر و صف آن‌ها را ببینی.",
                                                                  size=10, color=TXT2),
                                                          pill("＋ افزودن نماد", True, ACC,
                                                               lambda e: (S.update(wl_add=True), render()))])))
        else:
            for s in rows:
                price = s.get("last") or s.get("price")
                has = bool(s.get("price") or price)
                c = s.get("d") or 0
                qq = s.get("q")
                qcol = GREEN if qq == "buy" else (RED if qq == "sell" else DIM)
                qtxt = "خرید" if qq == "buy" else ("فروش" if qq == "sell" else "—")
                out.append(ft.Container(padding=ft.Padding(10, 8, 10, 8), bgcolor=op(0.022, W), border=BB,
                                        on_click=lambda e, sym=s["sym"]: open_symbol(sym),
                                        content=ft.Row(rtl=True, spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                                       controls=[
                                                           ft.Container(expand=5, content=ft.Column(spacing=0, controls=[
                                                               ft.Text(s["sym"], size=13, color=TXT,
                                                                       weight=ft.FontWeight.BOLD),
                                                               ft.Text(norm_fa(s.get("name") or ""), size=8, color=TXT2,
                                                                       max_lines=1)])),
                                                           ft.Container(expand=3, alignment=ft.Alignment(-1, 0),
                                                                        content=ft.Column(spacing=0, controls=[
                                                                            ft.Text(money(price) if has else "—", size=12,
                                                                                    color=TXT, weight=ft.FontWeight.BOLD),
                                                                            ft.Text((("▲" if c >= 0 else "▼") + dec(abs(c), 1) + "٪") if has else "",
                                                                                    size=9, color=GREEN if c >= 0 else RED)])),
                                                           ft.Text(dec(s.get("vol") or 0, 1) if has else "—", size=10,
                                                                   color=TXT2, expand=3),
                                                           ft.Text(dec((s.get("value_b") or 0) / 10.0, 1) if has else "—",
                                                                   size=10, color=TXT2, expand=3),
                                                           ft.Container(expand=2, alignment=ft.Alignment(-1, 0),
                                                                        content=ft.Text(qtxt, size=10, color=qcol,
                                                                                        weight=ft.FontWeight.BOLD)),
                                                       ])))
        if S.get("pa_sym"):
            out.append(pa_form(S["pa_sym"]))
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)

    # ---------- alerts ----------
    def alerts_view():
        out = []
        cap = _alert_cap()
        live_on = bool(S.get("live"))
        lf = fa(time.strftime("%H:%M", time.localtime(S["lastf"]))) if S.get("lastf") else "—"
        out.append(ft.Row(rtl=True, spacing=6, controls=[
            ft.Text("هشدارها", size=18, color=TXT, weight=ft.FontWeight.BOLD, expand=True),
            pill("پایش روشن" if live_on else "پایش خاموش", live_on, GREEN if live_on else TXT2,
                 lambda e: toggle_live())]))
        out.append(ft.Container(padding=13, border_radius=16, bgcolor=SURF,
                                border=ft.Border.all(1, op(0.4, GREEN if live_on else LINE)),
                                content=ft.Column(spacing=7, controls=[
                                    ft.Row(rtl=True, spacing=8, controls=[
                                        ft.Container(width=9, height=9, border_radius=99,
                                                     bgcolor=GREEN if live_on else GOLD),
                                        ft.Column(expand=True, spacing=1, controls=[
                                            ft.Text("پایش زنده فعال است" if live_on else "پایش خاموش است",
                                                    size=12, color=TXT, weight=ft.FontWeight.BOLD),
                                            ft.Text(f"قیمت‌ها هر ۱۵ ثانیه در بازار باز بررسی می‌شوند • آخرین بررسی: {lf}"
                                                    if live_on else
                                                    "برای کارکردن هشدارها، پایش را روشن کن.",
                                                    size=9, color=TXT2)]),
                                        pill("خاموش کن" if live_on else "روشن کن", not live_on,
                                             RED if live_on else GREEN, lambda e: toggle_live())]),
                                    ft.Text("هشدارها تا وقتی این برنامه باز است کار می‌کنند. برای اعلان بیرونی، "
                                            "ایمیل یا پیامک را در پایین تنظیم کن.", size=8, color=DIM)])))
        # price alerts
        out.append(sec_title("هشدارهای قیمتی", f"{fa(len([a for a in S['palerts'] if a.get('on', True)]))} فعال از {fa(cap)}"))
        out.append(ft.Container(padding=12, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE),
                                content=ft.Column(spacing=8, controls=[alert_add_block()])))
        for a in list(S.get("palerts") or []):
            st = find_stock(a.get("sym"))
            cur = (st.get("last") or st.get("price")) if st else None
            key = f"{a['sym']}|{a['op']}|{a['val']}"
            fired = (S.get("pa_state") or {}).get(key) is True
            optxt = {">": "بالاتر از", "<": "پایین‌تر از", "≥": "رسیدن به", "≤": "افت به"}.get(a["op"], a["op"])
            out.append(ft.Container(padding=ft.Padding(12, 9, 12, 9), border_radius=13, bgcolor=op(0.035, W),
                                    border=ft.Border.all(1, LINE), on_click=lambda e, s=a["sym"]: open_symbol(s),
                                    content=ft.Row(rtl=True, spacing=8, controls=[
                                        ft.Column(expand=True, spacing=1, controls=[
                                            ft.Text(f"{a['sym']} — {optxt} {money(a['val'])} ریال", size=12, color=TXT,
                                                    weight=ft.FontWeight.BOLD),
                                            ft.Text(f"قیمت فعلی: {money(cur) + ' ریال' if cur else '—'}",
                                                    size=9, color=TXT2)]),
                                        chip("عملکرده" if fired else "در انتظار", GREEN if fired else BLUE),
                                        ft.Container(content=ft.Icon(IC.DELETE_OUTLINE, size=16, color=RED), padding=4,
                                                     on_click=lambda e, a=a: (S["palerts"].remove(a),
                                                                              persist(), render()))])))
        # smart rules
        out.append(sec_title("هشدارهای هوشمند روی همهٔ نمادها"))
        rr = []
        for k, label, _p in RULES:
            on = bool(S["rules"].get(k))
            rr.append(ft.Container(padding=ft.Padding(12, 5, 12, 5), border_radius=12,
                                   bgcolor=op(0.035, W) if not on else op(0.06, ACC),
                                   border=ft.Border.all(1, op(0.4, ACC) if on else LINE),
                                   content=ft.Row(rtl=True, spacing=8, controls=[
                                       ft.Text(label, size=11, color=TXT if on else TXT2, expand=True),
                                       ft.Switch(value=on, active_color=ACC, scale=0.85,
                                                 on_change=lambda e, k=k: toggle_rule(k, e.control.value))])))
        out.append(ft.Column(spacing=5, controls=rr))
        # triggered alerts
        out.append(sec_title("رویدادهای ثبت‌شده", f"{fa(len(S.get('alerts') or []))} مورد"))
        if S.get("alerts"):
            out.append(ft.Row(rtl=True, controls=[
                ft.Container(expand=True),
                pill("پاک‌کردن رویدادها", False, TXT2, lambda e: (S.update(alerts=[]), render()))]))
            for a in S["alerts"][:25]:
                out.append(ft.Container(padding=ft.Padding(12, 8, 12, 8), border_radius=12, bgcolor=op(0.035, W),
                                        border=ft.Border.all(1, LINE),
                                        on_click=lambda e, s=a["sym"]: open_symbol(s),
                                        content=ft.Row(rtl=True, spacing=8, controls=[
                                            ft.Text(a["t"], size=9, color=DIM),
                                            ft.Text(a["sym"], size=11, color=TXT, weight=ft.FontWeight.BOLD),
                                            ft.Text(a["label"], size=10, color=GREEN, expand=True)])))
        else:
            out.append(ft.Text("هنوز هشداری فعال نشده است.", size=11, color=TXT2))
        # channel selection
        ntf = S.setdefault("notify", {})
        em = ntf.setdefault("email", {"host": "", "port": "587", "user": "", "pass": "", "to": ""})
        sm = ntf.setdefault("sms", {"provider": "kavenegar", "key": "", "sender": "", "to": ""})
        if "use_app" not in ntf:
            ntf["use_app"] = True
        em.setdefault("use", bool(em.get("host")))
        sm.setdefault("use", bool(sm.get("key")))
        opened = bool(S.get("notify_open"))
        out.append(sec_title("روش اطلاع‌رسانی", "خودت انتخاب کن"))
        ch_specs = [("اعلان داخل برنامه", "پیام روی همین صفحه + فهرست رویدادها", ntf, "use_app", ACC),
                    ("ایمیل", "نیاز به تنظیم SMTP دارد", em, "use", BLUE),
                    ("پیامک", "نیاز به کلید کاوه‌نگار یا ملی‌پیامک دارد", sm, "use", GOLD)]
        ch_rows = []
        for label, sub, bag, key, col in ch_specs:
            on = bool(bag.get(key))
            ch_rows.append(ft.Container(padding=ft.Padding(10, 6, 10, 6), border_radius=12,
                                        bgcolor=op(0.05, col) if on else op(0.025, W),
                                        border=ft.Border.all(1, op(0.45, col) if on else LINE),
                                        content=ft.Row(rtl=True, spacing=8, controls=[
                                            ft.Column(expand=True, spacing=0, controls=[
                                                ft.Text(label, size=11, color=TXT if on else TXT2,
                                                        weight=ft.FontWeight.BOLD),
                                                ft.Text(sub, size=8, color=TXT2)]),
                                            ft.Switch(value=on, active_color=col, scale=0.8,
                                                      on_change=lambda e, b=bag, k=key: (
                                                          b.__setitem__(k, bool(e.control.value)),
                                                          persist(), render()))])))
        out.append(ft.Container(padding=10, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE),
                                content=ft.Column(spacing=6, controls=ch_rows)))
        out.append(ft.Text("پیامک و ایمیل فقط وقتی برنامه باز است و پایش روشن است فرستاده می‌شوند؛ "
                           "برای هشدار ۲۴ساعته باید یک سرور همیشه‌روشن داشته باشی.", size=8, color=DIM))
        configured = bool(em.get("host") or sm.get("key"))
        sel_txt = " • ".join(x for x, ok in (
            ("داخل برنامه", ntf.get("use_app", True)),
            ("ایمیل", bool(em.get("use")) and bool(em.get("host"))),
            ("پیامک", bool(sm.get("use")) and bool(sm.get("key")))) if ok) or "هیچ روشی انتخاب نشده"
        out.append(ft.Container(padding=12, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE),
                                content=ft.Row(rtl=True, spacing=8, controls=[
                                    ft.Column(expand=True, spacing=1, controls=[
                                        ft.Text("تنظیمات ایمیل و پیامک", size=12, color=TXT,
                                                weight=ft.FontWeight.BOLD),
                                        ft.Text(f"روش‌های فعال: {sel_txt}" if configured
                                                else f"فعلاً: {sel_txt} — برای ایمیل/پیامک، تنظیمات را کامل کن.",
                                                size=9, color=TXT2)]),
                                    pill("بستن" if opened else "تنظیم", opened, BLUE,
                                         lambda e: (S.update(notify_open=not opened), render()))])))
        if opened:
            def ntf_tf(hint, val, wh, key, bag, pw=False, num=False):
                return ft.TextField(hint_text=hint, value=val or "", width=wh, border_radius=10, filled=True,
                                    fill_color=SURF, border_color=LINE, text_size=11, color=TXT, password=pw,
                                    content_padding=8, hint_style=ft.TextStyle(color=TXT2),
                                    keyboard_type=ft.KeyboardType.NUMBER if num else None,
                                    on_change=lambda e, k=key, b=bag: b.__setitem__(k, e.control.value or ""))
            def save_ntf(_):
                em["port"] = str(em.get("port") or "587")
                if em.get("host") and em.get("to"):
                    em["use"] = True
                if sm.get("key") and sm.get("to"):
                    sm["use"] = True
                persist(); toast("تنظیمات اعلان ذخیره شد ✅"); render()
            def test_ntf(_):
                if NOTIFY is None:
                    toast("ماژول اعلان بارگذاری نشد"); return
                def w():
                    try:
                        cfg2 = json.loads(json.dumps(S.get("notify") or {}))
                        if (cfg2.get("email") or {}).get("host"):
                            cfg2["email"]["use"] = True
                        if (cfg2.get("sms") or {}).get("key"):
                            cfg2["sms"]["use"] = True
                        res = NOTIFY.notify_all(cfg2, "تست اعلان BourseView",
                                                f"این یک پیام آزمایشی از BourseView است — {now_t()}")
                        msg = "هیچ کانال بیرونی تنظیم نشده است" if not res else " • ".join(
                            ("ایمیل" if c == "email" else "پیامک") + (" ✅" if ok else " ❌ " + m[:40])
                            for c, ok, m in res)
                    except Exception as ex:
                        msg = "خطا: " + str(ex)[:50]
                    try: toast(msg)
                    except Exception: pass
                threading.Thread(target=w, daemon=True).start()
            out.append(ft.Container(padding=12, border_radius=16, bgcolor=op(0.03, W), border=ft.Border.all(1, LINE),
                                    content=ft.Column(spacing=6, controls=[
                                        ft.Text("ایمیل (SMTP)", size=10, color=ACC, weight=ft.FontWeight.BOLD),
                                        ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
                                            ntf_tf("سرور SMTP مثل smtp.gmail.com", em.get("host"), 170, "host", em),
                                            ntf_tf("پورت", em.get("port"), 60, "port", em, num=True),
                                            ntf_tf("نام کاربری", em.get("user"), 130, "user", em),
                                            ntf_tf("رمز / App Password", em.get("pass"), 130, "pass", em, pw=True),
                                            ntf_tf("گیرنده", em.get("to"), 210, "to", em)]),
                                        ft.Text("پیامک (کاوه‌نگار / ملی‌پیامک)", size=10, color=ACC,
                                                weight=ft.FontWeight.BOLD),
                                        ft.Row(spacing=6, rtl=True, controls=[
                                            pill("کاوه‌نگار", sm.get("provider") == "kavenegar", BLUE,
                                                 lambda e: (sm.update(provider="kavenegar"), render())),
                                            pill("ملی‌پیامک", sm.get("provider") == "melipayamak", BLUE,
                                                 lambda e: (sm.update(provider="melipayamak"), render()))]),
                                        ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
                                            ntf_tf("API Key پنل", sm.get("key"), 150, "key", sm, pw=True),
                                            ntf_tf("شماره فرستنده", sm.get("sender"), 100, "sender", sm),
                                            ntf_tf("شماره گیرنده", sm.get("to"), 130, "to", sm)]),
                                        ft.Row(rtl=True, spacing=6, controls=[
                                            pill("💾 ذخیره", True, GREEN, save_ntf),
                                            pill("📨 ارسال آزمایشی", False, BLUE, test_ntf),
                                            ft.Text("رمزها فقط روی همین دستگاه می‌مانند.", size=8, color=DIM,
                                                    expand=True)])])))
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)

    def alert_add_block():
        if S.get("pa_sym"):
            return pa_form(S["pa_sym"])
        pa_q_tf.value = S.get("pa_q", "")
        ctrls, msg = _pa_rows()
        pa_row.controls = ctrls
        pa_msg.value = msg; pa_msg.visible = bool(msg)
        return ft.Column(spacing=8, controls=[pa_q_tf, pa_row, pa_msg])

    # ---------- search tab ----------
    def search_tab():
        q = (S.get("q2") or "").strip()
        grp = S.get("grp")
        res_mode = bool(q or grp)
        search2.value = S.get("q2", "")
        search2_col.visible = res_mode
        search2_body.visible = not res_mode
        if res_mode:
            search2_col.controls = _s2_rows()
        else:
            body = []
            if S.get("recent"):
                body.append(ft.Row(spacing=6, run_spacing=6, wrap=True, rtl=True, controls=[
                    ft.Text("اخیر:", size=10, color=TXT2)] +
                    [pill(r, False, ACC, lambda e, r=r: (ensure_stock(r), open_symbol(r))) for r in S["recent"][:8]]))
            body.append(sec_title("صنایع"))
            ig = []
            for gname in INDUSTRIES:
                ig.append(ft.Container(padding=10, border_radius=13, bgcolor=op(0.035, W),
                                       border=ft.Border.all(1, LINE),
                                       on_click=lambda e, g=gname: (S.update(grp=g, q2=""), setattr(search2, "value", ""), render()),
                                       content=ft.Column(spacing=4, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                                         controls=[
                                                             ft.Icon(IC.FACTORY, size=18, color=ACC),
                                                             ft.Text(gname, size=9, color=TXT, text_align=ft.TextAlign.CENTER,
                                                                     max_lines=1)])))
            body.append(ft.Row(spacing=7, run_spacing=7, wrap=True, rtl=True, controls=ig))
            search2_body.controls = body
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=[
            ft.Container(padding=4, border_radius=16, bgcolor=SURF, border=ft.Border.all(1, LINE), content=search2),
            search2_col, search2_body])

    # ---------- filter tab ----------
    def filter_tab():
        fl = [sec_title("فیلتر سهام", "فیلتر آماده یا دلخواه — نتیجه از دادهٔ زنده")]
        pre = []
        for k, label, pred in FPREDS:
            n = sum(1 for s in S["stocks"] if s.get("price") and is_main(s) and pred(s))
            on = k in S["filters"]
            pre.append(pill(f"{label} • {fa(n)}", on, ACC,
                            lambda e, k=k, label=label: (
                                S["filters"].symmetric_difference_update({k}),
                                S.update(order_rev=S["order_rev"] + 1),
                                toast(f"«{label}» {'فعال' if k in S['filters'] else 'خاموش'} شد"),
                                render())))
        fl.append(ft.Row(spacing=6, run_spacing=6, wrap=True, rtl=True, controls=pre))
        fvol_tf = ft.TextField(value=str(S.get("fvol") or 2.0), width=64, border_radius=10, filled=True,
                               fill_color=SURF, border_color=LINE, text_size=12, color=TXT, content_padding=8,
                               keyboard_type=ft.KeyboardType.NUMBER)
        def apply_fvol(_):
            try: S["fvol"] = max(0.5, float(pnum(fvol_tf.value) or "2"))
            except ValueError: S["fvol"] = 2.0
            render()
        fl.append(ft.Row(rtl=True, spacing=6, controls=[
            ft.Text("آستانهٔ حجم (× میانگین ۳۰ روز):", size=10, color=TXT2, expand=True),
            fvol_tf, pill("اعمال", True, ACC, apply_fvol)]))
        preds = [p for k, _l, p in FPREDS if k in S["filters"]]
        active = bool(S["filters"] or S.get("fconds"))
        res = [s for s in S["stocks"] if s.get("price") and is_main(s) and all(p(s) for p in preds)
               and (adv.filter_match(s) if (adv and S.get("fconds")) else True)] if active else []
        if active:
            fl.append(ft.Row(rtl=True, spacing=6, controls=[
                ft.Container(width=3, height=16, border_radius=2, bgcolor=ACC),
                ft.Text("نتیجهٔ فیلتر", size=14, color=TXT, weight=ft.FontWeight.BOLD, expand=True),
                chip(fa(len(res)) + " نماد", ACC)]))
            if not res:
                fl.append(ft.Container(padding=14, border_radius=13, bgcolor=SURF, border=ft.Border.all(1, LINE),
                                       content=ft.Text("نمادی با این ترکیب پیدا نشد. فیلترها را کمتر یا ساده‌تر کن.",
                                                       size=11, color=TXT2)))
            else:
                res_sorted = sorted(res, key=lambda z: (z.get("value_b") or 0), reverse=True)
                for s2 in res_sorted[:60]:
                    rv = s2.get("value_b") or 0
                    fl.append(stock_row(s2, f"{norm_fa(s2.get('name') or '')} • ارزش {dec(rv / 10.0, 1)} همت • "
                                              f"حجم {dec(ratio(s2), 1)}×"))
        else:
            fl.append(ft.Container(padding=14, border_radius=14, bgcolor=SURF, border=ft.Border.all(1, LINE),
                                   content=ft.Row(rtl=True, spacing=8, controls=[
                                       ft.Icon(IC.FILTER_ALT, size=18, color=ACC),
                                       ft.Text("یکی از فیلترهای بالا را بزن یا پایین‌تر شرط دلخواه بساز؛ نتیجه همان‌جا نمایش داده می‌شود.",
                                               size=10, color=TXT2, expand=True)])))
        if adv:
            try: fl += adv.filter_ui()
            except Exception: pass
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=fl)

    # ---------- more ----------
    def more_view():
        def card(title, sub, icn, col, click):
            return ft.Container(width=170, padding=13, border_radius=16, bgcolor=SURF,
                                border=ft.Border.all(1, LINE), on_click=click,
                                content=ft.Column(spacing=6, controls=[
                                    ft.Container(width=34, height=34, border_radius=11, bgcolor=op(0.12, col),
                                                 alignment=ft.Alignment(0, 0), content=ft.Icon(icn, size=19, color=col)),
                                    ft.Text(title, size=12, color=TXT, weight=ft.FontWeight.BOLD, max_lines=1),
                                    ft.Text(sub, size=8, color=TXT2, max_lines=1)]))
        def go(i):
            return lambda e: (S.update(tab=i, sym_view=None, audit=False), render())
        caps = S.get("caps") or {}
        out = [ft.Row(rtl=True, spacing=8, controls=[
                    ft.Container(width=42, height=42, border_radius=13, gradient=ft.LinearGradient(
                        begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1), colors=[ACC, BLUE]),
                        alignment=ft.Alignment(0, 0), content=ft.Text("ب", size=19, color=BG, weight=ft.FontWeight.BOLD)),
                    ft.Column(expand=True, spacing=0, controls=[
                        ft.Text("BourseView", size=17, color=TXT, weight=ft.FontWeight.BOLD),
                        ft.Text(f"پلن {caps.get('name', 'پلاتینیوم')} • دادهٔ واقعی TSETMC", size=9, color=TXT2)])]),
               sec_title("بخش‌ها"),
               ft.Row(rtl=True, spacing=8, wrap=True, run_spacing=8, controls=[
                   card("نقشهٔ بازار", "نمای حبابی صنایع", IC.MAP, ACC, lambda e: (S.update(tab=0, sym_view=None, map_on=True), render())),
                   card("فیلتر هوشمند", "ترکیب شرط‌ها", IC.FILTER_ALT, BLUE, go(6)),
                   card("پرتفوی", "سود و زیان سهام", IC.WORK, GREEN, go(7)),
                   card("اخبار", "RSS و بولتن", IC.NEWSPAPER, GOLD, go(3))]),
               ft.Row(rtl=True, spacing=8, wrap=True, run_spacing=8, controls=[
                   card("جستجو و صنایع", "همهٔ نمادها", IC.SEARCH, ACC, go(4)),
                   card("اختیار معامله", "زنجیره و یونانی‌ها", IC.SHOW_CHART, GOLD, go(10)),
                   card("رمز ارز", "دلاری و ریالی", IC.CURRENCY_BITCOIN, ORANGE, go(11)),
                   card("صنایع", "رتبه‌بندی صنایع", IC.FACTORY, GREEN, go(12))]),
               ft.Row(rtl=True, spacing=8, wrap=True, run_spacing=8, controls=[
                   card("تولید و فروش", "گزارش‌های کدال", IC.ASSESSMENT, GOLD, go(13)),
                   card("هشدارها", "قوانین و پایش", IC.NOTIFICATIONS_ACTIVE, ORANGE, go(8))]),
               sec_title("ابزارها"),
               ft.Row(rtl=True, spacing=6, run_spacing=6, wrap=True, controls=[
                   pill("پلن‌ها", bool(S.get("plan_open")), GOLD, lambda e: (S.update(plan_open=not S.get("plan_open")), render())),
                   pill("تست اتصال 🩺", bool(S.get("diag_open")), BLUE, lambda e: (S.update(diag_open=not S.get("diag_open")), render())),
                   pill("واردات داده", S.get("imp"), BLUE, lambda e: (S.update(imp=not S.get("imp")), render())),
                   pill("پایش خودکار: روشن" if S.get("live") else "پایش خودکار: خاموش", bool(S.get("live")), GREEN, toggle_live),
                   pill("🔄 به‌روزرسانی", False, ORANGE, refresh)]),
               ft.Text("همهٔ قیمت‌ها و تاریخچه‌ها از TSETMC خوانده می‌شوند. هر جا داده کافی نباشد، «—» نمایش داده می‌شود؛ "
                       "هیچ عدد ساختگی ساخته نمی‌شود.", size=9, color=DIM)]
        return ft.Column(spacing=10, controls=out)

    # ---------- render machinery ----------
    _tc = {}
    def _sig(tab):
        caps = (S.get("caps") or {}).get("key")
        base = [tab, S.get("order_rev"), repr(S.get("lists")), repr(S.get("lorder")), repr(S.get("pins")),
                int(getattr(page, "width", 0) or 0), int(getattr(page, "height", 0) or 0),
                caps, S.get("src"), S.get("fetching"), S.get("srcerr"), S.get("live"), S.get("mtf"),
                len(S["stocks"]), S.get("sym_view"), S.get("fetching"), repr(S.get("pa_sym")),
                len(S.get("hb") or []), len(S.get("hfail") or [])]
        if tab == 0:
            base += [S.get("map_on"), S.get("map_layer"), S.get("fund_cat"), S.get("fund_sort"), len(S.get("ph") or {}), S.get("q"),
                     repr(S.get("qres")), S.get("qbusy"), S.get("idx_ts"), len(S.get("indexes") or []),
                     S.get("idx_err"), S.get("idx_busy"), len(S.get("idx_hist") or {})]
        elif tab == 1:
            _ch = {k: v for k, v in (S.get("chart") or {}).items()
                   if not str(k).startswith("_") and k != "visible_candles"}
            base += [repr(_ch), len(S.get("ph") or {}), len(S.get("adjust_ev") or {}),
                     len(S.get("hb") or []), len(S.get("hfail") or [])]
        elif tab == 2:
            g = S.get("gold") or {}
            base += [g.get("_ts"), S.get("gold_busy"), S.get("gold_err"), repr(S.get("gold_scn")),
                     repr(S.get("gold_form")), S.get("gold_fund_mode"), S.get("pg_rev"), id(g)]
        elif tab == 3:
            base += [S.get("news_busy"), S.get("news_err"), len(S.get("news") or []), S.get("news_ts"), S.get("news_mode")]
        elif tab == 4:
            base += [S.get("q2"), S.get("grp"), repr(S.get("recent")), S.get("sbusy")]
        elif tab == 5:
            base += [S.get("lactive"), S.get("sort"), S.get("desc"), S.get("wl_new"), S.get("wl_edit"),
                     S.get("wl_add"), S.get("wl_q"), S.get("edit_name"), S.get("pkbusy"),
                     len(S["lists"].get(S.get("lactive", ""), [])), repr(S.get("pa_sym")),
                     S.get("pa_op"), repr(S.get("notes"))]
        elif tab == 6:
            base += [repr(S.get("filters")), S.get("price"), S.get("fvol"), repr(S.get("fconds")),
                     S.get("fcomb"), S.get("ff"), S.get("fo"), S.get("fv"), S.get("f_ind"),
                     repr(S.get("saved_filters"))]
        elif tab == 7:
            base += [repr(S.get("pf_form")), S.get("pf_sym"), S.get("pf_rev")]
        elif tab == 8:
            base += [repr(S.get("rules")), len(S.get("alerts") or []), repr(S.get("notify_open")),
                     repr(S.get("notify")), len(S.get("palerts") or []), S.get("pa_sym"), S.get("pa_op"),
                     S.get("pa_q"), repr(S.get("pa_res")), repr(S.get("pa_state")), S.get("live"),
                     S.get("lastf")]
        elif tab == 9:
            base += [S.get("plan_open"), S.get("diag_open"), S.get("imp"), S.get("diag_busy"),
                     repr(S.get("diag_res")), S.get("live"), S.get("fetching"), S.get("caps")]
        elif tab == 10:
            base += [S.get("opt_busy"), id(S.get("opt")), S.get("opt_ua"), S.get("opt_exp"), S.get("opt_err")]
        elif tab == 11:
            base += [id(S.get("coins")), S.get("coin_sel"), S.get("coin_rial"),
                     repr(S.get("coin_hist"))[:3000], S.get("usd_irt")]
        elif tab == 12:
            base += [S.get("ind_sel")]
        elif tab == 13:
            base += [S.get("ps_sym"), S.get("ps_q"), repr(S.get("codal")), repr(S.get("codal_busy"))]
        return hash(tuple(str(x) for x in base))

    market_pill = ft.Container(padding=ft.Padding(9, 4, 9, 4), border_radius=999, bgcolor=op(0.04, W),
                               border=ft.Border.all(1, LINE))
    bell_box = ft.Container(padding=8, border_radius=12, bgcolor=op(0.045, W), border=ft.Border.all(1, LINE),
                            on_click=lambda e: (S.update(tab=8, sym_view=None, audit=False), render()))
    refresh_box = ft.Container(content=ft.Icon(IC.REFRESH, size=18, color=ACC), padding=8, border_radius=12,
                               bgcolor=op(0.045, W), border=ft.Border.all(1, LINE), on_click=refresh,
                               tooltip="به‌روزرسانی")
    nav = ft.Container(padding=ft.Padding(6, 6, 6, 6), border_radius=24, bgcolor=op(0.96, BG2),
                       border=ft.Border.all(1, op(0.9, LINE)),
                       shadow=[ft.BoxShadow(blur_radius=24, color="#66000000", offset=ft.Offset(0, 8))])
    content = ft.Container(expand=True)
    forms_box = ft.Column(spacing=8, visible=False)
    toast_box = ft.Container(visible=False, opacity=0, animate_opacity=200, padding=11,
                             border_radius=14, bgcolor=op(0.96, BG3), border=ft.Border.all(1, LINE))
    NAV = [(0, "بازار", IC.PIE_CHART), (1, "نمودار", IC.SHOW_CHART), (5, "دیده‌بان", IC.STAR),
           (2, "طلا", IC.SAVINGS), (9, "بیشتر", IC.GRID_VIEW)]
    def build_nav():
        ctrls = []
        for i, lab, icn in NAV:
            act = ((S["tab"] == i) or (i == 9 and S["tab"] in (3, 4, 6, 7, 8, 9, 10, 11, 12, 13))) \
                and not S.get("sym_view")
            ctrls.append(ft.Container(expand=True, padding=ft.Padding(2, 6, 2, 6), border_radius=16,
                                      bgcolor=op(0.12, ACC) if act else None,
                                      border=ft.Border.all(1, op(0.30, ACC)) if act else None,
                                      alignment=ft.Alignment(0, 0), on_click=lambda e, i=i:
                                      (S.update(tab=i, sym_view=None, audit=False, map_on=False), render()),
                                      content=ft.Column(spacing=1, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                                        controls=[
                                                            ft.Icon(icn, size=19, color=ACC if act else TXT2),
                                                            ft.Text(lab, size=8, color=ACC if act else TXT2,
                                                                    weight=ft.FontWeight.BOLD if act else None, max_lines=1)])))
        nav.content = ft.Row(spacing=4, rtl=True, controls=ctrls)

    adv = None
    def _render():
        sync_order()
        _full = bool(S["tab"] == 1 and (S.get("chart") or {}).get("full") and not S.get("sym_view"))
        try:
            if _full:
                header.visible = False; nav.visible = False; forms_box.visible = False; toast_box.visible = False
                inner.spacing = 0
                root.padding = ft.Padding(6, 6, 6, 6)
            else:
                header.visible = True; nav.visible = True; inner.spacing = 8
                root.padding = ft.Padding(11, 9, 11, 4)
        except Exception:
            pass
        ms, mc = market()
        market_pill.content = ft.Row(spacing=5, controls=[
            ft.Container(width=6, height=6, border_radius=99, bgcolor=mc),
            ft.Text(f"{ms} • {WD[datetime.now(TZT).weekday()]} {now_t()}", size=9, color=TXT2)])
        na = len(S.get("alerts") or [])
        badge = ft.Container(width=15, height=15, border_radius=99, bgcolor=ORANGE, alignment=ft.Alignment(0, 0),
                             offset=ft.Offset(9, -8), content=ft.Text(fa(na), size=8, color=BG,
                                                                      weight=ft.FontWeight.BOLD), visible=na > 0)
        bell_box.content = ft.Stack(clip_behavior=ft.ClipBehavior.NONE, controls=[
            ft.Icon(IC.NOTIFICATIONS_NONE, size=19, color=GOLD if na else TXT2), badge])
        build_nav()
        fb = []
        if S.get("imp"): fb.append(imp_form)
        if adv:
            try:
                if S.get("plan_open"):
                    _ps = adv.plan_sheet()
                    if getattr(_ps, "visible", True): fb.append(_ps)
                if S.get("diag_open"):
                    _dg = adv.diag_sheet()
                    if getattr(_dg, "visible", True): fb.append(_dg)
            except Exception:
                pass
        forms_box.visible = bool(fb); forms_box.controls = fb
        _tab = S["tab"]; _sgv = _sig(_tab)
        hit = _tc.get(_tab)
        if hit and hit[0] == _sgv:
            scr = hit[1]
        else:
            if S.get("sym_view"):
                scr = sym_page()
            elif adv and S.get("map_on") and _tab == 0:
                try:
                    scr = ft.Column(expand=True, spacing=8, controls=[
                        ft.Row(rtl=True, controls=[pill("→ بازگشت", False, TXT2,
                                                        lambda e: (S.update(map_on=False), render()))]),
                        adv.map_bar(), adv.map_view()])
                except Exception:
                    scr = home_view()
            elif _tab == 0:
                scr = home_view()
            elif _tab == 1:
                scr = ft.Column(expand=True, spacing=8, controls=[adv.chart_tab() if adv else
                                                                   ft.Text("ماژول نمودار بارگذاری نشد", size=12, color=RED)])
            elif _tab == 2:
                scr = ft.Column(expand=True, spacing=8, controls=[adv.gold_tab()])
            elif _tab == 5:
                scr = watchlist_view()
            elif _tab == 3:
                scr = ft.Column(expand=True, spacing=8, controls=[adv.news_view()])
            elif _tab == 4:
                scr = search_tab()
            elif _tab == 6:
                scr = filter_tab()
            elif _tab == 7:
                scr = ft.Column(expand=True, spacing=8, controls=[adv.portfolio_view()])
            elif _tab == 8:
                scr = alerts_view()
            elif _tab == 9:
                scr = ft.ListView(expand=True, spacing=10, padding=ft.Padding(2, 2, 2, 6), controls=[more_view()])
            elif _tab in (10, 11, 12, 13) and adv:
                back = ft.Row(rtl=True, controls=[pill("→ بازگشت به منو", False, TXT2,
                                                       lambda e: (S.update(tab=9), render()))])
                body = (adv.option_view() if _tab == 10 else adv.crypto_view() if _tab == 11 else
                        adv.industry_view() if _tab == 12 else adv.prodsale_view())
                if isinstance(body, ft.ListView):
                    body.controls = [back] + list(body.controls); scr = body
                else:
                    scr = ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6),
                                      controls=[back] + list(body))
            else:
                scr = home_view()
            _tc[_tab] = (_sgv, scr)
        if content.content is not scr:
            content.content = scr
        if S.get("toast"):
            tr = [ft.Text(S["toast"], size=12, color=TXT, expand=True)]
            if S.get("undo"):
                tr.append(pill("↩ بازگردانی", True, GOLD, lambda e: do_undo()))
            toast_box.content = ft.Row(rtl=True, controls=tr)
            toast_box.visible = True; toast_box.opacity = 1
        else:
            toast_box.opacity = 0; toast_box.visible = False
        page.update()

    def do_undo():
        S["toast"] = None; S["undo"] = None; render()

    _MAIN_THREAD = threading.current_thread()
    try:
        _LOOP = asyncio.get_running_loop()
    except Exception:
        _LOOP = None
    _rlk = threading.RLock(); _pending = [False]
    def _render_safe():
        try:
            _render()
        except Exception as ex:
            import traceback
            tb = traceback.format_exc()
            try: Path("data/crash.log").write_text(tb, encoding="utf-8")
            except Exception: pass
            content.content = ft.ListView(padding=10, spacing=8, controls=[
                ft.Text("⚠ خطای نمایش — جزئیات در data/crash.log", size=12, color=RED, weight=ft.FontWeight.BOLD),
                ft.Text(str(ex), size=11, color=RED),
                ft.Text(tb[-1600:], size=9, color=TXT2)])
            try: page.update()
            except Exception: pass
    def _later():
        with _rlk:
            if not _pending[0]: return
            _pending[0] = False
        _render_safe()
    def render():
        if threading.current_thread() is _MAIN_THREAD or _LOOP is None:
            with _rlk: _pending[0] = False
            _render_safe()
            return
        with _rlk:
            if _pending[0]: return
            _pending[0] = True
        try:
            _LOOP.call_soon_threadsafe(lambda: _LOOP.call_later(0.1, _later))
        except Exception:
            _later()

    if ADV:
        try:
            adv = ADV.Advanced(dict(S=S, page=page, render=render, toast=toast, persist=persist,
                                    TS=TS, RF=None, fa=fa, money=money, dec=dec, op=op, pill=pill, chip=chip,
                                    sec_title=sec_title, stat=stat, _ic=_ic, IC=IC, BB=BB, SURF=SURF, LINE=LINE,
                                    TXT=TXT, TXT2=TXT2, DIM=DIM, CARD=CARD, BG=BG, GREEN=GREEN, ORANGE=ORANGE, RED=RED, GOLD=GOLD,
                                    BLUE=BLUE, ACC=ACC, W=W, chg=chg, is_main=is_main, ratio=ratio,
                                    real_ret=real_ret, GRP=GRP, INDUSTRIES=INDUSTRIES,
                                    ensure_hist=ensure_hist, ensure_quote=ensure_quote,
                                    blank_stock=blank_stock, refresh_crypto=refresh_crypto,
                                    match_symbols=match_symbols, ensure_stock=ensure_stock,
                                    jfmt=jfmt, pnum=pnum, is_fund=is_fund, fund_cat=fund_cat,
                                    GOLD_FUND_SYMS=GOLD_FUND_SYMS, SILVER_FUND_SYMS=SILVER_FUND_SYMS))
        except Exception as _ex:
            try: Path("data/crash.log").write_text("adv init: " + repr(_ex), encoding="utf-8")
            except Exception: pass
            adv = None

    logo = ft.Container(width=36, height=36, border_radius=12, alignment=ft.Alignment(0, 0),
                        gradient=ft.LinearGradient(begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1),
                                                    colors=[ACC, BLUE]),
                        shadow=[ft.BoxShadow(blur_radius=14, color=op(0.25, ACC), offset=ft.Offset(0, 4))],
                        content=ft.Text("ب", size=18, color=BG, weight=ft.FontWeight.BOLD))
    header = ft.Row(rtl=True, spacing=8, controls=[
        logo,
        ft.Column(expand=True, spacing=1, controls=[
            ft.Text("BourseView", size=16, color=TXT, weight=ft.FontWeight.BOLD, max_lines=1),
            market_pill]),
        bell_box, refresh_box])
    inner = ft.Column(expand=True, spacing=8, controls=[header, forms_box, content, toast_box, nav])
    root = ft.Container(expand=True, padding=ft.Padding(11, 9, 11, 4),
                        gradient=ft.LinearGradient(begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1),
                                                    colors=["#080D17", "#0C1524", "#0A111E"]),
                        content=ft.Row(expand=True, alignment=ft.MainAxisAlignment.CENTER,
                                       vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                                       controls=[ft.Container(expand=True, content=inner)]))
    page.add(root)

    for _x in S["lists"].values():
        for _m in _x:
            if not find_stock(_m): S["stocks"].append(blank_stock(_m))
    try:
        if TS:
            S["histp"] = json.loads(TS.HIST.read_text())
    except Exception:
        pass
    try:
        if TS and TS.PH.exists():
            S["ph"] = json.loads(TS.PH.read_text())
            for st in S["stocks"]:
                h = S["ph"].get(st["sym"])
                if h:
                    vs = [q2[2] for q2 in h[-30:] if len(q2) > 2 and q2[2] > 0]
                    if vs: st["avg"] = round(sum(vs) / len(vs) / 1e6, 2)
    except Exception:
        pass
    try:
        if TS:
            _cr, _cts = TS.cached()
            if _cr:
                apply_rows(_cr); S["lastf"] = _cts; S["src"] = "live"
    except Exception:
        pass
    if any(a.get("on", True) for a in S.get("palerts") or []) or any(S["rules"].values()):
        S["live"] = True
    threading.Thread(target=hist_job, daemon=True).start()
    threading.Thread(target=indexes_job, daemon=True).start()
    threading.Thread(target=_crypto, daemon=True).start()
    threading.Thread(target=lambda: do_fetch(silent=True), daemon=True).start()
    if S["live"]:
        threading.Thread(target=live_loop, daemon=True).start()
    def _retry_loop():
        while True:
            time.sleep(45)
            try:
                if S["src"] != "live" or S.get("srcerr"): do_fetch(silent=True)
                if not S.get("indexes"): indexes_job()
                if TS and not S.get("hjob") and len(S.get("ph") or {}) < len(S["stocks"]):
                    threading.Thread(target=hist_job, daemon=True).start()
            except Exception:
                pass
    threading.Thread(target=_retry_loop, daemon=True).start()
    render()

ft.run(main, view=ft.AppView.WEB_BROWSER, host=os.environ.get("BV_HOST", "0.0.0.0"),
       port=int(os.environ.get("BV_PORT", "8551")), no_cdn=True)
