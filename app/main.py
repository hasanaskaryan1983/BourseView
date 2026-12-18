# BourseView — تحلیل‌گر بورس تهران (Flet 1.x)
import random, threading, time
from datetime import datetime,timezone,timedelta
TZT=timezone(timedelta(hours=3,minutes=30))
import flet as ft

# ---------- palette ----------
BG="#0A111F"; BG2="#0D1830"
TXT="#EAF1FB"; TXT2="#93A0B4"
GREEN="#19C97E"; ORANGE="#F7931A"; RED="#F6465D"; GOLD="#FFC24B"; BLUE="#4FA3FF"
W=ft.Colors.WHITE
def op(a,c): return ft.Colors.with_opacity(a,c)
SURF=op(0.055,W); LINE=op(0.10,W)
IC=getattr(ft,"Icons",None) or getattr(ft,"icons")

# ---------- persian fmt ----------
FA="۰۱۲۳۴۵۶۷۸۹"
def fa(x): return str(x).translate(str.maketrans("0123456789.,",FA+"٫٬"))
def money(n): return fa(f"{int(round(n)):,}")
def dec(n,d=1): return fa(f"{n:.{d}f}")
def now_t(): return fa(datetime.now(TZT).strftime("%H:%M"))
WD={5:"شنبه",6:"یکشنبه",0:"دوشنبه",1:"سه‌شنبه",2:"چهارشنبه",3:"پنجشنبه",4:"جمعه"}
def market():
    n=datetime.now(TZT); t=n.hour*60+n.minute
    o=n.weekday() in {5,6,0,1,2} and 540<=t<750
    return ("بازار باز",GREEN) if o else ("بازار بسته",TXT2)

# ---------- seed data (نمونه تا اتصال TSETMC) ----------
def mk(sym,name,price,d,vol,avg,flow,power,q,prev=None,ev=None,log=None):
    return dict(sym=sym,name=name,price=price,d=d,vol=vol,avg=avg,flow=flow,
                power=power,q=q,prev=prev,ev=ev,log=log or [])
STOCKS=[
 mk("خودرو","ایران خودرو",2850,3.1,412,180,18.4,1.9,"buy",log=["۰۹:۰۵ تشکیل صف خرید","۱۰:۴۱ حجم ۲٫۳× میانگین"]),
 mk("خساپا","سایپا",1940,2.8,388,160,12.1,1.7,"buy",log=["۰۹:۱۲ تشکیل صف خرید"]),
 mk("فولاد","فولاد مبارکه",7480,1.4,296,120,22.7,1.6,None,log=["۱۰:۰۲ حجم مشکوک ۲٫۵×","۱۱:۱۵ ورود پول حقیقی"]),
 mk("فملی","ملی مس ایران",12600,0.9,188,110,9.3,1.2,None,log=["۰۹:۴۰ تعادل عرضه و تقاضا"]),
 mk("شستا","سرمایه‌گذاری تأمین اجتماعی",3320,-1.2,240,150,-8.6,0.8,"sell",log=["۰۹:۲۰ تشکیل صف فروش"]),
 mk("وبملت","بانک ملت",4870,2.2,310,130,15.2,1.8,None,"sell","صف فروش جمع شد",["۰۹:۳۰ صف فروش","۱۰:۵۰ جمع‌آوری صف فروش ✅"]),
 mk("شپنا","پالایش نفت اصفهان",6150,-0.8,205,95,-4.1,0.9,None,"buy","صف خرید ریخت",["۰۹:۰۰ صف خرید","۱۱:۰۵ ریختن صف خرید ⚠️"]),
 mk("ذوب","ذوب آهن اصفهان",1680,-2.4,350,170,-11.3,0.6,"sell",log=["۰۹:۱۰ تشکیل صف فروش"]),
 mk("کگل","گل‌گهر",21400,1.1,96,60,6.8,1.4,None,log=["۱۰:۳۰ رشد آرام با حجم عادی"]),
 mk("کچاد","چادرملو",18900,0.6,84,58,3.2,1.1,None,log=[]),
 mk("وغدیر","سرمایه‌گذاری غدیر",9750,-0.4,120,90,-2.5,0.95,None,log=[]),
 mk("شتران","پالایش نفت تهران",5540,1.9,265,115,10.9,1.5,None,log=["۱۰:۱۰ حجم ۲٫۳× میانگین"]),
 mk("تاپیکو","سرمایه‌گذاری نفت و گاز",27300,2.5,78,42,8.1,2.1,None,log=["۰۹:۵۵ قدرت خریدار ۲٫۱"]),
 mk("فارس","صنایع پتروشیمی خلیج فارس",54800,0.8,64,40,5.4,1.3,None,log=[]),
 mk("نوری","پتروشیمی نوری",68500,1.6,52,30,7.7,1.7,None,log=["۱۰:۴۵ ورود پول هوشمند"]),
 mk("بوعلی","پتروشیمی بوعلی سینا",43200,-1.1,47,38,-3.9,0.85,None,log=[]),
]
TF=[("1d","۱روز",16,1.0),("1w","۱هفته",7,2.2),("1m","۱ماه",30,4.5),
    ("3m","۳ماه",13,7.0),("6m","۶ماه",26,10.0),("1y","۱سال",52,14.0)]
