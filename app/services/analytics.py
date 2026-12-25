# موتور تحلیل: فرمول‌های گزارش + اندیکاتورها + تعدیل قیمت + کندل + بلک-شولز (یونانی‌ها)
import math
from datetime import datetime, timezone

# ================= فرمول‌های الزامی گزارش =================


def buyer_power(bi_v, bi_c, si_v, si_c):
    """قدرت خریدار حقیقی = (حجم خرید÷تعداد خرید) ÷ (حجم فروش÷تعداد فروش)."""
    try:
        if not (bi_c and si_c and si_v):
            return 0.0
        a = float(bi_v) / float(bi_c)
        b = float(si_v) / float(si_c)
        if b <= 0:
            return 0.0
        return round(a / b, 3)
    except Exception:
        return 0.0


def smart_money(power, legal_net):
    """ورود پول هوشمند: قدرت خریدار ≥ ۲ همراه با خروج حقوقی (legal_net منفی = خروج حقوقی)."""
    return bool(power and power >= 2 and legal_net is not None and legal_net < 0)


def suspicious_volume(vol, avg30, k=3.0):
    """حجم مشکوک: حجم امروز ≥ ۳ × میانگین حجم ۳۰ روز."""
    try:
        return bool(avg30 and avg30 > 0 and vol >= k * avg30)
    except Exception:
        return False


def order_pressure(bid_vol, ask_vol):
    """فشار عرضه/تقاضا = (حجم خرید − حجم فروش) ÷ (حجم خرید + حجم فروش) در بازهٔ −۱ تا ۱."""
    try:
        b, a = float(bid_vol or 0), float(ask_vol or 0)
        if b + a <= 0:
            return 0.0
        return round((b - a) / (b + a), 3)
    except Exception:
        return 0.0


def period_return(end, start):
    """بازدهی بازه = (پایان − شروع) ÷ شروع."""
    try:
        if not start:
            return None
        return round((end / start - 1.0) * 100.0, 2)
    except Exception:
        return None


# ================= حباب طلا =================
OUNCE_GRAMS = 31.1034768


def gold_intrinsic(ounce_usd, usd_irt, purity=0.75):
    """ارزش ذاتی هر گرم طلا (ریال) بر پایهٔ انس جهانی و دلار آزاد. purity 0.75 = عیار ۱۸."""
    try:
        return ounce_usd * usd_irt / OUNCE_GRAMS * purity
    except Exception:
        return 0.0


def coin_intrinsic(ounce_usd, usd_irt, weight_g=8.133, purity=0.900):
    """ارزش ذاتی سکه بر پایهٔ طلای خالص به‌کاررفته."""
    try:
        return gold_intrinsic(ounce_usd, usd_irt, 1.0) * weight_g * purity
    except Exception:
        return 0.0


def bubble(market_price, intrinsic):
    """حباب = (قیمت بازار − NAV یا ارزش ذاتی) ÷ NAV."""
    try:
        if not intrinsic or intrinsic <= 0:
            return 0.0
        return round((market_price - intrinsic) / intrinsic * 100.0, 2)
    except Exception:
        return 0.0


def scenario_price(base_market, intrinsic_now, usd_change_pct=0.0, ounce_change_pct=0.0):
    """محاسبه‌گر سناریو: قیمت جدید با حفظ همان حباب فعلی."""
    intr_new = intrinsic_now * (1 + usd_change_pct / 100.0) * (1 + ounce_change_pct / 100.0)
    if not intrinsic_now:
        return 0.0, 0.0
    ratio = base_market / intrinsic_now
    return round(intr_new), round(intr_new * ratio)


# ================= سری کندل و تعدیل =================


def to_candles(rows):
    """تبدیل ردیف‌های تاریخچهٔ TSETMC به کندل استاندارد.
    ردیف کوتاه: [date, close, vol] یا بلند: [date, close, vol, open, high, low, last, value, trades]."""
    out = []
    for r in rows or []:
        try:
            d = int(r[0]); cl = float(r[1]); vol = float(r[2] or 0)
            op = float(r[3]) if len(r) > 3 and r[3] else cl
            hi = float(r[4]) if len(r) > 4 and r[4] else max(op, cl)
            lo = float(r[5]) if len(r) > 5 and r[5] else min(op, cl)
            last = float(r[6]) if len(r) > 6 and r[6] else cl
            val = float(r[7]) if len(r) > 7 and r[7] else 0.0
            tr = float(r[8]) if len(r) > 8 and r[8] else 0.0
            if cl <= 0 or len(str(d)) != 8:
                continue
            out.append(dict(d=d, o=op or cl, h=max(hi, op or cl, cl),
                            l=min(lo, op or cl, cl), c=cl, v=vol, last=last,
                            val=val, trades=tr))
        except Exception:
            continue
    out.sort(key=lambda x: x["d"])
    return out


