# رمزارز: قیمت دلاری (CoinGecko با پشتیبان بایننس) + قیمت ریالی (نرخ دلار tgju / والکس)
import time
import httpx

HDR = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/130 Mobile Safari/537.36",
       "Accept": "application/json, text/plain, */*"}
COINS = [
    ("bitcoin", "بیت‌کوین", "BTC"), ("ethereum", "اتریوم", "ETH"),
    ("tether", "تتر", "USDT"), ("binancecoin", "بایننس‌کوین", "BNB"),
    ("solana", "سولانا", "SOL"), ("ripple", "ریپل", "XRP"),
    ("dogecoin", "دوج‌کوین", "DOGE"), ("tron", "ترون", "TRX"),
    ("toncoin", "تون‌کوین", "TON"), ("cardano", "کاردانو", "ADA"),
]
_CACHE = dict(ts=0, coins={}, usd_irt=0)


def _cg_markets(timeout=12):
    ids = ",".join(c[0] for c in COINS)
    url = ("https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&ids=" + ids +
           "&price_change_percentage=24h,7d")
    with httpx.Client(headers=HDR, timeout=timeout, verify=False) as c:
        r = c.get(url); r.raise_for_status()
        return r.json()


def _binance(timeout=10):
    out = {}
    with httpx.Client(headers=HDR, timeout=timeout, verify=False) as c:
        for cid, name, sym in COINS:
            if sym == "USDT":
                continue
            try:
                b = c.get(f"https://api.binance.com/api/v3/ticker/24hr?symbol={sym}USDT").json()
                out[cid] = dict(id=cid, name=name, sym=sym, usd=float(b["lastPrice"]),
                                pct=float(b["priceChangePercent"]), pct7=None)
            except Exception:
                continue
    return out


def fetch_usd_irt(timeout=10):
    """نرخ دلار (ریال): tgju سپس والکس."""
    try:
        with httpx.Client(headers=HDR, timeout=timeout, verify=False) as c:
            d = c.get("https://api.tgju.org/v1/market/indicator/summary-table-data/price_dollar_rl").json()
            row = (d.get("data") or [None])[0]
            if row:
                v = float(str(row[0]).replace(",", ""))
                if v > 0:
                    return v
    except Exception:
        pass
    try:
        with httpx.Client(headers=HDR, timeout=timeout, verify=False) as c:
            w = c.get("https://api.wallex.ir/v1/markets").json()
            sym = (w.get("result") or {}).get("symbols", {}).get("USDTTMN") or \
                  (w.get("result") or {}).get("symbols", {}).get("USDTIRT")
            if sym:
                v = float((sym.get("stats") or {}).get("lastPrice") or 0)
                if v > 0:
                    return v * (10 if v < 100000 else 1)
    except Exception:
        pass
    return 0.0


def fetch_coins(force=False, timeout=12):
    """خروجی: (coins dict, usd_irt). کش ۳۰ ثانیه‌ای."""
    if not force and time.time() - _CACHE["ts"] < 30 and _CACHE["coins"]:
        return _CACHE["coins"], _CACHE["usd_irt"]
    coins = {}
    try:
        for it in _cg_markets(timeout):
            coins[it["id"]] = dict(id=it["id"], name=next((n for i, n, s in COINS if i == it["id"]), it["id"]),
                                   sym=(it.get("symbol") or "").upper(), usd=float(it.get("current_price") or 0),
                                   pct=float(it.get("price_change_percentage_24h") or 0),
                                   pct7=it.get("price_change_percentage_7d_in_currency"))
    except Exception:
        try:
            coins = _binance(timeout)
        except Exception:
            coins = {}
    usd_irt = fetch_usd_irt(timeout)
    for c in coins.values():
        c["rial"] = round(c["usd"] * usd_irt) if usd_irt else 0
    _CACHE.update(ts=time.time(), coins=coins, usd_irt=usd_irt)
    return coins, usd_irt


_HIST = {}


def history(coin_id, days=30, timeout=12):
    """تاریخچهٔ قیمت دلاری (CoinGecko market_chart): list[(ts_sec, usd)]. کش ۱۰ دقیقه‌ای."""
    key = (coin_id, int(days))
    c = _HIST.get(key)
    if c and time.time() - c[0] < 600:
        return c[1]
    out = []
    try:
        url = (f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart"
               f"?vs_currency=usd&days={int(days)}")
        with httpx.Client(headers=HDR, timeout=timeout, verify=False) as cl:
            r = cl.get(url); r.raise_for_status()
            for ts, px in (r.json().get("prices") or []):
                out.append((int(ts // 1000), float(px)))
    except Exception:
        out = []
    _HIST[key] = (time.time(), out)
    return out
