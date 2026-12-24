# دادهٔ طلا/نقره/ارز از tgju + محاسبهٔ حباب سه‌گانه + محاسبه‌گر سناریو
import re
import time
import httpx
from . import analytics as AN

API = "https://api.tgju.org/v1/market/indicator/summary-table-data/"
HDR = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/130 Mobile Safari/537.36",
       "Accept": "application/json, text/plain, */*"}
# key: (برچسب، واحد، دسته)
KEYS = {
    "geram18": ("طلای ۱۸ عیار", "ریال/گرم", "gold"),
    "geram24": ("طلای ۲۴ عیار", "ریال/گرم", "gold"),
    "mesghal": ("مثقال طلا", "ریال", "gold"),
    "sekeb": ("سکه بهار آزادی", "ریال", "coin"),
    "sekee": ("سکه امامی", "ریال", "coin"),
    "nim": ("نیم سکه", "ریال", "coin"),
    "rob": ("ربع سکه", "ریال", "coin"),
    "gold_mini_size": ("سکه گرمی", "ریال", "coin"),
    "ons": ("انس جهانی طلا", "دلار/اونس", "global"),
    "silver_925": ("نقره ۹۲۵", "ریال/گرم", "silver"),
    "silver_999": ("نقره ۹۹۹", "ریال/گرم", "silver"),
    "price_dollar_rl": ("دلار آمریکا", "ریال", "fx"),
    "price_eur": ("یورو", "ریال", "fx"),
}
# وزن خالص سکه‌ها (گرم طلای ۲۴ عیار) برای ارزش ذاتی
COIN_PURITY_G = {"sekeb": 8.133 * 0.900, "sekee": 8.133 * 0.900,
                 "nim": 4.067 * 0.900, "rob": 2.034 * 0.900, "gold_mini_size": 1.0 * 0.900}
COIN_LABELS = {"sekeb": "سکه بهار آزادی", "sekee": "سکه امامی", "nim": "نیم سکه",
               "rob": "ربع سکه", "gold_mini_size": "سکه گرمی"}


def _num(s):
    try:
        t = re.sub(r"<[^>]*>", " ", str(s)).replace(",", "").replace("%", " ")
        m = re.search(r"-?\d+(?:\.\d+)?", t)
        return float(m.group()) if m else 0.0
    except Exception:
        return 0.0


def _get(key, timeout=12):
    """برگشت لیست ردیف‌ها از tgju؛ هر ردیف: [0]=قیمت، [4]=تغییر، [5]=درصد، [6]=تاریخ میلادی، [7]=شمسی."""
    with httpx.Client(headers=HDR, timeout=timeout, follow_redirects=True, verify=False) as c:
        r = c.get(API + key)
        r.raise_for_status()
        d = r.json()
    rows = d.get("data") or []
    out = []
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) < 8:
            continue
        out.append(dict(price=_num(row[0]), change=_num(row[4]), pct=_num(row[5]),
                        greg=str(row[6]).replace("/", ""), jalali=str(row[7])))
    return out


def fetch_all(keys=None, timeout=10):
    """قیمت لحظه‌ای همهٔ شاخص‌های طلا/نقره/ارز. خروجی dict key→{label,unit,cat,price,change,pct,jalali,ts}."""
    keys = keys or list(KEYS)
    out = {}
    with httpx.Client(headers=HDR, timeout=timeout, follow_redirects=True, verify=False) as c:
        for k in keys:
            try:
                r = c.get(API + k)
                r.raise_for_status()
                rows = r.json().get("data") or []
                row = rows[0] if rows else None
                if not row:
                    continue
                lab, unit, cat = KEYS.get(k, (k, "", "other"))
                out[k] = dict(key=k, label=lab, unit=unit, cat=cat, price=_num(row[0]),
                              change=_num(row[4]), pct=_num(row[5]),
                              greg=str(row[6]).replace("/", ""),
                              jalali=str(row[7]), ts=int(time.time()))
            except Exception:
                continue
    return out


def fetch_history(key, days=60, timeout=12):
    """تاریخچهٔ روزانه: [(greg_yyyymmdd, price), ...] از قدیم به جدید."""
    try:
        rows = _get(key, timeout)
    except Exception:
        return []
    out = []
    for r in rows[:days]:
        if r["price"] > 0 and len(r["greg"]) == 8:
            out.append((r["greg"], r["price"]))
    out.sort(key=lambda x: x[0])
    return out


def compute(live, h_gram=None, h_ons=None, h_usd=None):
    """محاسبهٔ ارزش ذاتی و حباب سه‌گانه.
    - حباب اسمی (٪): (بازار − ارزش ذاتی) ÷ ارزش ذاتی؛ ارزش ذاتی از انس جهانی × دلار آزاد
    - حباب ذاتی (ریال): فاصلهٔ مطلق بازار با ارزش ذاتی
    - حباب واقعی (٪): حباب اسمی منهای میانگین حباب ۳۰ روز اخیر (تاریخچهٔ tgju)"""
    res = dict(ok=False, items={}, coins={}, bubble_history=[])
    g = live.get("geram18"); ons = live.get("ons"); usd = live.get("price_dollar_rl")
    if not (g and ons and usd and ons["price"] > 0 and usd["price"] > 0):
        return res
    res["ok"] = True
    res["usd"] = usd["price"]
    res["ons"] = ons["price"]

    def bubb(market, intr):
        return dict(market=market, intrinsic=round(intr), gap=round(market - intr),
                    pct=AN.bubble(market, intr))

    gram = bubb(g["price"], AN.gold_intrinsic(ons["price"], usd["price"], 0.75))
    res["gram"] = gram
    g24 = live.get("geram24")
    if g24:
        res["gram24"] = bubb(g24["price"], AN.gold_intrinsic(ons["price"], usd["price"], 1.0))
    for k, pg in COIN_PURITY_G.items():
        c = live.get(k)
        if not c:
            continue
        intr = AN.gold_intrinsic(ons["price"], usd["price"], 1.0) * pg
        res["coins"][k] = dict(label=COIN_LABELS.get(k, k), **bubb(c["price"], intr))

    # تاریخچهٔ حباب اسمی گرم ۱۸ و سکه
    hist = []
    if h_gram and h_ons and h_usd:
        ons_d = dict(h_ons); usd_d = dict(h_usd)
        for d, px in h_gram:
            if d in ons_d and d in usd_d and px > 0:
                intr = AN.gold_intrinsic(ons_d[d], usd_d[d], 0.75)
                hist.append((d, AN.bubble(px, intr)))
    res["bubble_history"] = hist
    if hist:
        last30 = [p for _, p in hist[-30:]]
        avg30 = sum(last30) / len(last30)
        res["avg30"] = round(avg30, 2)
        res["gram"]["pct_real"] = round(gram["pct"] - avg30, 2)
        for k, c in res["coins"].items():
            if k == "sekeb" or k == "sekee":
                # میانگین حباب سکه از تاریخچهٔ موجود محاسبه نمی‌شود؛ حباب واقعی = اسمی − میانگین گرم
                c["pct_real"] = round(c["pct"] - avg30, 2)
    return res


def load_all(days=90):
    """دریافت کامل: قیمت‌ها + تاریخچه‌ها + محاسبهٔ حباب."""
    live = fetch_all()
    h_gram = fetch_history("geram18", days)
    h_ons = fetch_history("ons", days)
    h_usd = fetch_history("price_dollar_rl", days)
    res = compute(live, h_gram, h_ons, h_usd)
    res["live"] = live
    res["hist"] = dict(gram=h_gram, ons=h_ons, usd=h_usd)
    return res
