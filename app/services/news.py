# اخبار (RSS روزنامه‌های اقتصادی) + بولتن تحلیلی روزانهٔ خودکار از داده‌های خود اپ
import html
import re
import time
import xml.etree.ElementTree as ET
import httpx

HDR = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/130 Mobile Safari/537.36",
       "Accept": "application/rss+xml, application/xml, text/xml, */*"}
FEEDS = [
    ("دنیای اقتصاد", "https://donya-e-eqtesad.com/rss"),
    ("اقتصاد آنلاین", "https://www.eghtesadonline.com/rss"),
    ("تجارت‌نیوز", "https://tejaratnews.com/rss"),
]
_CACHE = dict(ts=0, items=[], err="")


def _clean(t):
    t = re.sub(r"<[^>]+>", " ", t or "")
    t = html.unescape(t)
    return re.sub(r"\s+", " ", t).strip()


def _parse(xml_text, src, limit=10):
    out = []
    try:
        root = ET.fromstring(xml_text.encode("utf-8", "ignore") if isinstance(xml_text, str) else xml_text)
    except Exception:
        return out
    for it in root.iter("item"):
        g = lambda k: (it.findtext(k) or "").strip()
        title = _clean(g("title"))
        if not title:
            continue
        out.append(dict(src=src, title=title[:160], link=g("link"),
                        date=_clean(g("pubDate"))[:31], desc=_clean(g("description"))[:220]))
        if len(out) >= limit:
            break
    return out


def fetch_news(force=False, timeout=10):
    """آخرین خبرها از فید RSS چند منبع. کش ۵ دقیقه‌ای. خروجی: (items, err)"""
    if not force and time.time() - _CACHE["ts"] < 300 and _CACHE["items"]:
        return _CACHE["items"], _CACHE["err"]
    items, errs = [], []
    with httpx.Client(headers=HDR, timeout=timeout, follow_redirects=True, verify=False) as c:
        for name, url in FEEDS:
            try:
                r = c.get(url); r.raise_for_status()
                items += _parse(r.text, name)
            except Exception as e:
                errs.append(f"{name}: {type(e).__name__}")
    items.sort(key=lambda x: x["date"], reverse=True)
    err = " • ".join(errs) if errs and not items else ""
    _CACHE.update(ts=time.time(), items=items, err=err)
    return items, err


def bulletin(S):
    """بولتن تحلیلی روزانه از داده‌های همین اپ (بدون متن تولیدی/سیگنال)."""
    lines = [f"بولتن بازار — {time.strftime('%Y-%m-%d %H:%M')}", ""]
    stocks = [s for s in (S.get("stocks") or []) if s.get("price")]
    if S.get("src") == "live" and stocks:
        up = sorted(stocks, key=lambda s: s.get("d") or 0, reverse=True)[:5]
        dn = sorted(stocks, key=lambda s: s.get("d") or 0)[:5]
        lines.append("■ وضعیت کلی")
        pos = sum(1 for s in stocks if (s.get("d") or 0) > 0)
        neg = sum(1 for s in stocks if (s.get("d") or 0) < 0)
        lines.append(f"نمادهای مثبت: {pos} • منفی: {neg} • کل: {len(stocks)}")
        lines.append("")
        lines.append("■ بیشترین رشد امروز")
        lines += [f"• {s['sym']} ({s['name']}): {s.get('d', 0):+.2f}٪" for s in up if (s.get("d") or 0) > 0] or ["—"]
        lines.append("")
        lines.append("■ بیشترین افت امروز")
        lines += [f"• {s['sym']} ({s['name']}): {s.get('d', 0):+.2f}٪" for s in dn if (s.get("d") or 0) < 0] or ["—"]
        lines.append("")
        smart = [s for s in stocks if (s.get("power") or 0) >= 2 and (s.get("flow") or 0) < 0 and (s.get("ratio") or 0) >= 2][:8]
        lines.append("■ پول هوشمند (قدرت خریدار ≥ ۲، نسبت حجم ≥ ۲، خروج حقوقی)")
        lines += [f"• {s['sym']}: قدرت {s.get('power', 0):.2f} • نسبت حجم {s.get('ratio', 0):.2f}" for s in smart] or ["—"]
        lines.append("")
    else:
        lines += ["■ دادهٔ زندهٔ بورس هنوز دریافت نشده است.", ""]
    g = S.get("gold") or {}
    if isinstance(g, dict) and g.get("gram"):
        gr = g["gram"]; b = gr.get("bubble") or {}
        lines.append("■ طلا و ارز")
        lines.append(f"گرم ۱۸ عیار: {gr.get('market', 0):,.0f} ریال • حباب اسمی: {b.get('nominal', 0):+.2f}٪ • "
                     f"دلار: {g.get('usd', 0):,.0f} ریال")
        lines.append("")
    coins = S.get("coins") or {}
    if coins:
        lines.append("■ رمزارز")
        for cid, c in list(coins.items())[:5]:
            lines.append(f"• {c.get('name')}: ${c.get('usd', 0):,.2f} ({c.get('pct', 0):+.2f}٪)")
        lines.append("")
    news = S.get("news") or []
    if news:
        lines.append("■ تیترها")
        lines += [f"• [{n['src']}] {n['title']}" for n in news[:8]]
        lines.append("")
    lines.append("این بولتن فقط خلاصهٔ عددی داده‌ها است و سیگنال خرید/فروش نیست.")
    return "\n".join(lines)
