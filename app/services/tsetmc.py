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
import threading as _th
_RL_LOCK = _th.Lock()
_RL_LAST = [0.0]
RL_MIN_INTERVAL = 0.12  # فاصلهٔ حداقل بین درخواست‌ها (rate-limit دوستانه)


def _get(url, timeout=25, retries=2, backoff=0.8):
    """GET با محدودکنندهٔ نرخ و تلاش مجدد (backoff) برای 429/5xx/خطای شبکه."""
    last = None
    for attempt in range(retries + 1):
        try:
            with _RL_LOCK:
                wait = RL_MIN_INTERVAL - (time.time() - _RL_LAST[0])
                if wait > 0:
                    time.sleep(wait)
                _RL_LAST[0] = time.time()
            with httpx.Client(headers=HDR, timeout=timeout,
                              follow_redirects=True, verify=False) as c:
                r = c.get(url)
                if r.status_code in (429, 500, 502, 503, 504):
                    r.raise_for_status()
                r.raise_for_status()
                return r.json()
        except Exception as e:
            last = e
            if attempt < retries:
                time.sleep(backoff * (2 ** attempt))
    raise last
def fetch_clienttype(timeout=25):
    d = _get(CDN + "/ClientType/GetClientTypeAll", timeout)
    items = d.get("clientTypeAllDto") or d.get("clientType") or d.get("clientTypeAll") or []
    out = []
    for it in items:
        out.append(dict(code=str(it.get("insCode") or ""),
            bi_v=_num(it.get("buy_I_Volume")), si_v=_num(it.get("sell_I_Volume")),
            bn_v=_num(it.get("buy_N_Volume")), sn_v=_num(it.get("sell_N_Volume")),
            bi_c=_num(it.get("buy_CountI")), si_c=_num(it.get("sell_CountI")),
            bn_c=_num(it.get("buy_CountN")), sn_c=_num(it.get("sell_CountN"))))
    return out
_MARKET_Q = ("/ClosingPrice/GetMarketWatch?market=0&industrialGroup=&showTraded=false"
             "&withBestLimits=false&hEven=0&RefID=0" +
             "".join(f"&paperTypes%5B{i}%5D={i + 1}" for i in range(9)))


def _row_ok(sym, close, d, vol):
    """رد ردیف‌های نامعتبر (قیمت صفر، درصد جهش غیرممکن، حجم منفی)."""
    if not _main_ok(sym) or close <= 0:
        return False
    try:
        return abs(float(d or 0)) <= 15 and 0 <= float(vol or 0) <= 2e11
    except Exception:
        return False


