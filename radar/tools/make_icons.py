#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ساخت لوگوها و آیکون‌های رادار بازار (بدون وابستگی به فونت/متن).

نیاز: Pillow.  اجرا:  python3 radar/tools/make_icons.py radar/icons
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("icons")
OUT.mkdir(parents=True, exist_ok=True)

S = 2048           # بوم طراحی (۲ برابر ۱۰۲۴)
K = S / 1024.0     # تبدیل مختصات ۱۰۲۴ به بوم

TEAL = (48, 213, 191)
BLUE = (79, 156, 247)
GREEN = (37, 199, 140)
RED = (255, 95, 123)
GOLD = (246, 196, 83)
LINE = (126, 170, 220)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))


def P(x, y):
    return (x * K, y * K)


def line_round(d, pts, width, fill):
    w = max(1, int(round(width * K)))
    p = [P(x, y) for x, y in pts]
    d.line(p, fill=fill, width=w, joint="curve")
    r = w / 2.0
    for x, y in p:
        d.ellipse((x - r, y - r, x + r, y + r), fill=fill)


def grad_line(d, pts, width, c1, c2, sub=28):
    """خط ضخیم با گرادیان رنگ در طول مسیر."""
    segs = list(zip(pts[:-1], pts[1:]))
    total = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in segs) or 1
    acc = 0.0
    for (a, b) in segs:
        seg_len = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(2, int(sub * seg_len / total) + 1)
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            x0, y0 = a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0
            x1, y1 = a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1
            t = (acc + seg_len * t1) / total
            col = lerp(c1, c2, t)
            line_round(d, [(x0, y0), (x1, y1)], width, col)
        acc += seg_len


def glow(layer, blur=26, boost=1.0):
    """لایهٔ درخشان از روی لایهٔ محتوا."""
    g = layer.filter(ImageFilter.GaussianBlur(blur * K))
    if boost != 1.0:
        r, gg, b, a = g.split()
        a = a.point(lambda v: min(255, int(v * boost)))
        g = Image.merge("RGBA", (r, gg, b, a))
    return g


def bg_gradient(c1=(14, 28, 52), c2=(6, 11, 21), glow_at=(500, 450), glow_col=TEAL, glow_r=520,
                glow_a=64, glow_off=(880, 90), glow2=BLUE):
    img = Image.new("RGBA", (S, S), (0, 0, 0, 255))
    d = ImageDraw.Draw(img)
    for y in range(S):
        t = y / (S - 1)
        col = lerp(c1, c2, t)
        d.line([(0, y), (S, y)], fill=col + (255,))
    # هالهٔ نرم پشت نشان
    ov = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    gx, gy = glow_at
    od.ellipse((P(gx - glow_r, gy - glow_r * 0.92)[0], P(0, gy - glow_r * 0.92)[1],
                P(gx + glow_r, gy + glow_r * 0.92)[0], P(0, gy + glow_r * 0.92)[1]),
               fill=glow_col + (glow_a,))
    od.ellipse((P(glow_off[0] - 330, glow_off[1] - 330)[0], P(0, glow_off[1] - 330)[1],
                P(glow_off[0] + 330, glow_off[1] + 330)[0], P(0, glow_off[1] + 330)[1]),
               fill=glow2 + (int(glow_a * 0.55),))
    ov = ov.filter(ImageFilter.GaussianBlur(150 * K))
    img.alpha_composite(ov)
    return img


def arc_ring(d, cx, cy, r, width, fill, start=0, end=360):
    box = (P(cx - r, cy - r)[0], P(cx - r, cy - r)[1], P(cx + r, cy + r)[0], P(cx + r, cy + r)[1])
    d.arc(box, start, end, fill=fill, width=max(1, int(round(width * K))))