def tf_meta(k): return next(t for t in TF if t[0]==k)
def chg(s,k):
    _,_,_,sc=tf_meta(k); r=random.Random(s["sym"]+k)
    return max(-60,min(60,s["d"]*sc+r.uniform(-1.5,1.5)))
def ratio(s): return s["vol"]/s["avg"]
def smart(s): return s["power"]>=1.3 and ratio(s)>=1.5 and s["flow"]>0
def walk(sym,k,n,c):
    r=random.Random(sym+k); v=100.0; p=[]
    for _ in range(n): v*=1+(r.uniform(-1.6,1.6)+c/n)/100; p.append(v)
    lo,hi=min(p),max(p); rg=(hi-lo) or 1
    return [(x-lo)/rg for x in p]

# ---------- app state ----------
S=dict(q="",tf="1d",price=0,sig="all",sort="chg",desc=True,live=False,
       sel=None,add=False,toast=None,undo=None,stocks=list(STOCKS))
SIGS=[("all","همه"),("vol","حجم مشکوک"),("smart","پول هوشمند"),
      ("buyq","صف خرید"),("sellq","صف فروش"),("alert","هشدار صف")]
PRICES=[(0,"همه"),(10000,"۱۰هزار+"),(20000,"۲۰هزار+"),(50000,"۵۰هزار+")]
SORTS=[("chg","تغییر٪"),("vol","حجم×"),("flow","پول")]

def filtered():
    out=[]
    for s in S["stocks"]:
        if S["q"] and S["q"].lower() not in (s["sym"]+s["name"]).lower(): continue
        if s["price"]<S["price"]: continue
        g=S["sig"]
        if g=="vol" and ratio(s)<2: continue
        if g=="smart" and not smart(s): continue
        if g=="buyq" and s["q"]!="buy": continue
        if g=="sellq" and s["q"]!="sell": continue
        if g=="alert" and s["ev"] not in ("صف خرید ریخت","صف فروش جمع شد"): continue
        out.append(s)
    key={"chg":lambda s:chg(s,S["tf"]),"vol":ratio,"flow":lambda s:s["flow"]}[S["sort"]]
    return sorted(out,key=key,reverse=S["desc"])

# ---------- ui atoms ----------
def pill(label,active,color,click,tip=None):
    return ft.Container(
        content=ft.Text(label,size=12,color=color if active else TXT2,
                        weight=ft.FontWeight.BOLD if active else None),
        padding=ft.Padding(12,7,12,7),border_radius=999,on_click=click,tooltip=tip,
        bgcolor=op(0.16,color) if active else SURF,
        border=ft.Border.all(1,op(0.65,color) if active else LINE),
        animate_opacity=150)
