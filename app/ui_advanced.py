# ویوهای پیشرفته: طلا و نقره، پلن‌ها، نقشهٔ بازار، سازندهٔ فیلتر، زنجیرهٔ اختیار، رمزارز، بنیادی/کدال
import json
import math
import threading
import time
import flet as ft
import flet.canvas as cv
from services import analytics as AN
from services import gold as GOLD
from services import plans as PL
from services import store as DB
from services import news as NEWS
from services import crypto as XC
from services import report_status as RSTAT
from ui_chart import ChartView

PURPLE = "#B388FF"
PORT_COLORS = [("#FFC24B", "GOLD"), ("#4FA3FF", "BLUE"), ("#19C97E", "GREEN"),
               ("#F7931A", "ORANGE"), ("#B388FF", "PURPLE"), ("#F6465D", "RED")]
F_FIELDS = [("chg", "بازدهی روز٪"), ("r1w", "بازدهی هفته٪"), ("power", "قدرت خریدار"),
            ("ratio", "نسبت حجم"), ("flow", "پول حقیقی (م.ت)"), ("pe", "P/E"), ("eps", "EPS"),
            ("price", "قیمت"), ("val", "ارزش معاملات (همت)"), ("ind", "صنعت")]
F_OPS = [(">=", "≥"), ("<=", "≤"), (">", ">"), ("<", "<"), ("=", "=")]
MAP_LAYERS = [("chg", "بازدهی روز"), ("value", "ارزش معاملات"), ("vol", "حجم معاملات"),
              ("power", "قدرت خریدار"), ("flow", "پول حقیقی"), ("ratio", "نسبت حجم"),
              ("pressure", "فشار عرضه/تقاضا"), ("week", "بازدهی هفته")]


