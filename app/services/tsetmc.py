# klient کامل TSETMC v7 — CDN رسمی + پشتیبان old + تاریخچه + جستجو + رمز ارز
import json, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import httpx
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = DATA / "cache.json"; HIST = DATA / "history.json"
PH = DATA / "price_hist.json"; DIAG = DATA / "diag.txt"; RAW = DATA / "raw_response.txt"
CDN = "https://cdn.tsetmc.com/api"
OLD_EPS = ["https://old.tsetmc.com/tsev2/data/MarketWatchPlus.aspx?h=0",
           "http://old.tsetmc.com/tsev2/data/MarketWatchPlus.aspx?h=0"]
HDR = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 "
                     "(KHTML, like Gecko) Chrome/130.0 Mobile Safari/537.36",
       "Accept": "application/json, text/plain, */*",
       "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
       "Referer": "https://main.tsetmc.com/", "Origin": "https://main.tsetmc.com"}
def _num(x):
    try: return float(str(x).strip().replace(",", ""))
    except Exception: return 0.0
def _fa_ok(t):
    return bool(t) and len(t) <= 8 and any("\u0600" <= c <= "\u06FF" for c in t)
def _main_ok(sym):
    return (_fa_ok(sym)
            and not any(ch.isdigit() or (ch.isascii() and ch.isalpha()) for ch in sym)
            and not sym.endswith("ح"))
def _get(url, timeout=25):
    with httpx.Client(headers=HDR, timeout=timeout,
                      follow_redirects=True, verify=False) as c:
        r = c.get(url); r.raise_for_status(); return r.json()
def fetch_clienttype(timeout=25):
    d = _get(CDN + "/ClientType/GetClientTypeAll", timeout)
    items = d.get("clientTypeAllDto") or d.get("clientTypeAll") or []
    out = []
    for it in items:
        out.append(dict(code=str(it.get("insCode") or ""),
            bi_v=_num(it.get("buy_I_Volume")), si_v=_num(it.get("sell_I_Volume")),
            bn_v=_num(it.get("buy_N_Volume")), sn_v=_num(it.get("sell_N_Volume")),
            bi_c=_num(it.get("buy_CountI")), si_c=_num(it.get("sell_CountI")),
            bn_c=_num(it.get("buy_CountN")), sn_c=_num(it.get("sell_CountN"))))
    return out
def fetch_market(timeout=25):
    DATA.mkdir(parents=True, exist_ok=True)
    diag = []
    try:
        d = _get(CDN + "/ClosingPrice/GetMarketWatch?market=0&withBestLimits=false"
                       "&hEven=0&RefID=0", timeout)
        items = d.get("marketwatch") or d.get("marketWatch") or []
        diag.append(f"cdn watch {len(items)}")
        rows = []
        for it in items:
            sym = (it.get("lVal18AFC") or "").strip()
            if not _main_ok(sym): continue
            close = _num(it.get("pClosing")); last = _num(it.get("pDrCotVal")) or close
            yest = _num(it.get("priceYesterday")) or close
            if close <= 0: continue
            vol = _num(it.get("qTotTran5J")); val = _num(it.get("zTotTran"))
            pmax = _num(it.get("pMax") or it.get("priceMax"))
            pmin = _num(it.get("pMin") or it.get("priceMin"))
            q = "buy" if (pmax and last >= pmax) else ("sell" if (pmin and last <= pmin) else None)
            rows.append(dict(sym=sym, name=(it.get("lVal30") or sym).strip(),
                price=close, last=last,
                d=round((close/yest-1)*100, 2) if yest else 0.0,
                last_d=round((last/yest-1)*100, 2) if yest else 0.0,
                vol=round(vol/1e6, 2), value_b=round(val/1e9, 2),
                sector=(it.get("lSecVal") or "").strip(),
                code=str(it.get("insCode") or ""), q=q,
                shares=_num(it.get("qTotCap"))))
        if len(rows) >= 50:
            try:
                ct = fetch_clienttype(timeout)
                by = {c["code"]: c for c in ct}
                for r in rows:
                    c = by.get(r["code"])
                    if c: r.update(c)
                diag.append(f"clienttype {len(ct)}")
            except Exception as e:
                diag.append(f"clienttype ERR {type(e).__name__}")
            DIAG.write_text("\n".join(diag), encoding="utf-8")
            return _finalize(rows)
        diag.append(f"cdn rows {len(rows)} (<50)")
    except Exception as e:
        diag.append(f"cdn ERR {type(e).__name__}: {e}")
    with httpx.Client(headers=HDR, timeout=30,
                      follow_redirects=True, verify=False) as c:
        for u in OLD_EPS:
            try:
                r = c.get(u)
                diag.append(f"old {r.status_code} {len(r.text)}B")
                if r.status_code == 200 and r.text.strip():
                    RAW.write_text(r.text[:30000], encoding="utf-8")
                    rows = _rows(r.text)
                    diag.append(f"old parsed {len(rows)}")
                    if len(rows) >= 50:
                        DIAG.write_text("\n".join(diag), encoding="utf-8")
                        return _finalize(rows)
            except Exception as e:
                diag.append(f"old ERR {type(e).__name__}")
    DIAG.write_text("\n".join(diag), encoding="utf-8")
    raise RuntimeError("no valid data — data/diag.txt")