def merge_adjust_events(price_adjust=None, share_changes=None, window_days=7):
    """ادغام رویدادهای تعدیل: GetPriceAdjustList (سود نقدی/سایر) + GetInstrumentShareChange (افزایش سرمایه).
    تکراری‌های ۷ روزه حذف می‌شوند تا ضریب دوبار اعمال نشود.
    خروجی: dict با کلیدهای cash، split، total؛ هر کدام [(dEven, ratio), ...] مرتب."""
    cash, split = {}, {}
    for a in price_adjust or []:
        try:
            d = int(a.get("dEven")); adj = float(a.get("pClosing") or 0); raw = float(a.get("pClosingNotAdjusted") or 0)
            if d and adj > 0 and raw > 0:
                cash[d] = cash.get(d, 1.0) * (adj / raw)
        except Exception:
            continue
    ts_dates = sorted(cash)
    seen = set()
    for s in share_changes or []:
        try:
            d = int(s.get("dEven")); old = float(s.get("numberOfShareOld") or 0); new = float(s.get("numberOfShareNew") or 0)
            if not d or old <= 0 or new <= 0:
                continue
            key = (d, old, new)
            if key in seen:
                continue
            seen.add(key)
            if any(abs(d - t) <= window_days for t in ts_dates):
                continue  # همین رویداد در لیست تعدیل TSETMC هست
            split[d] = split.get(d, 1.0) * (old / new)
        except Exception:
            continue
    total = dict(cash)
    for d, r in split.items():
        total[d] = total.get(d, 1.0) * r
    return dict(cash=sorted(cash.items()), split=sorted(split.items()),
                total=sorted(total.items()))


ADJUST_METHODS = [
    ("none_close", "بدون تعدیل (پایانی)"),
    ("none_last", "بدون تعدیل (آخرین)"),
    ("total_close", "عملکردی (پایانی)"),
    ("total_last", "عملکردی (آخرین)"),
    ("forward", "آینده‌نگر"),
    ("split", "فقط افزایش سرمایه"),
]


def _factor_for(events, d):
    """ضریب تعدیل گذشته‌نگر برای تاریخ d: ضرب نسبت رویدادهای بعد از d."""
    f = 1.0
    for ev_d, ratio in events or []:
        if ev_d > d:
            f *= ratio
    return f


def adjust_candles(candles, events=None, method="none_close"):
    """اعمال ۶ روش تعدیل. events خروجی merge_adjust_events است (یا لیست ساده).
    - none_close/none_last: بدون تعدیل
    - total_close/total_last: تعدیل عملکردی گذشته‌نگر (کل بازده)
    - forward: آینده‌نگر؛ قیمت‌های بعد از رویداد تقسیم می‌شوند تا اولین قیمت ثابت بماند
    - split: فقط افزایش سرمایه"""
    if isinstance(events, dict):
        ev = events.get("total" if method in ("total_close", "total_last", "forward") else
                        "split" if method == "split" else "cash", [])
    else:
        ev = events or []
    candles = candles or []
    out = []
    base = None
    for c in candles:
        x = dict(c)
        if method in ("total_close", "total_last", "split"):
            f = _factor_for(ev, c["d"])
            for k in ("o", "h", "l", "c", "last"):
                x[k] = round(c[k] * f, 4)
        elif method == "forward":
            # ضریب آینده‌نگر: نسبت به قدیمی‌ترین تاریخ (اولین کندل)
            if base is None:
                base = _factor_for(ev, c["d"])
            f = _factor_for(ev, c["d"]) / base if base else 1.0
            for k in ("o", "h", "l", "c", "last"):
                x[k] = round(c[k] * f, 4)
        out.append(x)
    return out


def _last_price(c):
    return c.get("last") if c.get("last") else c["c"]