def fetch_market(timeout=25):
    DATA.mkdir(parents=True, exist_ok=True)
    diag = []
    try:
        d = _get(CDN + _MARKET_Q, timeout)
        items = d.get("marketwatch") or d.get("marketWatch") or []
        diag.append(f"cdn watch {len(items)}")
        rows = []
        for it in items:
            sym = (it.get("lVal18AFC") or "").strip()
            if not _main_ok(sym): continue
            close = _num(it.get("pClosing")); last = _num(it.get("pDrCotVal")) or close
            yest = _num(it.get("priceYesterday")) or close
            if close <= 0: continue
            vol = _num(it.get("qTotTran5J")); val = _num(it.get("qTotCap"))
            dd = round((close / yest - 1) * 100, 2) if yest else 0.0
            if abs(dd) > 15 or vol < 0 or vol > 2e11: continue
            pmax = _num(it.get("pMax") or it.get("priceMax"))
            pmin = _num(it.get("pMin") or it.get("priceMin"))
            q = "buy" if (pmax and last >= pmax) else ("sell" if (pmin and last <= pmin) else None)
            rows.append(dict(sym=sym, name=(it.get("lVal30") or sym).strip(),
                price=close, last=last,
                d=dd,
                last_d=round((last/yest-1)*100, 2) if yest else 0.0,
                vol=round(vol/1e6, 2), value_b=round(val/1e9, 2),
                sector=(it.get("lSecVal") or "").strip(),
                code=str(it.get("insCode") or ""), q=q,
                trades=_num(it.get("zTotTran")),
                mflow=_num(it.get("flow")), yval=_num(it.get("yVal")),
                nav=_num(it.get("pRedTran")), oi=_num(it.get("buyOP")),
                eps=_num(it.get("eps")), pe=_num(it.get("pe")),
                base_vol=_num(it.get("baseVol")),
                open=_num(it.get("priceFirst")), high=pmax, low=pmin))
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
            tot_val = sum((r.get("value_b") or 0) for r in rows)
            if tot_val < 50:
                # بازار بسته/تعطیل: CDN حجم و ارزش روز را صفر می‌دهد؛
                # از MarketWatchPlus (old) آخرین روز معاملاتی را بیاور و روی ردیف‌ها بگذار.
                diag.append(f"tot_val {tot_val:.1f} -> old merge")
                try:
                    with httpx.Client(headers=HDR, timeout=18, follow_redirects=True, verify=False) as oc:
                        for ou in OLD_EPS:
                            try:
                                orr = oc.get(ou)
                                if orr.status_code != 200 or not orr.text.strip():
                                    continue
                                old_rows = _rows(orr.text)
                                diag.append(f"old merge rows {len(old_rows)}")
                                if len(old_rows) < 50:
                                    continue
                                byo = {x["sym"]: x for x in old_rows}
                                merged = 0
                                for r in rows:
                                    o = byo.get(r["sym"])
                                    if not o or (o.get("price") or 0) <= 0:
                                        continue
                                    if not ((o.get("value_b") or 0) > 0 or (o.get("vol") or 0) > 0 or (o.get("d") or 0) != 0):
                                        continue
                                    r.update(price=o["price"], last=o.get("last") or o["price"],
                                             d=o.get("d") or 0, last_d=o.get("last_d", o.get("d") or 0),
                                             vol=o.get("vol") or 0, value_b=o.get("value_b") or 0,
                                             trades=o.get("trades") or r.get("trades") or 0, q=o.get("q"),
                                             eps=o.get("eps") or r.get("eps") or 0,
                                             base_vol=o.get("base_vol") or r.get("base_vol") or 0,
                                             open=o.get("open") or r.get("open") or 0,
                                             high=o.get("high") or r.get("high") or 0,
                                             low=o.get("low") or r.get("low") or 0)
                                    if not r.get("nav"):
                                        r["nav"] = o.get("nav") or 0
                                    merged += 1
                                diag.append(f"old merged {merged}")
                                if merged:
                                    break
                            except Exception as e:
                                diag.append(f"old merge ERR {type(e).__name__}")
                except Exception as e:
                    diag.append(f"old merge outer ERR {type(e).__name__}")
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
def _split_old_history(text):
    """پارس CSV قدیمی TSETMC (InstTradeHistory): ستون‌ها:
    date,pmax,pmin,pc,pl,pf,py,tval,tvol,tno — جداکنندهٔ ردیف ';' و ستون '@' (یا ',')."""
    out = []
    for row in (text or "").replace("\r", "").split(";"):
        f = row.split("@" if "@" in row else ",")
        if len(f) < 7:
            continue
        de = f[0].strip()
        hi, lo, cl, last, op = _num(f[1]), _num(f[2]), _num(f[3]), _num(f[4]), _num(f[5])
        if not (len(de) == 8 and 1 <= cl <= 10_000_000):
            continue
        vo = _num(f[8]) if len(f) > 8 else 0
        val = _num(f[7]) if len(f) > 7 else 0
        tr = _num(f[9]) if len(f) > 9 else 0
        out.append([de, cl, vo, op or cl, hi or max(op, cl), lo or min(op, cl), last or cl, val, tr])
    return out