def fetch_history(code, count=400, timeout=20):
    out = []
    try:
        d = _get(CDN + f"/ClosingPrice/GetClosingPriceDailyList/{code}/{count}", timeout)
        for it in (d.get("closingPriceDaily") or []):
            de = str(it.get("dEven") or ""); cl = _num(it.get("pClosing"))
            vo = _num(it.get("qTotTran5J"))
            if len(de) == 8 and 1 <= cl <= 10_000_000 and vo >= 0: out.append([de, cl, vo])
    except Exception:
        try:
            with httpx.Client(headers=HDR, timeout=timeout,
                              follow_redirects=True, verify=False) as c:
                r = c.get("https://old.tsetmc.com/tsev2/data/InstTradeHistory.aspx"
                          f"?i={code}&Top={count}&A=0")
            for row in r.text.replace("\r", "").split(";"):
                f = row.split(",")
                if len(f) < 6: continue
                de = f[0].strip()
                cl = _num(f[4]) or _num(f[3])
                vo = _num(f[5]) if len(f) > 5 else 0
                if len(de) == 8 and 1 <= cl <= 10_000_000: out.append([de, cl, vo])
        except Exception:
            pass
    ded = {}
    for e in out: ded[e[0]] = e
    return [ded[k2] for k2 in sorted(ded)]
def fetch_histories(pairs, workers=6, on_progress=None):
    ph = {}
    if PH.exists():
        try: ph = json.loads(PH.read_text())
        except Exception: ph = {}
    todo = [(s2, c) for s2, c in pairs if c and s2 not in ph]
    done = 0
    def one(pair):
        s2, c = pair
        try: return s2, fetch_history(c)
        except Exception: return s2, None
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for s2, hist in ex.map(one, todo):
            done += 1
            if hist:
                ph[s2] = hist[-400:]
                if done % 25 == 0:
                    PH.write_text(json.dumps(ph, ensure_ascii=False))
                    if on_progress: on_progress(len(ph), len(todo))
    PH.write_text(json.dumps(ph, ensure_ascii=False))
    return ph
def fetch_search(q, timeout=15):
    try:
        d = _get(CDN + f"/Instrument/GetInstrumentSearch/{q}", timeout)
        items = d.get("instrumentSearch") or []
    except Exception:
        return []
    out = []
    for i in items:
        sym = (i.get("lVal18AFC") or "").strip()
        if not _main_ok(sym): continue
        out.append(dict(sym=sym, name=(i.get("lVal30") or sym).strip(),
                        code=str(i.get("insCode") or ""),
                        sector=(i.get("lSecVal") or "").strip()))
    return out
