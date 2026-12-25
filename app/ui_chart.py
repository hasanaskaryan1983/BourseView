# BourseView v9 — نمودار حرفه‌ای: جستجوی زنده بدون پرش کیبورد، تایم‌فریم و بازهٔ کامل،
# تعدیل (بدون تعدیل/عملکردی/آینده‌نگر)، اندیکاتورهای رویی و پنلی، ترسیم، بازپخش، مولتی‌چارت، تمام‌صفحه
import threading
import time
import flet as ft
import flet.canvas as cv
from services import analytics as AN
from services import store as DB

PURPLE = "#B388FF"
_TF = [("1d", "روزانه"), ("1w", "هفتگی"), ("1M", "ماهانه"), ("3M", "سه‌ماهه"), ("1y", "سالانه")]
_RNG = [("1M", "۱ماه"), ("3M", "۳ماه"), ("6M", "۶ماه"), ("1y", "۱سال"),
        ("2y", "۲سال"), ("3y", "۳سال"), ("4y", "۴سال"), ("all", "همه")]
_RNG_DAYS = {"1M": 30, "3M": 91, "6M": 182, "1y": 365, "2y": 730, "3y": 1095, "4y": 1460, "all": 0}
_TF_DAYS = {"1d": 1, "1w": 7, "1M": 30, "3M": 91, "1y": 365}
_TOOLS = [("trend", "خط روند"), ("hline", "خط افقی"), ("fibo", "فیبوناچی"), ("channel", "کانال")]
_TOOL_NEED = {"trend": 2, "hline": 1, "fibo": 2, "channel": 3}
_ADJ = [("none_close", "بدون تعدیل"), ("total_close", "با تعدیل"), ("forward", "آینده‌نگر")]

_FA = "۰۱۲۳۴۵۶۷۸۹"


def _jfmt(ds):
    """تاریخ میلادی YYYYMMDD به شمسی YYYY/MM/DD با رقم فارسی."""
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
            if days < 186:
                jm = 1 + days // 31; jd = 1 + days % 31
            else:
                jm = 7 + (days - 186) // 30; jd = 1 + (days - 186) % 30
            return f"{jy}/{jm:02d}/{jd:02d}".translate(str.maketrans("0123456789", _FA))
    except Exception:
        pass
    return str(ds)