def fetch_history(code, count=1200, timeout=20):
    """تاریخچهٔ روزانه با OHLC.
    ردیف: [date, close, vol, open, high, low, last, value, trades]
    (سه ستون اول برای سازگاری با نسخهٔ قبل حفظ شده است)"""
    out = []
    try:
        d = _get(CDN + f"/ClosingPrice/GetClosingPriceDailyList/{code}/{count}", timeout)
        for it in (d.get("closingPriceDaily") or []):
            de = str(it.get("dEven") or ""); cl = _num(it.get("pClosing"))
            vo = _num(it.get("qTotTran5J"))
            if not (len(de) == 8 and 1 <= cl <= 10_000_000 and vo >= 0):
                continue
            op = _num(it.get("priceFirst")) or cl
            hi = _num(it.get("priceMax")) or max(op, cl)
            lo = _num(it.get("priceMin")) or min(op, cl)
            out.append([de, cl, vo, op, hi, lo, _num(it.get("pDrCotVal")) or cl,
                        _num(it.get("qTotCap")), _num(it.get("zTotTran"))])
    except Exception:
        try:
            with httpx.Client(headers=HDR, timeout=timeout,
                              follow_redirects=True, verify=False) as c:
                r = c.get("https://old.tsetmc.com/tsev2/data/InstTradeHistory.aspx"
                          f"?i={code}&Top={count}&A=0")
            for row in _split_old_history(r.text):
                out.append(row)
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
    """جستجوی نماد در TSETMC. اگر نمایش با فاصله (مثل «کی بی سی») جواب نداد، بدون فاصله هم امتحان می‌شود."""
    from urllib.parse import quote
    q = (q or "").strip().replace("ك", "ک").replace("ي", "ی").replace("ى", "ی")
    if not q:
        return []
    tries = [q]
    nq = "".join(q.split())
    if nq != q:
        tries.append(nq)
    out, seen = [], set()
    for tq in tries:
        try:
            d = _get(CDN + f"/Instrument/GetInstrumentSearch/{quote(tq)}", timeout)
            items = d.get("instrumentSearch") or []
        except Exception:
            items = []
        for i in items:
            if not isinstance(i, dict):
                continue
            sym = (i.get("lVal18AFC") or "").strip()
            if not _main_ok(sym) or sym in seen:
                continue
            seen.add(sym)
            out.append(dict(sym=sym, name=(i.get("lVal30") or sym).strip(),
                            code=str(i.get("insCode") or ""),
                            sector=(i.get("lSecVal") or "").strip()))
        if out:
            break
    return out
def fetch_adjustments(code, timeout=20):
    """رویدادهای تعدیل: GetPriceAdjustList (سود نقدی/سایر) + GetInstrumentShareChange (افزایش سرمایه).
    خروجی dict(cash=[...], split=[...], total=[...]) — در خطا خالی برمی‌گردد."""
    pa, sc = [], []
    try:
        d = _get(CDN + f"/ClosingPrice/GetPriceAdjustList/{code}", timeout)
        pa = d.get("priceAdjust") or []
    except Exception:
        pass
    try:
        d = _get(CDN + f"/Instrument/GetInstrumentShareChange/{code}", timeout)
        sc = d.get("instrumentShareChange") or []
    except Exception:
        pass
    try:
        from . import analytics as AN
        return AN.merge_adjust_events(pa, sc)
    except Exception:
        return dict(cash=[], split=[], total=[])


def fetch_price_info(code, timeout=15):
    """GetClosingPriceInfo: اطلاعات پایه/بنیادی امروز نماد (EPS/PE و …)."""
    try:
        d = _get(CDN + f"/ClosingPrice/GetClosingPriceInfo/{code}", timeout)
        return d.get("closingPriceInfo") or {}
    except Exception:
        return {}