def blip(crisp, gl, x, y, r, col, halo=True):
    if halo:
        h = r * 2.6
        gl.ellipse((P(x - h, y - h)[0], P(x - h, y - h)[1], P(x + h, y + h)[0], P(x + h, y + h)[1]),
                   fill=col + (170,))
    c = crisp
    c.ellipse((P(x - r, y - r)[0], P(x - r, y - r)[1], P(x + r, y + r)[0], P(x + r, y + r)[1]),
              fill=col + (255,))
    rr = r * 0.42
    c.ellipse((P(x - rr, y - rr)[0], P(x - rr, y - rr)[1], P(x + rr, y + rr)[0], P(x + rr, y + rr)[1]),
              fill=(240, 255, 252, 255))


def arrow_head(crisp, gl, tip, back_angle_deg, size, col, col2=None):
    """نوک فلش در tip؛ back_angle جهتی که دم فلش از آن می‌آید (درجه، 0=راست، منفی=بالا)."""
    tx, ty = tip
    a = math.radians(back_angle_deg)
    spread = math.radians(32)
    p1 = (tx - size * math.cos(a - spread), ty - size * math.sin(a - spread))
    p2 = (tx - size * math.cos(a + spread), ty - size * math.sin(a + spread))
    notch = (tx - size * 0.62 * math.cos(a), ty - size * 0.62 * math.sin(a))
    for c in (crisp, gl):
        pts = [P(*tip), P(*p1), P(*notch), P(*p2)]
        c.polygon(pts, fill=col if c is crisp else col + (200,))


# ------------------------------------------------------------------ متغیر ۱: رادار + خط صعودی
def v_radar():
    gl = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cr = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd, cd = ImageDraw.Draw(gl), ImageDraw.Draw(cr)
    cx, cy = 512, 408
    rings = [(112, 13, 125), (208, 11, 82), (300, 9, 56)]
    for r, w, a in rings:
        arc_ring(cd, cx, cy, r, w, LINE + (a,))
    # خطوط نشانه‌گیری
    for (x0, y0, x1, y1) in [(cx - 300, cy, cx - 208, cy), (cx + 208, cy, cx + 300, cy),
                             (cx, cy - 300, cx, cy - 208), (cx, cy + 208, cx, cy + 300)]:
        line_round(cd, [(x0, y0), (x1, y1)], 8, LINE + (70,))
    # جاروی رادار: دنبالهٔ محو، لبهٔ روشن
    lead = -32.0
    tail = 82.0
    n = 40
    for i in range(n):
        a0 = lead - tail * (i / n)
        a1 = lead - tail * ((i + 1) / n)
        al = int(130 * (i / (n - 1)) ** 2.2)
        gd.pieslice((P(cx - 300, cy - 300)[0], P(cx - 300, cy - 300)[1],
                     P(cx + 300, cy + 300)[0], P(cx + 300, cy + 300)[1]),
                    a0, a1, fill=TEAL + (al,))
    # لبهٔ درخشان جارو
    ex = cx + 296 * math.cos(math.radians(lead))
    ey = cy + 296 * math.sin(math.radians(lead))
    line_round(gd, [(cx, cy), (ex, ey)], 14, TEAL + (235,))
    line_round(cd, [(cx, cy), (ex, ey)], 7, (170, 250, 240, 235))
    # نقطه‌های شناسایی
    blip(cd, gd, 648, 300, 24, GOLD)
    blip(cd, gd, 372, 468, 20, GREEN)
    blip(cd, gd, 652, 512, 18, TEAL)
    blip(cd, gd, 442, 236, 16, BLUE)
    # خط نمودار صعودی
    pts = [(176, 862), (318, 806), (448, 838), (596, 736), (712, 772), (838, 606)]
    grad_line(gd, pts, 44, TEAL, BLUE)
    grad_line(cd, pts, 28, TEAL, BLUE)
    arrow_head(cd, gd, (880, 548), -44, 86, BLUE, BLUE)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.alpha_composite(glow(gl, 24, 1.15))
    out.alpha_composite(cr)
    return out