def fetch_crypto(timeout=15):
    out = {}
    try:
        d = _get("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum"
                 "&vs_currencies=usd&include_24hr_change=true", timeout)
        out = {"بیت‌کوین": (d["bitcoin"]["usd"], d["bitcoin"].get("usd_24h_change", 0)),
               "اتریوم": (d["ethereum"]["usd"], d["ethereum"].get("usd_24h_change", 0))}
    except Exception:
        try:
            with httpx.Client(headers=HDR, timeout=timeout, verify=False) as c:
                b = c.get("https://api.binance.com/api/v3/ticker/24hr?symbol=BTCUSDT").json()
                e2 = c.get("https://api.binance.com/api/v3/ticker/24hr?symbol=ETHUSDT").json()
            out = {"بیت‌کوین": (float(b["lastPrice"]), float(b["priceChangePercent"])),
                   "اتریوم": (float(e2["lastPrice"]), float(e2["priceChangePercent"]))}
        except Exception:
            pass
    return out
def _rows(text):
    t = text.replace("\r", "").strip()
    if t[:1] in "[{":
        try: d = json.loads(t)
        except Exception: return []
        items = d if isinstance(d, list) else (d.get("marketwatch") or d.get("data") or [])
        out = []
        for it in items:
            if not isinstance(it, dict): continue
            sym = (it.get("lVal18AFC") or it.get("symbol") or "").strip()
            if not _main_ok(sym): continue
            close = _num(it.get("pClosing") or it.get("price") or 0)
            if close <= 0: continue
            yest = _num(it.get("priceYesterday")) or close
            out.append(dict(sym=sym, name=(it.get("lVal30") or sym).strip(),
                price=close, last=_num(it.get("pDrCotVal")) or close,
                d=round((close/yest-1)*100, 2) if yest else 0.0,
                vol=round(_num(it.get("qTotTran5J") or it.get("vol") or 0)/1e6, 2),
                sector=(it.get("lSecVal") or "").strip(),
                code=str(it.get("insCode") or "")))
        return out
    best, bs = None, -1
    for rs in ["@", ";", "\n"]:
        chunks = t.split(rs)
        if len(chunks) < 5: continue
        for fs in [",", ";"]:
            if fs == rs: continue
            good = 0
            for c in chunks[:500]:
                f = c.split(fs)
                if len(f) < 10: continue
                if not any(_fa_ok(x.strip()) for x in f): continue
                nums = [_num(x) for x in f if x and all(ch in "0123456789.-" for ch in x)]
                if any(50 < v < 5_000_000 for v in nums): good += 1
            if good > bs: bs, best = good, (rs, fs)
    if not best: return []
    rs, fs = best
    out = []
    for r in t.split(rs):
        f = [x.strip() for x in r.split(fs)]
        if len(f) < 10: continue
        pers = [x for x in f if any("\u0600" <= c <= "\u06FF" for c in x)]
        sym = next((x for x in pers if _fa_ok(x)), None)
        if not sym or not _main_ok(sym): continue
        name = next((x for x in pers if x != sym and len(x) > 3), sym)
        nums = [_num(x) for x in f if x and all(ch in "0123456789.-" for ch in x)]
        price = next((v for v in nums if 50 < v < 5_000_000), 0)
        if not price: continue
        vol = next((v for v in nums if v > 10000), 0)
        d = next((v for v in nums if -7 <= v <= 7 and v not in (0, price)), 0)
        code = next((x for x in f if x.isdigit() and len(x) >= 10), "")
        out.append(dict(sym=sym, name=name, price=price, last=price, d=d,
                        vol=round(vol/1e6, 2), code=code))
    return out
def _finalize(rows):
    hist = {}
    if HIST.exists():
        try: hist = json.loads(HIST.read_text())
        except Exception: hist = {}
    day = time.strftime("%Y-%m-%d")
    for x in rows:
        h = hist.setdefault(x["sym"], {})
        h[day] = {"vol": x["vol"], "price": x["price"]}
        vals = [(v["vol"] if isinstance(v, dict) else v) for v in h.values()][-30:]
        vals = [v for v in vals if v > 0]
        x["avg"] = round(sum(vals)/len(vals), 2) if vals else x["vol"]
    HIST.write_text(json.dumps(hist, ensure_ascii=False))
    CACHE.write_text(json.dumps({"ts": time.time(), "rows": rows}, ensure_ascii=False))
    return rows
def cached():
    try:
        d = json.loads(CACHE.read_text())
        return d.get("rows") or [], d.get("ts", 0)
    except Exception:
        return [], 0