def fetch_best_limits(code, timeout=15):
    """عمق بازار ۵ سطحی: dict(bids=[(price,vol,count)], asks=[...])."""
    out = dict(bids=[], asks=[])
    try:
        d = _get(CDN + f"/BestLimits/{code}", timeout)
        for r in (d.get("bestLimits") or []):
            try:
                pd = _num(r.get("pd")); qd = _num(r.get("qd")); zd = _num(r.get("zd"))
                po = _num(r.get("po")); qo = _num(r.get("qo")); zo = _num(r.get("zo"))
                if pd > 0 or qd > 0:
                    out["bids"].append((pd, qd, zd))
                if po > 0 or qo > 0:
                    out["asks"].append((po, qo, zo))
            except Exception:
                continue
    except Exception:
        pass
    return out


def fetch_indexes(timeout=20):
    """شاخص‌های منتخب بورس و فرابورس از CDN رسمی.
    خروجی: list[dict(code, name, value, change, pct, high, low, t, market)]
    فیلدها: xDrNivJIdx004 مقدار، indexChange تغییر، xVarIdxJRfV درصد."""
    out = []
    for sel in (1, 2):
        try:
            d = _get(CDN + f"/Index/GetIndexB1LastAll/SelectedIndexes/{sel}", timeout)
        except Exception:
            continue
        for it in (d.get("indexB1") or []):
            try:
                v = _num(it.get("xDrNivJIdx004"))
                if v <= 0:
                    continue
                out.append(dict(code=str(it.get("insCode") or ""),
                    name=(it.get("lVal30") or "").strip(), value=v,
                    change=_num(it.get("indexChange")), pct=_num(it.get("xVarIdxJRfV")),
                    high=_num(it.get("xPhNivJIdx004")), low=_num(it.get("xPbNivJIdx004")),
                    t=_num(it.get("hEven")), market=sel))
            except Exception:
                continue
    return out


def fetch_index_history(code, timeout=20):
    """تاریخچهٔ روزانهٔ شاخص: [(date, value), ...]"""
    try:
        d = _get(CDN + f"/Index/GetIndexB2History/{code}", timeout)
        rows = d.get("indexB2") or []
    except Exception:
        return []
    out = []
    for r in rows:
        try:
            de = str(r.get("dEven") or "")
            # فیلد واقعی تاریخچهٔ شاخص: xNivInuClMresIbs (قیمت پایانی)
            v = _num(r.get("xNivInuClMresIbs")) or _num(r.get("xDrNivJIdx004"))
            if len(de) == 8 and v > 0:
                out.append((de, v))
        except Exception:
            continue
    out.sort()
    return out