# ------------------------------------------------------------------ متغیر ۲: کندل‌ها
def v_candles():
    gl = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cr = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd, cd = ImageDraw.Draw(gl), ImageDraw.Draw(cr)
    # خط روند پشت کندل‌ها
    grad_line(gd, [(196, 856), (856, 316)], 16, TEAL, BLUE)
    # کندل ۱ (قرمز)
    line_round(cd, [(286, 602), (286, 786)], 14, RED + (235,))
    line_round(gd, [(286, 602), (286, 786)], 14, RED + (200,))
    cd.rounded_rectangle((P(228, 650), P(340, 752)), radius=int(20 * K), fill=RED + (255,))
    gd.rounded_rectangle((P(228, 650), P(340, 752)), radius=int(20 * K), fill=RED + (190,))
    # کندل ۲ (سبز)
    line_round(cd, [(444, 512), (444, 706)], 14, GREEN + (235,))
    line_round(gd, [(444, 512), (444, 706)], 14, GREEN + (200,))
    cd.rounded_rectangle((P(386, 552), P(498, 674)), radius=int(20 * K), fill=GREEN + (255,))
    gd.rounded_rectangle((P(386, 552), P(498, 674)), radius=int(20 * K), fill=GREEN + (190,))
    # کندل ۳ (قرمز کوچک)
    line_round(cd, [(602, 618), (602, 786)], 14, RED + (235,))
    line_round(gd, [(602, 618), (602, 786)], 14, RED + (200,))
    cd.rounded_rectangle((P(544, 652), P(656, 744)), radius=int(20 * K), fill=RED + (255,))
    gd.rounded_rectangle((P(544, 652), P(656, 744)), radius=int(20 * K), fill=RED + (190,))
    # کندل ۴ (سبز بلند)
    line_round(cd, [(760, 246), (760, 678)], 14, TEAL + (245,))
    line_round(gd, [(760, 246), (760, 678)], 16, TEAL + (220,))
    cd.rounded_rectangle((P(702, 318), P(814, 612)), radius=int(22 * K), fill=TEAL + (255,))
    gd.rounded_rectangle((P(702, 318), P(814, 612)), radius=int(22 * K), fill=TEAL + (220,))
    cd.rounded_rectangle((P(702, 318), P(814, 470)), radius=int(22 * K), fill=BLUE + (255,))
    gd.rounded_rectangle((P(702, 318), P(814, 470)), radius=int(22 * K), fill=BLUE + (210,))
    # نوک فلش انتهای خط روند
    arrow_head(cd, gd, (884, 290), 46, 74, GOLD, GOLD)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.alpha_composite(glow(gl, 24, 1.1))
    out.alpha_composite(cr)
    return out


# ------------------------------------------------------------------ متغیر ۳: نبض بازار
def v_pulse():
    gl = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cr = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd, cd = ImageDraw.Draw(gl), ImageDraw.Draw(cr)
    for y in (330, 430, 530, 630, 730):
        line_round(cd, [(150, y), (874, y)], 6, LINE + (38,))
    pts = [(136, 552), (330, 552), (396, 552), (452, 626), (512, 626), (584, 316),
           (650, 760), (716, 486), (770, 552), (888, 552)]
    grad_line(gd, pts, 52, TEAL, BLUE)
    grad_line(cd, pts, 30, TEAL, BLUE)
    blip(cd, gd, 584, 316, 22, GOLD)
    blip(cd, gd, 650, 760, 17, GREEN)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.alpha_composite(glow(gl, 26, 1.25))
    out.alpha_composite(cr)
    return out