class Advanced:
    def __init__(self, ctx):
        self.__dict__.update(ctx)
        self.S = ctx["S"]
        S = self.S
        S.setdefault("gold", None); S.setdefault("gold_busy", False); S.setdefault("gold_err", None)
        S.setdefault("gold_form", dict(asset="geram18", side="buy", qty="", price=""))
        S.setdefault("gold_scn", dict(usd="0", ons="0", res=None))
        S.setdefault("gold_fund_mode", "value")
        S.setdefault("map_on", False); S.setdefault("map_layer", "value")
        S.setdefault("fconds", []); S.setdefault("fcomb", "and")
        S.setdefault("ff", "chg"); S.setdefault("fo", ">="); S.setdefault("fv", ""); S.setdefault("f_ind", None)
        S.setdefault("opt", None); S.setdefault("opt_busy", False); S.setdefault("opt_err", None)
        S.setdefault("opt_ua", None); S.setdefault("opt_exp", None)
        S.setdefault("codal", {}); S.setdefault("codal_busy", set())
        S.setdefault("plan_open", False)
        S.setdefault("chart", {})
        S.setdefault("news", None); S.setdefault("news_busy", False); S.setdefault("news_err", None)
        S.setdefault("news_mode", "news")
        S.setdefault("diag_open", False); S.setdefault("diag_res", None); S.setdefault("diag_busy", False)
        S.setdefault("coin_sel", None); S.setdefault("coin_rial", False); S.setdefault("coin_hist", {})
        S.setdefault("saved_filters", [])
        S.setdefault("pf_form", dict(side="buy", qty="", price=""))
        S.setdefault("ind_sel", None); S.setdefault("ps_sym", None)
        self.chart_view = ChartView(ctx)

    # ================= common =================
    def plan_chip(self):
        caps = self.S.get("caps") or {}
        lab = ("🎁 " if caps.get("trial") else "پلن: ") + caps.get("name", "پایه")
        if caps.get("trial"):
            lab += f" ({self.fa(caps.get('trial_left_days', 0))} روز)"
        return self.pill(lab, True, self.GOLD, lambda e: (self.S.update(plan_open=not self.S.get("plan_open")), self.render()))

    def plan_sheet(self):
        S = self.S
        if not S.get("plan_open"):
            return ft.Container(visible=False)
        caps = S.get("caps") or {}
        cur = caps.get("key", "free")
        body = [ft.Row(rtl=True, spacing=6, controls=[
            ft.Text("اشتراک‌ها و پلن‌ها", size=14, color=self.GOLD, weight=ft.FontWeight.BOLD, expand=True),
            self.pill("✕ بستن", False, self.TXT2, lambda e: (S.update(plan_open=False), self.render()))])]
        if caps.get("trial"):
            body.append(ft.Container(padding=8, border_radius=10, bgcolor=self.op(0.15, self.GREEN),
                                     content=ft.Text(f"🎁 هدیهٔ ثبت‌نام: {self.fa(caps.get('trial_left_days', 0))} روز اشتراک طلایی فعال است.",
                                                     size=11, color=self.TXT)))
        cards = []
        for key in PL.ORDER:
            p = PL.raw_caps(key)
            act = cur == key
            feats = []
            if p.get("gold"):
                feats.append("داشبورد طلا/نقره")
            if p.get("options"):
                feats.append("زنجیرهٔ اختیار + یونانی‌ها")
            if p.get("reports"):
                feats.append("گزارش پرتفولیو/تولید و فروش")
            if p.get("industry_filter"):
                feats.append("فیلتر صنایع")
            if p.get("advanced_indicators"):
                feats.append("اندیکاتور پیشرفته")
            price = "رایگان" if not p["price_month"] else (
                f"{self.money(p['price_month'])} تومان/ماه • {self.money(p['price_year'])} تومان/سال")
            cards.append(ft.Container(padding=10, border_radius=12, bgcolor=self.SURF,
                                     border=ft.Border.all(1, self.ORANGE if act else self.LINE),
                                     content=ft.Column(spacing=4, controls=[
                                         ft.Row(rtl=True, controls=[
                                             ft.Text(p["name"], size=13, color=self.TXT, weight=ft.FontWeight.BOLD, expand=True),
                                             self.chip("فعال" if act else "انتخاب", self.GREEN if act else self.TXT2, True)]),
                                         ft.Text(price, size=10, color=self.GOLD),
                                         ft.Text(f"دیده‌بان {self.fa(p['lists'])} • هر لیست {self.fa(p['symbols'])} نماد • "
                                                 f"{self.fa(p['alerts'])} هشدار هم‌زمان • مولتی‌چارت {self.fa(p['multichart'])} • "
                                                 f"ریپلی {self.fa(p['replay'])} کندل", size=9, color=self.TXT2),
                                         ft.Row(spacing=4, run_spacing=4, wrap=True, rtl=True, controls=[
                                             self.chip(f, self.BLUE) for f in feats]) if feats else ft.Container(),
                                         ft.Row(rtl=True, controls=[
                                             self.pill("انتخاب این پلن", act, self.ORANGE,
                                                      lambda e, k=key: self._set_plan(k))])])))
        body.append(ft.Container(height=340, content=ft.ListView(spacing=8, padding=0, controls=cards)))
        adds = PL.CFG.get("addons", {})
        if adds:
            body.append(ft.Text("اشتراک‌های اختصاصی: " + " • ".join(
                f"{v['name']} {self.money(v['price_month'])} تومان/ماه" for v in adds.values()),
                size=9, color=self.TXT2))
        body.append(ft.Text("توجه: در این نسخه درگاه پرداخت فعال نیست؛ انتخاب پلن محلی است و برای فروش واقعی باید درگاه پرداخت اضافه شود.",
                            size=9, color=self.ORANGE))
        try:
            gaps = [f"{sid} ({name})" for sid, name, st, _n in RSTAT.STATUS if st != "done"]
            body.append(ft.Text("موارد ناقص یا پیاده‌نشدهٔ گزارش (شفاف):", size=9, color=self.TXT2, weight=ft.FontWeight.BOLD))
            body.append(ft.Text(" • ".join(gaps), size=8, color=self.TXT2))
            body.append(ft.Text("شرح کامل هر مورد در docs/STATUS_v5.md", size=8, color=self.TXT2))
        except Exception:
            pass
        return ft.Container(padding=12, border_radius=14, bgcolor=self.SURF,
                            border=ft.Border.all(1, self.op(0.5, self.GOLD)),
                            content=ft.Column(spacing=8, controls=body))

    def _set_plan(self, key):
        S = self.S
        S["plan_key"] = key
        try:
            S["first_seen"] = ""  # با انتخاب دستی، هدیهٔ آزمایشی حذف می‌شود
            S["caps"] = PL.effective(key)
        except Exception:
            pass
        S["plan_open"] = False
        self.persist()
        self.toast(f"پلن «{PL.raw_caps(key)['name']}» انتخاب شد ✅")
        self.render()

    # ================= chart =================
    def chart_tab(self):
        return self.chart_view.tab()

    def open_chart(self, sym):
        self.chart_view.open_chart(sym)

    # ================= market map =================
    def map_bar(self):
        S = self.S
        return ft.Row(rtl=True, spacing=6, controls=[
            self.pill("🗺 نقشهٔ بازار", bool(S.get("map_on")), self.BLUE,
                      lambda e: (S.update(map_on=not S.get("map_on")), self.render()),
                      "نمای حبابی/نقشه‌ای بازار با لایه‌های تحلیلی")])

    def _has_ct(self, s):
        return bool(s.get("bi_v") or s.get("si_v") or s.get("bi_c") or s.get("si_c") or s.get("bn_v") or s.get("sn_v"))

    def _layer_val(self, s, layer):
        if layer == "chg":
            return s.get("d") or 0
        if layer == "week":
            return self.real_ret(s["sym"], "1w")
        if layer == "value":
            return s.get("value_b") or 0
        if layer == "vol":
            return s.get("vol") or 0
        if layer == "power":
            if not self._has_ct(s):
                return None
            return s.get("power") if (s.get("power") or 0) > 0 else None
        if layer == "flow":
            if not (s.get("bi_v") or s.get("si_v")):
                return None
            return (s.get("flow") or 0) / 1000.0  # میلیارد تومان
        if layer == "ratio":
            return self.ratio(s) if (s.get("avg") or 0) else None
        if layer == "pressure":
            if not (s.get("bi_v") or s.get("si_v")):
                return None
            return AN.order_pressure(s.get("bi_v") or 0, s.get("si_v") or 0)
        return None

    def _layer_fmt(self, s, layer):
        v = self._layer_val(s, layer)
        if v is None:
            return ""
        if layer in ("chg", "week"):
            return ("+" if v >= 0 else "") + self.dec(v, 2) + "٪"
        if layer == "value":
            return self.dec(v / 10.0, 1) + " همت"
        if layer == "vol":
            return self.dec(v, 1) + " م سهم"
        if layer == "power":
            return self.dec(v, 2) + "×"
        if layer == "flow":
            return ("+" if v >= 0 else "") + self.dec(v, 1) + " م.ت"
        if layer == "ratio":
            return self.dec(v, 1) + "×"
        if layer == "pressure":
            return ("+" if v >= 0 else "") + self.dec(v, 2)
        return ""

    def _layer_color(self, s, layer):
        v = self._layer_val(s, layer) or 0
        if layer in ("chg", "week"):
            return self.GREEN if v >= 0 else self.RED
        if layer == "power":
            return self.GREEN if v >= 1.3 else (self.RED if v < 0.9 else self.BLUE)
        if layer == "flow":
            return self.GREEN if v >= 0 else self.RED
        if layer == "pressure":
            return self.GREEN if v > 0.1 else (self.RED if v < -0.1 else self.BLUE)
        if layer == "value":
            return self.GOLD
        if layer == "vol":
            return self.BLUE
        if layer == "ratio":
            return self.ORANGE
        return self.BLUE

    def _layer_candidates(self, layer, stocks):
        out = []
        for s in stocks:
            v = self._layer_val(s, layer)
            if v is None:
                continue
            out.append((s, v))
        return out

    def map_view(self):
        S = self.S
        layer = S.get("map_layer") or "value"
        out = [ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
            self.pill(lab, layer == k, self.BLUE, lambda e, k=k: (S.update(map_layer=k), self.render()))
            for k, lab in MAP_LAYERS])]
        stocks = [s for s in S["stocks"] if s.get("price") and self.is_main(s)]
        cands = self._layer_candidates(layer, stocks)
        if layer in ("chg", "week", "power", "flow", "pressure"):
            cands.sort(key=lambda t: abs(t[1]), reverse=True)
        else:
            cands.sort(key=lambda t: t[1], reverse=True)
        top = cands[:42]
        if not stocks:
            out.append(ft.Container(padding=14, border_radius=14, bgcolor=self.SURF, border=ft.Border.all(1, self.LINE),
                                    content=ft.Text("داده‌ای برای نقشه نیست. ابتدا دادهٔ بازار را به‌روز کن.", size=11, color=self.TXT2)))
            return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)
        if top and all(abs(v) < 1e-9 for _s, v in top):
            top = []
        if not top:
            if layer in ("power", "flow", "pressure"):
                msg = "دادهٔ حقیقی/حقوقی برای این لایه هنوز نرسیده است. چند لحظه بعد دوباره نگاه کن یا یکی از لایه‌های «ارزش معاملات» یا «بازدهی روز» را ببین."
            elif layer in ("chg", "week"):
                msg = "تغییر قیمت در این لحظه صفر است (بازار بسته یا تعطیل). با باز شدن بازار، نمادها و رنگ‌ها به‌روز می‌شوند."
            elif layer in ("value", "vol"):
                msg = "در این لحظه معامله‌ای ثبت نشده است (بازار بسته یا تعطیل). حجم و ارزش امروز در دسترس نیست."
            else:
                msg = "برای این لایه تاریخچهٔ کافی موجود نیست. چند لحظه بعد دوباره نگاه کن."
            out.append(ft.Container(padding=14, border_radius=14, bgcolor=self.SURF, border=ft.Border.all(1, self.LINE),
                                    content=ft.Text(msg, size=11, color=self.TXT2)))
            return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)
        out.append(ft.Container(padding=10, border_radius=14, bgcolor=self.SURF,
                                border=ft.Border.all(1, self.LINE),
                                content=ft.Row(rtl=True, spacing=6, controls=[
                                    ft.Text(f"نقشهٔ بازار — {dict(MAP_LAYERS).get(layer, layer)}",
                                            size=12, color=self.TXT, weight=ft.FontWeight.BOLD, expand=True),
                                    self.chip(f"{self.fa(len(top))} نماد برتر", self.BLUE)])))
        maxabs = max((abs(v) for _s, v in top), default=1) or 1
        try:
            pw = int(getattr(self.page, "width", 0) or 380)
        except Exception:
            pw = 380
        tile_w = max(90, min(160, int((pw - 40) / 3)))
        tiles = []
        for s, v in top:
            col = self._layer_color(s, layer)
            opv = 0.16 + 0.5 * min(1.0, abs(v) / maxabs)
            tiles.append(ft.Container(
                width=tile_w, height=52, padding=5, border_radius=10, bgcolor=self.op(min(0.78, opv), col),
                border=ft.Border.all(1, self.op(0.45, col)), tooltip=s.get("name") or s["sym"],
                on_click=lambda e, s=s: (self.ensure_stock(s["sym"]),
                                         S.update(map_on=False, sym_view=s["sym"], tab=0), self.render()),
                content=ft.Column(spacing=0, alignment=ft.MainAxisAlignment.CENTER,
                                  horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                                      ft.Text(s["sym"], size=11, color=self.TXT, weight=ft.FontWeight.BOLD,
                                              max_lines=1, text_align=ft.TextAlign.CENTER),
                                      ft.Text(self._layer_fmt(s, layer), size=9, color=self.TXT, max_lines=1)])))
        out.append(ft.Row(spacing=4, run_spacing=4, wrap=True, rtl=True, controls=tiles))
        out.append(ft.Text("در هر لایه، نمادها بر اساس همان معیار انتخاب و مرتب می‌شوند؛ پس با عوض کردن لایه، "
                           "نمادها و رنگ‌ها تغییر می‌کنند. رنگ پررنگ‌تر = مقدار بزرگ‌تر. با زدن هر خانه، صفحهٔ نماد باز می‌شود. "
                           "«قدرت خریدار» و «پول حقیقی» از دادهٔ حقیقی/حقوقی TSETMC و «نسبت حجم» از تاریخچهٔ روزانه محاسبه می‌شود.",
                           size=8, color=self.DIM))
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)

    # ================= filter builder =================
    def filter_ui(self):
        S = self.S
        caps = S.get("caps") or {}
        adv_ok = bool(caps.get("advanced_filters"))
        ff = S.get("ff") or "chg"
        fo = S.get("fo") or ">="

        def save_filter(_):
            conds0 = S.get("fconds") or []
            if not conds0:
                self.toast("اول یک شرط اضافه کن تا بتوانی ذخیره کنی")
                return
            sf = S.setdefault("saved_filters", [])
            sf.insert(0, dict(name=f"فیلتر {self.fa(len(sf) + 1)}",
                              conds=json.loads(json.dumps(conds0)), comb=S.get("fcomb", "and")))
            S["saved_filters"] = sf[:20]
            self.persist(); self.toast("فیلتر ذخیره شد 💾")

        out = [ft.Container(height=1, bgcolor=self.LINE)]
        out.append(ft.Container(padding=11, border_radius=14, bgcolor=self.SURF, border=ft.Border.all(1, self.LINE),
                                content=ft.Row(rtl=True, spacing=8, controls=[
                                    ft.Container(width=34, height=34, border_radius=11, bgcolor=self.op(0.12, self.BLUE),
                                                 alignment=ft.Alignment(0, 0),
                                                 content=ft.Icon(getattr(self.IC, "TUNE", None) or self.IC.FILTER_ALT,
                                                                 size=18, color=self.BLUE)),
                                    ft.Column(expand=True, spacing=1, controls=[
                                        ft.Text("سازندهٔ فیلتر دلخواه", size=13, color=self.TXT, weight=ft.FontWeight.BOLD),
                                        ft.Text("۱) فیلد را بزن  ۲) عملگر را بزن  ۳) عدد را بنویس  ۴) دکمهٔ سبز را بزن",
                                                size=9, color=self.TXT2)])])))
        if not adv_ok:
            out.append(ft.Text("🔒 سازندهٔ فیلتر در پلن نقره‌ای و بالاتر فعال است.", size=10, color=self.ORANGE))
            return out

        def add_cond(_):
            if ff == "ind":
                if not caps.get("industry_filter"):
                    self.toast("فیلتر صنایع مخصوص پلن پلاتینیوم است 🔒"); return
                if not S.get("f_ind"):
                    self.toast("یک صنعت انتخاب کن"); return
                cond = dict(field=ff, op="=", val=S["f_ind"])
            else:
                raw = self.pnum(S.get("fv") or "")
                try:
                    val = float(raw)
                except ValueError:
                    self.toast("یک عدد وارد کن (مثلاً ۲ یا ۵) ⚠"); return
                cond = dict(field=ff, op=fo, val=val)
            S.setdefault("fconds", []).append(cond)
            S["fv"] = ""
            self.toast("شرط اضافه شد ✅ نتیجهٔ فیلتر بالای صفحه آمد")
            self.render()

        out.append(ft.Text("فیلد:", size=10, color=self.TXT2))
        out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
            self.pill(lab, ff == k, self.BLUE, lambda e, k=k: (S.update(ff=k, fv=""), self.render()))
            for k, lab in F_FIELDS]))
        if ff == "ind":
            inds = list(self.INDUSTRIES)[:24]
            out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
                self.pill(g, S.get("f_ind") == g, self.GOLD,
                          lambda e, g=g: (S.update(f_ind=g), self.render())) for g in inds]))
        else:
            vt = ft.TextField(hint_text="عدد… مثلاً ۲ یا ۵", value=S.get("fv", ""), width=118, border_radius=12,
                              filled=True, fill_color=self.CARD, border_color=self.LINE, text_size=13,
                              color=self.TXT, content_padding=9, keyboard_type=ft.KeyboardType.NUMBER,
                              hint_style=ft.TextStyle(color=self.TXT2, size=11),
                              on_change=lambda e: S.__setitem__("fv", e.control.value),
                              on_submit=lambda e: add_cond(e))
            out.append(ft.Row(rtl=True, spacing=6, run_spacing=6, wrap=True, controls=[
                ft.Text("عملگر:", size=10, color=self.TXT2),
                ft.Row(spacing=4, controls=[self.pill(lab, fo == k, self.ORANGE,
                                                      lambda e, k=k: (S.update(fo=k), self.render()))
                                            for k, lab in F_OPS]),
                vt]))
        out.append(ft.Row(rtl=True, spacing=6, run_spacing=6, wrap=True, controls=[
            self.pill("＋ افزودن شرط و نمایش نتیجه", True, self.GREEN, add_cond),
            self.pill("💾 ذخیرهٔ فیلتر", False, self.BLUE, save_filter)]))
        conds = S.get("fconds") or []
        if conds:
            def fmt(c):
                fl = dict(F_FIELDS).get(c["field"], c["field"])
                if c["field"] == "ind":
                    return f"صنعت = {c['val']}"
                op = dict(F_OPS).get(c["op"], c["op"])
                v = c["val"]
                if c["field"] == "flow":
                    vs = f"{self.dec(v, 1)} میلیارد تومان"
                elif c["field"] == "val":
                    vs = f"{self.dec(v, 1)} همت"
                elif c["field"] in ("pe", "eps", "price"):
                    vs = self.money(v)
                else:
                    vs = f"{v:.2f}".rstrip("0").rstrip(".")
                return f"{fl} {op} {vs}"
            chips = [ft.Container(padding=ft.Padding(9, 5, 9, 5), border_radius=10, bgcolor=self.op(0.14, self.BLUE),
                                  content=ft.Row(spacing=5, controls=[
                                      ft.Text(fmt(c), size=10, color=self.TXT),
                                      ft.Container(content=ft.Icon(self.IC.CLOSE, size=13, color=self.RED), padding=2,
                                                   on_click=lambda e, c=c: (S["fconds"].remove(c), self.render()))]))
                     for c in conds]
            chips.append(self.pill("پاک‌کردن همه", False, self.RED, lambda e: (S.update(fconds=[]), self.render())))
            if len(conds) > 1:
                chips.append(self.pill("ترکیب: " + ("و (AND)" if S.get("fcomb", "and") == "and" else "یا (OR)"), False, self.ORANGE,
                                       lambda e: (S.update(fcomb="or" if S.get("fcomb", "and") == "and" else "and"), self.render())))
            out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=chips))
        if S.get("saved_filters"):
            out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
                ft.Text("ذخیره‌شده‌ها:", size=10, color=self.TXT2)] + [
                ft.Row(spacing=2, controls=[
                    self.pill(f["name"], False, self.GOLD,
                              lambda e, f=f: (S.update(fconds=json.loads(json.dumps(f["conds"])),
                                                       fcomb=f.get("comb", "and")), self.render())),
                    ft.Container(content=ft.Icon(self.IC.DELETE_OUTLINE, size=14, color=self.RED), padding=4,
                                 on_click=lambda e, f=f: (S["saved_filters"].remove(f), self.persist(), self.render()))])
                for f in S.get("saved_filters", [])]))
        return out

    def _cond_val(self, s, field):
        if field == "chg":
            return self.chg(s, "1d") or 0
        if field == "r1w":
            v = self.real_ret(s["sym"], "1w")
            return v if v is not None else (self.chg(s, "1w") or 0)
        if field == "power":
            return s.get("power") or 0
        if field == "ratio":
            return self.ratio(s)
        if field == "flow":
            return (s.get("flow") or 0) / 1000.0
        if field == "pe":
            return s.get("pe") or 0
        if field == "eps":
            return s.get("eps") or 0
        if field == "price":
            return s.get("price") or 0
        if field == "val":
            return (s.get("value_b") or 0) / 10.0  # همت
        if field == "ind":
            return self.GRP.get(s["sym"], "سایر")
        return None

    def filter_match(self, s):
        conds = self.S.get("fconds") or []
        if not conds:
            return True
        res = []
        for c in conds:
            v = self._cond_val(s, c["field"])
            if c["field"] == "ind":
                res.append(v == c["val"])
                continue
            if v is None:
                res.append(False)
                continue
            op = c["op"]; val = c["val"]
            res.append(v >= val if op == ">=" else v <= val if op == "<=" else
                       v > val if op == ">" else v < val if op == "<" else abs(v - val) < 1e-9)
        return all(res) if self.S.get("fcomb", "and") == "and" else any(res)

        # ================= crypto =================
    def _mini_line(self, vals, labels, w=330, h=110, color=None):
        """نمودار خطی کوچک با Canvas (vals خالی نیست)."""
        S = []
        col = color or self.GOLD
        x0, x1, y0, y1 = 4, w - 52, 6, h - 14
        hi, lo = max(vals), min(vals)
        if hi <= lo:
            hi = lo + 1
        n = len(vals)
        for k in range(3):
            v = lo + (hi - lo) * k / 2
            yy = y1 - (v - lo) / (hi - lo) * (y1 - y0)
            S.append(cv.Line(x0, yy, x1, yy, paint=ft.Paint(color=self.op(0.08, self.W), stroke_width=1)))
            S.append(cv.Text(x1 + 4, yy - 6, f"{v:,.0f}" if v > 100 else f"{v:,.2f}",
                             style=ft.TextStyle(size=8, color=self.TXT2)))
        prev = None
        for i, v in enumerate(vals):
            px = x0 + (i / max(1, n - 1)) * (x1 - x0)
            py = y1 - (v - lo) / (hi - lo) * (y1 - y0)
            if prev is not None:
                S.append(cv.Line(prev[0], prev[1], px, py,
                                 paint=ft.Paint(color=col, stroke_width=1.4, style=ft.PaintingStyle.STROKE)))
            prev = (px, py)
        for i, lab in ((0, labels[0]), (n - 1, labels[-1])):
            px = x0 + (i / max(1, n - 1)) * (x1 - x0)
            tx = max(x0, min(px - 20, x1 - 44))
            S.append(cv.Text(tx, h - 11, lab, style=ft.TextStyle(size=8, color=self.TXT2)))
        return cv.Canvas(width=w, height=h, shapes=S)

    def crypto_view(self):
        S = self.S
        caps = S.get("caps") or {}
        coins = S.get("coins") or {}
        rate = S.get("usd_irt") or 0
        rial_ok = bool(caps.get("crypto_rial"))
        out = [ft.Row(rtl=True, spacing=6, controls=[
            ft.Text("رمز ارزها — دلار (USDT) و ریال", size=13, color=self.TXT, weight=ft.FontWeight.BOLD, expand=True),
            self.pill("🔄 به‌روزرسانی", False, self.BLUE, lambda e: self.refresh_crypto())])]
        if not coins:
            out.append(ft.Text("در حال دریافت قیمت رمزارزها…", size=11, color=self.TXT2))
            return out
        if rate:
            out.append(ft.Text(f"نرخ تبدیل: ۱ دلار = {self.money(rate)} ریال", size=9, color=self.TXT2))
        sel = S.get("coin_sel") if S.get("coin_sel") in coins else None

        def pick(cid):
            S["coin_sel"] = cid
            self.fetch_coin_hist(cid)
            self.render()
        for cid, c in coins.items():
            pct = c.get("pct") or 0
            col = self.GREEN if pct >= 0 else self.RED
            rial_txt = self.money(c["rial"]) + " ریال" if c.get("rial") and rial_ok else "🔒 ریال"
            usd_txt = ("$" + self.fa(f"{c['usd']:,.4f}".rstrip("0").rstrip("."))) if c["usd"] < 100 else ("$" + self.money(c["usd"]))
            out.append(ft.Container(padding=10, border_radius=12, bgcolor=self.SURF,
                                    border=ft.Border.all(1, self.ORANGE if sel == cid else self.LINE),
                                    on_click=lambda e, cid=cid: pick(cid),
                                    content=ft.Row(rtl=True, spacing=8, controls=[
                                        ft.Column(expand=True, spacing=0, controls=[
                                            ft.Text(f"{c['name']} ({c.get('sym','')})", size=12, color=self.TXT,
                                                    weight=ft.FontWeight.BOLD),
                                            ft.Text(f"{usd_txt}  •  {rial_txt}", size=10, color=self.TXT2)]),
                                        self.chip(("▲" if pct >= 0 else "▼") + self.dec(abs(pct), 2) + "٪", col)])))
            if not rial_ok and cid == next(iter(coins)):
                out.append(ft.Text("🔒 نمایش قیمت ریالی رمزارز در پلن نقره‌ای و بالاتر فعال است.", size=9, color=self.ORANGE))
        if not sel:
            out.append(ft.Text("برای دیدن نمودار دلاری و ریالی، روی یک ارز بزن.", size=9, color=self.TXT2))
            return out
        c = coins[sel]
        hist = (S.get("coin_hist") or {}).get(sel)
        mode = "rial" if (S.get("coin_rial") and rial_ok) else "usd"
        out.append(ft.Row(rtl=True, spacing=6, controls=[
            ft.Text(f"نمودار {c['name']} (۳۰ روز)", size=12, color=self.TXT, weight=ft.FontWeight.BOLD, expand=True),
            self.pill("دلاری", mode == "usd", self.BLUE, lambda e: (S.update(coin_rial=False), self.render())),
            self.pill("ریالی" + ("" if rial_ok else " 🔒"), mode == "rial", self.GOLD,
                      lambda e: ((S.update(coin_rial=True), self.render()) if rial_ok
                                 else self.toast("نمودار ریالی رمزارز در پلن نقره‌ای و بالاتر فعال است 🔒")))]))
        if hist is None:
            self.fetch_coin_hist(sel)
            out.append(ft.Text("در حال دریافت تاریخچه از CoinGecko…", size=10, color=self.TXT2))
            return out
        if not hist:
            out.append(ft.Text("دریافت تاریخچه ناموفق بود.", size=10, color=self.RED))
            return out
        mult = rate if mode == "rial" else 1.0
        if mode == "rial" and not rate:
            out.append(ft.Text("نرخ دلار در دسترس نیست؛ نمودار دلاری نمایش داده می‌شود.", size=9, color=self.ORANGE))
            mult = 1.0
        vals = [p * mult for _, p in hist]
        labels = [time.strftime("%m/%d", time.localtime(ts)) for ts, _ in (hist[0], hist[-1])]
        out.append(ft.Container(padding=6, border_radius=12, bgcolor=self.op(0.04, self.W),
                                border=ft.Border.all(1, self.LINE),
                                content=self._mini_line(vals, labels, color=self.GOLD if mode == "rial" else self.BLUE)))
        chg = (vals[-1] / vals[0] - 1) * 100 if vals[0] else 0
        out.append(ft.Text(f"بازه: {self.dec(min(vals), 0)} تا {self.dec(max(vals), 0)} • تغییر ۳۰ روزه: {self.dec(chg, 2)}٪"
                           + (" (ریال)" if mode == "rial" and rate else " (دلار)"), size=9, color=self.TXT2))
        return out

    def fetch_coin_hist(self, cid):
        S = self.S
        if S.get("coin_hist", {}).get(cid) is not None:
            return
        busy = S.setdefault("coin_busy", set())
        if cid in busy:
            return
        busy.add(cid)

        def w():
            try:
                S.setdefault("coin_hist", {})[cid] = XC.history(cid, 30)
            except Exception:
                S.setdefault("coin_hist", {})[cid] = []
            finally:
                busy.discard(cid)
            try:
                self.render()
            except Exception:
                pass
        threading.Thread(target=w, daemon=True).start()

    # ================= options chain =================
    def option_view(self):
        S = self.S
        caps = S.get("caps") or {}
        out = [ft.Row(rtl=True, spacing=6, controls=[
            ft.Text("زنجیرهٔ اختیار معامله", size=13, color=self.TXT, weight=ft.FontWeight.BOLD, expand=True),
            self.pill("🔄 دریافت", False, self.BLUE, lambda e: self.load_options(force=True))])]
        if not caps.get("options"):
            out.append(ft.Container(padding=14, border_radius=14, bgcolor=self.SURF,
                                    border=ft.Border.all(1, self.op(0.4, self.ORANGE)),
                                    content=ft.Column(spacing=6, controls=[
                                        ft.Text("🔒 زنجیرهٔ اختیار معامله مخصوص پلن پلاتینیوم است.", size=12, color=self.ORANGE),
                                        ft.Text("شامل قیمت اعمال، سررسید، قیمت کال/پوت، حجم، موقعیت باز و یونانی‌ها (دلتا/گاما/تتا/وگا).",
                                                size=10, color=self.TXT2),
                                        self.pill("مشاهدهٔ پلن‌ها", True, self.GOLD,
                                                  lambda e: (S.update(plan_open=True, tab=0), self.render()))])))
            return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)
        if S.get("opt") is None and not S.get("opt_busy"):
            self.load_options()
        if S.get("opt_busy") and S.get("opt") is None:
            out.append(ft.Row(alignment=ft.MainAxisAlignment.CENTER, controls=[ft.ProgressRing(width=24, height=24)]))
            out.append(ft.Text("در حال دریافت زنجیرهٔ اختیار از TSETMC…", size=10, color=self.TXT2))
            return ft.ListView(expand=True, spacing=8, controls=out)
        if S.get("opt_err"):
            out.append(ft.Text(f"دریافت ناموفق: {S['opt_err']}", size=10, color=self.RED))
        chain = S.get("opt") or []
        if not chain:
            out.append(ft.Text("زنجیره‌ای دریافت نشد. (این بخش به دادهٔ زندهٔ TSETMC نیاز دارد.)", size=11, color=self.TXT2))
            return ft.ListView(expand=True, spacing=8, controls=out)
        uas = []
        for r in chain:
            if r["ua_sym"] and r["ua_sym"] not in uas:
                uas.append(r["ua_sym"])
        ua = S.get("opt_ua") if S.get("opt_ua") in uas else uas[0]
        exps = []
        for r in chain:
            if r["ua_sym"] == ua and r["expiry"] and r["expiry"] not in exps:
                exps.append(r["expiry"])
        exps.sort()
        exp = S.get("opt_exp") if S.get("opt_exp") in exps else (exps[0] if exps else None)
        out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
            self.pill(u, ua == u, self.GOLD, lambda e, u=u: (S.update(opt_ua=u, opt_exp=None), self.render()))
            for u in uas[:16]]))
        out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
            self.pill(self.fa(x), exp == x, self.BLUE, lambda e, x=x: (S.update(opt_exp=x), self.render()))
            for x in exps]))
        rows = [r for r in chain if r["ua_sym"] == ua and r["expiry"] == exp]
        rows.sort(key=lambda r: r["strike"])
        if not rows:
            out.append(ft.Text("قراردادی برای این سررسید نیست", size=11, color=self.TXT2))
            return ft.ListView(expand=True, spacing=8, controls=out)
        ua_last = rows[0]["ua_last"] or rows[0]["ua_close"]
        out.append(ft.Text(f"دارایی پایه: {ua} • قیمت: {self.money(ua_last)} ریال • اندازهٔ قرارداد: {self.money(rows[0]['size'])}",
                           size=10, color=self.TXT2))

        def cell(t, w, col=None, bold=False):
            return ft.Container(width=w, content=ft.Text(str(t), size=9, color=col or self.TXT,
                                                         weight=ft.FontWeight.BOLD if bold else None,
                                                         text_align=ft.TextAlign.CENTER))
        hdr = ft.Container(padding=6, bgcolor=self.op(0.06, self.W), border_radius=8,
                           content=ft.Row(spacing=2, rtl=True, controls=[
                               cell("اعمال", 46, self.TXT2, True), cell("کال آخرین", 50, self.GREEN, True),
                               cell("OI کال", 40, self.TXT2, True), cell("پوت آخرین", 50, self.RED, True),
                               cell("OI پوت", 40, self.TXT2, True), cell("Δ کال", 30, self.TXT2, True),
                               cell("IV کال", 30, self.TXT2, True), cell("Δ پوت", 30, self.TXT2, True),
                               cell("IV پوت", 30, self.TXT2, True)]))
        out.append(hdr)
        last_sum = None
        for r in rows:
            K = r["strike"]
            T = max(0.5, r["remained"]) / 365.0
            call, put = r["call"], r["put"]
            cpx = call["close"] or call["last"] or ((call["bid"] + call["ask"]) / 2 if call["bid"] and call["ask"] else 0)
            ppx = put["close"] or put["last"] or ((put["bid"] + put["ask"]) / 2 if put["bid"] and put["ask"] else 0)
            iv = AN.implied_vol(cpx, ua_last, K, T, 0.2, "call") if cpx and ua_last else None
            piv = AN.implied_vol(ppx, ua_last, K, T, 0.2, "put") if ppx and ua_last else None
            g = AN.greeks(ua_last, K, T, 0.2, iv, "call") if iv else dict(delta=0)
            gp = AN.greeks(ua_last, K, T, 0.2, piv, "put") if piv else dict(delta=0)
            money_col = self.GREEN if K < ua_last else (self.RED if K > ua_last else self.TXT)
            last_sum = dict(K=K, iv=iv, delta=g.get("delta"), gamma=g.get("gamma"), theta=g.get("theta"),
                            vega=g.get("vega"), piv=piv, pdelta=gp.get("delta"), take=last_sum)
            out.append(ft.Container(padding=6, border_radius=8, bgcolor=self.SURF,
                                    border=ft.Border.all(1, self.LINE),
                                    content=ft.Row(spacing=2, rtl=True, controls=[
                                        cell(self.money(K), 46, money_col, True),
                                        cell(self.money(call["last"] or call["close"]), 50, self.GREEN),
                                        cell(self.money(call["oi"]), 40, self.TXT2),
                                        cell(self.money(put["last"] or put["close"]), 50, self.RED),
                                        cell(self.money(put["oi"]), 40, self.TXT2),
                                        cell(self.fa(f"{g.get('delta', 0):.2f}"), 30, self.TXT),
                                        cell(self.fa(f"{iv*100:.0f}%" if iv else "—"), 30, self.TXT2),
                                        cell(self.fa(f"{gp.get('delta', 0):.2f}"), 30, self.TXT),
                                        cell(self.fa(f"{piv*100:.0f}%" if piv else "—"), 30, self.TXT2)])))
        if last_sum and last_sum.get("iv"):
            out.append(ft.Text("یونانی‌های کال نزدیک‌ترین اعمال (بلک-شولز، نرخ بی‌ریسک ۲۰٪): "
                               + f"Δ {last_sum['delta']} • Γ {last_sum['gamma']} • Θ {last_sum['theta']} • Vega {last_sum['vega']}",
                               size=9, color=self.TXT2))
        out.append(ft.Text("یونانی‌ها با مدل بلک-شولز، نرخ بی‌ریسک ۲۰٪ و نوسان ضمنی از قیمت پایانی محاسبه شده‌اند؛ "
                           "قیمت‌ها به ریال است.", size=8, color=self.TXT2))
        return ft.ListView(expand=True, spacing=6, padding=ft.Padding(2, 2, 2, 6), controls=out)

    def load_options(self, force=False):
        S = self.S
        if S.get("opt_busy"):
            return
        if S.get("opt") is not None and not force:
            return
        if self.TS is None:
            S["opt"] = []
            return
        S["opt_busy"] = True; S["opt_err"] = None
        if force:
            S["opt"] = None
        self.render()

        def w():
            try:
                S["opt"] = self.TS.fetch_option_chain(0)
                S["opt_err"] = None
            except Exception as ex:
                S["opt_err"] = str(ex)[:90]
                S["opt"] = S.get("opt") or []
            finally:
                S["opt_busy"] = False
                try:
                    self.render()
                except Exception:
                    pass
        threading.Thread(target=w, daemon=True).start()

    # ================= fundamentals / Codal =================
    def fundamental_block(self, s):
        S = self.S
        caps = S.get("caps") or {}
        out = [self.sec_title("بنیادی، کدال و ارزش دلاری")]
        if not caps.get("fundamental"):
            out.append(ft.Text("🔒 دادهٔ بنیادی و کدال در پلن طلایی و پلاتینیوم فعال است.", size=10, color=self.ORANGE))
            return ft.Column(spacing=6, controls=out)
        usd = S.get("usd_irt") or (S.get("gold") or {}).get("usd") or 0
        eur = 0
        g = S.get("gold") or {}
        if g.get("live", {}).get("price_eur"):
            eur = g["live"]["price_eur"]["price"]
        price = s.get("price") or 0
        rows = [ft.Row(spacing=6, rtl=True, controls=[
            self.stat("P/E", self.dec(s.get("pe", 0), 2) if s.get("pe") else "—", self.BLUE),
            self.stat("EPS", self.fa(s.get("eps", 0)) if s.get("eps") else "—", self.BLUE),
            self.stat("ارزش بازار", self.money(s.get("cap_b", 0)) + " م.ریال" if s.get("cap_b") else "—", self.TXT)]),
            ft.Row(spacing=6, rtl=True, controls=[
                self.stat("قیمت دلاری", ("$" + self.fa(f"{price/usd:,.2f}")) if usd and price else "—", self.GOLD),
                self.stat("قیمت یورویی", ("€" + self.fa(f"{price/eur:,.2f}")) if eur and price else "—", self.GOLD),
                self.stat("قیمت پایانی", self.money(price), self.TXT)])]
        out += rows
        sym = s["sym"]; code = s.get("code")
        if not code:
            out.append(ft.Text("برای دریافت اطلاعیه‌های کدال، ابتدا دادهٔ زندهٔ TSETMC این نماد لازم است.", size=9, color=self.TXT2))
            return ft.Column(spacing=6, controls=out)
        notices = S["codal"].get(sym)
        btn = ft.Row(rtl=True, spacing=6, controls=[
            self.pill("📄 دریافت اطلاعیه‌های کدال", False, self.BLUE, lambda e: self.load_codal(sym, code))])
        out.append(btn)
        if notices is None:
            return ft.Column(spacing=6, controls=out)
        if not notices:
            out.append(ft.Text("اطلاعیه‌ای دریافت نشد (کدال در دسترس نیست یا نماد اطلاعیه ندارد).", size=9, color=self.TXT2))
            return ft.Column(spacing=6, controls=out)
        if caps.get("reports"):
            prod = [n for n in notices if any(k in (n.get("title") or "") for k in ("تولید", "فروش", "عملکرد ماهانه"))]
            if prod:
                out.append(ft.Text("گزارش تولید و فروش (پلاتینیوم)", size=11, color=self.GOLD, weight=ft.FontWeight.BOLD))
                for n in prod[:6]:
                    out.append(ft.Text(f"• {n.get('date','')} — {n.get('title','')[:80]}", size=9, color=self.TXT))
        out.append(ft.Text("آخرین اطلاعیه‌های کدال", size=11, color=self.TXT2, weight=ft.FontWeight.BOLD))
        for n in notices[:8]:
            out.append(ft.Text(f"• {n.get('date','')} — {n.get('title','')[:80]}", size=9, color=self.TXT))
        out.append(ft.Text("دریافت اطلاعیه‌ها از کدال انجام می‌شود؛ تجزیهٔ کامل صورت‌های مالی "
                           "(ترازنامه/سود و زیان) در این نسخه پیاده نشده است.", size=8, color=self.DIM))
        return ft.Column(spacing=6, controls=out)

    def load_codal(self, sym, code):
        S = self.S
        if self.TS is None or sym in S["codal_busy"]:
            return
        S["codal_busy"].add(sym)

        def w():
            try:
                S["codal"][sym] = self.TS.fetch_codal(code, sym=sym)
            except Exception:
                S["codal"][sym] = []
            finally:
                S["codal_busy"].discard(sym)
            try:
                self.render()
            except Exception:
                pass
        threading.Thread(target=w, daemon=True).start()

    # ================= gold & silver =================
    def ensure_gold(self, force=False):
        S = self.S
        if S.get("gold_busy"):
            return
        if not force and S.get("gold") and time.time() - S["gold"].get("_ts", 0) < 120:
            return
        S["gold_busy"] = True; S["gold_err"] = None
        self.render()

        def w():
            try:
                d = GOLD.load_all(90)
                d["_ts"] = time.time()
                S["gold"] = d
                S["gold_err"] = None
            except Exception as ex:
                S["gold_err"] = str(ex)[:120]
            finally:
                S["gold_busy"] = False
                try:
                    self.render()
                except Exception:
                    pass
        threading.Thread(target=w, daemon=True).start()

    def _gold_price(self, item):
        p = item.get("price") or 0
        if abs(p) < 100000:
            return self.fa(f"{p:,.2f}")
        return self.money(p)

    def _bubble_chart(self, pts, w=310, h=110):
        S = []
        if not pts:
            return S
        vals = [p for _, p in pts]
        hi, lo = max(vals + [0]), min(vals + [0])
        if hi <= lo:
            hi = lo + 1
        pad = (hi - lo) * 0.1
        hi += pad; lo -= pad
        x0, x1, y0, y1 = 4, w - 34, 4, h - 12
        step = (x1 - x0) / max(1, len(pts) - 1)

        def py(v):
            return y1 - (v - lo) / (hi - lo) * (y1 - y0)
        zero = py(0)
        S.append(cv.Line(x0, zero, x1, zero, paint=ft.Paint(color=self.op(0.35, self.TXT2), stroke_width=1,
                                                            style=ft.PaintingStyle.STROKE)))
        for k in range(3):
            v = lo + (hi - lo) * k / 2
            S.append(cv.Text(x1 + 3, py(v) - 6, f"{v:.1f}%", style=ft.TextStyle(size=7, color=self.TXT2)))
        prev = None
        col = self.GOLD
        for i, (_d, v) in enumerate(pts):
            p = (x0 + i * step, py(v))
            if prev is not None:
                S.append(cv.Line(prev[0], prev[1], p[0], p[1],
                                 paint=ft.Paint(color=col, stroke_width=1.5, style=ft.PaintingStyle.STROKE)))
            prev = p
        S.append(cv.Circle(prev[0], prev[1], 2.5, paint=ft.Paint(color=self.ORANGE)))
        S.append(cv.Text(x0, y1 + 1, str(pts[0][0]), style=ft.TextStyle(size=7, color=self.TXT2)))
        S.append(cv.Text(max(x0, x1 - 44), y1 + 1, str(pts[-1][0]), style=ft.TextStyle(size=7, color=self.TXT2)))
        return S

    def gold_tab(self):
        S = self.S
        caps = S.get("caps") or {}
        out = []
        if not caps.get("gold"):
            return ft.ListView(expand=True, spacing=10, padding=ft.Padding(2, 2, 2, 6), controls=[
                self.sec_title("داشبورد طلا و نقره"),
                ft.Container(padding=16, border_radius=14, bgcolor=self.SURF,
                             border=ft.Border.all(1, self.op(0.4, self.GOLD)),
                             content=ft.Column(spacing=8, controls=[
                                 ft.Text("🔒 داشبورد طلا، نقره و سکه در پلن طلایی و پلاتینیوم فعال است.", size=12, color=self.GOLD),
                                 ft.Text("شامل قیمت لحظه‌ای، حباب سه‌گانه، روند حباب، محاسبه‌گر سناریو و سبد طلایی.", size=10, color=self.TXT2),
                                 self.pill("مشاهدهٔ پلن‌ها", True, self.GOLD,
                                           lambda e: (S.update(plan_open=True), self.render()))]))])
        g = S.get("gold")
        if g is None and not S.get("gold_busy"):
            self.ensure_gold()
        out.append(ft.Row(rtl=True, spacing=6, controls=[
            self.sec_title("داشبورد طلا و نقره"), ft.Container(expand=True),
            self.pill("🔄 به‌روزرسانی", bool(S.get("gold_busy")), self.BLUE,
                      lambda e: self.ensure_gold(force=True))]))
        if S.get("gold_busy") and not g:
            out.append(ft.Row(alignment=ft.MainAxisAlignment.CENTER, controls=[ft.ProgressRing(width=26, height=26)]))
            out.append(ft.Text("در حال دریافت قیمت طلا، سکه، نقره و ارز از tgju…", size=10, color=self.TXT2))
            return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)
        if S.get("gold_err") and not g:
            out.append(ft.Text(f"دریافت ناموفق: {S['gold_err']}", size=10, color=self.RED))
            return ft.ListView(expand=True, spacing=8, controls=out)
        if not g:
            return ft.ListView(expand=True, spacing=8, controls=out)

        live = g.get("live") or {}
        if not g.get("ok"):
            out.append(ft.Text("قیمت انس یا دلار در دسترس نیست؛ محاسبهٔ حباب انجام نشد.", size=10, color=self.ORANGE))

        # ---- live prices ----
        groups = [("طلا", "gold"), ("سکه", "coin"), ("جهانی و ارز", "global"), ("نقره", "silver")]
        for title, cat in groups:
            items = [v for v in live.values() if v.get("cat") == cat or (cat == "global" and v.get("key") in ("price_dollar_rl", "price_eur"))]
            if not items:
                continue
            out.append(ft.Text(title, size=12, color=self.TXT, weight=ft.FontWeight.BOLD))
            cards = []
            for it in items:
                pct = it.get("pct") or 0
                col = self.GREEN if pct >= 0 else (self.RED if pct < 0 else self.TXT2)
                cards.append(ft.Container(width=158, padding=9, border_radius=12, bgcolor=self.SURF,
                                          border=ft.Border.all(1, self.LINE),
                                          content=ft.Column(spacing=1, controls=[
                                              ft.Text(it["label"], size=10, color=self.TXT2),
                                              ft.Text(self._gold_price(it), size=13, color=self.TXT,
                                                      weight=ft.FontWeight.BOLD),
                                              ft.Row(rtl=True, controls=[
                                                  ft.Text(("▲" if pct >= 0 else "▼") + self.dec(abs(pct), 2) + "٪",
                                                          size=9, color=col),
                                                  ft.Text(it.get("unit", ""), size=8, color=self.TXT2, expand=True)])])))
            out.append(ft.Row(spacing=6, run_spacing=6, wrap=True, rtl=True, controls=cards))

        # ---- bubbles ----
        if g.get("ok"):
            out.append(ft.Text("حباب سه‌گانه", size=12, color=self.TXT, weight=ft.FontWeight.BOLD))
            out.append(self._bubble_row("گرم ۱۸ عیار", g["gram"], True))
            if g.get("gram24"):
                out.append(self._bubble_row("گرم ۲۴ عیار", g["gram24"], True))
            for k, c in (g.get("coins") or {}).items():
                out.append(self._bubble_row(c["label"], c, False))
            out.append(ft.Text("حباب اسمی٪ = (بازار − ارزش ذاتی) ÷ ارزش ذاتی؛ ارزش ذاتی از انس جهانی × دلار آزاد. "
                               "حباب ذاتی = فاصلهٔ ریالی با ارزش ذاتی. "
                               "حباب واقعی٪ = حباب اسمی منهای میانگین ۳۰ روز اخیر"
                               + (f" (میانگین: {self.dec(g.get('avg30', 0), 2)}٪)" if g.get("avg30") is not None else "")
                               + ".", size=8, color=self.TXT2))
            bh = g.get("bubble_history") or []
            if len(bh) >= 2:
                out.append(ft.Container(padding=6, border_radius=12, bgcolor=self.op(0.04, self.W),
                                        border=ft.Border.all(1, self.LINE),
                                        content=ft.Column(spacing=2, controls=[
                                            ft.Text("روند حباب گرم ۱۸ عیار (٪)", size=10, color=self.TXT2),
                                            cv.Canvas(width=310, height=110, shapes=self._bubble_chart(bh[-90:]))])))

            # ---- scenario calculator ----
            sc = S["gold_scn"]
            ut = ft.TextField(hint_text="٪", value=str(sc.get("usd", "0")), width=74, border_radius=10,
                              filled=True, fill_color=self.SURF, border_color=self.LINE, text_size=12,
                              color=self.TXT, content_padding=8, keyboard_type=ft.KeyboardType.NUMBER,
                              on_change=lambda e: sc.__setitem__("usd", e.control.value))
            ot = ft.TextField(hint_text="٪", value=str(sc.get("ons", "0")), width=74, border_radius=10,
                              filled=True, fill_color=self.SURF, border_color=self.LINE, text_size=12,
                              color=self.TXT, content_padding=8, keyboard_type=ft.KeyboardType.NUMBER,
                              on_change=lambda e: sc.__setitem__("ons", e.control.value))

            def calc(_):
                try:
                    du = float((sc.get("usd") or "0").replace("٪", "").replace(",", ""))
                    do = float((sc.get("ons") or "0").replace("٪", "").replace(",", ""))
                except ValueError:
                    self.toast("درصدها را عددی وارد کن ⚠")
                    return
                gram = g["gram"]
                n_intr = gram["intrinsic"] * (1 + du / 100) * (1 + do / 100)
                n_mkt = AN.scenario_price(gram["market"], gram["intrinsic"], du, do)[1]
                res = dict(du=du, do=do, intr=n_intr, gram=n_mkt, intr_gap=n_intr - n_mkt)
                se = (g.get("coins") or {}).get("sekee")
                if se:
                    res["sek"] = AN.scenario_price(se["market"], se["intrinsic"], du, do)[1]
                    res["sek_intr"] = se["intrinsic"] * (1 + du / 100) * (1 + do / 100)
                sc["res"] = res
                self.render()

            out.append(ft.Text("محاسبه‌گر سناریو (با حفظ حباب فعلی)", size=12, color=self.TXT, weight=ft.FontWeight.BOLD))
            out.append(ft.Row(rtl=True, spacing=6, controls=[
                ft.Text("تغییر دلار٪:", size=10, color=self.TXT2), ut,
                ft.Text("تغییر انس٪:", size=10, color=self.TXT2), ot,
                self.pill("محاسبه", True, self.GREEN, calc)]))
            res = sc.get("res")
            if res:
                txt = (f"با دلار {res['du']:+.0f}٪ و انس {res['do']:+.0f}٪ ← ارزش ذاتی گرم ۱۸: {self.money(res['intr'])} ریال • "
                       f"قیمت بازار گرم ۱۸: {self.money(res['gram'])} ریال")
                if res.get("sek"):
                    txt += f" • سکه امامی: {self.money(res['sek'])} ریال (ذاتی {self.money(res['sek_intr'])})"
                out.append(ft.Container(padding=8, border_radius=10, bgcolor=self.op(0.12, self.BLUE),
                                        content=ft.Text(txt, size=10, color=self.TXT)))

        out += self._gold_funds()
        out.append(ft.Container(padding=12, border_radius=14, bgcolor=self.op(0.05, self.GOLD),
                                border=ft.Border.all(1, self.op(0.3, self.GOLD)),
                                content=ft.Column(spacing=4, controls=[
                                    ft.Text("این داشبورد فقط تحلیل و هشدار است", size=11, color=self.GOLD,
                                            weight=ft.FontWeight.BOLD),
                                    ft.Text("خرید و فروش در BourseView انجام نمی‌شود. قیمت‌ها، حباب، سناریو و صندوق‌ها "
                                            "را ببین و برای خبر‌دار شدن از تغییر قیمت، هشدار قیمتی یا هشدارهای "
                                            "هوشمند را در بخش «هشدارها» فعال کن.", size=9, color=self.TXT2)])))
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)

    def _bubble_row(self, label, b, is_gram):
        col = self.RED if b.get("pct", 0) > 3 else (self.GREEN if b.get("pct", 0) < 0 else self.GOLD)
        real = b.get("pct_real")
        return ft.Container(padding=8, border_radius=10, bgcolor=self.SURF, border=ft.Border.all(1, self.LINE),
                            content=ft.Row(rtl=True, spacing=4, controls=[
                                ft.Container(width=84, content=ft.Text(label, size=10, color=self.TXT, weight=ft.FontWeight.BOLD)),
                                ft.Column(spacing=0, expand=True, controls=[
                                    ft.Text(f"بازار: {self.money(b['market'])}", size=9, color=self.TXT),
                                    ft.Text(f"ذاتی: {self.money(b['intrinsic'])}", size=9, color=self.TXT2)]),
                                ft.Column(spacing=0, controls=[
                                    ft.Text(f"اسمی {self.dec(b['pct'], 2)}٪", size=10, color=col, weight=ft.FontWeight.BOLD),
                                    ft.Text(f"ذاتی {self.money(b['gap'])}", size=8, color=self.TXT2),
                                    ft.Text(f"واقعی {self.dec(real, 2)}٪" if real is not None else "واقعی —",
                                            size=8, color=self.TXT2)])]))

    def _gold_portfolio(self, g, caps):
        S = self.S
        out = [ft.Text("سبد طلایی", size=12, color=self.TXT, weight=ft.FontWeight.BOLD)]
        if not caps.get("gold_portfolio"):
            out.append(ft.Text("🔒 مدیریت سبد طلایی در پلن طلایی و پلاتینیوم فعال است.", size=10, color=self.ORANGE))
            return out
        live = g.get("live") or {}
        assets = [k for k in ("geram18", "geram24", "mesghal", "sekeb", "sekee", "nim", "rob",
                              "gold_mini_size", "silver_925", "silver_999") if k in live]
        if not assets:
            out.append(ft.Text("قیمت دارایی‌ها در دسترس نیست", size=10, color=self.TXT2))
            return out
        form = S["gold_form"]
        qt = ft.TextField(hint_text="تعداد", value=form.get("qty", ""), width=74, border_radius=10,
                          filled=True, fill_color=self.SURF, border_color=self.LINE, text_size=12,
                          color=self.TXT, content_padding=8, keyboard_type=ft.KeyboardType.NUMBER,
                          on_change=lambda e: form.__setitem__("qty", e.control.value))
        pt = ft.TextField(hint_text="قیمت هر واحد (ریال)", value=form.get("price", ""), width=140, border_radius=10,
                          filled=True, fill_color=self.SURF, border_color=self.LINE, text_size=12,
                          color=self.TXT, content_padding=8, keyboard_type=ft.KeyboardType.NUMBER,
                          on_change=lambda e: form.__setitem__("price", e.control.value))

        def add(_):
            try:
                q = float((form.get("qty") or "").replace(",", ""))
                p = float((form.get("price") or "").replace(",", ""))
                if q <= 0 or p <= 0:
                    raise ValueError
            except ValueError:
                self.toast("تعداد و قیمت را درست وارد کن ⚠")
                return
            DB.gold_add(form.get("asset", "geram18"), form.get("side", "buy"), q, p)
            S["pg_rev"] = S.get("pg_rev", 0) + 1
            form["qty"] = ""; form["price"] = ""
            self.toast("به سبد طلایی اضافه شد ✅")

        out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
            self.pill(live[a]["label"], form.get("asset") == a, self.GOLD,
                      lambda e, a=a: (form.update(asset=a), self.render())) for a in assets]))
        out.append(ft.Row(rtl=True, spacing=6, controls=[
            self.pill("خرید", form.get("side") == "buy", self.GREEN,
                      lambda e: (form.update(side="buy"), self.render())),
            self.pill("فروش", form.get("side") == "sell", self.RED,
                      lambda e: (form.update(side="sell"), self.render())),
            qt, pt, self.pill("＋ ثبت", True, self.BLUE, add)]))
        rows = DB.gold_rows()
        if not rows:
            out.append(ft.Text("هنوز معامله‌ای ثبت نشده است. خرید/فروش خود را وارد کن تا ارزش و سود سبد محاسبه شود.",
                               size=9, color=self.TXT2))
            return out
        pos = {}
        for r in rows:
            a = pos.setdefault(r["asset"], dict(buy_q=0.0, buy_cost=0.0, sell_q=0.0, sell_val=0.0))
            if r["side"] == "buy":
                a["buy_q"] += r["qty"]; a["buy_cost"] += r["qty"] * r["price"]
            else:
                a["sell_q"] += r["qty"]; a["sell_val"] += r["qty"] * r["price"]
        total_val = 0.0
        parts = []
        for i, (asset, a) in enumerate(pos.items()):
            cur = (live.get(asset) or {}).get("price") or 0
            net = a["buy_q"] - a["sell_q"]
            avg = (a["buy_cost"] / a["buy_q"]) if a["buy_q"] else 0
            val = max(0.0, net) * cur
            total_val += val
            pl = val - net * avg if net > 0 else 0.0
            col = PORT_COLORS[i % len(PORT_COLORS)][0]
            parts.append((val, col, (live.get(asset) or {}).get("label", asset)))
            if net > 0.000001 or a["sell_q"]:
                out.append(ft.Container(padding=8, border_radius=10, bgcolor=self.SURF, border=ft.Border.all(1, self.LINE),
                                        content=ft.Row(rtl=True, spacing=4, controls=[
                                            ft.Container(width=4, height=30, border_radius=2, bgcolor=col),
                                            ft.Column(expand=True, spacing=0, controls=[
                                                ft.Text(f"{parts[-1][2]} • {self.fa(f'{net:g}')} واحد", size=10, color=self.TXT,
                                                        weight=ft.FontWeight.BOLD),
                                                ft.Text(f"ارزش: {self.money(val)} ریال", size=9, color=self.TXT2)]),
                                            ft.Column(spacing=0, controls=[
                                                ft.Text(("سود " if pl >= 0 else "زیان ") + self.money(abs(pl)),
                                                        size=9, color=self.GREEN if pl >= 0 else self.RED),
                                                ft.Text(f"میانگین خرید {self.money(avg)}", size=8, color=self.TXT2)])])))
        usd = g.get("usd") or 0
        out.append(ft.Container(padding=10, border_radius=12, bgcolor=self.op(0.1, self.GOLD),
                                content=ft.Row(rtl=True, controls=[
                                    ft.Text("ارزش کل سبد", size=11, color=self.TXT2, expand=True),
                                    ft.Text(f"{self.money(total_val)} ریال" + (f" ≈ ${self.money(total_val/usd)}" if usd else ""),
                                            size=12, color=self.GOLD, weight=ft.FontWeight.BOLD)])))
        # allocation bar
        if total_val > 0:
            segs = [ft.Container(width=max(3, int(val / total_val * 300)), height=12, bgcolor=col,
                                 tooltip=f"{lab} {val/total_val*100:.0f}٪") for val, col, lab in parts if val > 0]
            out.append(ft.Row(spacing=0, controls=segs))
            out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
                self.chip(f"{lab} {self.fa(int(val/total_val*100))}٪", col) for val, col, lab in parts if val > 0]))
        # recent records
        recs = []
        for r in rows[:5]:
            recs.append(ft.Row(rtl=True, spacing=4, controls=[
                ft.Text(('خرید' if r['side']=='buy' else 'فروش') + ' ' +
                        (live.get(r['asset']) or {}).get('label', r['asset']) +
                        ' • ' + self.fa(f"{r['qty']:g}") + ' @ ' + self.money(r['price']),
                        size=9, color=self.TXT2, expand=True),
                ft.Container(content=ft.Icon(self.IC.DELETE_OUTLINE, size=14, color=self.RED), padding=3,
                             on_click=lambda e, r=r: (DB.gold_delete(r["id"]),
                                                      S.__setitem__("pg_rev", S.get("pg_rev", 0) + 1),
                                                      self.render()))]))
        out.append(ft.Container(padding=8, border_radius=10, bgcolor=self.op(0.03, self.W),
                                content=ft.Column(spacing=3, controls=recs)))
        return out

    def _gold_funds(self):
        S = self.S
        out = []
        fc = getattr(self, "fund_cat", None) or (lambda s: "")
        isf = getattr(self, "is_fund", None) or (lambda s: False)
        funds = [s for s in S["stocks"] if s.get("price") and isf(s)]
        gold = [s for s in funds if fc(s) == "طلا"]
        silver = [s for s in funds if fc(s) == "نقره"]
        mode = S.get("gold_fund_mode") or "value"
        out.append(ft.Row(rtl=True, spacing=6, controls=[
            ft.Container(width=3, height=16, border_radius=2, bgcolor=self.GOLD),
            ft.Text("صندوق‌های طلا و نقره", size=14, color=self.TXT, weight=ft.FontWeight.BOLD, expand=True),
            self.chip(f"{self.fa(len(gold))} طلا • {self.fa(len(silver))} نقره", self.GOLD)]))
        if not gold and not silver:
            out.append(ft.Text("برای نمایش صندوق‌های طلا و نقره، دادهٔ زندهٔ TSETMC لازم است؛ با به‌روزرسانی دوباره پر می‌شود.",
                               size=9, color=self.TXT2))
            return out
        out.append(ft.Row(rtl=True, spacing=5, wrap=True, run_spacing=5, controls=[
            ft.Text("مرتب‌سازی:", size=9, color=self.TXT2)] + [
            self.pill(lab, mode == k, self.GOLD, lambda e, k=k: (S.update(gold_fund_mode=k), self.render()))
            for k, lab in (("value", "ارزش معاملات"), ("vol", "حجم معاملات"), ("chg", "بازدهی روز"))]))

        def sort_items(items):
            items = list(items)
            if mode == "vol":
                items.sort(key=lambda s: s.get("vol") or 0, reverse=True)
            elif mode == "chg":
                items.sort(key=lambda s: s.get("d") or 0, reverse=True)
            else:
                items.sort(key=lambda s: s.get("value_b") or 0, reverse=True)
            return items

        def open_fund(sy):
            self.ensure_stock(sy)
            S.update(tab=0, sym_view=sy, map_on=False)
            self.render()

        def rows_for(title, col, items):
            if not items:
                return []
            part = [ft.Row(rtl=True, spacing=6, controls=[
                ft.Container(width=3, height=14, border_radius=2, bgcolor=col),
                ft.Text(title, size=11, color=col, weight=ft.FontWeight.BOLD, expand=True),
                self.chip(self.fa(len(items)) + " صندوق", col)])]
            part.append(ft.Row(rtl=True, spacing=4, controls=[
                ft.Text("نماد / نام", size=8, color=self.DIM, expand=4),
                ft.Text("قیمت / تغییر", size=8, color=self.DIM, expand=3, text_align=ft.TextAlign.LEFT),
                ft.Text("ارزش / حجم", size=8, color=self.DIM, expand=3, text_align=ft.TextAlign.LEFT)]))
            for s in sort_items(items)[:15]:
                cc = s.get("d") or 0
                val = (s.get("value_b") or 0) / 10.0
                vol = s.get("vol") or 0
                nav = s.get("nav") or 0
                p = s.get("price") or 0
                body = ft.Row(rtl=True, spacing=4, controls=[
                    ft.Container(expand=4, content=ft.Column(spacing=0, controls=[
                        ft.Text(s["sym"], size=12, color=self.TXT, weight=ft.FontWeight.BOLD),
                        ft.Text(s.get("name") or "", size=8, color=self.TXT2, max_lines=1)])),
                    ft.Container(expand=3, content=ft.Column(spacing=0, controls=[
                        ft.Text(self.money(s.get("last") or p), size=10, color=self.TXT),
                        ft.Text(("▲ " if cc >= 0 else "▼ ") + self.dec(abs(cc), 2) + "٪", size=9,
                                color=self.GREEN if cc >= 0 else self.RED)])),
                    ft.Container(expand=3, content=ft.Column(spacing=0, controls=[
                        ft.Text((self.dec(val, 1) + " همت") if val else "—", size=10, color=self.TXT2),
                        ft.Text((self.dec(vol, 1) + " م سهم") if vol else "—", size=8, color=self.DIM)]))])
                if nav and p:
                    bub = (p - nav) / nav * 100
                    bcol = self.GREEN if bub <= 0 else (self.ORANGE if bub < 3 else self.RED)
                    content = ft.Column(spacing=4, controls=[body, ft.Row(rtl=True, spacing=5, controls=[
                        self.chip("NAV " + self.money(nav), self.TXT2),
                        self.chip("حباب " + self.dec(bub, 2) + "٪", bcol)])])
                else:
                    content = body
                part.append(ft.Container(padding=8, border_radius=12, bgcolor=self.SURF,
                                         border=ft.Border.all(1, self.LINE),
                                         on_click=lambda e, sy=s["sym"]: open_fund(sy),
                                         content=content))
            return part

        out += rows_for("صندوق‌های طلا", self.GOLD, gold)
        out += rows_for("صندوق‌های نقره", self.BLUE, silver)
        out.append(ft.Text("دسته‌بندی از روی نماد و نام رسمی صندوق‌ها است. NAV و حباب از فیلد pRedTran دیده‌بان TSETMC "
                           "خوانده می‌شود؛ سبز = حباب منفی یا صفر، نارنجی = کمتر از ۳٪، قرمز = ۳٪ یا بیشتر. "
                           "این جدول فقط تحلیل است و خرید/فروش ندارد.", size=8, color=self.DIM))
        return out

    # ================= اخبار و بولتن =================
    def ensure_news(self, force=False):
        S = self.S
        if S.get("news_busy"):
            return
        if not force and S.get("news") is not None and time.time() - S.get("news_ts", 0) < 300:
            return
        S["news_busy"] = True; S["news_err"] = None
        self.render()

        def w():
            try:
                items, err = NEWS.fetch_news(force=True)
                S["news"] = items; S["news_err"] = err; S["news_ts"] = time.time()
            except Exception as ex:
                S["news_err"] = str(ex)[:80]; S["news"] = S.get("news") or []
            finally:
                S["news_busy"] = False
                try:
                    self.render()
                except Exception:
                    pass
        threading.Thread(target=w, daemon=True).start()

    def news_view(self):
        S = self.S
        mode = S.get("news_mode") or "news"
        out = [ft.Row(rtl=True, spacing=6, controls=[
            self.pill("📰 اخبار", mode == "news", self.BLUE, lambda e: (S.update(news_mode="news"), self.render())),
            self.pill("📊 بولتن روزانه", mode == "bulletin", self.GOLD, lambda e: (S.update(news_mode="bulletin"), self.render())),
            ft.Container(expand=True),
            self.pill("🔄 به‌روزرسانی", bool(S.get("news_busy")), self.BLUE, lambda e: (self.ensure_news(force=True), self.render()))])]
        if mode == "bulletin":
            txt = NEWS.bulletin(S)
            out.append(ft.Container(padding=12, border_radius=14, bgcolor=self.SURF, border=ft.Border.all(1, self.LINE),
                                    content=ft.Text(txt, size=10, color=self.TXT, selectable=True,
                                                    style=ft.TextStyle(height=1.7))))
            out.append(ft.Text("بولتن از داده‌های همین اپ ساخته می‌شود و سیگنال معاملاتی نیست.", size=8, color=self.TXT2))
            return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)
        if S.get("news") is None and not S.get("news_busy"):
            self.ensure_news()
        if S.get("news_busy") and S.get("news") is None:
            out.append(ft.Row(alignment=ft.MainAxisAlignment.CENTER, controls=[ft.ProgressRing(width=24, height=24)]))
            out.append(ft.Text("در حال دریافت خبرها از فیدهای RSS…", size=10, color=self.TXT2))
            return ft.ListView(expand=True, spacing=8, controls=out)
        if S.get("news_err"):
            out.append(ft.Text(f"برخی منابع پاسخ ندادند: {S['news_err']}", size=9, color=self.ORANGE))
        items = S.get("news") or []
        if not items:
            out.append(ft.Text("خبری دریافت نشد. اتصال اینترنت را بررسی کنید.", size=11, color=self.TXT2))
            return ft.ListView(expand=True, spacing=8, controls=out)
        for n in items[:30]:
            def open_link(e, url=n.get("link")):
                try:
                    if url:
                        self.page.launch_url(url)
                except Exception:
                    self.toast("مرورگر باز نشد")
            out.append(ft.Container(padding=10, border_radius=12, bgcolor=self.SURF,
                                    border=ft.Border.all(1, self.LINE), on_click=open_link,
                                    content=ft.Column(spacing=3, controls=[
                                        ft.Text(n["title"], size=11, color=self.TXT, weight=ft.FontWeight.BOLD),
                                        ft.Row(rtl=True, spacing=6, controls=[
                                            self.chip(n["src"], self.BLUE), self.chip("↗", self.TXT2),
                                            ft.Text(n.get("date", ""), size=8, color=self.TXT2, expand=True)])])))
        out.append(ft.Text("منبع: فیدهای RSS دنیای اقتصاد، اقتصاد آنلاین و تجارت‌نیوز • با زدن هر خبر در مرورگر باز می‌شود",
                           size=8, color=self.TXT2))
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)

    # ================= پرتفوی سهام =================
    def portfolio_view(self):
        S = self.S
        caps = S.get("caps") or {}
        out = [self.sec_title("پرتفوی سهام و گزارش سود/زیان")]
        if not caps.get("reports"):
            out.append(ft.Container(padding=14, border_radius=14, bgcolor=self.SURF,
                                    border=ft.Border.all(1, self.op(0.4, self.ORANGE)),
                                    content=ft.Column(spacing=6, controls=[
                                        ft.Text("🔒 گزارش پرتفوی مخصوص پلن پلاتینیوم است.", size=12, color=self.ORANGE),
                                        ft.Text("ثبت خرید/فروش، ارزش روز، سود/زیان هر نماد، ترکیب دارایی و گزارش کل.",
                                                size=10, color=self.TXT2),
                                        self.pill("مشاهدهٔ پلن‌ها", True, self.GOLD,
                                                  lambda e: (S.update(plan_open=True, tab=0), self.render()))])))
            return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)
        pf = S.setdefault("pf_form", dict(side="buy", qty="", price=""))
        cands = [x["sym"] for x in S["stocks"] if x.get("price") and self.is_main(x)]
        cur_sym = S.get("pf_sym") if S.get("pf_sym") in cands else (cands[0] if cands else None)
        sym_tf = ft.TextField(value=cur_sym or "", hint_text="نماد", width=84, border_radius=10, filled=True,
                              fill_color=self.SURF, border_color=self.LINE, text_size=11, color=self.TXT,
                              content_padding=8, hint_style=ft.TextStyle(color=self.TXT2),
                              on_change=lambda e: S.__setitem__("pf_sym", (e.control.value or "").strip()))
        qty_tf = ft.TextField(value=pf.get("qty", ""), hint_text="تعداد", width=70, border_radius=10, filled=True,
                              fill_color=self.SURF, border_color=self.LINE, text_size=11, color=self.TXT,
                              content_padding=8, keyboard_type=ft.KeyboardType.NUMBER,
                              hint_style=ft.TextStyle(color=self.TXT2),
                              on_change=lambda e: pf.__setitem__("qty", e.control.value or ""))
        pr_tf = ft.TextField(value=pf.get("price", ""), hint_text="قیمت خرید/فروش", width=100, border_radius=10,
                             filled=True, fill_color=self.SURF, border_color=self.LINE, text_size=11, color=self.TXT,
                             content_padding=8, keyboard_type=ft.KeyboardType.NUMBER,
                             hint_style=ft.TextStyle(color=self.TXT2),
                             on_change=lambda e: pf.__setitem__("price", e.control.value or ""))

        def add(_):
            sym = (sym_tf.value or S.get("pf_sym") or "").strip()
            st = next((x for x in S["stocks"] if x["sym"] == sym), None)
            try:
                q = float((qty_tf.value or "").replace(",", "").replace("٬", ""))
                p = float((pr_tf.value or "").replace(",", "").replace("٬", ""))
            except ValueError:
                self.toast("تعداد و قیمت را عددی وارد کنید")
                return
            if not sym or q <= 0 or p <= 0:
                self.toast("نماد، تعداد و قیمت لازم است")
                return
            DB.pf_add(sym, st["name"] if st else sym, pf.get("side", "buy"), q, p)
            S["pf_rev"] = S.get("pf_rev", 0) + 1
            pf.update(qty="", price="")
            S["pf_sym"] = sym
            self.toast(f"{sym} ثبت شد ✅")
        out.append(ft.Container(padding=10, border_radius=12, bgcolor=self.SURF, border=ft.Border.all(1, self.LINE),
                                content=ft.Column(spacing=6, controls=[
                                    ft.Row(rtl=True, spacing=6, controls=[
                                        self.pill("خرید", pf.get("side") == "buy", self.GREEN,
                                                  lambda e: (pf.update(side="buy"), self.render())),
                                        self.pill("فروش", pf.get("side") == "sell", self.RED,
                                                  lambda e: (pf.update(side="sell"), self.render())),
                                        sym_tf, qty_tf, pr_tf,
                                        self.pill("افزودن", True, self.BLUE, add)]),
                                    ft.Row(spacing=4, run_spacing=4, wrap=True, rtl=True, controls=[
                                        self.pill(s, s == cur_sym, self.ORANGE,
                                                  lambda e, s=s: (S.update(pf_sym=s), self.render())) for s in cands[:12]])])))
        rows = DB.pf_rows()
        if not rows:
            out.append(ft.Text("هنوز معامله‌ای ثبت نشده است. خرید/فروش را وارد و «افزودن» را بزن تا گزارش ساخته شود.",
                               size=10, color=self.TXT2))
            return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)
        pos = {}
        for r in rows:
            p = pos.setdefault(r["sym"], dict(name=r.get("name") or r["sym"], buys=0.0, bcost=0.0, sells=0.0, spro=0.0))
            if r["side"] == "sell":
                p["sells"] += r["qty"]; p["spro"] += r["qty"] * r["price"]
            else:
                p["buys"] += r["qty"]; p["bcost"] += r["qty"] * r["price"]
        tot_val = tot_cost = tot_real = 0.0
        cards = []
        segs = []
        idx = 0
        for sym, p in pos.items():
            st = next((x for x in S["stocks"] if x["sym"] == sym), None)
            qty = p["buys"] - p["sells"]
            avg = p["bcost"] / p["buys"] if p["buys"] else 0.0
            price = (st or {}).get("price") or avg
            val = qty * price
            cost = qty * avg
            pnl = val - cost
            real = p["spro"] - p["sells"] * avg
            tot_val += max(0.0, val); tot_cost += max(0.0, cost); tot_real += real
            col = self.GREEN if pnl >= 0 else self.RED
            pct = (pnl / cost * 100) if cost else 0
            cards.append(ft.Row(rtl=True, spacing=6, controls=[
                ft.Column(expand=True, spacing=0, controls=[
                    ft.Text(f"{sym} — {p['name']}", size=11, color=self.TXT, weight=ft.FontWeight.BOLD),
                    ft.Text(f"تعداد خالص: {self.fa(f'{qty:g}')} • میانگین خرید: {self.money(avg)} • قیمت روز: {self.money(price)}",
                            size=9, color=self.TXT2)]),
                ft.Column(spacing=0, horizontal_alignment=ft.CrossAxisAlignment.END, controls=[
                    ft.Text(self.money(val) + " ریال", size=10, color=self.TXT),
                    ft.Text(("▲ " if pnl >= 0 else "▼ ") + self.money(abs(pnl)) + f" ({self.dec(pct, 1)}٪)",
                            size=9, color=col)])]))
            if val > 0:
                segs.append((sym, val, PORT_COLORS[idx % len(PORT_COLORS)][0])); idx += 1
        pnl_tot = tot_val - tot_cost
        out.append(ft.Container(padding=10, border_radius=12, bgcolor=self.SURF, border=ft.Border.all(1, self.LINE),
                                content=ft.Column(spacing=4, controls=[
                                    ft.Row(rtl=True, controls=[
                                        self.stat("ارزش روز", self.money(tot_val), self.BLUE),
                                        self.stat("بهای تمام‌شده", self.money(tot_cost), self.TXT2),
                                        self.stat("سود/زیان باز", self.money(pnl_tot), self.GREEN if pnl_tot >= 0 else self.RED)]),
                                    ft.Row(rtl=True, controls=[
                                        self.stat("سود محقق‌شده (فروش‌ها)", self.money(tot_real), self.GREEN if tot_real >= 0 else self.RED),
                                        self.stat("بازدهی باز", self.dec((pnl_tot / tot_cost * 100) if tot_cost else 0, 1) + "٪",
                                                  self.GREEN if pnl_tot >= 0 else self.RED)]),
                                    ft.Text("قیمت روز از دادهٔ زندهٔ TSETMC؛ در حالت آفلاین میانگین خرید جایگزین می‌شود."
                                            if S.get("src") != "live" else "قیمت روز از دادهٔ زندهٔ TSETMC",
                                            size=8, color=self.TXT2)])))
        if segs:
            tv = sum(v for _, v, _ in segs)
            out.append(ft.Container(padding=10, border_radius=12, bgcolor=self.SURF, border=ft.Border.all(1, self.LINE),
                                    content=ft.Column(spacing=6, controls=[
                                        ft.Text("ترکیب پرتفوی", size=11, color=self.TXT2),
                                        ft.Row(spacing=0, controls=[ft.Container(width=max(6, int(v / tv * 300)), height=12,
                                                                                 bgcolor=c, tooltip=f"{s} {v / tv * 100:.1f}٪")
                                                                   for s, v, c in segs]),
                                        ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
                                            self.chip(f"{s} {self.dec(v / tv * 100, 1)}٪", c) for s, v, c in segs])])))
        out.append(ft.Text("موقعیت‌های باز", size=11, color=self.TXT2, weight=ft.FontWeight.BOLD))
        for c in cards:
            out.append(ft.Container(padding=8, border_radius=10, bgcolor=self.SURF, border=ft.Border.all(1, self.LINE),
                                    content=c))
        recs = []
        for r in rows[:30]:
            _qt = self.fa(f"{r['qty']:g}")
            _lbl = ("خرید" if r["side"] == "buy" else "فروش") + f" {r['sym']} — {_qt} @ {self.money(r['price'])}"
            recs.append(ft.Row(rtl=True, spacing=6, controls=[
                ft.Text(_lbl, size=9, color=self.GREEN if r["side"] == "buy" else self.RED, expand=True),
                ft.Container(content=ft.Icon(self.IC.DELETE_OUTLINE, size=14, color=self.RED), padding=3,
                             on_click=lambda e, r=r: (DB.pf_delete(r["id"]),
                                                      S.__setitem__("pf_rev", S.get("pf_rev", 0) + 1),
                                                      self.render()))]))
        out.append(ft.Container(padding=8, border_radius=10, bgcolor=self.op(0.03, self.W),
                                content=ft.Column(spacing=3, controls=recs)))
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)

    # ================= صنایع (پلاتینیوم) =================
    def industry_view(self):
        S = self.S
        caps = S.get("caps") or {}
        out = [self.sec_title("تحلیل صنایع")]
        if not caps.get("industry_filter"):
            out.append(ft.Container(padding=14, border_radius=14, bgcolor=self.SURF,
                                    border=ft.Border.all(1, self.op(0.4, self.ORANGE)),
                                    content=ft.Text("🔒 فیلتر و رتبه‌بندی صنایع مخصوص پلن پلاتینیوم است.", size=12, color=self.ORANGE)))
            return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)
        stocks = [s for s in S["stocks"] if s.get("price") and self.is_main(s)]
        by = {}
        for s in stocks:
            by.setdefault(self.GRP.get(s["sym"], "سایر") or "سایر", []).append(s)
        if not by:
            out.append(ft.Text("داده‌ای برای تحلیل صنایع نیست.", size=11, color=self.TXT2))
            return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)

        def ind_stats(items):
            rets = [self.chg(s, "1d") or 0 for s in items]
            val = sum((s["price"] * s.get("vol", 0)) for s in items)
            return dict(n=len(items), avg=(sum(rets) / len(rets)) if rets else 0, val=val,
                        pos=sum(1 for r in rets if r >= 0), items=items)
        stats = {g: ind_stats(items) for g, items in by.items()}
        rank = sorted(stats.items(), key=lambda kv: kv[1]["avg"], reverse=True)
        sel = S.get("ind_sel") if S.get("ind_sel") in by else rank[0][0]
        out.append(ft.Text("رتبه‌بندی صنایع بر اساس میانگین بازدهی روز", size=12, color=self.TXT, weight=ft.FontWeight.BOLD))
        rcards = []
        for i, (g, st) in enumerate(rank[:8]):
            col = self.GREEN if st["avg"] >= 0 else self.RED
            rcards.append(ft.Container(width=150, padding=8, border_radius=10,
                                       bgcolor=self.op(0.14, self.GOLD) if g == sel else self.SURF,
                                       border=ft.Border.all(1, self.op(0.6, self.GOLD) if g == sel else self.LINE),
                                       on_click=lambda e, g=g: (S.update(ind_sel=g), self.render()),
                                       content=ft.Column(spacing=1, controls=[
                                           ft.Text(f"{self.fa(i + 1)}. {g}", size=10, color=self.TXT, weight=ft.FontWeight.BOLD, max_lines=1),
                                           ft.Text(('+' if st["avg"] >= 0 else '') + self.dec(st["avg"], 2) + "٪", size=13, color=col, weight=ft.FontWeight.BOLD),
                                           ft.Text(f"{self.fa(st['n'])} نماد • {self.fa(st['pos'])} مثبت", size=8, color=self.TXT2)])))
        out.append(ft.Row(spacing=6, run_spacing=6, wrap=True, rtl=True, controls=rcards))
        out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
            self.pill(g, g == sel, self.GOLD, lambda e, g=g: (S.update(ind_sel=g), self.render()))
            for g in sorted(by)]))
        st = stats[sel]
        out.append(ft.Row(spacing=6, rtl=True, controls=[
            self.stat("تعداد نماد", self.fa(st["n"]), self.BLUE),
            self.stat("میانگین بازدهی روز", ("+" if st["avg"] >= 0 else "") + self.dec(st["avg"], 2) + "٪", self.GREEN if st["avg"] >= 0 else self.RED),
            self.stat("ارزش معاملات (ریال)", self.money(st["val"]), self.TXT)]))
        ranked = sorted(st["items"], key=lambda s: (self.chg(s, "1d") or 0), reverse=True)
        out.append(ft.Text(f"نمادهای صنعت «{sel}» به ترتیب بازدهی روز", size=12, color=self.TXT, weight=ft.FontWeight.BOLD))
        for i, s in enumerate(ranked[:30]):
            cc = self.chg(s, "1d") or 0
            out.append(ft.Container(padding=8, border_radius=10, bgcolor=self.SURF, border=ft.Border.all(1, self.LINE),
                                    on_click=lambda e, s=s: (S.update(tab=4, q2=s["sym"], grp=None, sel=s["sym"]), self.render()),
                                    content=ft.Row(rtl=True, spacing=6, controls=[
                                        ft.Text(self.fa(i + 1), size=10, color=self.TXT2, width=22),
                                        ft.Column(expand=True, spacing=0, controls=[
                                            ft.Text(s["sym"], size=11, color=self.TXT, weight=ft.FontWeight.BOLD),
                                            ft.Text(s["name"], size=8, color=self.TXT2, max_lines=1)]),
                                        ft.Text(self.money(s["price"]), size=10, color=self.TXT),
                                        self.chip(("▲" if cc >= 0 else "▼") + self.dec(abs(cc), 2) + "٪",
                                                  self.GREEN if cc >= 0 else self.RED)])))
        out.append(ft.Text("بازدهی روز و ارزش معاملات از دادهٔ زندهٔ TSETMC است؛ نماد بدون داده نمایش داده نمی‌شود.", size=8, color=self.DIM))
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)

    # ================= گزارش تولید و فروش (پلاتینیوم) =================
    def _ps_pick(self, sym):
        self.ensure_stock(sym)
        self.S["ps_sym"] = sym
        self.S["ps_q"] = ""
        self.S.setdefault("codal", {})[sym] = self.S.get("codal", {}).get(sym)
        try:
            if self.ps_tf is not None:
                self.ps_tf.value = ""
        except Exception:
            pass
        self.render()

    def _ps_change(self, q):
        self.S["ps_q"] = q or ""
        try:
            self.ps_host.controls = self._ps_body()
            self.ps_host.update()
        except Exception:
            self.render()

    def _ps_body(self):
        S = self.S
        out = []
        q = (S.get("ps_q") or "").strip()
        if q:
            matches = self.match_symbols(q, 18)
        else:
            matches = [s for s in sorted(S["stocks"], key=lambda x: x.get("value_b") or 0, reverse=True)
                       if s.get("price") and self.is_main(s)][:12]
        if matches:
            out.append(ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
                self.pill(x["sym"], S.get("ps_sym") == x["sym"], self.GOLD,
                          lambda e, s=x["sym"]: self._ps_pick(s))
                for x in matches]))
        elif q:
            out.append(ft.Text("نمادی با این نام پیدا نشد. نام شرکت را هم می‌توانی بنویسی.", size=10, color=self.TXT2))
        if not q:
            out.append(ft.Text("یا از جستجوی بالا هر نماد دیگری را پیدا کن.", size=8, color=self.DIM))
        sel = S.get("ps_sym")
        if not sel:
            return out
        st = next((s for s in S["stocks"] if s["sym"] == sel), None)
        if not st:
            self.ensure_stock(sel)
            st = next((s for s in S["stocks"] if s["sym"] == sel), None)
        if not st:
            return out
        out.append(ft.Row(rtl=True, spacing=6, controls=[
            ft.Column(expand=True, spacing=0, controls=[
                ft.Text(st["sym"], size=14, color=self.TXT, weight=ft.FontWeight.BOLD),
                ft.Text(st.get("name") or "", size=9, color=self.TXT2, max_lines=1)]),
            self.chip("کدال" if st.get("code") else "در حال یافتن کد نماد…", self.BLUE)]))
        if not st.get("code"):
            out.append(ft.Text("کد TSETMC این نماد در حال دریافت است؛ چند لحظه بعد دوباره نگاه کن.", size=10, color=self.TXT2))
            return out
        notices = S["codal"].get(sel)
        if notices is None:
            if sel not in S["codal_busy"]:
                self.load_codal(sel, st["code"])
            out.append(ft.Row(rtl=True, spacing=8, controls=[
                ft.ProgressRing(width=18, height=18, stroke_width=2),
                ft.Text(f"در حال دریافت اطلاعیه‌های کدال برای {sel}…", size=10, color=self.TXT2)]))
            return out
        if not notices:
            out.append(ft.Container(padding=12, border_radius=12, bgcolor=self.SURF,
                                    border=ft.Border.all(1, self.LINE),
                                    content=ft.Column(spacing=6, controls=[
                                        ft.Text(f"اطلاعیه‌ای برای {sel} دریافت نشد (کدال در دسترس نیست یا نماد اطلاعیه ندارد).",
                                                size=10, color=self.TXT2),
                                        self.pill("تلاش دوباره", True, self.BLUE,
                                                  lambda e, s=sel: (S["codal"].pop(s, None), self.render()))])))
        else:
            keys = ("تولید", "فروش", "عملکرد ماهانه", "فروش محصولات", "درآمد", "مقدار", "نرخ")
            prod = [n for n in notices if any(k in (n.get("title") or "") for k in keys)]
            def nrow(n, col):
                title = (n.get("title") or "—").strip()
                date = str(n.get("date") or "—").strip()
                link = (n.get("link") or "").strip()
                row = ft.Row(rtl=True, spacing=6, controls=[
                    ft.Container(width=4, height=34, border_radius=2, bgcolor=col),
                    ft.Column(expand=True, spacing=1, controls=[
                        ft.Text(title[:110], size=10, color=self.TXT, weight=ft.FontWeight.BOLD, max_lines=2),
                        ft.Text(f"تاریخ: {date}", size=8, color=self.TXT2)]),
                    (ft.Icon(self.IC.OPEN_IN_NEW, size=15, color=self.BLUE) if link else ft.Container())])
                c = ft.Container(padding=8, border_radius=10, bgcolor=self.SURF,
                                 border=ft.Border.all(1, self.op(0.35, col)), content=row)
                if link:
                    c.on_click = lambda e, u=link: self.page.launch_url(u)
                return c
            if prod:
                out.append(ft.Text(f"گزارش‌های تولید و فروش {sel} ({self.fa(len(prod))} مورد)",
                                   size=12, color=self.GOLD, weight=ft.FontWeight.BOLD))
                out += [nrow(n, self.GOLD) for n in prod[:12]]
            rest = [n for n in notices if n not in prod]
            if rest:
                out.append(ft.Text(f"سایر اطلاعیه‌های کدال {sel}", size=12, color=self.TXT2, weight=ft.FontWeight.BOLD))
                out += [nrow(n, self.BLUE) for n in rest[:12]]
            out.append(ft.Text("عنوان، تاریخ و لینک مستقیم اطلاعیه‌ها از کدال است؛ با زدن هر مورد، صفحهٔ گزارش در "
                               "مرورگر باز می‌شود. جدول عددی ماهانه در این نسخه تجزیه نشده است.", size=8, color=self.DIM))
        # اخبار مرتبط
        try:
            news = S.get("news")
            if news is None and not S.get("news_busy"):
                self.ensure_news()
            nm = (st.get("name") or "").replace("شرکت", "").strip()
            rel = []
            for n in (S.get("news") or []):
                t = (n.get("title") or "")
                if sel in t or (nm and len(nm) > 3 and nm[:10] in t):
                    rel.append(n)
            out.append(ft.Text(f"اخبار مرتبط با {sel}", size=12, color=self.TXT2, weight=ft.FontWeight.BOLD))
            if rel:
                for n in rel[:6]:
                    link = n.get("link") or ""
                    row = ft.Row(rtl=True, spacing=6, controls=[
                        ft.Container(width=4, height=26, border_radius=2, bgcolor=self.ACC),
                        ft.Text((n.get("title") or "")[:110], size=10, color=self.TXT, expand=True, max_lines=2),
                        ft.Text(str(n.get("date") or n.get("source") or "")[:16], size=8, color=self.TXT2)])
                    c = ft.Container(padding=7, border_radius=10, bgcolor=self.SURF,
                                     border=ft.Border.all(1, self.LINE), content=row)
                    if link:
                        c.on_click = lambda e, u=link: self.page.launch_url(u)
                    out.append(c)
            else:
                out.append(ft.Text("خبری با نام این نماد در خوراک خبری فعلی پیدا نشد.", size=9, color=self.TXT2))
        except Exception:
            pass
        return out

    def prodsale_view(self):
        S = self.S
        caps = S.get("caps") or {}
        out = [self.sec_title("گزارش تولید و فروش")]
        if not caps.get("reports"):
            out.append(ft.Container(padding=14, border_radius=14, bgcolor=self.SURF,
                                    border=ft.Border.all(1, self.op(0.4, self.ORANGE)),
                                    content=ft.Text("🔒 گزارش تولید و فروش مخصوص پلن پلاتینیوم است.", size=12, color=self.ORANGE)))
            return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)
        out.append(ft.Text("نام هر نمادی را جستجو کن تا گزارش‌های ماهانه و اطلاعیه‌های کدال آن با تاریخ و لینک بیاید. "
                           "همچنین اخبار مرتبط با همان نماد نمایش داده می‌شود.", size=9, color=self.TXT2))
        if not hasattr(self, "ps_tf") or self.ps_tf is None:
            self.ps_tf = ft.TextField(hint_text="جستجوی نماد… مثلاً خودرو، فولاد، کی بی سی",
                                      value=S.get("ps_q", ""), expand=True, border_radius=14, filled=True,
                                      fill_color=self.SURF, border_color=self.LINE, focused_border_color=self.ACC,
                                      text_size=12, color=self.TXT, content_padding=10,
                                      hint_style=ft.TextStyle(color=self.TXT2), prefix_icon=self.IC.SEARCH,
                                      on_change=lambda e: self._ps_change(e.control.value or ""))
        self.ps_host = ft.Column(spacing=8)
        self.ps_host.controls = self._ps_body()
        out.append(ft.Container(padding=4, border_radius=14, bgcolor=self.SURF,
                                border=ft.Border.all(1, self.LINE), content=self.ps_tf))
        out.append(self.ps_host)
        return ft.ListView(expand=True, spacing=8, padding=ft.Padding(2, 2, 2, 6), controls=out)

    # ================= تست اتصال =================
    def diag_sheet(self):
        S = self.S
        if not S.get("diag_open"):
            return ft.Container(visible=False)
        res = S.get("diag_res")
        body = [ft.Row(rtl=True, spacing=6, controls=[
            ft.Text("تست اتصال زندهٔ داده‌ها", size=13, color=self.TXT, weight=ft.FontWeight.BOLD, expand=True),
            self.pill("✕ بستن", False, self.TXT2, lambda e: (S.update(diag_open=False), self.render()))]),
            ft.Text("این تست همان مسیرهایی را می‌زند که اپ استفاده می‌کند: بازار، تاریخچه، تعدیل، زنجیرهٔ اختیار، کدال، "
                    "طلا و رمزارز. روی گوشی و شبکهٔ ایران اجرا کنید و اگر موردی قرمز شد، متن گزارش را بفرستید.",
                    size=9, color=self.TXT2)]
        if S.get("diag_busy"):
            body.append(ft.Row(alignment=ft.MainAxisAlignment.CENTER, controls=[ft.ProgressRing(width=22, height=22)]))
            body.append(ft.Text("در حال اجرای تست‌ها… (اگر شبکه مسدود باشد ممکن است تا ۴۰ ثانیه طول بکشد)", size=9, color=self.TXT2))
        elif res is None:
            body.append(self.pill("▶ اجرای تست", True, self.BLUE, lambda e: self.run_diag()))
        else:
            for r in res:
                body.append(ft.Container(padding=7, border_radius=10, bgcolor=self.SURF,
                                         border=ft.Border.all(1, self.op(0.4, self.GREEN if r["ok"] else self.RED)),
                                         content=ft.Row(rtl=True, spacing=6, controls=[
                                             self.chip("✓" if r["ok"] else "✗", self.GREEN if r["ok"] else self.RED, True),
                                             ft.Text(r["name"], size=10, color=self.TXT, expand=True),
                                             ft.Text(f"{self.fa(r['ms'])}ms", size=8, color=self.TXT2),
                                             ft.Text(r["info"][:44], size=8, color=self.TXT2 if r["ok"] else self.RED)])))
            body.append(ft.Row(rtl=True, spacing=6, controls=[
                self.pill("🔁 اجرای دوباره", False, self.BLUE, lambda e: self.run_diag()),
                ft.Text("گزارش در data/diag_report.txt ذخیره شد", size=8, color=self.TXT2, expand=True)]))
        return ft.Container(padding=12, border_radius=14, bgcolor=self.SURF, border=ft.Border.all(1, self.BLUE),
                            content=ft.Column(spacing=6, controls=body))

    def run_diag(self):
        S = self.S
        if S.get("diag_busy"):
            return
        S["diag_busy"] = True; S["diag_res"] = None; S["diag_open"] = True
        self.render()

        def w():
            try:
                if self.TS is not None:
                    S["diag_res"] = self.TS.selfcheck(timeout=6)
                else:
                    S["diag_res"] = [dict(name="ماژول TSETMC", ok=False, ms=0, info="بارگذاری نشد")]
            except Exception as ex:
                S["diag_res"] = [dict(name="اجرای تست", ok=False, ms=0, info=str(ex)[:60])]
            finally:
                S["diag_busy"] = False
                try:
                    self.render()
                except Exception:
                    pass
        threading.Thread(target=w, daemon=True).start()