def fetch_option_chain(market=0, timeout=20):
    """زنجیرهٔ اختیار معامله: هر ردیف = یک جفت کال/پوت.
    market: 0 هر دو، 1 بورس، 2 فرابورس."""
    try:
        d = _get(CDN + f"/Instrument/GetInstrumentOptionMarketWatch/{market}", timeout)
    except Exception:
        return []
    # کلید واقعی CDN: instrumentOptMarketWatch (فهرست) — نام‌های دیگر برای تحمل
    items = d if isinstance(d, list) else (d.get("instrumentOptMarketWatch") or d.get("optionMarketWatch") or d.get("data") or [])
    if not items and isinstance(d, dict):
        items = next((v for v in d.values() if isinstance(v, list)), [])
    out = []
    today = time.strftime("%Y%m%d")
    for it in items:
        if not isinstance(it, dict):
            continue
        try:
            end = str(it.get("endDate") or "")
            rem = it.get("remainedDay")
            if rem is None:
                try:
                    from datetime import datetime
                    rem = max(0, (datetime.strptime(end[:10].replace("-", ""), "%Y%m%d")
                                  - datetime.strptime(today, "%Y%m%d")).days) if len(end) >= 8 else 0
                except Exception:
                    rem = 0
            out.append(dict(
                ua=it.get("uaInsCode"), ua_sym=((it.get("lval30_UA") or it.get("lVal30_UA") or "")).strip(),
                ua_close=_num(it.get("pClosing_UA")), ua_last=_num(it.get("pDrCotVal_UA")) or _num(it.get("pClosing_UA")),
                ua_prev=_num(it.get("priceYesterday_UA")),
                strike=_num(it.get("strikePrice")),
                expiry=end, remained=int(_num(rem)),
                size=_num(it.get("contractSize")),
                call=dict(code=it.get("insCode_C"), sym=(it.get("lVal18AFC_C") or "").strip(),
                          name=(it.get("lVal30_C") or "").strip(), last=_num(it.get("pDrCotVal_C")),
                          close=_num(it.get("pClosing_C")), prev=_num(it.get("priceYesterday_C")),
                          vol=_num(it.get("qTotTran5J_C")), trades=_num(it.get("zTotTran_C")),
                          value=_num(it.get("qTotCap_C")), oi=_num(it.get("oP_C")),
                          bid=_num(it.get("pMeDem_C")), ask=_num(it.get("pMeOf_C"))),
                put=dict(code=it.get("insCode_P"), sym=(it.get("lVal18AFC_P") or "").strip(),
                         name=(it.get("lVal30_P") or "").strip(), last=_num(it.get("pDrCotVal_P")),
                         close=_num(it.get("pClosing_P")), prev=_num(it.get("priceYesterday_P")),
                         vol=_num(it.get("qTotTran5J_P")), trades=_num(it.get("zTotTran_P")),
                         value=_num(it.get("qTotCap_P")), oi=_num(it.get("oP_P")),
                         bid=_num(it.get("pMeDem_P")), ask=_num(it.get("pMeOf_P")))))
        except Exception:
            continue
    return out


def _codal_search(sym, letter_type=None, timeout=20):
    """جستجوی اطلاعیه‌ها در API عمومی کدال (search.codal.ir).
    خروجی: list[dict(title, date, link)]. در خطا خالی برمی‌گردد."""
    from urllib.parse import quote
    url = "https://search.codal.ir/api/search/v2/q?Symbol=" + quote(sym) + "&PageNumber=1&PageSize=50"
    if letter_type is not None:
        url += f"&LetterType={letter_type}"
    try:
        with httpx.Client(headers={**HDR, "Accept": "application/json"}, timeout=timeout,
                          follow_redirects=True, verify=False) as c:
            r = c.get(url)
            r.raise_for_status()
            d = r.json()
    except Exception:
        return []
    out = []
    for it in (d.get("Letters") or []):
        if not isinstance(it, dict):
            continue
        title = (it.get("Title") or "").strip()
        if not title:
            continue
        date = str(it.get("PublishDateTime") or it.get("SentDateTime") or "").strip()
        u = (it.get("Url") or "").strip()
        link = ("https://www.codal.ir" + u) if u.startswith("/") else u
        out.append(dict(title=title, date=date, link=link, letter_type=str(it.get("LetterType") or "")))
    return out


def fetch_codal(code, n=50, timeout=20, sym=""):
    """اطلاعیه‌های کدال یک نماد.
    ۱) API عمومی کدال (جستجو با نماد؛ شامل گزارش‌های ماهانه LetterType=58)
    ۲) پروکسی TSETMC (GetPreparedDataByInsCode) به‌عنوان پشتیبان.
    خروجی: list[dict(title, date, link)]."""
    if sym:
        out, seen = [], set()
        for lt in (None, 58):
            for it in _codal_search(sym, lt, timeout):
                k = (it.get("title"), it.get("date"))
                if k in seen:
                    continue
                seen.add(k)
                out.append(it)
        if out:
            return out
    try:
        d = _get(CDN + f"/Codal/GetPreparedDataByInsCode/{n}/{code}", timeout)
    except Exception:
        return []
    items = None
    if isinstance(d, dict):
        for k in ("preparedData", "codal", "data", "items"):
            if isinstance(d.get(k), list):
                items = d[k]; break
    if not isinstance(items, list):
        return []
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        g = it.get
        title = g("title") or g("lVal30") or g("reportTitle") or g("subject") or g("descriptions") or ""
        date = g("dEven") or g("date") or g("publishDate") or g("sentDate") or g("receiveDate") or ""
        link = g("link") or g("url") or g("attachmentUrl") or g("pdfLink") or g("attachment") or g("fileUrl") or ""
        out.append(dict(title=str(title).strip(), date=str(date).strip(), link=str(link).strip()))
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
_OLD_COLS = ["ins_code", "isin", "l18", "l30", "heven", "pf", "pc", "pl", "tno", "tvol", "tval",
             "pmin", "pmax", "py", "eps", "bvol", "visitcount", "flow", "cs", "tmax", "tmin", "z",
             "yval", "predtran", "buyop", "cgrvalcot"]