# ------------------------------------------------------------------ متغیر ۴: چشم رادار
def v_eye():
    gl = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cr = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd, cd = ImageDraw.Draw(gl), ImageDraw.Draw(cr)
    cx, cy = 512, 512
    upper, lower = [], []
    n = 48
    for i in range(n + 1):
        t = i / n
        x = 142 + (884 - 142) * t
        s = math.sin(math.pi * t) ** 0.85
        upper.append((x, cy - 250 * s))
        lower.append((x, cy + 250 * s))
    for d in (cd, gd):
        line_round(d, upper, 40, TEAL + (255,) if d is cd else TEAL + (215,))
        line_round(d, lower, 40, BLUE + (255,) if d is cd else BLUE + (215,))
    # عنبیه = صفحهٔ رادار
    arc_ring(cd, cx, cy, 166, 16, LINE + (170,))
    arc_ring(cd, cx, cy, 104, 10, LINE + (110,))
    for (x0, y0, x1, y1) in [(cx - 166, cy, cx - 104, cy), (cx + 104, cy, cx + 166, cy),
                             (cx, cy - 166, cx, cy - 104), (cx, cy + 104, cx, cy + 166)]:
        line_round(cd, [(x0, y0), (x1, y1)], 8, LINE + (85,))
    lead = -62.0
    for i in range(26):
        a0 = lead - 70 * (i / 26)
        a1 = lead - 70 * ((i + 1) / 26)
        gd.pieslice((P(cx - 162, cy - 162)[0], P(cx - 162, cy - 162)[1],
                     P(cx + 162, cy + 162)[0], P(cx + 162, cy + 162)[1]),
                    a0, a1, fill=TEAL + (int(140 * (i / 25) ** 2),))
    blip(cd, gd, cx, cy, 40, GOLD)
    blip(cd, gd, cx + 118, cy - 78, 19, TEAL)
    blip(cd, gd, cx - 116, cy + 62, 17, GREEN)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.alpha_composite(glow(gl, 24, 1.2))
    out.alpha_composite(cr)
    return out


VARIANTS = [
    ("logo-radar", "رادار + روند", v_radar),
    ("logo-candles", "کندل‌ها", v_candles),
    ("logo-pulse", "نبض بازار", v_pulse),
    ("logo-eye", "چشم رادار", v_eye),
]


def rounded_mask(radius):
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, S - 1, S - 1), radius=int(radius * K), fill=255)
    return m


def compose(variant_fn, content_scale=1.0, rounded=True, radius=228):
    bg = bg_gradient()
    content = variant_fn()
    if content_scale != 1.0:
        ns = max(1, int(round(S * content_scale)))
        content = content.resize((ns, ns), Image.LANCZOS)
        layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        layer.alpha_composite(content, ((S - ns) // 2, (S - ns) // 2))
        content = layer
    bg.alpha_composite(content)
    if rounded:
        bg.putalpha(rounded_mask(radius))
    return bg


def save_png(img, path, size):
    img.resize((size, size), Image.LANCZOS).save(path, "PNG", optimize=True)


def main():
    chosen = None
    for fname, title, fn in VARIANTS:
        icon512 = compose(fn)
        if fname == "logo-radar":
            chosen = icon512
        save_png(icon512, OUT / (fname + ".png"), 512)

    # فایل‌های نصب‌شده (از لوگوی اصلی = رادار + روند)
    save_png(chosen, OUT / "icon-512.png", 512)
    save_png(chosen, OUT / "icon-192.png", 192)
    # ماسک‌دار اندروید: تمام‌صفحه و محتوا کوچک‌تر (داخل ناحیهٔ امن)
    maskable = compose(v_radar, content_scale=0.72, rounded=False)
    save_png(maskable, OUT / "maskable-512.png", 512)
    save_png(maskable, OUT / "maskable-192.png", 192)
    # اپل: تمام‌صفحه (خود سیستم گرد می‌کند)
    apple = compose(v_radar, rounded=False)
    save_png(apple, OUT / "apple-touch-icon.png", 180)
    # فاوآیکون
    save_png(chosen, OUT / "favicon-32.png", 32)
    save_png(chosen, OUT / "favicon-48.png", 48)
    ico_src = compose(v_radar)
    ico_src.resize((256, 256), Image.LANCZOS).save(OUT / "favicon.ico", format="ICO",
                                                   sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    print("icons written to", OUT)


if __name__ == "__main__":
    main()
