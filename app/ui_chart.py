# تب نمودار: کندل/خط + تایم‌فریم (میان‌روز تا سالانه) + ۶ روش تعدیل + اندیکاتور + مولتی‌چارت + ریپلی + رسم + ذخیرهٔ تحلیل
import math
import threading
import time
import flet as ft
import flet.canvas as cv
from services import analytics as AN
from services import store as DB

PURPLE = "#B388FF"
_TF = [("1m", "۱د"), ("5m", "۵د"), ("15m", "۱۵د"), ("30m", "۳۰د"), ("60m", "۶۰د"),
       ("1d", "روز"), ("1w", "هفته"), ("1M", "ماه"), ("1y", "سال")]
_NCH = [("30", "۳۰"), ("60", "۶۰"), ("120", "۱۲۰"), ("250", "۲۵۰"), ("0", "همه")]
_TOOLS = [("trend", "خط روند"), ("hline", "خط افقی"), ("fibo", "فیبوناچی"), ("channel", "کانال")]
_TOOL_NEED = {"trend": 2, "hline": 1, "fibo": 2, "channel": 3}
_INTRA = ("1m", "5m", "15m", "30m", "60m")


class ChartView:
    def __init__(self, ctx):
        self.__dict__.update(ctx)
        self.S = ctx["S"]
        ch = self.S.setdefault("chart", {})
        ch.setdefault("sym", None); ch.setdefault("tf", "1d"); ch.setdefault("adjust", "none_close")
        ch.setdefault("n", 90); ch.setdefault("inds", ["sma20"]); ch.setdefault("tool", None)
        ch.setdefault("pts", []); ch.setdefault("drawings", []); ch.setdefault("replay", 0)
        ch.setdefault("multi", False); ch.setdefault("name", ""); ch.setdefault("q", "")
        self.S.setdefault("adjust_ev", {})

    # ---------- helpers ----------
    def _stock(self, sym):
        return next((x for x in self.S["stocks"] if x["sym"] == sym), None)

    def _c_sym(self):
        ch = self.S["chart"]
        sym = ch.get("sym")
        if sym and self._stock(sym):
            return sym
        members = self.S["lists"].get(self.S.get("lactive", ""), [])
        for m in members:
            st = self._stock(m)
            if st and st.get("price"):
                ch["sym"] = m
                return m
        for s in self.S["stocks"]:
            if s.get("price"):
                ch["sym"] = s["sym"]
                return s["sym"]
        return None

    def open_chart(self, sym):
        self.S["chart"]["sym"] = sym
        self.S["chart"]["pts"] = []
        self.S["chart"]["tool"] = None
        self.S["tab"] = 1
        self.render()

    def _events(self, sym):
        ev = self.S["adjust_ev"]
        if sym in ev:
            return ev[sym]
        st = self._stock(sym)
        if not st or not st.get("code") or self.TS is None:
            return {}
        if sym in self.S.setdefault("adj_busy", set()):
            return {}
        self.S["adj_busy"].add(sym)

        def w():
            try:
                ev[sym] = self.TS.fetch_adjustments(st["code"])
            except Exception:
                ev[sym] = {}
            finally:
                self.S["adj_busy"].discard(sym)
            try:
                self.render()
            except Exception:
                pass
        threading.Thread(target=w, daemon=True).start()
        return {}

    def _candles(self, sym, tf, adjust):
        """returns (candles, source) ; source: hist|ticks|none"""
        if tf in _INTRA:
            ticks = DB.snapshots(sym, since_ts=time.time() - 10 * 86400)
            cands = AN.aggregate_ticks(ticks, int(tf[:-1]))
            if len(cands) >= 2:
                return cands, "ticks"
            return [], "ticks"
        rows = (self.S.get("ph") or {}).get(sym) or []
        cands = AN.to_candles(rows)
        if not cands:
            return [], "none"
        if adjust != "none_close" and adjust != "none_last":
            evs = self._events(sym)
            if evs:
                cands = AN.adjust_candles(cands, evs, adjust)
        cands = AN.resample(cands, tf)
        return cands, "hist"

    # ---------- canvas geometry ----------
    @staticmethod
    def _geom(w, h, small=False):
        pl = 2 if small else 4
        pr = 2 if small else 46
        pt = 4
        pb = 2 if small else 16
        x0, x1 = pl, w - pr
        y0, y1 = pt, h - pb
        split = y0 + (y1 - y0) * (0.80 if not small else 1.0)
        return x0, x1, y0, split, y1

    def _shapes(self, candles, inds, w, h, adjust="none_close", drawings=None,
                tool=None, pts=None, small=False, with_vol=True):
        S = []
        GOLD, BLUE, ORANGE, RED, GREEN, TXT, TXT2 = self.GOLD, self.BLUE, self.ORANGE, self.RED, self.GREEN, self.TXT, self.TXT2
        cmap = dict(gold=GOLD, blue=BLUE, orange=ORANGE, purple=PURPLE, gray=TXT2)
        if not candles:
            return S, None
        x0, x1, y0, yp1, y1 = self._geom(w, h, small)
        n = len(candles)
        is_line = adjust.endswith("_last")
        hi = max(c["h"] for c in candles)
        lo = min(c["l"] for c in candles)
        if hi <= lo:
            hi = lo + 1
        pad = (hi - lo) * 0.05
        hi += pad; lo -= pad
        step = (x1 - x0) / max(1, n)
        bw = max(1.0, min(9.0, step * 0.62))

        def px(i):
            return x0 + (i + 0.5) * step

        def py(v):
            return yp1 - (v - lo) / (hi - lo) * (yp1 - y0)

        # grid + labels
        if not small:
            for k in range(5):
                v = lo + (hi - lo) * k / 4
                yy = py(v)
                S.append(cv.Line(x0, yy, x1, yy, paint=ft.Paint(color=self.op(0.08, self.W), stroke_width=1)))
                S.append(cv.Text(x1 + 4, yy - 6, f"{v:,.0f}",
                                 style=ft.TextStyle(size=8, color=TXT2)))
        # volume
        if with_vol and not small:
            vmax = max((c["v"] for c in candles), default=0) or 1
            vh = y1 - yp1 - 2
            for i, c in enumerate(candles):
                hh = max(1.0, c["v"] / vmax * vh)
                col = self.op(0.35, GREEN if c["c"] >= c["o"] else RED)
                S.append(cv.Rect(px(i) - bw / 2, y1 - hh, bw, hh, paint=ft.Paint(color=col)))
        # candles / line
        if is_line:
            prev = None
            for i, c in enumerate(candles):
                v = c["last"] or c["c"]
                if prev is not None:
                    S.append(cv.Line(prev[0], prev[1], px(i), py(v),
                                     paint=ft.Paint(color=BLUE, stroke_width=1.4, style=ft.PaintingStyle.STROKE)))
                prev = (px(i), py(v))
        else:
            up, dn = GREEN, RED
            for i, c in enumerate(candles):
                col = up if c["c"] >= c["o"] else dn
                x = px(i)
                S.append(cv.Line(x, py(c["h"]), x, py(c["l"]),
                                 paint=ft.Paint(color=col, stroke_width=1)))
                top = py(max(c["o"], c["c"])); bot = py(min(c["o"], c["c"]))
                S.append(cv.Rect(x - bw / 2, top, bw, max(1.0, bot - top),
                                 paint=ft.Paint(color=col)))
        # overlays
        for name in inds or []:
            if name not in AN.INDICATORS or AN.INDICATORS[name][1] != "overlay":
                continue
            try:
                res = AN.compute_indicator(name, candles)
            except Exception:
                continue
            for _lab, vals, ckey in res["lines"]:
                col = cmap.get(ckey, TXT2)
                prev = None
                for i, v in enumerate(vals):
                    if v is None or v > hi or v < lo:
                        prev = None
                        continue
                    p = (px(i), py(v))
                    if prev is not None:
                        S.append(cv.Line(prev[0], prev[1], p[0], p[1],
                                         paint=ft.Paint(color=col, stroke_width=1.2,
                                                        style=ft.PaintingStyle.STROKE)))
                    prev = p
        # drawings (anchor: rel index from last candle)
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
        # pending points
        for rel, price in pts or []:
            S.append(cv.Circle(dpx(rel), dpy(price), 3, paint=ft.Paint(color=ORANGE)))
        if tool and len(pts or []) >= 1 and tool in ("trend", "fibo", "channel") and len(pts or []) >= 2:
            S.append(cv.Line(dpx(pts[0][0]), dpy(pts[0][1]), dpx(pts[-1][0]), dpy(pts[-1][1]),
                             paint=ft.Paint(color=ORANGE, stroke_width=1, style=ft.PaintingStyle.STROKE)))
        # date labels
        if not small:
            fmt = lambda d: (f"{str(d)[:4]}/{str(d)[4:6]}/{str(d)[6:8]}" if len(str(d)) == 8
                             else f"{str(d)[8:10]}:{str(d)[10:12]}")
            S.append(cv.Text(x0, y1 + 3, fmt(candles[0]["d"]),
                             style=ft.TextStyle(size=8, color=TXT2)))
            S.append(cv.Text(max(x0, x1 - 56), y1 + 3, fmt(candles[-1]["d"]),
                             style=ft.TextStyle(size=8, color=TXT2)))
        geo = dict(x0=x0, x1=x1, y0=y0, yp1=yp1, y1=y1, lo=lo, hi=hi, step=step, n=n)
        return S, geo

    def _panel_shapes(self, name, candles, w, h=74):
        S = []
        x0, x1, y0, yp1, y1 = 4, w - 46, 4, h - 4, h - 4
        if not candles:
            return S
        try:
            res = AN.compute_indicator(name, candles)
        except Exception:
            return S
        cmap = dict(gold=self.GOLD, blue=self.BLUE, orange=self.ORANGE, purple=PURPLE, gray=self.TXT2)
        vals = [v for _l, arr, _c in res["lines"] for v in arr if v is not None]
        if not vals:
            return S
        hi, lo = max(vals), min(vals)
        if hi <= lo:
            hi = lo + 1
        step = (x1 - x0) / max(1, len(candles))
        for k in range(3):
            v = lo + (hi - lo) * k / 2
            yy = y1 - (v - lo) / (hi - lo) * (y1 - y0)
            S.append(cv.Line(x0, yy, x1, yy, paint=ft.Paint(color=self.op(0.07, self.W), stroke_width=1)))
            S.append(cv.Text(x1 + 4, yy - 6, f"{v:,.1f}", style=ft.TextStyle(size=8, color=self.TXT2)))
        if name == "rsi":
            for lv in (30, 70):
                yy = y1 - (lv - lo) / (hi - lo) * (y1 - y0)
                S.append(cv.Line(x0, yy, x1, yy, paint=ft.Paint(color=self.op(0.25, self.ORANGE), stroke_width=0.8)))
        for _lab, arr, ckey in res["lines"]:
            col = cmap.get(ckey, self.TXT2)
            prev = None
            for i, v in enumerate(arr):
                if v is None:
                    prev = None
                    continue
                p = (x0 + (i + 0.5) * step, y1 - (v - lo) / (hi - lo) * (y1 - y0))
                if prev is not None:
                    S.append(cv.Line(prev[0], prev[1], p[0], p[1],
                                     paint=ft.Paint(color=col, stroke_width=1.2, style=ft.PaintingStyle.STROKE)))
                prev = p
        lab = " / ".join(f"{l}: {next((v for v in reversed(arr) if v is not None), 0):,.1f}"
                         for l, arr, _ in res["lines"])
        S.append(cv.Text(x0 + 2, 2, lab, style=ft.TextStyle(size=8, color=self.TXT2)))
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
            return  # پایین‌تر از ناحیهٔ قیمت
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

    # ---------- UI pieces ----------
    def _locked(self, label):
        return self.chip("🔒 " + label, self.ORANGE)

    def _select_chips(self, items, cur, cb, col=None):
        return ft.Row(spacing=6, run_spacing=6, wrap=True, rtl=True, controls=[
            self.pill(lab, cur == key, col or self.BLUE, lambda e, k=key: cb(k))
            for key, lab in items])

    def tab(self):
        S = self.S
        caps = S.get("caps") or {}
        ch = S["chart"]
        out = []
        sym = self._c_sym()
        st = self._stock(sym) if sym else None
        if not sym or not st:
            return ft.ListView(expand=True, controls=[ft.Text("نمادی برای نمودار انتخاب نشد", size=12, color=self.TXT2)])

        # ---- header + symbol chooser ----
        q = (ch.get("q") or "").strip().lower()
        cands = [x for x in S["stocks"] if x.get("price") and self.is_main(x)]
        if q:
            cands = [x for x in cands if q in (x["sym"] + x["name"]).lower()]
        wl_syms = []
        for m in S["lists"].get(S.get("lactive", ""), []):
            if self._stock(m) and m not in wl_syms:
                wl_syms.append(m)
        quick = wl_syms[:8] or [x["sym"] for x in cands[:8]]
        c = self.chg(st, "1d") or 0
        out.append(ft.Row(rtl=True, spacing=6, controls=[
            ft.Column(expand=True, spacing=0, controls=[
                ft.Text(f"{st['sym']} — {st['name']}", size=14, color=self.TXT, weight=ft.FontWeight.BOLD),
                ft.Text(f"{self.money(st['price'])} ریال • {self.dec(abs(c),2)}٪",
                        size=11, color=self.GREEN if c >= 0 else self.RED)]),
            self.chip("● زنده" if st.get("live") else ("✓ مرجع" if st.get("verified") else "◌ بدون داده"),
                      self.BLUE if st.get("live") else (self.GREEN if st.get("verified") else self.ORANGE))]))
        tq = ft.TextField(hint_text="جستجوی نماد…", value=ch.get("q", ""), width=150,
                          border_radius=999, filled=True, fill_color=self.SURF, border_color=self.LINE,
                          text_size=12, color=self.TXT, content_padding=10, hint_style=ft.TextStyle(color=self.TXT2),
                          on_submit=lambda e: (ch.update(q=e.control.value or ""), self.render()),
                          prefix_icon=self.IC.SEARCH)
        out.append(ft.Row(rtl=True, spacing=6, controls=[
            tq, self.pill("اعمال", False, self.BLUE, lambda e: (ch.update(q=tq.value or ""), self.render()))]))
        out.append(ft.Row(spacing=6, scroll=ft.ScrollMode.AUTO, rtl=True, controls=[
            self.pill(s, sym == s, self.ORANGE, lambda e, s=s: self.open_chart(s)) for s in quick]))
        if q:
            out.append(ft.Row(spacing=6, run_spacing=6, wrap=True, rtl=True, controls=[
                self.pill(x["sym"], sym == x["sym"], self.BLUE, lambda e, s=x["sym"]: self.open_chart(s))
                for x in cands[:24]]))

        # ---- timeframe ----
        def set_tf(k):
            if k in _INTRA and not caps.get("intraday"):
                self.toast("تایم‌فریم میان‌روز در پلن طلایی و پلاتینیوم فعال است 🔒")
                return
            ch["tf"] = k
            ch["pts"] = []
            self.render()

        tf_ctrls = []
        for k, lab in _TF:
            locked = k in _INTRA and not caps.get("intraday")
            tf_ctrls.append(self.pill(("🔒" if locked else "") + lab, ch["tf"] == k,
                                      self.BLUE if not locked else self.TXT2, lambda e, k=k: set_tf(k)))
        out.append(ft.Row(rtl=True, spacing=4, controls=[ft.Text("تایم:", size=10, color=self.TXT2)] +
                          [ft.Row(spacing=4, controls=tf_ctrls, scroll=ft.ScrollMode.AUTO)]))

        # ---- adjust ----
        def set_adj(k):
            if k != "none_close" and k != "none_last" and not caps.get("adjust"):
                self.toast("روش‌های تعدیل قیمت در پلن طلایی و پلاتینیوم فعال است 🔒")
                return
            ch["adjust"] = k
            self.render()

        adj_ctrls = [self.pill(("🔒" if not caps.get("adjust") and k not in ("none_close", "none_last") else "")
                               + lab, ch["adjust"] == k, self.GOLD,
                               lambda e, k=k: set_adj(k))
                     for k, lab in AN.ADJUST_METHODS]
        out.append(ft.Row(rtl=True, spacing=4, controls=[
            ft.Text("تعدیل:", size=10, color=self.TXT2),
            ft.Row(spacing=4, controls=adj_ctrls, scroll=ft.ScrollMode.AUTO)]))

        # ---- n + indicators ----
        def set_n(k):
            ch["n"] = int(k); ch["replay"] = 0; self.render()
        out.append(ft.Row(rtl=True, spacing=6, controls=[
            ft.Text("بازه:", size=10, color=self.TXT2),
            ft.Row(spacing=4, controls=[self.pill(lab, str(ch["n"]) == k, self.BLUE,
                                                 lambda e, k=k: set_n(k)) for k, lab in _NCH]),
            self.pill("مولتی‌چارت" + (" 🔒" if caps.get("multichart", 1) < 2 else ""),
                      ch.get("multi", False), self.ORANGE, lambda e: self._toggle_multi())]))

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
        ind_ctrls = []
        for name, (lab, kind, free) in AN.INDICATORS.items():
            locked = not free and not caps.get("advanced_indicators")
            ind_ctrls.append(self.pill(("🔒" if locked else "") + lab, name in ch.get("inds", []),
                                       self.ORANGE if not locked else self.TXT2,
                                       lambda e, n=name: toggle_ind(n)))
        out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True,
                          controls=[ft.Text("اندیکاتور:", size=10, color=self.TXT2)] + ind_ctrls))

        # ---- data prep ----
        tf = ch["tf"]; adjust = ch["adjust"]
        candles, src = self._candles(sym, tf, adjust)
        note = None
        if tf in _INTRA and not candles:
            note = ("کندل میان‌روز از اسنپ‌شات‌های زندهٔ خود اپ ساخته می‌شود و هنوز دادهٔ کافی نیست. "
                    "اپ را در حالت «● زنده» باز بگذارید. فعلاً نمودار روزانه نمایش داده می‌شود.")
            candles, src = self._candles(sym, "1d", adjust)
        if not candles and tf not in _INTRA:
            self.ensure_hist(sym)
            note = ("تاریخچهٔ روزانهٔ این نماد هنوز دریافت نشده است. "
                    + ("در حال دریافت از TSETMC…" if st.get("code") else
                       "برای دریافت تاریخچه، دادهٔ زندهٔ TSETMC لازم است (تب بازار ← همگام‌سازی)."))
        n_lim = int(ch["n"]) or 0
        visible = candles[-n_lim:] if n_lim else candles
        visible = visible[-1000:]
        replay = ch.get("replay") or 0
        if replay and candles:
            replay = max(5, min(len(visible), int(replay)))
            k_show = len(candles) - len(visible) + replay
            visible = candles[:k_show][-1000:]
        if not visible and candles:
            visible = candles[-90:]

        # ---- main chart ----
        W, H = 330, 210
        if visible:
            shapes, geo = self._shapes(visible, ch.get("inds"), W, H, adjust,
                                       drawings=ch.get("drawings"), tool=ch.get("tool"),
                                       pts=ch.get("pts"))
            ch["_geom"] = geo
            ch["visible_candles"] = True
            canvas = cv.Canvas(width=W, height=H, shapes=shapes)
            main_chart = ft.GestureDetector(content=canvas,
                                            on_tap_down=lambda e: self._tap(e, W, H))
        else:
            ch["visible_candles"] = False
            main_chart = ft.Container(width=W, height=H, border_radius=12, bgcolor=self.SURF,
                                      alignment=ft.Alignment(0, 0),
                                      content=ft.ProgressRing(width=24, height=24) if st.get("code") and src == "none" and tf not in _INTRA
                                      else ft.Text("داده‌ای برای نمایش نیست", size=11, color=self.TXT2))
        out.append(ft.Container(padding=6, border_radius=14, bgcolor=self.op(0.04, self.W),
                                border=ft.Border.all(1, self.LINE),
                                content=ft.Column(spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                                  controls=[main_chart])))
        if note:
            out.append(ft.Text(note, size=9, color=self.ORANGE))

        # ---- sub panel (first panel indicator) ----
        panel_ind = next((i for i in ch.get("inds", [])
                          if i in AN.INDICATORS and AN.INDICATORS[i][1] == "panel"), None)
        if panel_ind and visible:
            pshapes = self._panel_shapes(panel_ind, visible, W, 74)
            out.append(ft.Container(padding=4, border_radius=12, bgcolor=self.op(0.04, self.W),
                                    border=ft.Border.all(1, self.LINE),
                                    content=cv.Canvas(width=W, height=74, shapes=pshapes)))

        # ---- replay ----
        if note is None and candles and tf not in _INTRA:
            if replay:
                def on_slider(e):
                    ch["replay"] = int(e.control.value or 0)
                    self.render()
                out.append(ft.Row(rtl=True, spacing=6, controls=[
                    ft.Text("بازپخش:", size=10, color=self.TXT2),
                    ft.Container(expand=True, content=ft.Slider(
                        min=5, max=max(6, len(visible)), divisions=max(1, len(visible) - 5),
                        value=replay, active_color=self.ORANGE, on_change_end=on_slider)),
                    self.chip(f"{self.fa(len(visible))} / {self.fa(min(len(candles), int(caps.get('replay', 1000))))}",
                              self.ORANGE)]))
            else:
                out.append(ft.Row(rtl=True, spacing=6, controls=[
                    self.pill("▶ بازپخش نمودار", False, self.ORANGE,
                              lambda e: (ch.update(replay=max(6, min(len(visible), int(caps.get("replay", 1000))) - 15)),
                                         self.render())),
                    ft.Text(f"حداکثر {self.fa(caps.get('replay', 100))} کندل", size=9, color=self.TXT2)]))
        if candles and tf in _INTRA and visible:
            out.append(ft.Text("کندل میان‌روز از اسنپ‌شات‌های زنده ساخته شده است "
                               f"({self.fa(len(visible))} کندل)", size=9, color=self.BLUE))

        # ---- drawing tools ----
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
        if ch.get("tool"):
            need = _TOOL_NEED.get(ch["tool"], 2)
            out.append(ft.Text(f"روی نمودار بزن تا نقاط «{dict(_TOOLS)[ch['tool']]}» را بگذاری "
                               f"({self.fa(len(ch.get('pts', [])))} از {self.fa(need)})", size=9, color=self.ORANGE))

        # ---- save analysis ----
        name_tf = ft.TextField(hint_text="نام تحلیل…", value=ch.get("name", ""), expand=True, border_radius=10,
                               filled=True, fill_color=self.SURF, border_color=self.LINE, text_size=11,
                               color=self.TXT, content_padding=8, hint_style=ft.TextStyle(color=self.TXT2))
        max_save = int(caps.get("save_analyses", 0))

        def do_save(_):
            nm = (name_tf.value or "").strip() or f"{sym} {tf}"
            try:
                if max_save and DB.count_analyses() >= max_save:
                    self.toast(f"سقف ذخیرهٔ تحلیل در این پلن {self.fa(max_save)} است ⚠")
                    return
                DB.save_analysis(nm, sym, tf, adjust, ch.get("inds", []), ch.get("drawings", []))
                self.S["order_rev"] = self.S.get("order_rev", 0) + 1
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
                                                           self.S.__setitem__("order_rev", self.S.get("order_rev", 0) + 1),
                                                           self.render()))]))
            out.append(ft.Container(padding=10, border_radius=12, bgcolor=self.SURF,
                                    border=ft.Border.all(1, self.LINE),
                                    content=ft.Column(spacing=6, controls=[
                                        ft.Text("تحلیل‌های ذخیره‌شده", size=11, color=self.TXT2)] + rows)))

        # ---- multi chart ----
        if ch.get("multi"):
            out += self._multi_view(caps)
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)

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
                  pts=[], tool=None, multi=False, name="")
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
        for x in S["stocks"]:
            if x.get("price") and len(syms) < n_max and x["sym"] not in syms:
                syms.append(x["sym"])
        syms = syms[:n_max]
        tiles = []
        Wm, Hm = 158, 96
        for sym in syms:
            st = self._stock(sym)
            rows = (S.get("ph") or {}).get(sym) or []
            if not rows:
                self.ensure_hist(sym)
            cands = AN.to_candles(rows)[-40:]
            if cands:
                shapes, _ = self._shapes(cands, [], Wm, Hm, "none_close", small=True, with_vol=False)
                mini = cv.Canvas(width=Wm, height=Hm, shapes=shapes)
            else:
                mini = ft.Container(width=Wm, height=Hm, alignment=ft.Alignment(0, 0),
                                    content=ft.Text("در انتظار تاریخچه…", size=9, color=self.TXT2))
            c = self.chg(st, "1d") or 0
            tiles.append(ft.Container(width=Wm + 8, padding=4, border_radius=12, bgcolor=self.SURF,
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