def _rows(text):
    """پارس دیده‌بان: JSON کدهای CDN یا متن قدیمی MarketWatchPlus.
    قالب قدیمی: بخش‌ها با '@' جدا می‌شوند و بخش سوم (inst_prices) ردیف‌ها با ';' و ستون‌ها با ','.
    ستون‌ها: ins_code, isin, l18(نماد), l30(نام), heven, pf(اولین), pc(پایانی), pl(آخرین),
    tno(تعداد), tvol(حجم), tval(ارزش), pmin, pmax, py(دیروز), ... (۲۳ یا ۲۶ ستون).
    هیچ عددی حدس زده نمی‌شود؛ ردیف ناخوانا یا نامعتبر کنار گذاشته می‌شود."""
    t = (text or "").replace("\r", "").strip()
    if not t:
        return []
    if t[:1] in "[{":
        try:
            d = json.loads(t)
        except Exception:
            return []
        items = d if isinstance(d, list) else (d.get("marketwatch") or d.get("data") or [])
        out = []
        for it in items:
            if not isinstance(it, dict):
                continue
            sym = (it.get("lVal18AFC") or it.get("symbol") or "").strip()
            close = _num(it.get("pClosing") or it.get("price") or 0)
            if close <= 0:
                continue
            yest = _num(it.get("priceYesterday")) or close
            dd = round((close / yest - 1) * 100, 2) if yest else 0.0
            vol_m = _num(it.get("qTotTran5J") or it.get("vol") or 0) / 1e6
            if not _row_ok(sym, close, dd, vol_m):
                continue
            out.append(dict(sym=sym, name=(it.get("lVal30") or sym).strip(), price=close,
                            last=_num(it.get("pDrCotVal")) or close, d=dd,
                            vol=round(vol_m, 2), value_b=round(_num(it.get("qTotCap")) / 1e9, 2),
                            sector=(it.get("lSecVal") or "").strip(),
                            code=str(it.get("insCode") or "")))
        return out
    parts = t.split("@")
    if len(parts) < 3:
        return []
    inst = parts[2].strip()
    if not inst:
        return []
    out = []
    for r in inst.split(";"):
        f = r.split(",")
        if len(f) < 14:
            continue
        d = dict(zip(_OLD_COLS, f))
        sym = (d.get("l18") or "").strip()
        close = _num(d.get("pc"))
        last = _num(d.get("pl")) or close
        yest = _num(d.get("py")) or close
        if close <= 0:
            continue
        dd = round((close / yest - 1) * 100, 2) if yest else 0.0
        vol_m = _num(d.get("tvol")) / 1e6
        if not _row_ok(sym, close, dd, vol_m):
            continue
        pmax = _num(d.get("pmax")); pmin = _num(d.get("pmin"))
        q = "buy" if (pmax and last >= pmax) else ("sell" if (pmin and last <= pmin) else None)
        out.append(dict(sym=sym, name=(d.get("l30") or sym).strip(), price=close, last=last,
                        d=dd, last_d=round((last / yest - 1) * 100, 2) if yest else 0.0,
                        vol=round(vol_m, 2), value_b=round(_num(d.get("tval")) / 1e9, 2),
                        sector="", code=str(d.get("ins_code") or ""), q=q,
                        trades=_num(d.get("tno")), eps=_num(d.get("eps")),
                        mflow=_num(d.get("flow")), nav=_num(d.get("predtran")),
                        base_vol=_num(d.get("bvol")), open=_num(d.get("pf")),
                        high=pmax, low=pmin))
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
    CACHE.write_text(json.dumps({"v": 2, "ts": time.time(), "rows": rows}, ensure_ascii=False))
    return rows