def chip(txt,color,bold=False):
    return ft.Container(content=ft.Text(txt,size=11,color=color,
        weight=ft.FontWeight.BOLD if bold else None),
        padding=ft.Padding(8,4,8,4),border_radius=8,bgcolor=op(0.13,color))
def spark(s,k,w,h,big=False):
    n=tf_meta(k)[2]*(2 if big else 1); n=min(n,48)
    c=chg(s,k); col=GREEN if c>=0 else RED
    bw=max(2,int(w/n)-1)
    bars=[ft.Container(width=bw,height=max(3,int(f*(h-4))+3),border_radius=2,
          bgcolor=col if i==n-1 else op(0.20,W),animate_size=250)
          for i,f in enumerate(walk(s["sym"],k,n,c))]
    return ft.Container(width=w,content=ft.Row(controls=bars,spacing=1,height=h,
                  vertical_alignment=ft.CrossAxisAlignment.END))
def stat(label,val,color=TXT):
    return ft.Container(expand=True,content=ft.Column(spacing=2,controls=[
        ft.Text(label,size=10,color=TXT2),ft.Text(val,size=13,color=color,
        weight=ft.FontWeight.BOLD)]),padding=8,border_radius=10,bgcolor=SURF)

def main(page: ft.Page):
    page.title="BourseView"; page.bgcolor=BG; page.padding=0
    page.theme_mode=ft.ThemeMode.DARK
    page.fonts={"Vazir":"https://cdn.jsdelivr.net/gh/rastikerdar/vazirmatn@v33.003/fonts/webfonts/Vazirmatn-Regular.woff2"}
    try:
        page.theme=ft.Theme(font_family="Vazir",scrollbar_theme=ft.ScrollbarTheme(
            thickness=5,radius=8,thumb_color=op(0.4,ORANGE),track_color=op(0.05,W)))
    except Exception:
        page.theme=ft.Theme(font_family="Vazir")

    # ----- persistent widgets -----
    search=ft.TextField(hint_text="جستجوی نماد یا نام…",prefix_icon=IC.SEARCH,
        expand=True,border_radius=12,filled=True,fill_color=SURF,border_color=LINE,
        focused_border_color=op(0.6,ORANGE),text_size=13,color=TXT,cursor_color=ORANGE,
        content_padding=12,hint_style=ft.TextStyle(color=TXT2),
        on_change=lambda e:(S.update(q=e.control.value or ""),render()))
    f_sym=ft.TextField(hint_text="نماد (مثلاً کاوه)",border_radius=10,filled=True,
        fill_color=SURF,border_color=LINE,text_size=13,color=TXT,expand=True,content_padding=10)
    f_name=ft.TextField(hint_text="نام شرکت",border_radius=10,filled=True,
        fill_color=SURF,border_color=LINE,text_size=13,color=TXT,expand=True,content_padding=10)
    f_price=ft.TextField(hint_text="قیمت (تومان)",border_radius=10,filled=True,
        fill_color=SURF,border_color=LINE,text_size=13,color=TXT,width=130,content_padding=10,
        keyboard_type=ft.KeyboardType.NUMBER)
    f_err=ft.Text("",size=11,color=RED,visible=False)
    form=ft.Container(visible=False,padding=12,border_radius=14,bgcolor=SURF,
        border=ft.Border.all(1,op(0.4,GOLD)),content=ft.Column(spacing=8,controls=[
            ft.Text("افزودن نماد به دیده‌بان",size=13,color=GOLD,weight=ft.FontWeight.BOLD),
            ft.Row(rtl=True,controls=[f_sym,f_name]),
            ft.Row(rtl=True,controls=[f_price,
                pill("＋ افزودن",True,GREEN,lambda e:add_submit()),
                pill("انصراف",False,TXT2,lambda e:(S.update(add=False),render()))]),f_err]))
    market_pill=ft.Container(padding=ft.Padding(10,5,10,5),border_radius=999,bgcolor=SURF,
        border=ft.Border.all(1,LINE))
    summary=ft.Row(spacing=8,rtl=True)
    tf_row=ft.Row(spacing=6,scroll=ft.ScrollMode.AUTO)
    price_row=ft.Row(spacing=6,scroll=ft.ScrollMode.AUTO)
    sig_row=ft.Row(spacing=6,scroll=ft.ScrollMode.AUTO,expand=True)
    misc_row=ft.Row(spacing=6,rtl=True)
    lv=ft.ListView(expand=True,spacing=10,padding=ft.Padding(2,2,2,6))
    toast_box=ft.Container(visible=False,opacity=0,animate_opacity=250,padding=12,
        border_radius=14,bgcolor=op(0.95,BG2),border=ft.Border.all(1,LINE),
        shadow=[ft.BoxShadow(blur_radius=24,color=op(0.35,"#000000"),offset=ft.Offset(0,8))])

    # ----- actions -----
    def toast(msg,undo=None):
        S["toast"]=msg; S["undo"]=undo; render()
        def gone():
            if S["toast"]==msg:
                S["toast"]=None; S["undo"]=None
                try: render()
                except Exception: pass
        threading.Timer(5,gone).start()
    def simulate():
        r=random.Random()
        for s in S["stocks"]:
            s["price"]=max(50,round(s["price"]*(1+r.uniform(-0.011,0.011))))
            s["d"]=max(-7,min(7,s["d"]+r.uniform(-0.5,0.5)))
            s["vol"]=max(5,s["vol"]*(1+r.uniform(-0.05,0.09)))
            s["flow"]+=r.uniform(-2.5,2.5)
            s["power"]=max(0.2,min(4,s["power"]+r.uniform(-0.12,0.12)))
            x=r.random(); s["prev"]=s["q"]; s["ev"]=None
            if s["q"]=="buy" and x<0.18: s["q"]=None; s["ev"]="صف خرید ریخت"
            elif s["q"]=="sell" and x<0.22: s["q"]=None; s["ev"]="صف فروش جمع شد"
            elif s["q"] is None and x<0.07: s["q"]="buy"; s["ev"]="تشکیل صف خرید"
            elif s["q"] is None and x<0.12: s["q"]="sell"; s["ev"]="تشکیل صف فروش"
            if s["ev"]: s["log"].append(f"{now_t()} {s['ev']}")
    def refresh(_=None): simulate(); toast(f"به‌روزرسانی شد • {now_t()}")
    def live_loop():
        while S["live"]:
            time.sleep(4)
            if not S["live"]: break
            try: simulate(); render()
            except Exception: break
    def toggle_live(_):
        S["live"]=not S["live"]
        if S["live"]: threading.Thread(target=live_loop,daemon=True).start()
        render()
    def add_submit():
        sym=f_sym.value.strip(); name=f_name.value.strip() or sym
        try: pr=float((f_price.value or "").replace(",","").replace("٬",""))
        except ValueError: pr=0
        if not sym or pr<=0:
            f_err.value="نماد و قیمت عددیِ بزرگ‌تر از صفر لازم است."; f_err.visible=True
            render(); return
        r=random.Random(sym)
        S["stocks"].insert(0,mk(sym,name,pr,r.uniform(-3,3),r.uniform(40,300),
            r.uniform(30,150),r.uniform(-10,15),r.uniform(0.5,2.5),None,
            log=[f"{now_t()} افزوده شد به دیده‌بان"]))
        f_sym.value=f_name.value=f_price.value=""; f_err.visible=False
        S["add"]=False; toast(f"«{sym}» افزوده شد ✅")
    def remove(s):
        i=S["stocks"].index(s); S["stocks"].pop(i)
        if S["sel"]==s["sym"]: S["sel"]=None
        toast(f"«{s['sym']}» حذف شد",undo=(i,s))
    def do_undo():
        if S["undo"]:
            i,s=S["undo"]; S["stocks"].insert(min(i,len(S["stocks"])),s)
            S["undo"]=None; toast("بازگردانی شد ↩")
    def move(s,d):
        i=S["stocks"].index(s); j=i+d
        if 0<=j<len(S["stocks"]):
            S["stocks"][i],S["stocks"][j]=S["stocks"][j],S["stocks"][i]; render()
    def reset(_=None):
        S.update(q="",tf="1d",price=0,sig="all",sort="chg",desc=True,sel=None)
        search.value=""; render()
    def cycle_sort(_):
        ks=[k for k,_ in SORTS]; S["sort"]=ks[(ks.index(S["sort"])+1)%len(ks)]; render()

    # ----- rows -----
    def detail(s):
        c=chg(s,S["tf"]); rt=ratio(s)
        qtxt={"buy":"صف خرید","sell":"صف فروش"}.get(s["q"],"عادی")
        qcol={"buy":GREEN,"sell":RED}.get(s["q"],TXT2)
        grid=ft.Column(spacing=6,controls=[
            ft.Row(spacing=6,rtl=True,controls=[
                stat("حجم امروز",dec(s["vol"],0)+" م.سهم"),
                stat("میانگین ۳۰روز",dec(s["avg"],0)+" م.سهم"),
                stat("نسبت حجم",dec(rt,1)+"×",ORANGE if rt>=2 else TXT)]),
            ft.Row(spacing=6,rtl=True,controls=[
                stat("قدرت خریدار",dec(s["power"],2),GREEN if s["power"]>=1.3 else TXT),
                stat("پول حقیقی",("＋" if s["flow"]>=0 else "−")+dec(abs(s["flow"]),1)+" م.ت",
                     GREEN if s["flow"]>=0 else RED),
                stat("وضعیت صف",qtxt,qcol)])])
        logs=ft.Column(spacing=3,controls=[ft.Text("• "+l,size=11,color=TXT2,
            text_align=ft.TextAlign.RIGHT) for l in s["log"][-3:]] or
            [ft.Text("رویدادی ثبت نشده",size=11,color=TXT2)])
        acts=ft.Row(spacing=6,rtl=True,controls=[
            pill("↑ بالا",False,TXT2,lambda e:move(s,-1)),
            pill("↓ پایین",False,TXT2,lambda e:move(s,1)),
            pill("🗑 حذف",False,RED,lambda e:remove(s)),
            pill("✕ بستن",False,TXT2,lambda e:(S.update(sel=None),render()))])
        return ft.Column(spacing=10,controls=[
            ft.Container(height=1,bgcolor=LINE),
            spark(s,S["tf"],300,64,big=True),grid,logs,acts])
    def card(s):
        c=chg(s,S["tf"]); up=c>=0; col=GREEN if up else RED; rt=ratio(s)
        head=ft.Row(rtl=True,spacing=10,controls=[
            ft.Column(expand=True,spacing=1,controls=[
                ft.Text(s["sym"],size=15,color=TXT,weight=ft.FontWeight.BOLD),
                ft.Text(s["name"],size=10,color=TXT2)]),
            spark(s,S["tf"],86,32),
            ft.Column(spacing=3,horizontal_alignment=ft.CrossAxisAlignment.END,controls=[
                ft.Text(money(s["price"]),size=15,color=TXT,weight=ft.FontWeight.BOLD),
                chip(("▲ " if up else "▼ ")+dec(abs(c),1)+"٪",col,True)])])
        bar=ft.Stack(width=64,height=6,controls=[
            ft.Container(width=64,height=6,border_radius=3,bgcolor=op(0.10,W)),
            ft.Container(width=max(4,min(64,int(min(rt,3)/3*64))),height=6,
                border_radius=3,bgcolor=ORANGE if rt>=2 else op(0.45,W),animate_size=300)])
        meta=[ft.Container(content=bar,tooltip="حجم امروز ÷ میانگین ۳۰روز"),
              chip("حجم "+dec(rt,1)+"×",ORANGE if rt>=2 else TXT2,rt>=2),
              chip(("＋" if s["flow"]>=0 else "−")+dec(abs(s["flow"]),1)+" م.ت",
                   GREEN if s["flow"]>=0 else RED)]
        if smart(s): meta.append(chip("⚡ پول هوشمند",ORANGE,True))
        if s["q"]: meta.append(chip("صف خرید" if s["q"]=="buy" else "صف فروش",
                                    GREEN if s["q"]=="buy" else RED,True))
        if s["ev"]=="صف خرید ریخت": meta.append(chip("⚠ صف خرید ریخت",GOLD,True))
        if s["ev"]=="صف فروش جمع شد": meta.append(chip("✅ صف فروش جمع شد",GREEN,True))
        body=[head,ft.Row(spacing=6,scroll=ft.ScrollMode.AUTO,controls=meta)]
        opened=S["sel"]==s["sym"]
        if opened: body.append(detail(s))
        return ft.Container(content=ft.Column(spacing=9,controls=body),
            padding=12,border_radius=16,bgcolor=SURF,animate_opacity=200,
            border=ft.Border.all(1,op(0.45,ORANGE) if opened else LINE),
            on_click=lambda e,s=s:(S.update(sel=None if S["sel"]==s["sym"] else s["sym"]),render()),
            shadow=[ft.BoxShadow(blur_radius=18,color=op(0.10,ORANGE),offset=ft.Offset(0,6))]
            if smart(s) else None)

    # ----- render -----
    def render():
        ms,mc=market()
        market_pill.content=ft.Row(spacing=5,controls=[
            ft.Container(width=7,height=7,border_radius=99,bgcolor=mc),
            ft.Text(f"{ms} • {WD[datetime.now(TZT).weekday()]} {now_t()}",size=10,color=TXT2)])
        buyq=sum(1 for s in S["stocks"] if s["q"]=="buy")
        sellq=sum(1 for s in S["stocks"] if s["q"]=="sell")
        net=sum(s["flow"] for s in S["stocks"])
        def mini(v,l,c):
            return ft.Container(expand=True,padding=9,border_radius=12,bgcolor=SURF,
                border=ft.Border.all(1,LINE),content=ft.Column(spacing=1,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,controls=[
                ft.Text(v,size=15,color=c,weight=ft.FontWeight.BOLD),
                ft.Text(l,size=9,color=TXT2)]))
        summary.controls=[mini(fa(len(S["stocks"])),"نماد",TXT),
            mini(fa(buyq),"صف خرید",GREEN),mini(fa(sellq),"صف فروش",RED),
            mini(("＋" if net>=0 else "−")+dec(abs(net),0),"پول خالص (م.ت)",
                 GREEN if net>=0 else RED)]
        tf_row.controls=[pill(l,S["tf"]==k,BLUE,
            lambda e,k=k:(S.update(tf=k),render())) for k,l,_,_ in TF]
        price_row.controls=[pill(l,S["price"]==p,GOLD,
            lambda e,p=p:(S.update(price=p),render())) for p,l in PRICES]
        sig_row.controls=[pill(l,S["sig"]==k,ORANGE,
            lambda e,k=k:(S.update(sig=k),render())) for k,l in SIGS]
        sl=dict(SORTS)[S["sort"]]
        misc_row.controls=[
            pill(f"مرتب: {sl}",True,GREEN,cycle_sort,"تغییر کلید مرتب‌سازی"),
            pill("▼ نزولی" if S["desc"] else "▲ صعودی",False,TXT2,
                 lambda e:(S.update(desc=not S["desc"]),render())),
            pill("● زنده" if S["live"] else "○ زنده",S["live"],GREEN,toggle_live,
                 "شبیه‌سازی زنده هر ۴ ثانیه")]
        form.visible=S["add"]
        rows=filtered()
        lv.controls=[card(s) for s in rows] or [ft.Container(
            padding=24,border_radius=16,bgcolor=SURF,border=ft.Border.all(1,LINE),
            content=ft.Column(spacing=10,horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[ft.Text("نمادی با این فیلترها یافت نشد",size=13,color=TXT2),
                      pill("پاک‌سازی فیلترها",True,ORANGE,reset)]))]
        if S["toast"]:
            tr=[ft.Text(S["toast"],size=12,color=TXT,expand=True)]
            if S["undo"]: tr.append(pill("↩ بازگردانی",True,GOLD,lambda e:do_undo()))
            toast_box.content=ft.Row(rtl=True,controls=tr)
            toast_box.visible=True; toast_box.opacity=1
        else:
            toast_box.opacity=0; toast_box.visible=False
        page.update()

    # ----- scaffold -----
    logo=ft.Container(width=40,height=40,border_radius=12,
        gradient=ft.LinearGradient(begin=ft.Alignment(-1,-1),end=ft.Alignment(1,1),
            colors=[ORANGE,GOLD,GREEN]),
        shadow=[ft.BoxShadow(blur_radius=18,color=op(0.35,ORANGE),offset=ft.Offset(0,6))],
        alignment=ft.Alignment(0,0),
        content=ft.Text("ب",size=20,color="#0A111F",
            weight=ft.FontWeight.BOLD))
    def ib(icon,tip,click,color=TXT2):
        return ft.Container(content=ft.Icon(icon,size=19,color=color),padding=9,
            border_radius=11,bgcolor=SURF,border=ft.Border.all(1,LINE),
            on_click=click,tooltip=tip)
    header=ft.Row(rtl=True,spacing=10,controls=[logo,
        ft.Column(expand=True,spacing=0,controls=[
            ft.Text("BourseView",size=18,color=TXT,weight=ft.FontWeight.BOLD),
            ft.Text("تحلیل‌گر بورس تهران",size=10,color=TXT2)]),
        market_pill,ib(IC.REFRESH,"به‌روزرسانی",refresh,ORANGE)])
    controls=ft.Container(padding=12,border_radius=16,bgcolor=SURF,
        border=ft.Border.all(1,LINE),content=ft.Column(spacing=8,controls=[
            ft.Row(rtl=True,spacing=8,controls=[search,
                ib(IC.ADD,"افزودن نماد",lambda e:(S.update(add=not S["add"]),render()),GOLD),
                ib(IC.CLOSE,"پاک‌سازی فیلترها",reset)]),
            tf_row,price_row,
            ft.Row(rtl=True,spacing=8,controls=[sig_row]),misc_row]))
    footer=ft.Text("دادهٔ نمونه • اتصال TSETMC در مرحلهٔ بعد • نسخهٔ ۰٫۱",
        size=9,color=op(0.5,TXT2),text_align=ft.TextAlign.CENTER)
    col=ft.Column(expand=True,spacing=10,controls=[
        header,summary,form,controls,lv,toast_box,footer])
    def glow(ax,ay,sz,col,al,bl):
        kw=dict(width=sz,height=sz,border_radius=999,bgcolor=op(al,col))
        B=getattr(ft,"Blur",None)
        if B: kw["blur"]=B(bl,bl)
        return ft.Container(expand=True,alignment=ft.Alignment(ax,ay),
            content=ft.Container(**kw))
    glow1=glow(1.1,-1.05,260,ORANGE,0.10,70)
    glow2=glow(-1.1,1.05,280,GREEN,0.08,80)
    frame=ft.Container(content=col,width=min(820,max(300,(page.width or 460)-28)))
    def _rs(e):
        frame.width=min(820,max(300,(page.width or 460)-28))
        try: page.update()
        except Exception: pass
    try: page.on_resize=_rs
    except Exception: pass
    root=ft.Container(expand=True,padding=ft.Padding(14,12,14,8),
        gradient=ft.LinearGradient(begin=ft.Alignment(-1,-1),end=ft.Alignment(1,1),
            colors=[BG,BG2,BG]),
        content=ft.Stack(expand=True,controls=[glow1,glow2,
            ft.Row(expand=True,alignment=ft.MainAxisAlignment.CENTER,
                vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[frame])]))
    page.add(root)
    render()

ft.run(main, view=ft.AppView.WEB_BROWSER, port=8550)