def resample(candles, tf):
    """تبدیل کندل روزانه به تایم‌فریم بالاتر.
    tf: 1d روزانه | 1w هفتگی | 1M ماهانه | 3M سه‌ماهه | 1y سالانه | 2y | 3y | 4y"""
    if tf in ("1d", None, "") or not candles:
        return list(candles)
    out = []
    try:
        y0 = int(str(candles[0]["d"])[:4])
    except Exception:
        y0 = 0
    for c in candles:
        d = str(c["d"])
        try:
            y, m = int(d[:4]), int(d[4:6])
        except Exception:
            continue
        if tf == "1w":
            key = datetime(y, m, int(d[6:8])).isocalendar()[:2]
        elif tf == "1M":
            key = (y, m)
        elif tf == "3M":
            key = (y, (m - 1) // 3 + 1)
        elif tf in ("1y", "2y", "3y", "4y"):
            span = int(tf[0])
            key = ((y - y0) // span,)
        else:
            key = (d,)
        if out and out[-1]["_k"] == key:
            g = out[-1]
            g["h"] = max(g["h"], c["h"]); g["l"] = min(g["l"], c["l"])
            g["c"] = c["c"]; g["last"] = c["last"]; g["d"] = c["d"]
            g["v"] += c["v"]; g["val"] += c.get("val", 0.0); g["trades"] += c.get("trades", 0.0)
            # تاریخ شروع بازه را نگه می‌داریم تا برچسب محور درست باشد؛ تاریخ پایان آخرین روز است
            g["d0"] = g.get("d0", g["d"])
        else:
            g = dict(c); g["_k"] = key; g["d0"] = c["d"]
            out.append(g)
    for g in out:
        g.pop("_k", None)
    return out


def aggregate_ticks(ticks, minutes):
    """ساخت کندل میان‌روز از اسنپ‌شات‌های (ts، قیمت، حجم تجمعی روز).
    هر سطل = دقیقهٔ گردشده. حجم هر کندل = اختلاف حجم تجمعی."""
    if not ticks:
        return []
    step = max(1, int(minutes)) * 60
    out = []
    prev_vol = None
    for ts, price, vol in ticks:
        bucket = ts - (ts % step)
        if out and out[-1]["_b"] == bucket:
            g = out[-1]
            g["h"] = max(g["h"], price); g["l"] = min(g["l"], price); g["c"] = price
            g["last"] = price
            if vol >= g["_pv"]:
                g["v"] += vol - g["_pv"]
            g["_pv"] = max(g["_pv"], vol)
        else:
            dv = (vol - prev_vol) if (prev_vol is not None and vol >= prev_vol) else vol
            out.append(dict(_b=bucket, _pv=vol, d=int(datetime.fromtimestamp(bucket, timezone.utc).strftime("%Y%m%d%H%M")),
                            o=price, h=price, l=price, c=price, last=price, v=max(0.0, dv), val=0.0, trades=0.0))
        prev_vol = vol
    for g in out:
        g.pop("_b", None); g.pop("_pv", None)
    return out


# ================= اندیکاتورها =================


def sma(vals, n=20):
    out = []
    s = 0.0
    for i, v in enumerate(vals):
        s += v
        if i >= n:
            s -= vals[i - n]
        out.append(s / n if i >= n - 1 else None)
    return out


def ema(vals, n=12):
    out, k, prev = [], 2.0 / (n + 1), None
    for i, v in enumerate(vals):
        if i == n - 1:
            prev = sum(vals[:n]) / n
        elif i >= n:
            prev = v * k + prev * (1 - k)
        out.append(round(prev, 4) if prev is not None else None)
    return out


def rsi_series(vals, n=14):
    out = [None] * len(vals)
    if len(vals) < n + 1:
        return out
    g = l = 0.0
    for i in range(1, n + 1):
        d = vals[i] - vals[i - 1]
        g += max(d, 0.0); l += max(-d, 0.0)
    ag, al = g / n, l / n
    out[n] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    for i in range(n + 1, len(vals)):
        d = vals[i] - vals[i - 1]
        ag = (ag * (n - 1) + max(d, 0.0)) / n
        al = (al * (n - 1) + max(-d, 0.0)) / n
        out[i] = 100.0 if al == 0 else round(100 - 100 / (1 + ag / al), 2)
    return out


def macd_series(vals, fast=12, slow=26, sig=9):
    ef, es = ema(vals, fast), ema(vals, slow)
    line = [None] * len(vals)
    for i in range(len(vals)):
        if ef[i] is not None and es[i] is not None:
            line[i] = round(ef[i] - es[i], 4)
    valid = [(i, v) for i, v in enumerate(line) if v is not None]
    signal = [None] * len(vals)
    if valid:
        sv = ema([v for _, v in valid], sig)
        for (i, _), v in zip(valid, sv):
            signal[i] = v
    return line, signal


def bollinger(vals, n=20, k=2.0):
    mid = sma(vals, n)
    up, lo = [None] * len(vals), [None] * len(vals)
    for i in range(n - 1, len(vals)):
        win = vals[i - n + 1:i + 1]
        m = sum(win) / n
        sd = math.sqrt(sum((x - m) ** 2 for x in win) / n)
        up[i] = round(m + k * sd, 4); lo[i] = round(m - k * sd, 4)
    return up, mid, lo


def atr_series(candles, n=14):
    trs = []
    for i, c in enumerate(candles):
        if i == 0:
            trs.append(c["h"] - c["l"])
        else:
            pc = candles[i - 1]["c"]
            trs.append(max(c["h"] - c["l"], abs(c["h"] - pc), abs(c["l"] - pc)))
    out = [None] * len(trs)
    if len(trs) >= n:
        a = sum(trs[:n]) / n
        out[n - 1] = round(a, 4)
        for i in range(n, len(trs)):
            a = (a * (n - 1) + trs[i]) / n
            out[i] = round(a, 4)
    return out


def stoch_series(candles, n=14):
    k = [None] * len(candles)
    for i in range(n - 1, len(candles)):
        win = candles[i - n + 1:i + 1]
        hh = max(x["h"] for x in win); ll = min(x["l"] for x in win)
        k[i] = round((candles[i]["c"] - ll) / (hh - ll) * 100, 2) if hh > ll else 50.0
    d = [None] * len(k)
    for i in range(n, len(k)):
        vals = [x for x in k[i - 2:i + 1] if x is not None]
        if vals:
            d[i] = round(sum(vals) / len(vals), 2)
    return k, d


def obv_series(candles):
    out, v = [], 0.0
    for i, c in enumerate(candles):
        if i:
            v += c["v"] if c["c"] >= candles[i - 1]["c"] else -c["v"]
        out.append(v)
    return out


def vwap_series(candles):
    out, pv, vv = [], 0.0, 0.0
    for c in candles:
        tp = (c["h"] + c["l"] + c["c"]) / 3
        pv += tp * c["v"]; vv += c["v"]
        out.append(round(pv / vv, 4) if vv else c["c"])
    return out


def williams_r(candles, n=14):
    out = [None] * len(candles)
    for i in range(n - 1, len(candles)):
        win = candles[i - n + 1:i + 1]
        hh = max(x["h"] for x in win); ll = min(x["l"] for x in win)
        out[i] = round((hh - candles[i]["c"]) / (hh - ll) * -100, 2) if hh > ll else -50.0
    return out


def cci_series(candles, n=20):
    tp = [(c["h"] + c["l"] + c["c"]) / 3 for c in candles]
    out = [None] * len(candles)
    for i in range(n - 1, len(candles)):
        win = tp[i - n + 1:i + 1]
        m = sum(win) / n
        md = sum(abs(x - m) for x in win) / n
        out[i] = round((tp[i] - m) / (0.015 * md), 2) if md else 0.0
    return out


def mfi_series(candles, n=14):
    tp = [(c["h"] + c["l"] + c["c"]) / 3 for c in candles]
    pos, neg = [0.0] * len(candles), [0.0] * len(candles)
    for i in range(1, len(candles)):
        flow = tp[i] * candles[i]["v"]
        if tp[i] > tp[i - 1]:
            pos[i] = flow
        elif tp[i] < tp[i - 1]:
            neg[i] = flow
    out = [None] * len(candles)
    for i in range(n, len(candles)):
        p = sum(pos[i - n + 1:i + 1]); q = sum(neg[i - n + 1:i + 1])
        out[i] = round(100.0 if q == 0 else 100 - 100 / (1 + p / q), 2)
    return out


def roc_series(vals, n=12):
    out = [None] * len(vals)
    for i in range(n, len(vals)):
        base = vals[i - n]
        out[i] = round((vals[i] - base) / base * 100, 3) if base else None
    return out


def mom_series(vals, n=10):
    out = [None] * len(vals)
    for i in range(n, len(vals)):
        out[i] = round(vals[i] - vals[i - n], 4)
    return out


def trix_series(vals, n=15):
    def ema_list(v, k):
        e = []
        for i, x in enumerate(v):
            e.append(x if i == 0 else e[-1] + (x - e[-1]) * 2 / (k + 1))
        return e
    e1, e2, e3 = ema_list(vals, n), ema_list(ema_list(vals, n), n), None
    e1 = ema_list(vals, n); e2 = ema_list(e1, n); e3 = ema_list(e2, n)
    out = [None] * len(vals)
    for i in range(1, len(vals)):
        out[i] = round((e3[i] - e3[i - 1]) / e3[i - 1] * 100, 4) if e3[i - 1] else None
    return out


def adx_series(candles, n=14):
    plus, minus, trs = [], [], []
    for i, c in enumerate(candles):
        if i == 0:
            plus.append(0.0); minus.append(0.0); trs.append(c["h"] - c["l"]); continue
        p = candles[i - 1]
        up = c["h"] - p["h"]; dn = p["l"] - c["l"]
        plus.append(up if (up > dn and up > 0) else 0.0)
        minus.append(dn if (dn > up and dn > 0) else 0.0)
        trs.append(max(c["h"] - c["l"], abs(c["h"] - p["c"]), abs(c["l"] - p["c"])))
    out_p, out_m, out_a = [None] * len(candles), [None] * len(candles), [None] * len(candles)
    dx_vals = []
    for i in range(n, len(candles)):
        tr = sum(trs[i - n + 1:i + 1])
        if tr <= 0:
            continue
        pd = sum(plus[i - n + 1:i + 1]) / tr * 100
        md = sum(minus[i - n + 1:i + 1]) / tr * 100
        out_p[i] = round(pd, 2); out_m[i] = round(md, 2)
        dx = abs(pd - md) / (pd + md) * 100 if (pd + md) else 0.0
        dx_vals.append((i, dx))
    if dx_vals:
        a = sum(v for _, v in dx_vals[:n]) / n
        out_a[dx_vals[0][0]] = round(a, 2)
        for idx, v in dx_vals[n:]:
            a = (a * (n - 1) + v) / n
            out_a[idx] = round(a, 2)
    return out_a, out_p, out_m


def donchian(candles, n=20):
    up, lo, mid = [None] * len(candles), [None] * len(candles), [None] * len(candles)
    for i in range(n - 1, len(candles)):
        win = candles[i - n + 1:i + 1]
        u = max(x["h"] for x in win); d = min(x["l"] for x in win)
        up[i] = u; lo[i] = d; mid[i] = round((u + d) / 2, 4)
    return up, mid, lo


INDICATORS = {
    # name: (label, kind, free_allowed)
    "sma20": ("SMA 20", "overlay", True),
    "ema12": ("EMA 12", "overlay", True),
    "ema26": ("EMA 26", "overlay", True),
    "bb": ("بولینگر 20,2", "overlay", False),
    "vwap": ("VWAP", "overlay", False),
    "rsi": ("RSI 14", "panel", True),
    "macd": ("MACD 12,26,9", "panel", False),
    "atr": ("ATR 14", "panel", False),
    "stoch": ("استوکاستیک 14", "panel", False),
    "obv": ("OBV", "panel", False),
    "sma50": ("SMA 50", "overlay", False),
    "ema50": ("EMA 50", "overlay", False),
    "donchian": ("دانچیان 20", "overlay", False),
    "wpr": ("ویلیامز %R", "panel", False),
    "cci": ("CCI 20", "panel", False),
    "mfi": ("MFI 14", "panel", False),
    "roc": ("ROC 12", "panel", False),
    "mom": ("مومنتوم 10", "panel", False),
    "trix": ("TRIX 15", "panel", False),
    "adx": ("ADX 14", "panel", False),
}


def compute_indicator(name, candles):
    """خروجی: dict(lines=[(label, values, color_key)], kind=overlay|panel)"""
    cl = [c["c"] for c in candles]
    if name == "sma20":
        return dict(kind="overlay", lines=[("SMA20", sma(cl, 20), "gold")])
    if name == "ema12":
        return dict(kind="overlay", lines=[("EMA12", ema(cl, 12), "blue")])
    if name == "ema26":
        return dict(kind="overlay", lines=[("EMA26", ema(cl, 26), "orange")])
    if name == "bb":
        u, m, l = bollinger(cl, 20, 2)
        return dict(kind="overlay", lines=[("BB+", u, "purple"), ("BB-", l, "purple"), ("BB", m, "gray")])
    if name == "vwap":
        return dict(kind="overlay", lines=[("VWAP", vwap_series(candles), "gold")])
    if name == "rsi":
        return dict(kind="panel", lines=[("RSI", rsi_series(cl), "purple")])
    if name == "macd":
        line, sig = macd_series(cl)
        return dict(kind="panel", lines=[("MACD", line, "blue"), ("Signal", sig, "orange")])
    if name == "atr":
        return dict(kind="panel", lines=[("ATR", atr_series(candles), "orange")])
    if name == "stoch":
        k, d = stoch_series(candles)
        return dict(kind="panel", lines=[("K", k, "blue"), ("D", d, "orange")])
    if name == "obv":
        return dict(kind="panel", lines=[("OBV", obv_series(candles), "gold")])
    if name == "sma50":
        return dict(kind="overlay", lines=[("SMA50", sma(cl, 50), "gold")])
    if name == "ema50":
        return dict(kind="overlay", lines=[("EMA50", ema(cl, 50), "blue")])
    if name == "donchian":
        u, m, l = donchian(candles, 20)
        return dict(kind="overlay", lines=[("DC+", u, "purple"), ("DC-", l, "purple"), ("DC", m, "gray")])
    if name == "wpr":
        return dict(kind="panel", lines=[("W%R", williams_r(candles), "purple")])
    if name == "cci":
        return dict(kind="panel", lines=[("CCI", cci_series(candles), "blue")])
    if name == "mfi":
        return dict(kind="panel", lines=[("MFI", mfi_series(candles), "gold")])
    if name == "roc":
        return dict(kind="panel", lines=[("ROC", roc_series(cl, 12), "orange")])
    if name == "mom":
        return dict(kind="panel", lines=[("MOM", mom_series(cl, 10), "blue")])
    if name == "trix":
        return dict(kind="panel", lines=[("TRIX", trix_series(cl, 15), "purple")])
    if name == "adx":
        a, p, m = adx_series(candles, 14)
        return dict(kind="panel", lines=[("ADX", a, "gold"), ("+DI", p, "green"), ("-DI", m, "red")])
    return dict(kind="overlay", lines=[])


# ================= بلک-شولز (اختیار معامله) =================


def _ncdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _npdf(x):
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def bs_price(S, K, T, r, sigma, kind="call"):
    if S <= 0 or K <= 0 or T <= 0 or sigma <= 0:
        return max(0.0, S - K) if kind == "call" else max(0.0, K - S)
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    if kind == "call":
        return S * _ncdf(d1) - K * math.exp(-r * T) * _ncdf(d2)
    return K * math.exp(-r * T) * _ncdf(-d2) - S * _ncdf(-d1)


def implied_vol(price, S, K, T, r=0.0, kind="call"):
    if not price or price <= 0 or S <= 0 or K <= 0 or T <= 0:
        return None
    lo, hi = 0.01, 4.0
    if bs_price(S, K, T, r, hi, kind) < price:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        if bs_price(S, K, T, r, mid, kind) > price:
            hi = mid
        else:
            lo = mid
    return round((lo + hi) / 2, 4)


def greeks(S, K, T, r, sigma, kind="call"):
    if S <= 0 or K <= 0 or T <= 0 or sigma <= 0:
        return dict(delta=0.0, gamma=0.0, theta=0.0, vega=0.0)
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    delta = _ncdf(d1) if kind == "call" else _ncdf(d1) - 1
    gamma = _npdf(d1) / (S * sigma * math.sqrt(T))
    vega = S * _npdf(d1) * math.sqrt(T) / 100.0
    theta = (-S * _npdf(d1) * sigma / (2 * math.sqrt(T))
             - r * K * math.exp(-r * T) * (_ncdf(d2) if kind == "call" else _ncdf(-d2))) / 365.0
    return dict(delta=round(delta, 3), gamma=round(gamma, 5),
                theta=round(theta, 1), vega=round(vega, 1))