def cached():
    """فقط کش جدید و معتبر (نسخهٔ ۲). کش قدیمی/خراب نادیده گرفته می‌شود تا دادهٔ ساختگی نمایش داده نشود."""
    try:
        d = json.loads(CACHE.read_text())
        if d.get("v") != 2:
            return [], 0
        rows = [r for r in (d.get("rows") or [])
                if isinstance(r, dict) and r.get("sym") and (r.get("price") or 0) > 0
                and "value_b" in r and abs(r.get("d") or 0) <= 15]
        if len(rows) < 20:
            return [], 0
        return rows, d.get("ts", 0)
    except Exception:
        return [], 0


def selfcheck(timeout=8):
    """تست زندهٔ همهٔ مسیرهای داده. خروجی: list[dict(name, ok, ms, info)].
    گزارش در data/diag_report.txt ذخیره می‌شود. برای اجرا روی گوشی/شبکهٔ ایران."""
    OWN = "46348559193224090"  # خودرو
    def t(name, fn):
        t0 = time.time(); ok, info = False, ""
        try:
            info = str(fn())[:110]; ok = not info.startswith("ERR")
        except Exception as e:
            info = "ERR " + type(e).__name__ + ": " + str(e)[:80]
        return dict(name=name, ok=ok, ms=int((time.time() - t0) * 1000), info=info)
    def cdn(path):
        with httpx.Client(headers=HDR, timeout=timeout, follow_redirects=True, verify=False) as c:
            r = c.get(CDN + path); r.raise_for_status(); return r
    def old(url):
        with httpx.Client(headers=HDR, timeout=timeout, follow_redirects=True, verify=False) as c:
            r = c.get(url); r.raise_for_status(); return r
    def mk_watch():
        d = cdn(_MARKET_Q).json()
        n = len(d.get("marketwatch") or [])
        if n < 50: return f"ERR فقط {n} ردیف"
        ok = len(_rows(json.dumps(d, ensure_ascii=False)))
        return f"{n} نماد ({ok} معتبر)"
    def c_type():
        d = cdn("/ClientType/GetClientTypeAll").json()
        return f"{len(d.get('clientTypeAllDto') or [])} ردیف"
    def hist():
        d = cdn(f"/ClosingPrice/GetClosingPriceDailyList/{OWN}/5").json()
        n = len(d.get("closingPriceDaily") or [])
        if n == 0: return "ERR خالی"
        return f"{n} کندل"
    def adj():
        d = cdn(f"/ClosingPrice/GetPriceAdjustList/{OWN}").json()
        return f"{len(d.get('priceAdjust') or [])} رویداد تعدیل"
    def info():
        d = cdn(f"/ClosingPrice/GetClosingPriceInfo/{OWN}").json()
        i = d.get("closingPriceInfo") or {}
        if not i: return "ERR خالی"
        return f"پایانی={i.get('pClosing')} آخرین={i.get('pDrCotVal')}"
    def lim():
        d = cdn(f"/BestLimits/{OWN}").json()
        return f"{len(d.get('bestLimits') or [])} سطح"
    def opt():
        d = cdn("/Instrument/GetInstrumentOptionMarketWatch/0").json()
        items = d if isinstance(d, list) else (d.get("instrumentOptMarketWatch") or d.get("optionMarketWatch") or d.get("data") or [])
        if not items and isinstance(d, dict):
            items = next((v for v in d.values() if isinstance(v, list)), [])
        if not items: return "ERR خالی"
        return f"{len(items)} جفت کال/پوت"
    def codal():
        d = cdn(f"/Codal/GetPreparedDataByInsCode/5/{OWN}").json()
        items = None
        if isinstance(d, dict):
            for k in ("preparedData", "codal", "data", "items"):
                if isinstance(d.get(k), list): items = d[k]; break
        if items is None: return "ERR ساختار نامعلوم: " + ",".join(list(d)[:4] if isinstance(d, dict) else [type(d).__name__])
        return f"{len(items)} اطلاعیه"
    def srch():
        d = cdn("/Instrument/GetInstrumentSearch/\u062e\u0648\u062f\u0631\u0648").json()
        return f"{len(d.get('instrumentSearch') or [])} نتیجه"
    def codal_s():
        r = _codal_search("\u062e\u0648\u062f\u0631\u0648", timeout=timeout)
        if not r: return "ERR خالی یا مسدود"
        return f"{len(r)} اطلاعیه (جستجوی کدال)"
    def old_hist():
        r = old(f"https://old.tsetmc.com/tsev2/data/InstTradeHistory.aspx?i={OWN}&Top=5&A=0")
        row = r.text.replace("\r", "").split(";")[0]
        return f"{len(r.text)}B / {len(row.split('@' if '@' in row else ','))} ستون"
    def old_watch():
        r = old("https://old.tsetmc.com/tsev2/data/MarketWatchPlus.aspx?h=0")
        return f"{len(r.text)}B"
    def tgju():
        with httpx.Client(headers=HDR, timeout=timeout, verify=False) as c:
            r = c.get("https://api.tgju.org/v1/market/indicator/summary-table-data/geram18"); r.raise_for_status()
            row = (r.json().get("data") or [None])[0]
            if not row: return "ERR خالی"
            return f"گرم ۱۸ = {row[0]}"
    def cg():
        with httpx.Client(headers=HDR, timeout=timeout, verify=False) as c:
            r = c.get("https://api.coingecko.com/api/v3/ping"); r.raise_for_status(); return "OK"
    tests = [
        ("CDN بازار (MarketWatch)", mk_watch), ("CDN حقیقی/حقوقی (ClientType)", c_type),
        ("CDN تاریخچهٔ روزانه (خودرو)", hist), ("CDN تعدیل قیمت (PriceAdjust)", adj),
        ("CDN اطلاعات قیمت (ClosingPriceInfo)", info), ("CDN عمق بازار (BestLimits)", lim),
        ("CDN زنجیرهٔ اختیار", opt), ("CDN کدال (اطلاعیه‌ها)", codal),
        ("CDN جستجو", srch), ("جستجوی کدال (search.codal.ir)", codal_s),
        ("old تاریخچه (InstTradeHistory)", old_hist),
        ("old دیده‌بان (MarketWatchPlus)", old_watch), ("طلا از tgju", tgju), ("رمزارز (CoinGecko)", cg),
    ]
    res = [None] * len(tests)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(t, n, f): i for i, (n, f) in enumerate(tests)}
        for fu in futs:
            res[futs[fu]] = fu.result()
    lines = [f"BourseView selfcheck {time.strftime('%Y-%m-%d %H:%M:%S')}"]
    delim = "=" * 62
    lines.append(delim)
    for r in res:
        lines.append(("[OK]  " if r["ok"] else "[FAIL]") + f" {r['name']} • {r['ms']}ms • {r['info']}")
    try:
        DIAG.write_text("\n".join(lines), encoding="utf-8")
        (DATA / "diag_report.txt").write_text("\n".join(lines), encoding="utf-8")
    except Exception:
        pass
    return res