class ChartView:
    def __init__(self, ctx):
        self.__dict__.update(ctx)
        self.S = ctx["S"]
        ch = self.S.setdefault("chart", {})
        ch.setdefault("sym", None); ch.setdefault("tf", "1d"); ch.setdefault("adjust", "none_close")
        ch.setdefault("rng", "6M"); ch.setdefault("n", 90); ch.setdefault("inds", ["sma20"])
        ch.setdefault("tool", None); ch.setdefault("pts", []); ch.setdefault("drawings", [])
        ch.setdefault("replay", 0); ch.setdefault("multi", False); ch.setdefault("name", "")
        ch.setdefault("q", ""); ch.setdefault("res", []); ch.setdefault("busy", False)
        ch.setdefault("pick", True); ch.setdefault("show_ind", False); ch.setdefault("show_adv", False)
        ch.setdefault("full", False)
        if ch.get("tf") not in ("1d", "1w", "1M", "3M", "1y"):
            ch["tf"] = "1d"
        if ch.get("rng") not in _RNG_DAYS:
            ch["rng"] = "6M"
        self.S.setdefault("adjust_ev", {})
        self.tf_q = None
        self.res_col = ft.Column(spacing=8)

    # ---------- helpers ----------
    def _stock(self, sym):
        return next((x for x in self.S["stocks"] if x["sym"] == sym), None)

    def _c_sym(self):
        sym = self.S["chart"].get("sym")
        return sym if (sym and self._stock(sym)) else None

    def _prep(self, sym):
        st = self._stock(sym)
        if not st:
            return
        if st.get("code"):
            if not (self.S.get("ph") or {}).get(sym):
                self.ensure_hist(sym)
            if not st.get("price"):
                try:
                    self.ensure_quote(sym)
                except Exception:
                    pass

    def _pick(self, sym):
        if not self._stock(sym):
            try:
                self.ensure_stock(sym)
            except Exception:
                pass
        self.open_chart(sym)

    def open_chart(self, sym):
        S = self.S
        ch = S["chart"]
        ch.update(sym=sym, pick=False, q="", res=[], busy=False, pts=[], tool=None, replay=0,
                  show_adv=False, multi=False)
        S["sym_view"] = None
        S["tab"] = 1
        self._prep(sym)
        self.render()

    # ---------- adjustment events ----------
    @staticmethod
    def _auto_events(sym, S):
        """اگر سرور تعدیل در دسترس نبود، جهش‌های غیرعادی قیمت (افزایش سرمایه/سود سهمی) را از تاریخچه می‌گیریم."""
        rows = (S.get("ph") or {}).get(sym) or []
        cands = AN.to_candles(rows)
        ev = []
        for i in range(1, len(cands)):
            a = cands[i - 1]["c"]; b = cands[i]["c"]
            if a and a > 0:
                r = b / a
                if r < 0.72 or r > 1.38:
                    ev.append((cands[i]["d"], round(r, 6)))
        return ev[-16:]

    def _events(self, sym):
        ev = self.S["adjust_ev"]
        if sym in ev:
            return ev[sym]
        st = self._stock(sym)
        if not st or not st.get("code") or self.TS is None:
            auto = self._auto_events(sym, self.S)
            ev[sym] = dict(cash=[], split=[], total=auto, src="auto" if auto else "none")
            return ev[sym]
        if sym in self.S.setdefault("adj_busy", set()):
            return {}
        self.S["adj_busy"].add(sym)

        def w():
            res = {}
            try:
                res = self.TS.fetch_adjustments(st["code"], timeout=7) or {}
            except Exception:
                res = {}
            ok = bool(res.get("total") or res.get("cash") or res.get("split"))
            if ok:
                res["src"] = "api"
                ev[sym] = res
            else:
                auto = self._auto_events(sym, self.S)
                ev[sym] = dict(cash=[], split=[], total=auto, src="auto" if auto else "none")
            self.S["adj_busy"].discard(sym)
            try:
                self.S["order_rev"] = self.S.get("order_rev", 0) + 1
                self.render()
            except Exception:
                pass
        threading.Thread(target=w, daemon=True).start()
        return {}

    def _candles(self, sym, tf, adjust):
        rows = (self.S.get("ph") or {}).get(sym) or []
        cands = AN.to_candles(rows)
        if not cands:
            return []
        if adjust not in ("none_close", "none_last"):
            evs = self._events(sym)
            if evs and evs.get("total"):
                cands = AN.adjust_candles(cands, evs, adjust)
        return AN.resample(cands, tf)

    @staticmethod
    def _range_slice(candles, tf, rng):
        days = _RNG_DAYS.get(rng, 0)
        if not days or not candles:
            return list(candles)
        bars = max(4, int(days / _TF_DAYS.get(tf, 1) + 0.999))
        return candles[-bars:] if len(candles) > bars else list(candles)

    # ---------- canvas geometry ----------
    @staticmethod
    def _geom(w, h, small=False):
        pl = 2 if small else 5
        pr = 2 if small else 48
        pt = 4
        pb = 2 if small else 18
        x0, x1 = pl, w - pr
        y0, y1 = pt, h - pb
        split = y0 + (y1 - y0) * (0.78 if not small else 1.0)
        return x0, x1, y0, split, y1

    def _shapes(self, candles, inds, w, h, adjust="none_close", drawings=None,
                tool=None, pts=None, small=False, with_vol=True, pre=None):
        S = []
        GOLD, BLUE, ORANGE, RED, GREEN, TXT, TXT2 = (self.GOLD, self.BLUE, self.ORANGE,
                                                      self.RED, self.GREEN, self.TXT, self.TXT2)
        cmap = dict(gold=GOLD, blue=BLUE, orange=ORANGE, purple=PURPLE, green=GREEN, red=RED, gray=TXT2)
        if not candles:
            return S, None
        x0, x1, y0, yp1, y1 = self._geom(w, h, small)
        n = len(candles)
        hi = max(c["h"] for c in candles)
        lo = min(c["l"] for c in candles)
        if hi <= lo:
            hi = lo + 1
        pad = (hi - lo) * 0.05
        hi += pad; lo -= pad
        step = (x1 - x0) / max(1, n)
        bw = max(1.0, min(11.0, step * 0.62))

        def px(i):
            return x0 + (i + 0.5) * step

        def py(v):
            return yp1 - (v - lo) / (hi - lo) * (yp1 - y0)

        if not small:
            for k in range(5):
                v = lo + (hi - lo) * k / 4
                yy = py(v)
                S.append(cv.Line(x0, yy, x1, yy, paint=ft.Paint(color=self.op(0.085, self.W), stroke_width=1)))
                S.append(cv.Text(x1 + 4, yy - 6, f"{v:,.0f}",
                                 style=ft.TextStyle(size=8, color=TXT2)))
        if with_vol and not small:
            vmax = max((c["v"] for c in candles), default=0) or 1
            vh = y1 - yp1 - 3
            for i, c in enumerate(candles):
                hh = max(1.0, c["v"] / vmax * vh)
                col = self.op(0.32, GREEN if c["c"] >= c["o"] else RED)
                S.append(cv.Rect(px(i) - bw / 2, y1 - hh, bw, hh, paint=ft.Paint(color=col)))
        # خط قیمت آخر
        if not small:
            yy = py(candles[-1]["c"])
            S.append(cv.Line(x0, yy, x1, yy, paint=ft.Paint(color=self.op(0.55, BLUE), stroke_width=0.9,
                                                            style=ft.PaintingStyle.STROKE)))
        for i, c in enumerate(candles):
            col = GREEN if c["c"] >= c["o"] else RED
            x = px(i)
            S.append(cv.Line(x, py(c["h"]), x, py(c["l"]),
                             paint=ft.Paint(color=col, stroke_width=1)))
            top = py(max(c["o"], c["c"])); bot = py(min(c["o"], c["c"]))
            S.append(cv.Rect(x - bw / 2, top, bw, max(1.0, bot - top),
                             paint=ft.Paint(color=col)))
        for name in inds or []:
            if name not in AN.INDICATORS or AN.INDICATORS[name][1] != "overlay":
                continue
            try:
                res = (pre or {}).get(name) or AN.compute_indicator(name, candles)
            except Exception:
                continue
            for _lab, vals, ckey in res["lines"]:
                col = cmap.get(ckey, TXT2)
                prev = None
                for i, v in enumerate(vals[:len(candles)]):
                    if v is None or v > hi or v < lo:
                        prev = None
                        continue
                    p = (px(i), py(v))
                    if prev is not None:
                        S.append(cv.Line(prev[0], prev[1], p[0], p[1],
                                         paint=ft.Paint(color=col, stroke_width=1.25,
                                                        style=ft.PaintingStyle.STROKE)))
                    prev = p
        last_idx = n - 1

        def dpx(drel):
            return px(last_idx + drel)

        def dpy(price):
            return py(price)

        for d in drawings or []:
            typ = d.get("type")
            dp = d.get("pts") or []
            col = GOLD if typ != "fibo" else BLUE
            if typ == "hline" and dp:
                yy = dpy(dp[0][1])
                S.append(cv.Line(x0, yy, x1, yy, paint=ft.Paint(color=ORANGE, stroke_width=1.1)))
            elif typ == "trend" and len(dp) >= 2:
                S.append(cv.Line(dpx(dp[0][0]), dpy(dp[0][1]), dpx(dp[1][0]), dpy(dp[1][1]),
                                 paint=ft.Paint(color=col, stroke_width=1.3)))
            elif typ == "fibo" and len(dp) >= 2:
                a, b = dpx(dp[0][0]), dpx(dp[1][0])
                p0, p1 = dp[0][1], dp[1][1]
                xa, xb = min(a, b), max(a, b)
                for lv in (0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0):
                    v = p0 + (p1 - p0) * lv
                    yy = dpy(v)
                    S.append(cv.Line(min(xa, x0), yy, max(xb, x1), yy,
                                     paint=ft.Paint(color=col, stroke_width=0.8,
                                                    style=ft.PaintingStyle.STROKE)))
                    if not small:
                        S.append(cv.Text(min(xa, x0) + 2, yy - 9, f"{lv*100:.1f}%",
                                         style=ft.TextStyle(size=7, color=col)))
            elif typ == "channel" and len(dp) >= 2:
                off = (dp[2][1] - dp[1][1]) if len(dp) >= 3 else 0
                S.append(cv.Line(dpx(dp[0][0]), dpy(dp[0][1]), dpx(dp[1][0]), dpy(dp[1][1]),
                                 paint=ft.Paint(color=col, stroke_width=1.2)))
                S.append(cv.Line(dpx(dp[0][0]), dpy(dp[0][1] + off), dpx(dp[1][0]), dpy(dp[1][1] + off),
                                 paint=ft.Paint(color=col, stroke_width=1.0,
                                                style=ft.PaintingStyle.STROKE)))
        for rel, price in pts or []:
            S.append(cv.Circle(dpx(rel), dpy(price), 3, paint=ft.Paint(color=ORANGE)))
        if tool and len(pts or []) >= 2 and tool in ("trend", "fibo", "channel"):
            S.append(cv.Line(dpx(pts[0][0]), dpy(pts[0][1]), dpx(pts[-1][0]), dpy(pts[-1][1]),
                             paint=ft.Paint(color=ORANGE, stroke_width=1, style=ft.PaintingStyle.STROKE)))
        if not small:
            # برچسب تاریخ شمسی: اول، میانه، آخر
            idxs = [0, n // 2, n - 1] if n > 6 else [0, n - 1]
            for j, i in enumerate(idxs):
                lab = _jfmt(candles[i]["d"])
                tx = px(i) - 22
                tx = max(x0, min(tx, x1 - 44))
                S.append(cv.Text(tx, y1 + 3, lab, style=ft.TextStyle(size=8, color=TXT2)))
        geo = dict(x0=x0, x1=x1, y0=y0, yp1=yp1, y1=y1, lo=lo, hi=hi, step=step, n=n)
        return S, geo

    def _panel_shapes(self, name, candles, w, h=84, pre=None):
        S = []
        x0, x1, y0, y1 = 5, w - 48, 5, h - 5
        if not candles:
            return S
        try:
            res = (pre or {}).get(name) or AN.compute_indicator(name, candles)
        except Exception:
            return S
        cmap = dict(gold=self.GOLD, blue=self.BLUE, orange=self.ORANGE, purple=PURPLE, gray=self.TXT2,
                    green=self.GREEN, red=self.RED)
        vals = [v for _l, arr, _c in res["lines"] for v in arr if v is not None]
        if not vals:
            return S
        hi, lo = max(vals), min(vals)
        if hi <= lo:
            hi = lo + 1
        pad = (hi - lo) * 0.08
        hi += pad; lo -= pad
        step = (x1 - x0) / max(1, len(candles))

        def py(v):
            return y1 - (v - lo) / (hi - lo) * (y1 - y0)

        for k in range(3):
            v = lo + (hi - lo) * k / 2
            yy = py(v)
            S.append(cv.Line(x0, yy, x1, yy, paint=ft.Paint(color=self.op(0.07, self.W), stroke_width=1)))
            S.append(cv.Text(x1 + 4, yy - 6, f"{v:,.1f}", style=ft.TextStyle(size=8, color=self.TXT2)))
        if name == "rsi":
            for lv in (30, 70):
                if lo <= lv <= hi:
                    yy = py(lv)
                    S.append(cv.Line(x0, yy, x1, yy,
                                     paint=ft.Paint(color=self.op(0.3, self.ORANGE), stroke_width=0.8,
                                                    style=ft.PaintingStyle.STROKE)))
        if name == "macd":
            yy = py(0)
            S.append(cv.Line(x0, yy, x1, yy, paint=ft.Paint(color=self.op(0.18, self.W), stroke_width=1)))
        for _lab, arr, ckey in res["lines"]:
            col = cmap.get(ckey, self.TXT2)
            prev = None
            for i, v in enumerate(arr[:len(candles)]):
                if v is None:
                    prev = None
                    continue
                p = (x0 + (i + 0.5) * step, py(v))
                if prev is not None:
                    S.append(cv.Line(prev[0], prev[1], p[0], p[1],
                                     paint=ft.Paint(color=col, stroke_width=1.25,
                                                    style=ft.PaintingStyle.STROKE)))
                prev = p
        return S

    # ---------- interaction ----------
    def _tap(self, e, w, h, small=False):
        ch = self.S["chart"]
        tool = ch.get("tool")
        if not tool or not ch.get("visible_candles"):
            return
        geo = ch.get("_geom")
        if not geo:
            return
        pos = getattr(e, "local_position", None)
        if pos is None:
            return
        x = getattr(pos, "x", None)
        y = getattr(pos, "y", None)
        if x is None:
            try:
                x, y = pos[0], pos[1]
            except Exception:
                return
        if y > geo["yp1"]:
            return
        n = geo["n"]
        rel = int(round((x - geo["x0"]) / geo["step"] - 0.5 - (n - 1)))
        rel = max(-(n - 1), min(0, rel))
        price = geo["hi"] - (y - geo["y0"]) / max(1e-9, geo["yp1"] - geo["y0"]) * (geo["hi"] - geo["lo"])
        pts = ch.setdefault("pts", [])
        pts.append([rel, round(price, 4)])
        need = _TOOL_NEED.get(tool, 2)
        if len(pts) >= need:
            ch.setdefault("drawings", []).append(dict(type=tool, pts=pts[:need]))
            ch["pts"] = []
            ch["tool"] = None
        self.render()

    # ---------- live search (بدون بازسازی کل صفحه => کیبورد نمی‌پرد) ----------
    def _matches(self, qq, limit=25):
        try:
            return self.match_symbols(qq, limit)
        except Exception:
            return []

    def _search_rows(self):
        S = self.S
        ch = S["chart"]
        q = (ch.get("q") or "").strip()
        res = list(ch.get("res") or [])
        out = []
        if ch.get("busy") and len(res) < 3:
            out.append(ft.Row(rtl=True, spacing=8, controls=[
                ft.ProgressRing(width=16, height=16, stroke_width=2),
                ft.Text("در حال جستجو در TSETMC…", size=11, color=self.TXT2)]))
        if res:
            for x in res:
                if not isinstance(x, dict):
                    continue
                c = x.get("d") or 0
                out.append(ft.Container(
                    padding=ft.Padding(12, 10, 12, 10), border_radius=14, bgcolor=self.SURF,
                    border=ft.Border.all(1, self.LINE),
                    on_click=lambda e, s=x["sym"]: self._pick(s),
                    content=ft.Row(rtl=True, spacing=8, controls=[
                        ft.Container(width=34, height=34, border_radius=10, bgcolor=self.op(0.12, self.ACC),
                                     alignment=ft.Alignment(0, 0),
                                     content=ft.Text("ب", size=14, color=self.ACC, weight=ft.FontWeight.BOLD)),
                        ft.Column(expand=True, spacing=0, controls=[
                            ft.Text(x["sym"], size=14, color=self.TXT, weight=ft.FontWeight.BOLD),
                            ft.Text(x.get("name") or "", size=10, color=self.TXT2, max_lines=1)]),
                        self._price_col(x, c)])))
        elif q and not ch.get("busy"):
            out.append(ft.Container(padding=20, border_radius=14, bgcolor=self.SURF,
                                    border=ft.Border.all(1, self.LINE),
                                    content=ft.Column(spacing=4, controls=[
                                        ft.Text("نمادی با این نام پیدا نشد.", size=12, color=self.TXT2),
                                        ft.Text("می‌توانی نام شرکت را هم بنویسی؛ مثلاً «کی بی سی» یا «فولاد مبارکه».",
                                                size=10, color=self.DIM)])))
        elif not q:
            rec = list(S.get("recent") or [])[:8]
            if rec:
                out.append(ft.Text("اخیراً دیده‌شده", size=11, color=self.TXT2))
                out.append(ft.Row(spacing=6, run_spacing=6, wrap=True, rtl=True, controls=[
                    self.pill(r, False, self.ACC, lambda e, r=r: self._pick(r)) for r in rec]))
            out.append(ft.Container(padding=18, border_radius=16, bgcolor=self.op(0.04, self.W),
                                    border=ft.Border.all(1, self.LINE),
                                    content=ft.Column(spacing=8, controls=[
                                        ft.Icon(self.IC.SHOW_CHART, size=34, color=self.ACC),
                                        ft.Text("نمودار حرفه‌ای نماد", size=14, color=self.TXT,
                                                weight=ft.FontWeight.BOLD),
                                        ft.Text("نام نماد یا شرکت را بنویس تا کندل، حجم، تایم‌فریم‌ها و "
                                                "اندیکاتورها از تاریخچهٔ واقعی TSETMC باز شود.",
                                                size=11, color=self.TXT2)])))
        return out

    def _refresh_search_ui(self):
        try:
            self.res_col.controls = self._search_rows()
            self.res_col.update()
        except Exception:
            pass

    def _on_q(self, q):
        S = self.S
        ch = S["chart"]
        ch["q"] = q or ""
        ch["pick"] = True
        qq = ch["q"].strip()
        if not qq:
            ch["res"] = []
            ch["busy"] = False
            self._refresh_search_ui()
            return
        ch["res"] = self._matches(qq, 25)
        ch["busy"] = self.TS is not None and len(ch["res"]) < 3
        self._refresh_search_ui()
        if self.TS is None:
            return
        gen = ch.get("gen", 0) + 1
        ch["gen"] = gen

        def w():
            time.sleep(0.3)
            if ch.get("gen") != gen:
                return
            try:
                rs = self.TS.fetch_search(qq, 8)
            except Exception:
                rs = []
            for r in rs:
                if r.get("sym") and not self._stock(r["sym"]):
                    S["stocks"].append(self.blank_stock(r["sym"], r.get("name") or r["sym"],
                                                        r.get("code", ""), r.get("sector", "")))
                    self.GRP[r["sym"]] = r.get("sector") or self.GRP.get(r["sym"]) or "سایر"
            if ch.get("gen") == gen:
                ch["res"] = self._matches((ch.get("q") or "").strip(), 25)
                ch["busy"] = False
                S["order_rev"] = S.get("order_rev", 0) + 1
                self._refresh_search_ui()
        threading.Thread(target=w, daemon=True).start()

    def _search_box(self):
        ch = self.S["chart"]
        if self.tf_q is None:
            self.tf_q = ft.TextField(
                hint_text="نام یا نماد را بنویس… مثلاً فولاد یا کی بی سی", value=ch.get("q", ""), expand=True,
                border_radius=14, filled=True, fill_color=self.SURF, border_color=self.LINE,
                focused_border_color=self.ACC, text_size=13, color=self.TXT, content_padding=12,
                hint_style=ft.TextStyle(color=self.TXT2), prefix_icon=self.IC.SEARCH,
                on_change=lambda e: self._on_q(e.control.value))
        else:
            want = ch.get("q", "")
            if (self.tf_q.value or "") != (want or ""):
                self.tf_q.value = want
        return self.tf_q

    def _price_col(self, x, c):
        if not x.get("price"):
            return ft.Text("انتخاب", size=10, color=self.ACC)
        return ft.Column(spacing=0, horizontal_alignment=ft.CrossAxisAlignment.END, controls=[
            ft.Text(self.money(x["price"]), size=12, color=self.TXT),
            ft.Text(("▲" if c >= 0 else "▼") + self.dec(abs(c), 2) + "٪", size=10,
                    color=self.GREEN if c >= 0 else self.RED)])

    def _search_view(self):
        self.tf_q = self._search_box()
        self.res_col.controls = self._search_rows()
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6),
                           controls=[self.tf_q, self.res_col])

    # ---------- main chart tab ----------
    def tab(self):
        S = self.S
        ch = S["chart"]
        if ch.get("pick") or not self._c_sym():
            return self._search_view()
        caps = S.get("caps") or {}
        sym = self._c_sym()
        st = self._stock(sym)
        full = bool(ch.get("full"))
        out = []

        head = ft.Row(rtl=True, spacing=6, controls=[
            self.pill("🔍 تغییر نماد", False, self.ACC,
                      lambda e: (ch.update(pick=True, q="", res=[], busy=False), self.render())),
            ft.Column(expand=True, spacing=0, controls=[
                ft.Text(st["sym"], size=15, color=self.TXT, weight=ft.FontWeight.BOLD),
                ft.Text(st.get("name") or "", size=9, color=self.TXT2, max_lines=1)]),
            self.pill("✕ خروج" if full else "⛶ تمام‌صفحه", full, self.ORANGE,
                      lambda e: (ch.update(full=not full), self.render()))])
        out.append(head)

        def set_tf(k):
            ch["tf"] = k
            ch["pts"] = []
            self.render()

        def set_rng(k):
            ch["rng"] = k
            ch["replay"] = 0
            self.render()

        def set_adj(k):
            if k not in ("none_close", "none_last") and not caps.get("adjust"):
                self.toast("روش‌های تعدیل قیمت در پلن طلایی و پلاتینیوم فعال است 🔒")
                return
            ch["adjust"] = k
            self.render()

        # ---- data ----
        tf = ch["tf"]; adjust = ch["adjust"]; rng = ch.get("rng", "6M")
        all_c = self._candles(sym, tf, adjust)
        if not all_c:
            if st.get("code"):
                self.ensure_hist(sym)
                hf = S.setdefault("hfail", set())
                if sym in hf:
                    body = [ft.Icon(self.IC.SHOW_CHART, size=34, color=self.TXT2),
                            ft.Text("تاریخچهٔ این نماد دریافت نشد", size=13, color=self.TXT,
                                    weight=ft.FontWeight.BOLD),
                            ft.Text("اتصال به TSETMC برقرار نشد یا نماد تاریخچه ندارد. دوباره تلاش کن.",
                                    size=10, color=self.TXT2),
                            self.pill("تلاش دوباره", True, self.ACC,
                                      lambda e, s=sym: (hf.discard(s), self.ensure_hist(s), self.render()))]
                else:
                    body = [ft.ProgressRing(width=22, height=22, stroke_width=2),
                            ft.Text("در حال دریافت تاریخچهٔ واقعی از TSETMC…", size=11, color=self.TXT2)]
            else:
                body = [ft.Icon(self.IC.SHOW_CHART, size=34, color=self.TXT2),
                        ft.Text("برای این نماد کد TSETMC موجود نیست", size=13, color=self.TXT,
                                weight=ft.FontWeight.BOLD),
                        ft.Text("نماد را از جستجو انتخاب کن یا یک بار دادهٔ بازار را به‌روز کن.",
                                size=10, color=self.TXT2)]
            out.append(ft.Container(height=230, border_radius=16, bgcolor=self.SURF,
                                    border=ft.Border.all(1, self.LINE), alignment=ft.Alignment(0, 0),
                                    content=ft.Column(spacing=10, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                                      controls=body)))
            return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)

        trimmed = self._range_slice(all_c, tf, rng)
        replay = ch.get("replay") or 0
        replay_max = len(trimmed)
        if replay:
            replay = max(5, min(replay_max, int(replay)))
            visible = trimmed[:replay]
        else:
            visible = trimmed
        if not visible:
            visible = trimmed
        if len(visible) > 1000:
            visible = visible[-1000:]

        # ---- price header ----
        lc = visible[-1]
        prev_c = (all_c[-(len(trimmed) + 1)]["c"] if len(all_c) > len(trimmed)
                  else (all_c[-2]["c"] if len(all_c) > 1 else lc["c"]))
        last_c = lc["c"]
        d = st.get("d") if (st.get("price") and not replay and len(visible) == len(trimmed)) else (
            round((last_c / prev_c - 1) * 100, 2) if prev_c else 0)
        price = st.get("price") or last_c
        up = d >= 0
        out.append(ft.Container(padding=12, border_radius=16, bgcolor=self.SURF,
                                border=ft.Border.all(1, self.LINE),
                                content=ft.Column(spacing=6, controls=[
                                    ft.Row(rtl=True, vertical_alignment=ft.CrossAxisAlignment.END, controls=[
                                        ft.Column(expand=True, spacing=0, controls=[
                                            ft.Text(self.money(price) + " ریال", size=18, color=self.TXT,
                                                    weight=ft.FontWeight.BOLD),
                                            ft.Text(f"آخرین معامله: {self.money(st.get('last') or price)} ریال • "
                                                    f"{self.fa(len(visible))} کندل {dict(_TF).get(tf, tf)}",
                                                    size=9, color=self.TXT2)]),
                                        self.chip(("▲ " if up else "▼ ") + self.dec(abs(d), 2) + "٪",
                                                  self.GREEN if up else self.RED, True)]),
                                    ft.Row(rtl=True, spacing=6, run_spacing=4, wrap=True, controls=[
                                        self._kv("O", self.money(lc["o"])),
                                        self._kv("H", self.money(lc["h"])),
                                        self._kv("L", self.money(lc["l"])),
                                        self._kv("C", self.money(lc["c"])),
                                        self._kv("حجم", self.dec(lc["v"] / 1e6, 1) + " م سهم")])])))

        # ---- timeframe / range / adjust rows ----
        out.append(ft.Row(spacing=5, rtl=True, scroll=ft.ScrollMode.AUTO, controls=
            [ft.Text("تایم‌فریم:", size=10, color=self.TXT2)] +
            [self.pill(lab, tf == k, self.ACC, lambda e, k=k: set_tf(k)) for k, lab in _TF]))
        out.append(ft.Row(spacing=5, rtl=True, scroll=ft.ScrollMode.AUTO, controls=
            [ft.Text("بازه:", size=10, color=self.TXT2)] +
            [self.pill(lab, rng == k, self.BLUE, lambda e, k=k: set_rng(k)) for k, lab in _RNG]))
        out.append(ft.Row(spacing=5, rtl=True, scroll=ft.ScrollMode.AUTO, controls=
            [ft.Text("تعدیل:", size=10, color=self.TXT2)] +
            [self.pill(lab, adjust == k, self.GOLD, lambda e, k=k: set_adj(k)) for k, lab in _ADJ] +
            [self.pill("اندیکاتورها " + ("▴" if ch.get("show_ind") else "▾"),
                       ch.get("show_ind", False), self.ACC,
                       lambda e: (ch.update(show_ind=not ch.get("show_ind")), self.render()))]))

        if adjust != "none_close":
            evs = self.S.get("adjust_ev", {}).get(sym) or {}
            n_ev = len(evs.get("total") or [])
            src = evs.get("src")
            if src == "api":
                note = f"{self.fa(n_ev)} رویداد تعدیل از TSETMC روی نمودار اعمال شد."
            elif src == "auto" and n_ev:
                note = (f"{self.fa(n_ev)} رویداد افزایش سرمایه/سود سهمی از روی جهش قیمت تاریخچه تشخیص داده شد "
                        "(سرور تعدیل TSETMC در دسترس نبود).")
            elif evs:
                note = "رویداد تعدیلی ثبت نشده؛ نمودار خام است."
            else:
                note = "در حال دریافت رویدادهای تعدیل…"
            out.append(ft.Text(note, size=8, color=self.DIM if src else self.ORANGE))

        if ch.get("show_ind"):
            def toggle_ind(name):
                info = AN.INDICATORS[name]
                if not info[2] and not caps.get("advanced_indicators"):
                    self.toast("اندیکاتورهای پیشرفته در پلن طلایی و پلاتینیوم فعال است 🔒")
                    return
                inds = ch.setdefault("inds", [])
                if name in inds:
                    inds.remove(name)
                else:
                    inds.append(name)
                self.render()
            over, panel = [], []
            for name, (lab, kind, free) in AN.INDICATORS.items():
                locked = not free and not caps.get("advanced_indicators")
                ctl = self.pill(("🔒" if locked else "") + lab, name in ch.get("inds", []),
                                self.ORANGE if not locked else self.TXT2,
                                lambda e, n=name: toggle_ind(n))
                (over if kind == "overlay" else panel).append(ctl)
            out.append(ft.Container(padding=10, border_radius=14, bgcolor=self.SURF,
                                    border=ft.Border.all(1, self.LINE),
                                    content=ft.Column(spacing=6, controls=[
                                        ft.Text("روی نمودار (میانگین/بولینگر/دانچیان)", size=9, color=self.TXT2),
                                        ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=over),
                                        ft.Text("پنل جدا (RSI/MACD/استوکاستیک/…)", size=9, color=self.TXT2),
                                        ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=panel)])))
        elif ch.get("inds"):
            out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
                self.chip(n, self.ACC) for n in ch["inds"]]))

        # ---- canvas (اندازه بر اساس عرض صفحه؛ در تمام‌صفحه بزرگ‌تر) ----
        try:
            pw = int(getattr(self.page, "width", 0) or 380)
            ph = int(getattr(self.page, "height", 0) or 800)
        except Exception:
            pw, ph = 380, 800
        W = max(300, min(1600, pw - (14 if full else 46)))
        H = (max(380, min(900, ph - 320)) if full else max(260, min(400, int(ph * 0.33))))
        pre = {}
        for _ind in ch.get("inds", []):
            try:
                _r = AN.compute_indicator(_ind, all_c)
                pre[_ind] = dict(kind=_r.get("kind"), lines=[
                    (_lab, list(arr[-len(visible):]), _ck) for _lab, arr, _ck in _r["lines"]])
            except Exception:
                continue
        shapes, geo = self._shapes(visible, ch.get("inds"), W, H, adjust,
                                   drawings=ch.get("drawings"), tool=ch.get("tool"), pts=ch.get("pts"), pre=pre)
        ch["_geom"] = geo
        ch["visible_candles"] = True
        main_chart = ft.GestureDetector(content=cv.Canvas(width=W, height=H, shapes=shapes),
                                        on_tap_down=lambda e: self._tap(e, W, H))
        out.append(ft.Container(padding=6, border_radius=16, bgcolor=self.SURF,
                                border=ft.Border.all(1, self.LINE),
                                content=ft.Column(spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                                  controls=[main_chart])))
        if full:
            out.append(ft.Text("برای نمای عریض‌تر، گوشی را افقی بگیر؛ نمودار خودش با عرض صفحه بزرگ می‌شود.",
                               size=8, color=self.DIM))

        # ---- legend ----
        legends = []
        for name in ch.get("inds", []):
            try:
                r = pre.get(name) or AN.compute_indicator(name, all_c)
                parts = []
                for lab, arr, _c in r["lines"]:
                    v = next((x for x in reversed(arr) if x is not None), None)
                    if v is not None:
                        parts.append(f"{lab} {v:,.1f}")
                if parts:
                    legends.append(self.chip(" • ".join(parts), self.TXT2))
                else:
                    legends.append(self.chip(AN.INDICATORS[name][0] + ": دادهٔ کافی نیست", self.DIM))
            except Exception:
                continue
        if legends:
            out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=legends))

        # ---- panel indicators (همهٔ موارد انتخاب‌شده) ----
        panel_inds = [i for i in ch.get("inds", [])
                      if i in AN.INDICATORS and AN.INDICATORS[i][1] == "panel"]
        for pname in panel_inds[:4]:
            r_p = pre.get(pname) or {}
            try:
                res = r_p or AN.compute_indicator(pname, visible)
                vals_txt = []
                for lab, arr, _ in res["lines"]:
                    lv = next((v for v in reversed(arr) if v is not None), None)
                    vals_txt.append(f"{lab}: " + (f"{lv:,.1f}" if lv is not None else "دادهٔ کافی نیست"))
                title = AN.INDICATORS[pname][0] + " — " + " / ".join(vals_txt)
            except Exception:
                title = AN.INDICATORS[pname][0]
            pshapes = self._panel_shapes(pname, visible, W, 86, pre=pre)
            out.append(ft.Container(padding=6, border_radius=14, bgcolor=self.SURF,
                                    border=ft.Border.all(1, self.LINE),
                                    content=ft.Column(spacing=2, controls=[
                                        ft.Text(title, size=9, color=self.TXT2),
                                        cv.Canvas(width=W, height=86, shapes=pshapes)])))
        if ch.get("tool"):
            need = _TOOL_NEED.get(ch["tool"], 2)
            out.append(ft.Text(f"روی نمودار بزن تا نقاط «{dict(_TOOLS)[ch['tool']]}» را بگذاری "
                               f"({self.fa(len(ch.get('pts', [])))} از {self.fa(need)})",
                               size=9, color=self.ORANGE))

        # ---- advanced tools (collapsed) ----
        out.append(self.pill("ابزارهای پیشرفته " + ("▴" if ch.get("show_adv") else "▾"),
                             ch.get("show_adv", False), self.BLUE,
                             lambda e: (ch.update(show_adv=not ch.get("show_adv")), self.render())))
        if ch.get("show_adv"):
            def set_tool(t):
                ch["tool"] = None if ch.get("tool") == t else t
                ch["pts"] = []
                self.render()
            out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
                ft.Text("ترسیم:", size=10, color=self.TXT2)] +
                [self.pill(lab, ch.get("tool") == k, self.ORANGE, lambda e, k=k: set_tool(k))
                 for k, lab in _TOOLS] +
                [self.pill("✕ پاک‌کردن", False, self.RED,
                           lambda e: (ch.update(drawings=[], pts=[], tool=None), self.render()))]))
            if replay:
                def on_slider(e):
                    try:
                        ch["replay"] = int(float(e.control.value or 0))
                    except Exception:
                        ch["replay"] = 0
                    self.render()
                out.append(ft.Row(rtl=True, spacing=6, controls=[
                    ft.Text("بازپخش:", size=10, color=self.TXT2),
                    ft.Container(expand=True, content=ft.Slider(
                        min=min(5, replay_max), max=max(6, replay_max),
                        divisions=max(1, replay_max - 5), value=min(replay, replay_max),
                        active_color=self.ORANGE, on_change_end=on_slider)),
                    self.pill("■ توقف", False, self.TXT2, lambda e: (ch.update(replay=0), self.render()))]))
            else:
                out.append(ft.Row(rtl=True, spacing=6, controls=[
                    self.pill("▶ بازپخش نمودار", False, self.ORANGE,
                              lambda e: (ch.update(replay=max(6, min(replay_max, int(caps.get("replay", 1000) or 1000)) - 15)),
                                         self.render())),
                    self.pill("مولتی‌چارت" + (" 🔒" if caps.get("multichart", 1) < 2 else ""),
                              ch.get("multi", False), self.BLUE, lambda e: self._toggle_multi())]))
            name_tf = ft.TextField(hint_text="نام تحلیل…", value=ch.get("name", ""), expand=True,
                                   border_radius=12, filled=True, fill_color=self.SURF, border_color=self.LINE,
                                   text_size=11, color=self.TXT, content_padding=8,
                                   hint_style=ft.TextStyle(color=self.TXT2))
            max_save = int(caps.get("save_analyses", 0) or 0)

            def do_save(_):
                nm = (name_tf.value or "").strip() or f"{sym} {tf}"
                try:
                    if max_save and DB.count_analyses() >= max_save:
                        self.toast(f"سقف ذخیرهٔ تحلیل در این پلن {self.fa(max_save)} است ⚠")
                        return
                    DB.save_analysis(nm, sym, tf, adjust, ch.get("inds", []), ch.get("drawings", []))
                    S["order_rev"] = S.get("order_rev", 0) + 1
                    ch["name"] = ""
                    self.toast("تحلیل ذخیره شد 💾")
                except Exception as ex:
                    self.toast(f"ذخیره ناموفق: {str(ex)[:40]}")
            out.append(ft.Row(rtl=True, spacing=6, controls=[
                name_tf, self.pill("💾 ذخیرهٔ تحلیل", True, self.BLUE, do_save)]))
            saved = DB.list_analyses(5)
            if saved:
                rows = []
                for a in saved:
                    rows.append(ft.Row(rtl=True, spacing=6, controls=[
                        ft.Text(f"{a['name']} • {a['symbol']} • {a['tf']}", size=10, color=self.TXT, expand=True),
                        self.pill("بازکردن", False, self.BLUE, lambda e, a=a: self._load_analysis(a)),
                        ft.Container(content=ft.Icon(self.IC.DELETE_OUTLINE, size=15, color=self.RED), padding=4,
                                     on_click=lambda e, a=a: (DB.delete_analysis(a["id"]),
                                                               S.__setitem__("order_rev", S.get("order_rev", 0) + 1),
                                                               self.render()))]))
                out.append(ft.Container(padding=10, border_radius=14, bgcolor=self.SURF,
                                        border=ft.Border.all(1, self.LINE),
                                        content=ft.Column(spacing=6, controls=[
                                            ft.Text("تحلیل‌های ذخیره‌شده", size=11, color=self.TXT2)] + rows)))
        if ch.get("multi"):
            out += self._multi_view(caps)
        if full:
            out.append(self.pill("✕ خروج از تمام‌صفحه", True, self.ORANGE,
                                 lambda e: (ch.update(full=False), self.render())))
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)

    def _kv(self, k, v):
        return ft.Container(padding=ft.Padding(7, 3, 7, 3), border_radius=8, bgcolor=self.op(0.04, self.W),
                            content=ft.Row(spacing=4, controls=[
                                ft.Text(k, size=9, color=self.DIM),
                                ft.Text(v, size=10, color=self.TXT, weight=ft.FontWeight.BOLD)]))

    def _toggle_multi(self):
        S = self.S; ch = S["chart"]
        caps = S.get("caps") or {}
        if caps.get("multichart", 1) < 2:
            self.toast("مولتی‌چارت در پلن طلایی و پلاتینیوم فعال است 🔒")
            return
        ch["multi"] = not ch.get("multi", False)
        self.render()

    def _load_analysis(self, a):
        ch = self.S["chart"]
        ch.update(sym=a["symbol"], tf=a["tf"] or "1d", adjust=a["adjust"] or "none_close",
                  inds=list(a.get("indicators") or []), drawings=list(a.get("drawings") or []),
                  pts=[], tool=None, multi=False, name="", pick=False)
        self._prep(a["symbol"])
        self.render()

    def _multi_view(self, caps):
        S = self.S
        n_max = max(2, min(8, int(caps.get("multichart", 2))))
        syms = []
        for m in S["lists"].get(S.get("lactive", ""), []):
            if m not in syms and self._stock(m):
                syms.append(m)
        for m in S.get("recent", []):
            if m not in syms and self._stock(m):
                syms.append(m)
        syms = syms[:n_max]
        tiles = []
        Wm, Hm = 158, 96
        for sym in syms:
            st = self._stock(sym)
            rows = (S.get("ph") or {}).get(sym) or []
            if not rows and st and st.get("code"):
                self.ensure_hist(sym)
            cands = AN.to_candles(rows)[-40:]
            if cands:
                shapes, _ = self._shapes(cands, [], Wm, Hm, "none_close", small=True, with_vol=False)
                mini = cv.Canvas(width=Wm, height=Hm, shapes=shapes)
            else:
                mini = ft.Container(width=Wm, height=Hm, alignment=ft.Alignment(0, 0),
                                    content=ft.Text("در انتظار تاریخچه…", size=9, color=self.TXT2))
            c = (st.get("d") if st else 0) or 0
            tiles.append(ft.Container(width=Wm + 8, padding=4, border_radius=14, bgcolor=self.SURF,
                                      border=ft.Border.all(1, self.LINE),
                                      on_click=lambda e, s=sym: (S["chart"].update(multi=False), self.open_chart(s)),
                                      content=ft.Column(spacing=2, controls=[
                                          ft.Row(rtl=True, controls=[
                                              ft.Text(sym, size=11, color=self.TXT, weight=ft.FontWeight.BOLD, expand=True),
                                              ft.Text(self.dec(c, 1) + "٪", size=9,
                                                      color=self.GREEN if c >= 0 else self.RED)]),
                                          mini])))
        return [self.sec_title(f"مولتی‌چارت ({self.fa(len(syms))} نماد)"),
                ft.Row(spacing=8, run_spacing=8, wrap=True, rtl=True, controls=tiles)]
