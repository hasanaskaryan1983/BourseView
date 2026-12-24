# BourseView v4 — کامل: بازار | جستجو | واچ لیست | فیلتر | هشدار
import asyncio, json, os, random, threading, time
from datetime import datetime, timezone, timedelta
from pathlib import Path
import flet as ft
try:
    from services import tsetmc as TS
except Exception:
    TS = None
try:
    from services import reference as RF
except Exception:
    RF = None
try:
    from services import universe as UV
except Exception:
    UV = None
try:
    from services import plans as PL
    from services import store as DB
    from services import crypto as XC
    from services import notify as NOTIFY
    from services import report_status as RSTAT
    import ui_advanced as ADV
except Exception as _ex:
    PL = DB = XC = NOTIFY = RSTAT = ADV = None
TZT = timezone(timedelta(hours=3, minutes=30))
BG="#0A111F"; BG2="#0D1830"; TXT="#EAF1FB"; TXT2="#93A0B4"
GREEN="#19C97E"; ORANGE="#F7931A"; RED="#F6465D"; GOLD="#FFC24B"; BLUE="#4FA3FF"
W=ft.Colors.WHITE
def op(a,c): return ft.Colors.with_opacity(a,c)
SURF=op(0.055,W); LINE=op(0.10,W)
IC=getattr(ft,"Icons",None) or getattr(ft,"icons")
def _g(*names):
    for n in names:
        v=getattr(IC,n,None)
        if v is not None: return v
    return getattr(IC,"APPS")
IC_EDIT=_g("EDIT_OUTLINE","EDIT","CREATE","MODE_EDIT")
IC_ADDC=_g("ADD_CIRCLE_OUTLINE","ADD_CIRCLE","ADD")
IC_CHECKC=_g("CHECK_CIRCLE_OUTLINE","CHECK_CIRCLE","CHECK")
IC_PIN=_g("PUSH_PIN","PIN","BOOKMARK")
IC_UP=_g("ARROW_UPWARD","ARROW_UP","KEYBOARD_ARROW_UP")
IC_DOWN=_g("ARROW_DOWNWARD","ARROW_DOWN","KEYBOARD_ARROW_DOWN")
IC_MENU=_g("MENU","DRAG_HANDLE","REORDER")
IC_INFO=_g("INFO_OUTLINE","INFO","HELP_OUTLINE")
def _ic(n,fb=None): return getattr(IC,n,fb if fb is not None else getattr(IC,"APPS"))
try: BB=ft.Border.only(bottom=ft.BorderSide(1,LINE))
except Exception: BB=ft.Border.all(1,LINE)
FA="۰۱۲۳۴۵۶۷۸۹"
def fa(x): return str(x).translate(str.maketrans("0123456789.,",FA+"٫٬"))
def money(n): return fa(f"{int(round(n or 0)):,}")
def dec(n,d=1): return fa(f"{(n or 0):.{d}f}")
def now_t(): return fa(datetime.now(TZT).strftime("%H:%M"))
WD={5:"شنبه",6:"یکشنبه",0:"دوشنبه",1:"سه‌شنبه",2:"چهارشنبه",3:"پنجشنبه",4:"جمعه"}
def market():
    n=datetime.now(TZT); t=n.hour*60+n.minute
    o=n.weekday() in {5,6,0,1,2} and 540<=t<750
    return ("بازار باز",GREEN) if o else ("بازار بسته",TXT2)
def mk(sym,name,price,d,vol,avg,flow,power,q,log=None):
    return dict(sym=sym,name=name,price=price,d=d,vol=vol,avg=avg,flow=flow,
                power=power,q=q,ev=None,log=log or [],verified=False,live=False)
STOCKS=[
 mk("خودرو","ایران خودرو",1152,2.95,412,180,18.4,1.9,"buy"),
 mk("خساپا","سایپا",1940,2.8,388,160,12.1,1.7,"buy"),
 mk("فولاد","فولاد مبارکه",7480,1.4,296,120,22.7,1.6,None),
 mk("فملی","ملی مس ایران",12600,0.9,188,110,9.3,1.2,None),
 mk("شستا","سرمایه‌گذاری تأمین اجتماعی",3320,-1.2,240,150,-8.6,0.8,"sell"),
 mk("وبملت","بانک ملت",4870,2.2,310,130,15.2,1.8,None),
 mk("شپنا","پالایش نفت اصفهان",6150,-0.8,205,95,-4.1,0.9,None),
 mk("ذوب","ذوب آهن اصفهان",1680,-2.4,350,170,-11.3,0.6,"sell"),
 mk("کگل","گل‌گهر",21400,1.1,96,60,6.8,1.4,None),
 mk("کچاد","چادرملو",18900,0.6,84,58,3.2,1.1,None),
 mk("وغدیر","سرمایه‌گذاری غدیر",9750,-0.4,120,90,-2.5,0.95,None),
 mk("شتران","پالایش نفت تهران",5540,1.9,265,115,10.9,1.5,None),
 mk("تاپیکو","سرمایه‌گذاری نفت و گاز",27300,2.5,78,42,8.1,2.1,None),
 mk("فارس","صنایع پتروشیمی خلیج فارس",54800,0.8,64,40,5.4,1.3,None),
 mk("نوری","پتروشیمی نوری",68500,1.6,52,30,7.7,1.7,None),
 mk("بوعلی","پتروشیمی بوعلی سینا",43200,-1.1,47,38,-3.9,0.85,None),
 mk("بورس","بورس اوراق بهادار تهران",2040,3.9,120,80,7.1,1.4,None),
 mk("اخزا","اسناد خزانه اسلامی",5397,-0.1,90,70,-0.4,0.9,None),
]
REF={"میدکو":("توسعه معادن وصن.معدنی خاورمیانه",3005,""),
 "خگستر":("گسترش سرمایه‌گذاری ایران خودرو",2057,""),
 "فارس":("صنایع پتروشیمی خلیج فارس",1794,""),
 "تاپیکو":("سرمایه‌گذاری نفت و گاز",775,"شنبه"),
 "پارسان":("پارسان",497,""),"وامید":("سرمایه‌گذاری امید",488,""),
 "تاصیکو":("سرمایه‌گذاری صدر تامین",280,""),
 "شپنا":("پالایش نفت اصفهان",2638,""),"شپدر":("شپدر",1028,"۱۴۹۰۰"),
 "شتران":("پالایش نفت تهران",782,""),"شبهریز":("شبهریز",489,""),
 "خساپا":("سایپا",2379,""),"خودرو":("ایران خودرو",873,""),
 "وسبحان":("سرمایه‌گذاری سبحان",294,""),"دابور":("داروسازی ابوریحان",229,""),
 "شستا":("سرمایه‌گذاری تأمین اجتماعی",460,"۳۴۲۵۰"),
 "نوری":("پتروشیمی نوری",635,""),"ذوب":("ذوب آهن اصفهان",474,""),
 "رانفور":("رانفور",351,""),"اخزا":("اسناد خزانه اسلامی",327,""),
 "شاراک":("شاراک",264,""),"ولساپا":("لیزینگ سایپا",230,"۲۲۰"),
 "سصفها":("سصفها",316,""),"بورس":("بورس اوراق بهادار تهران",204,""),
 "وبصادر":("بانک صادرات ایران",676,""),"سامان":("بانک سامان",260,""),
 "وپارس":("بانک پارسیان",187,"شنبه")}
for _s in STOCKS:
    _r=REF.get(_s["sym"]); _s["wflow"]=_r[1] if _r else 0; _s["wnote"]=_r[2] if _r else ""
for _sym,(_nm,_wf,_nt) in REF.items():
    if any(x["sym"]==_sym for x in STOCKS): continue
    _r=random.Random(_sym)
    STOCKS.append(mk(_sym,_nm,round(_r.uniform(1500,45000)),round(_r.uniform(-3,3),1),
        round(_r.uniform(30,300),1),round(_r.uniform(20,150),1),round(_r.uniform(-12,18),1),
        round(_r.uniform(0.5,2.6),2),_r.choice([None,None,"buy","sell"]),
        log=["مرجع: وایت‌برد ۲۱–۲۹ آذر"]))
    STOCKS[-1]["wflow"]=_wf; STOCKS[-1]["wnote"]=_nt
if RF:
    m=RF.MID
    for s in STOCKS:
        if s["sym"]=="میدکو":
            s.update(price=m["close"],d=m["close_d"],last=m["last"],last_d=m["last_d"],
                vol=m["vol"],avg=m["avg_m"],q="buy",qvol=m["q_buy"][0][1],
                qprice=m["q_buy"][0][0],qcount=m["q_buy"][0][2],buy_pc=m["buy_pc"],
                pe=m["pe"],eps=m["eps"],cap_b=m["cap_b"],trades=m["trades"],
                value_b=m["value_b"],base=m["base"],float_pct=m["float_pct"],
                thr=m["thr"],hist=m["hist"],verified=True,flow=0,power=0,
                log=[f"{RF.TS} مرجع tsetmc: صف خرید ۴۹٬۹۶۲٬۹۱ @ ۹٬۰۲۰"])
        p=RF.PEERS.get(s["sym"])
        if p:
            s.update(price=p[0],d=p[2],last=p[1],last_d=p[3],trades=p[4],
                     vol=p[5],value_b=p[6],avg=p[5]/1.6,verified=True,flow=0,power=0,q=None)
GRP={}
if UV:
    _have={x["sym"] for x in STOCKS}
    for _sym,_nm,_g in UV.UNIVERSE:
        GRP[_sym]=_g
        if _sym in _have: continue
        _kp=UV.KNOWN.get(_sym)
        _st=mk(_sym,_nm,_kp[0] if _kp else None,_kp[1] if _kp else 0,
               _kp[2] if _kp else 0,_kp[3] if _kp else 0,0,0,None,
               log=["مرجع: "+UV.ASOF] if _kp else ["در انتظار دادهٔ زنده"])
        STOCKS.append(_st); _have.add(_sym)
else:
    for _s in STOCKS: GRP[_s["sym"]]="سایر"
for _x in STOCKS:
    GRP.setdefault(_x["sym"],"سایر")
    _x["src_tag"]="ref" if _x.get("verified") else ("live" if _x.get("live")
                  else ("ref" if _x["price"] else "none"))
INDUSTRIES=["شیمیایی","خودرویی","فلزات","فرآورده نفتی","سیمان","بانکی","ساختمان",
 "استخراج فلزات","سرمایه‌گذاری","دارویی","بیمه","کانی غیرفلزی","زراعت","قند",
 "غذایی","پیمانکاری","حمل‌ونقل","رایانه","لاستیک","ساخت فلزی","کاشی",
 "تجهیزات مسکن","تولید برق","دستگاه‌های برقی","صندوق ETF"]
IND_IC={"شیمیایی":_ic("SCIENCE"),"خودرویی":_ic("DIRECTIONS_CAR"),"فلزات":_ic("CONSTRUCTION"),
 "فرآورده نفتی":_ic("OIL_BARREL"),"سیمان":_ic("FOUNDATION"),"بانکی":_ic("ACCOUNT_BALANCE"),
 "ساختمان":_ic("BUSINESS"),"استخراج فلزات":_ic("MINOR_CRASH"),"سرمایه‌گذاری":_ic("INSIGHTS"),
 "دارویی":_ic("MEDICAL_SERVICES"),"بیمه":_ic("VERIFIED_USER"),"کانی غیرفلزی":_ic("DIAMOND"),
 "زراعت":_ic("GRASS"),"قند":_ic("APPS"),"غذایی":_ic("RESTAURANT"),"پیمانکاری":_ic("HANDYMAN"),
 "حمل‌ونقل":_ic("LOCAL_SHIPPING"),"رایانه":_ic("COMPUTER"),"لاستیک":_ic("CIRCLE"),
 "ساخت فلزی":_ic("PRECISION_MANUFACTURING"),"کاشی":_ic("GRID_VIEW"),
 "تجهیزات مسکن":_ic("HOME_WORK"),"تولید برق":_ic("ELECTRIC_BOLT"),
 "دستگاه‌های برقی":_ic("ELECTRICAL_SERVICES"),"صندوق ETF":_ic("ACCOUNT_BALANCE_WALLET")}
CATS=["بورس","فرابورس","طلا","نقره","رمز ارز","اختیار معامله","بازار جهانی","فارکس"]
INDICES={
 "بورس":[("کل بورس","۱۰٬۴۶۷٬۳۸۵٫۸","واحد",-1.34,"-۱۴۲٬۶۷٫۸"),
         ("کل هم وزن","۳٬۲۷۹٬۶۴۸٫۸۴","واحد",-0.91,"-۲۹٬۷۳۱٫۳۲"),
         ("قیمت وزنی ارزشی","۱٬۷۲۵٬۱۴۴٫۵۶","واحد",-1.36,"-۲۳۵۱۳٫۲۸")],
 "فرابورس":[("کل فرابورس","۹۷٬۳۵۳٫۶۵","واحد",-0.90,"-۸۷٫۶۱"),
           ("شاخص کل هم وزن","۶۱۷٬۳۹۱٫۱۸","واحد",-0.71,"-۴٬۳۶۹٫۱"),
           ("شاخص قیمت فرابورس","۱۸٬۸۲۲٫۰۷","واحد",-0.91,"-۱۶۹٫۸۴")],
 "طلا":[("شاخص صندوق‌های طلا","۲۰٬۴۲۷٫۸۱","واحد",-1.88,"-۳۸۳٫۲۹"),
        ("انس طلا (دلار/اونس)","۳٬۶۵۸","دلار",0.0,"۰"),
        ("طلا گرم ۱۸ عیار","۲۴۸٬۲۵۸٬۰۰۰","ریال",-0.93,"-۲٬۳۰۹٬۳۱۶")],
 "نقره":[("انس نقره (دلار/اونس)","۴۲٫۹۵","دلار",1.11,"+۰٫۴۸"),
         ("شاخص صندوق‌های نقره","۱۲۳٫۶۸","واحد",-1.55,"-۱٫۹۲"),
         ("نقره گرمی ۹۹۹","۴٬۲۳۸٬۴۰","ریال",0.92,"+۳۸٬۸۵۲")],
 "رمز ارز":[("بیت‌کوین","۹۷٬۴۰۰","دلار",2.10,"+۲٬۰۰"),
           ("اتریوم","۳٬۴۵۰","دلار",1.40,"+۴۷")],
 "بازار جهانی":[("شاخص S&P 500","۶٬۸۹۰","واحد",0.40,"+۲۷"),
              ("شاخص نزدک","۲۳٬۴۵۰","واحد",0.60,"+۱۴۰")],
 "فارکس":[("یورو/دلار","۱٫۱۷","دلار",0.10,"+۰٫۰۰"),
          ("دلار/ین","۱۵۴٫۲","ین",-0.30,"-۰٫۴۶")]}
DONUT=[("سهام",62,GREEN),("صندوق‌ها",18,BLUE),("اوراق",18,GOLD),("حق تقدم",2,RED)]
TF=[("1d","روز",16,1.0),("1w","هفته",7,2.2),("2w","دو هفته",14,3.2),
    ("3w","سه هفته",21,4.2),("1m","ماه",30,4.5),("2m","دو ماه",60,6.5),
    ("3m","سه ماه",90,7.5),("6m","شش ماه",180,10.0),("1y","سال",365,14.0)]
PNUM={"1w":"۱","2w":"۲","3w":"۳","1m":"۱","2m":"۲","3m":"۳","6m":"۶","1y":"۱"}
def tf_meta(k): return next(t for t in TF if t[0]==k)
def ret_info(sym,k):
    from datetime import date as _d
    days={"1w":7,"2w":14,"3w":21,"1m":30,"2m":60,"3m":90,"6m":180,"1y":365}.get(k)
    h=S.get("ph",{}).get(sym)
    if not days or not h or len(h)<2: return None
    def dt(e):
        t=str(e[0]); return _d(int(t[:4]),int(t[4:6]),int(t[6:8]))
    try:
        last=h[-1]; ld=dt(last); tgt=ld.toordinal()-days
        base=h[0]
        for e in reversed(h):
            if dt(e).toordinal()<=tgt: base=e; break
        if base[1]<=0 or dt(base)>=ld: return None
        r=round((last[1]/base[1]-1)*100,2)
        if abs(r)>2000: return None
        return (r,base[0],last[0])
    except Exception:
        return None
def real_ret(sym,k):
    i=ret_info(sym,k)
    return i[0] if i else None
def is_main(s):
    sym=s["sym"]
    return (not any(ch.isdigit() or (ch.isascii() and ch.isalpha()) for ch in sym)
            and not sym.endswith("ح"))
def chg(s,k):
    if s.get("verified") and RF and s["sym"]=="میدکو":
        v=RF.MID["tf"].get(k)
        if v is not None: return v
    if s.get("verified") and k=="1d": return s["d"]
    if s.get("live") and k=="1d": return s["d"]
    rr=real_ret(s["sym"],k)
    if rr is not None: return rr
    days={"1w":7,"2w":14,"3w":21,"1m":30,"2m":60,"3m":90,"6m":180,"1y":365}.get(k)
    if days and S.get("histp"):
        h=S["histp"].get(s["sym"]) or {}
        pts=[(d2,h[d2]) for d2 in sorted(h)[-days:]
             if isinstance(h[d2],dict) and h[d2].get("price")]
        if len(pts)>=max(2,days//4):
            a0=pts[0][1]["price"]; b0=pts[-1][1]["price"]
            if a0>0: return round((b0/a0-1)*100,2)
    if k=="1d": return s["d"] or 0
    return None
def ratio(s): return s["vol"]/s["avg"] if s["avg"] else 0
def est_chg(s,k):
    r=random.Random(s["sym"]+k)
    base=(s["d"] or 0)*{"1w":1.5,"2w":2.2,"3w":2.8,"1m":3.5,"2m":5.0,
                          "3m":6.0,"6m":8.0,"1y":12.0}.get(k,1.5)
    return round(max(-45,min(120,base+r.uniform(-12,12))),1)
def smart(s): return s["power"]>=1.5 and ratio(s)>=1.5 and s["flow"]>0
def walk_raw(s,k,n):
    c=chg(s,k); r=random.Random(s["sym"]+k); v=100.0; p=[]
    for _ in range(n): v*=1+(r.uniform(-1.6,1.6)+c/n)/100; p.append(v)
    return p
def series(s,k,n):
    h=S.get("ph",{}).get(s["sym"])
    if h:
        pts=[q[1] for q in h[-n:]]
        if len(pts)>=2:
            lo,hi=min(pts),max(pts); rg=(hi-lo) or 1
            return [(x-lo)/rg for x in pts]
    if s.get("hist") and k in ("1w","1m"):
        h=s["hist"]; lo,hi=min(h),max(h); rg=(hi-lo) or 1
        return [(x-lo)/rg for x in h]
    return [0.5]*n
def rsi_real(s):
    h=S.get("ph",{}).get(s["sym"])
    if not h or len(h)<16: return False
    return rsi([q[1] for q in h])<30
def idx_series(seed,n=40,drift=-1.0):
    r=random.Random(seed); v=100.0; p=[]
    for i in range(n):
        p.append(v); v*=1+(r.uniform(-1.2,1.2)+drift/n)/100
    lo,hi=min(p),max(p); rg=(hi-lo) or 1
    return [(x-lo)/rg for x in p]
def rsi(vals,n=14):
    if len(vals)<n+1: return 50.0
    g=l=0.0
    for i in range(-n,0):
        d=vals[i]-vals[i-1]
        g+=max(d,0.0); l+=max(-d,0.0)
    if l==0: return 100.0
    return 100-100/(1+(g/n)/(l/n))
S=dict(tab=0,cat="بورس",q2="",grp=None,sel=None,add=False,imp=False,toast=None,
       undo=None,stocks=list(STOCKS),src="seed",fetching=False,lastf=0,srcerr=None,
       user=[],favs=set(),recent=[],filters=set(),fvol=2.0,sort="ins",desc=True,
       live=False,lactive="خرید جدید",
       lists={"خرید جدید":["خودرو","خساپا","وبملت","شپنا"],
              "خرید خرداد":["فولاد","فملی","میدکو"],
              "عرضه اولیه":["بورس","اخزا"]},
       rules={"rq_buy":False,"rq_sell":False,"vol":False,"rsi":False},
       alerts=[],seen=set(),audit=False,order_rev=0,
       pa_sym=None,pa_op=">",pa_auto=True,palerts=[],pfired=set(),newlist=False,
       histp={},ph={},wl_new=False,wl_edit=False,wl_add=False,chooser=None,
       wl_q="",edit_name=None,pins=set(),lorder=[],notes={})
S["price"]=0
S["mtf"]="1d"
S.update(plan_key="platinum",first_seen=None,caps=None,coins={},usd_irt=0,hb=set())
SORTS=[("ins","ترتیب افزودن"),("chg","تغییر٪"),("vol","حجم×"),("flow","پول"),("week","پول هفته")]
FPREDS=[
 ("smart_in","⚡ ورود پول هوشمند",lambda s: smart(s)),
 ("smart_out","⚡ خروج پول هوشمند",lambda s: s["power"]<=0.8 and s["flow"]<0 and ratio(s)>=1.2),
 ("vol_hi","📈 حجم بیشتر از میانگین",lambda s: ratio(s)>=S["fvol"]),
 ("q_buy","🟢 صف خرید",lambda s: s["q"]=="buy"),
 ("q_sell","🔴 صف فروش",lambda s: s["q"]=="sell"),
 ("rng_pos","▲ رنج مثبت",lambda s: 0<=s["d"]<1.5),
 ("rng_neg","▼ رنج منفی",lambda s: -1.5<s["d"]<0)]
RULES=[
 ("rq_buy","⚠ ریختن صف خرید",lambda s: s["ev"]=="صف خرید ریخت"),
 ("rq_sell","✅ جمع شدن صف فروش",lambda s: s["ev"]=="صف فروش جمع شد"),
 ("vol","📈 حجم بیشتر از میانگین",lambda s: ratio(s)>=S["fvol"]),
 ("rsi","📉 RSI اشباع فروش / کراس EMA",lambda s: rsi_real(s))]
def pill(label,active,color,click,tip=None):
    return ft.Container(content=ft.Text(label,size=11,
        color=color if active else TXT2,
        weight=ft.FontWeight.BOLD if active else None),
        padding=ft.Padding(9,5,9,5),border_radius=999,on_click=click,tooltip=tip,
        bgcolor=op(0.16,color) if active else SURF,
        border=ft.Border.all(1,op(0.65,color) if active else LINE))
def chip(txt,color,bold=False):
    return ft.Container(content=ft.Text(txt,size=11,color=color,
        weight=ft.FontWeight.BOLD if bold else None),
        padding=ft.Padding(8,4,8,4),border_radius=8,bgcolor=op(0.13,color))
def spark(s,k,w,h,big=False):
    n=tf_meta(k)[2]*(2 if big else 1); n=min(n,48)
    c=chg(s,k) or 0; col=GREEN if c>=0 else RED
    pts=series(s,k,n); n=len(pts); bw=max(2,int(w/n)-1)
    bars=[ft.Container(width=bw,height=max(3,int(f*(h-4))+3),border_radius=2,
          bgcolor=col if i==n-1 else op(0.20,W)) for i,f in enumerate(pts)]
    return ft.Container(width=w,content=ft.Row(controls=bars,spacing=1,height=h,
                  vertical_alignment=ft.CrossAxisAlignment.END))
def linespark(seed,w,h,drift):
    pts=idx_series(seed,36,drift); n=len(pts); bw=max(2,int(w/n)-1)
    col=GREEN if drift>=0 else RED
    bars=[ft.Container(width=bw,height=max(2,int(f*(h-4))+2),border_radius=1,
          bgcolor=col if i==n-1 else op(0.35,col)) for i,f in enumerate(pts)]
    return ft.Container(width=w,height=h,content=ft.Row(controls=bars,spacing=1,
        vertical_alignment=ft.CrossAxisAlignment.END))
def stat(label,val,color=TXT):
    return ft.Container(expand=True,content=ft.Column(spacing=2,controls=[
        ft.Text(label,size=10,color=TXT2),ft.Text(val,size=13,color=color,
        weight=ft.FontWeight.BOLD)]),padding=8,border_radius=10,bgcolor=SURF)
def sec_title(t):
    return ft.Row(rtl=True,controls=[ft.Container(width=4,height=18,border_radius=2,
        bgcolor=BLUE),ft.Text(t,size=14,color=TXT,weight=ft.FontWeight.BOLD)])
async def main(page: ft.Page):
    page.title="BourseView"; page.bgcolor=BG; page.padding=0
    page.theme_mode=ft.ThemeMode.DARK
    try:
        page.fonts={"Vazir":"fonts/Vazirmatn-Regular.ttf"}
    except Exception: pass
    try:
        page.theme=ft.Theme(font_family="Vazir",scrollbar_theme=ft.ScrollbarTheme(
            thickness=5,radius=8,thumb_color=op(0.4,ORANGE),track_color=op(0.05,W)))
    except Exception: pass
    # --- ذخیره‌سازی پایدار با SharedPreferences (در Flet 1.x جایگزین client_storage شده است) ---
    _sp=ft.SharedPreferences()
    try:
        page.services.append(_sp)
    except Exception:
        pass

    _sp_ok=True
    async def _pget(k):
        nonlocal _sp_ok
        if not _sp_ok: return None
        try:
            return await asyncio.wait_for(_sp.get("bv_"+k),2.5)
        except Exception:
            _sp_ok=False
            return None
    async def _pset(k,v):
        if not _sp_ok: return
        try:
            await asyncio.wait_for(_sp.set("bv_"+k,v),2.5)
        except Exception:
            pass

    def _jget(raw, default):
        try:
            return json.loads(raw) if raw else default
        except Exception:
            return default

    try:
        S["favs"]=set(_jget(await _pget("favs"), []))
        S["recent"]=_jget(await _pget("recent"), [])
        S["rules"].update(_jget(await _pget("rules"), {}))
        st=_jget(await _pget("lists"), {})
        if st: S["lists"].update(st)
        if not any(len(v) for v in S["lists"].values()):
            S["lists"]={"خرید جدید":["خودرو","خساپا","وبملت","شپنا"],
                        "خرید خرداد":["فولاد","فملی","میدکو"],
                        "عرضه اولیه":["بورس","اخزا"]}
        S["palerts"]=_jget(await _pget("palerts"), [])
        S["saved_filters"]=_jget(await _pget("saved_filters"), [])
        _nt=_jget(await _pget("notify"), {})
        if isinstance(_nt, dict):
            S.setdefault("notify", {}).update(_nt)
        _mt=_jget(await _pget("meta"), {})
        S["pins"]=set(_mt.get("pins",[])); S["lorder"]=_mt.get("lorder",[])
        S["notes"]=_mt.get("notes",{})
    except Exception: pass
    try:
        if DB: DB.init()
        S["plan_key"]=(await _pget("plan")) or "platinum"
        if not await _pget("platinum_on"):
            # این نسخه کپی کامل پلن پلاتینیوم است؛ یک بار همه را به پلاتینیوم ارتقا می‌دهیم
            S["plan_key"]="platinum"
            await _pset("platinum_on","1"); await _pset("plan","platinum")
        _fs=await _pget("first_seen")
        if _fs is None:
            S["first_seen"]=datetime.now(timezone.utc).isoformat()
            await _pset("first_seen", S["first_seen"])
        else:
            S["first_seen"]=_fs or None
        S["caps"]=PL.effective(S["plan_key"],None)
    except Exception:
        S["plan_key"]="platinum"; S["first_seen"]=None
        S["caps"]=PL.effective("platinum") if PL else None

    async def _persist_async():
        try:
            vals=(json.dumps(list(S["favs"])), json.dumps(S["recent"]), json.dumps(S["rules"]),
                  json.dumps(S["lists"], ensure_ascii=False), json.dumps(S["palerts"], ensure_ascii=False),
                  json.dumps({"pins":list(S["pins"]),"lorder":S["lorder"],"notes":S["notes"]}, ensure_ascii=False),
                  S.get("plan_key") or "free", S.get("first_seen") or "",
                  json.dumps(S.get("saved_filters") or [], ensure_ascii=False),
                  json.dumps(S.get("notify") or {}, ensure_ascii=False))
            for k,v in zip(("favs","recent","rules","lists","palerts","meta","plan","first_seen","saved_filters","notify"), vals):
                await _pset(k, v)
        except Exception: pass

    def persist():
        try:
            page.run_task(_persist_async)
        except Exception:
            pass
    search2=ft.TextField(hint_text="جستجوی نماد…",prefix_icon=IC.SEARCH,expand=True,
        border_radius=999,filled=True,fill_color=SURF,border_color=LINE,
        focused_border_color=op(0.6,ORANGE),text_size=13,color=TXT,cursor_color=ORANGE,
        content_padding=12,hint_style=ft.TextStyle(color=TXT2),
        on_change=lambda e:(S.update(q2=e.control.value or "",grp=None),render()))
    nc_tf=ft.TextField(hint_text="نام دیده‌بان",border_radius=10,filled=True,fill_color=SURF,
        border_color=LINE,text_size=13,color=TXT,expand=True,content_padding=10,
        on_change=lambda e:render())
    nc_pin=ft.Switch(value=False,active_color=GOLD)
    nc_err=ft.Text("",size=10,color=RED,visible=False)
    wl_create=ft.Container(visible=False,padding=12,border_radius=14,bgcolor=SURF,
        border=ft.Border.all(1,op(0.4,GOLD)),content=ft.Column(spacing=8,controls=[
            ft.Text("افزودن دیده‌بان جدید",size=13,color=GOLD,weight=ft.FontWeight.BOLD),
            ft.Text("نام دیده‌بان",size=10,color=TXT2),nc_tf,
            ft.Column(spacing=2,controls=[nc_err,
                ft.Row(rtl=True,spacing=4,controls=[ft.Icon(IC_INFO,size=12,color=TXT2),ft.Text("نام دیده‌بان باید حداقل دو حرف باشد.",size=10,color=TXT2)]),
                ft.Row(rtl=True,spacing=4,controls=[ft.Icon(IC_INFO,size=12,color=TXT2),ft.Text("نام دیده‌بان باید حداکثر ۵۰ حرف باشد.",size=10,color=TXT2)]),
                ft.Row(rtl=True,spacing=4,controls=[ft.Icon(IC_INFO,size=12,color=TXT2),ft.Text("نام دیده‌بان وارد شده معتبر نیست (تکراری).",size=10,color=TXT2)])]),
            ft.Row(rtl=True,spacing=6,controls=[
                ft.Text("دیده‌بان پیش‌فرض (پین)",size=11,color=TXT2,expand=True),nc_pin]),
            ft.Row(rtl=True,controls=[
                pill("ثبت",True,GREEN,lambda e:create_list_submit()),
                pill("انصراف",False,TXT2,lambda e:(S.update(wl_new=False),render()))])]))
    wl_edit_box=ft.Column(spacing=6)
    wl_edit=ft.Container(visible=False,padding=12,border_radius=14,bgcolor=SURF,
        border=ft.Border.all(1,op(0.4,BLUE)),content=ft.Column(spacing=8,controls=[
            ft.Text("ویرایش دیده‌بان‌ها",size=13,color=BLUE,weight=ft.FontWeight.BOLD),
            wl_edit_box,
            ft.Row(rtl=True,controls=[
                pill("ثبت تغییرات",True,GREEN,lambda e:(S.update(wl_edit=False,edit_name=None),persist(),render())),
                pill("انصراف",False,TXT2,lambda e:(S.update(wl_edit=False,edit_name=None),render()))])]))
    pk_tf=ft.TextField(hint_text="جستجوی نماد",border_radius=10,filled=True,fill_color=SURF,
        border_color=LINE,text_size=12,color=TXT,expand=True,content_padding=10,
        on_change=lambda e:pk_search(e.control.value or ""))
    pk_list=ft.ListView(expand=True,spacing=4)
    wl_add=ft.Container(visible=False,padding=12,border_radius=14,bgcolor=SURF,
        border=ft.Border.all(1,op(0.4,GREEN)),content=ft.Column(spacing=8,controls=[
            ft.Text("افزودن نماد به دیده‌بان",size=13,color=GREEN,weight=ft.FontWeight.BOLD),
            pk_tf,ft.Container(height=320,content=pk_list),
            ft.Row(rtl=True,controls=[
                pill("بستن",False,TXT2,lambda e:(S.update(wl_add=False),render()))])]))
    ch_box=ft.Column(spacing=6)
    wl_chooser=ft.Container(visible=False,padding=12,border_radius=14,bgcolor=SURF,
        border=ft.Border.all(1,op(0.4,GOLD)),content=ft.Column(spacing=8,controls=[
            ft.Text("افزودن / حذف از دیده‌بان‌ها",size=13,color=GOLD,weight=ft.FontWeight.BOLD),
            ch_box,
            ft.Row(rtl=True,controls=[
                pill("بستن",False,TXT2,lambda e:(S.update(chooser=None),render()))])]))
    note_tf=ft.TextField(hint_text="متن یادداشت…",multiline=True,min_lines=1,max_lines=3,
        border_radius=10,filled=True,fill_color=SURF,border_color=LINE,text_size=11,
        color=TXT,content_padding=8)

    pa_tf=ft.TextField(hint_text="قیمت هدف…",width=120,border_radius=10,filled=True,
        fill_color=SURF,border_color=LINE,text_size=12,color=TXT,content_padding=10,
        keyboard_type=ft.KeyboardType.NUMBER)
    pa_title=ft.TextField(hint_text="عنوان هشدار…",border_radius=10,filled=True,
        fill_color=SURF,border_color=LINE,text_size=11,color=TXT,expand=True,content_padding=10)
    imp=ft.TextField(hint_text="متن خام MarketWatchPlus را پیست کنید…",multiline=True,
        min_lines=3,max_lines=6,border_radius=10,filled=True,fill_color=SURF,
        border_color=LINE,text_size=11,color=TXT,content_padding=10)
    imp_err=ft.Text("",size=11,color=RED,visible=False)
    imp_form=ft.Container(visible=False,padding=12,border_radius=14,bgcolor=SURF,
        border=ft.Border.all(1,op(0.4,BLUE)),content=ft.Column(spacing=8,controls=[
            ft.Text("همگام‌سازی دادهٔ واقعی بازار",size=13,color=BLUE,weight=ft.FontWeight.BOLD),
            ft.Text("۱) «منبع در مرورگر» را بزن ۲) در Chrome کل متن صفحه را انتخاب و کپی کن "
                    "۳) اینجا پیست کن و «پردازش و اعمال» را بزن — قیمت/حجم/صف همهٔ نمادها واقعی می‌شود",
                    size=10,color=TXT2),
            imp,imp_err,
            ft.Row(rtl=True,controls=[
                pill("⛓ پردازش و اعمال",True,BLUE,lambda e:parse_imp()),
                pill("🌐 منبع در مرورگر",False,GOLD,lambda e:open_src(e)),
                pill("انصراف",False,TXT2,lambda e:(S.update(imp=False),render()))])]))
    fvol_tf=ft.TextField(value="2.0",width=70,border_radius=10,filled=True,fill_color=SURF,
        border_color=LINE,text_size=12,color=TXT,content_padding=8,
        keyboard_type=ft.KeyboardType.NUMBER)
    market_pill=ft.Container(padding=ft.Padding(10,5,10,5),border_radius=999,bgcolor=SURF,
        border=ft.Border.all(1,LINE))
    tools_row=ft.Row(spacing=6,run_spacing=6,wrap=True,rtl=True)
    wl_chips=ft.Row(spacing=6,run_spacing=6,wrap=True,rtl=True)
    recent_row=ft.Row(spacing=6,run_spacing=6,wrap=True,rtl=True)
    ind_grid=ft.Row(spacing=8,run_spacing=8,wrap=True,rtl=True)
    mkt_lv=ft.ListView(expand=True,spacing=12,padding=ft.Padding(2,2,2,6))
    search_lv=ft.ListView(expand=True,spacing=8,padding=ft.Padding(2,2,2,6))
    watch_lv=ft.ListView(expand=True,spacing=8,padding=ft.Padding(2,2,2,6))
    filter_lv=ft.ListView(expand=True,spacing=8,padding=ft.Padding(2,2,2,6))
    alert_lv=ft.ListView(expand=True,spacing=8,padding=ft.Padding(2,2,2,6))
    rules_col=ft.Column(spacing=8)
    toast_box=ft.Container(visible=False,opacity=0,animate_opacity=250,padding=12,
        border_radius=14,bgcolor=op(0.95,BG2),border=ft.Border.all(1,LINE))
    footer=ft.Text("",size=9,color=op(0.5,TXT2),text_align=ft.TextAlign.CENTER)
    nav=ft.Container(padding=ft.Padding(6,8,6,8),border_radius=18,bgcolor=op(0.92,BG2),
        border=ft.Border.all(1,LINE))
    content=ft.Container(expand=True)
    forms_box=ft.Column(spacing=8,visible=False)
    NAV=[(0,"بازار",_ic("PIE_CHART")),(1,"نمودار",_ic("SHOW_CHART","CANDLESTICK_CHART")),
         (2,"طلا",_ic("SAVINGS","MONETIZATION_ON")),(5,"دیده‌بان",IC.STAR),
         (9,"بیشتر",_ic("GRID_VIEW","APPS"))]
    def build_nav():
        ctrls=[]; na=len(S["alerts"])
        for i,lab,icn in NAV:
            act=((S["tab"]==i) or (i==9 and S["tab"] in (3,4,6,7,8,9,10,11,12,13))) and not S["audit"]
            badge=ft.Container(width=15,height=15,border_radius=99,bgcolor=RED,
                alignment=ft.Alignment(0,0),offset=ft.Offset(11,-9),
                content=ft.Text(fa(na),size=8,color=W,weight=ft.FontWeight.BOLD),
                visible=(i==9 and na>0))
            stk=ft.Stack(clip_behavior=ft.ClipBehavior.NONE,controls=[
                ft.Icon(icn,size=21,color=ORANGE if act else TXT2),badge])
            colu=ft.Column(spacing=2,horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[stk,
                ft.Text(lab,size=10,color=ORANGE if act else TXT2,
                        weight=ft.FontWeight.BOLD if act else None,max_lines=1),
                ft.Container(width=16,height=3,border_radius=2,
                    bgcolor=ORANGE if act else op(0.0,W))])
            ctrls.append(ft.Container(expand=True,alignment=ft.Alignment(0,0),
                on_click=lambda e,i=i:(S.update(tab=i,audit=False),render()),content=colu))
        nav.content=ft.Row(spacing=4,rtl=True,controls=ctrls)
    def toast(msg,undo=None):
        S["toast"]=msg; S["undo"]=undo; render()
        def gone():
            if S["toast"]==msg:
                S["toast"]=None; S["undo"]=None
                try: render()
                except Exception: pass
        threading.Timer(5,gone).start()
    def check_alerts():
        for key,label,pred in RULES:
            if not S["rules"].get(key): continue
            for s in S["stocks"]:
                k2=key+"|"+s["sym"]
                if k2 in S["seen"]: continue
                try: hit=pred(s)
                except Exception: hit=False
                if hit:
                    S["seen"].add(k2)
                    S["alerts"].insert(0,dict(t=now_t(),sym=s["sym"],label=label))
                    S["alerts"]=S["alerts"][:40]
        fire_price_alerts()
    def fire_price_alerts():
        for a in S["palerts"]:
            if not a.get("on",True): continue
            st=next((x for x in S["stocks"] if x["sym"]==a["sym"]),None)
            if not st: continue
            v=st.get("last",st["price"])
            if v is None: continue
            k=a["sym"]+a["op"]+str(a["val"]); o=a["op"]
            hit=(v>a["val"]) if o==">" else (v<a["val"]) if o=="<" else \
                (v>=a["val"]) if o=="≥" else (v<=a["val"])
            if hit and k not in S["pfired"]:
                S["pfired"].add(k)
                lbl=a["title"] or f"آخرین قیمت {o} {money(a['val'])}"
                S["alerts"].insert(0,dict(t=now_t(),sym=a["sym"],label=lbl))
                S["alerts"]=S["alerts"][:40]
                toast(f"🔔 {a['sym']}: {lbl}")
                send_notify(f"هشدار قیمتی {a['sym']}", f"{a['sym']}: {lbl} — قیمت {money(v)} ریال ({now_t()})")
    def simulate():
        return
    def row_stock(x):
        st=mk(x["sym"],x["name"] or x["sym"],x["price"],x.get("d",0),
              max(0.0,x.get("vol",0)),x.get("avg") or 0,0,0,x.get("q"),
              log=[f"{now_t()} دریافت زنده TSETMC"])
        st["live"]=True; st["src_tag"]="live"
        st["last"]=x.get("last",x["price"]); st["last_d"]=x.get("last_d",x.get("d",0))
        st["code"]=x.get("code",""); st["sector"]=x.get("sector","")
        st["value_b"]=x.get("value_b",0); st["shares"]=x.get("shares",0)
        st["eps"]=x.get("eps",0); st["pe"]=x.get("pe",0); st["base_vol"]=x.get("base_vol",0)
        st["nav"]=x.get("nav",0); st["mflow"]=x.get("mflow",0); st["yval"]=x.get("yval",0); st["oi"]=x.get("oi",0)
        for k in ("bi_v","si_v","bi_c","si_c","bn_v","sn_v"):
            st[k]=x.get(k,0)
        if st["bi_c"] and st["si_c"] and st["si_v"]:
            st["power"]=round((st["bi_v"]/st["bi_c"])/(st["si_v"]/st["si_c"]),2)
        st["flow"]=round((st["bi_v"]-st["si_v"])*st["price"]/1e7,1)
        rr=REF.get(x["sym"])
        st["wflow"]=rr[1] if rr else 0; st["wnote"]=rr[2] if rr else ""
        if rr and rr[0]: st["name"]=rr[0]
        return st
    def grp_by_name(nm):
        rules=[("سیمان","سیمان"),("پتروشیمی","شیمیایی"),("پالایش","فرآورده نفتی"),
               ("بانک","بانکی"),("بیمه","بیمه"),("فولاد","فلزات"),("مس ","فلزات"),
               ("خودرو","خودرویی"),("سایپا","خودرویی"),("زامیاد","خودرویی"),
               ("دارو","دارویی"),("سرمایه‌گذاری","سرمایه‌گذاری"),("لیزینگ","سرمایه‌گذاری"),
               ("معدنی","استخراج فلزات"),("زغال","استخراج فلزات"),
               ("قند","قند"),("شکر","قند"),("کشت و صنعت","زراعت"),("زراعت","زراعت"),
               ("دام","زراعت"),("نوش","غذایی"),("شیرین","غذایی"),("غذا","غذایی"),
               ("کاشی","کاشی"),("سرامیک","کاشی"),("لاستیک","لاستیک"),("تایر","لاستیک"),
               ("برق","تولید برق"),("نیروگاه","تولید برق"),
               ("کشتیرانی","حمل‌ونقل"),("حمل","حمل‌ونقل"),("ریل","حمل‌ونقل"),
               ("رایانه","رایانه"),("انفورماتیک","رایانه"),("پرداخت","رایانه"),
               ("صندوق","صندوق ETF"),("خزانه","صندوق ETF"),
               ("عمران","ساختمان"),("ساختمان","ساختمان"),
               ("پیمان","پیمانکاری"),("گچ","کانی غیرفلزی"),("سنگ","کانی غیرفلزی")]
        for kw,g in rules:
            if kw in nm: return g
        return "سایر"
    def apply_rows(rows):
        by={r["sym"]:r for r in rows}
        hit=0
        for s in S["stocks"]:
            r=by.get(s["sym"])
            if not r: continue
            s.update(price=r["price"],d=r["d"],vol=max(0.0,r["vol"]),
                     live=True,src_tag="live")
            for k in ("last","last_d","code","sector","value_b","shares","nav","mflow","yval","oi",
                      "bi_v","si_v","bi_c","si_c","bn_v","sn_v","eps","pe","base_vol","open","high","low"):
                if r.get(k) is not None: s[k]=r[k]
            if r.get("sector"): GRP[s["sym"]]=r["sector"]
            if s.get("bi_c") and s.get("si_c") and s.get("si_v"):
                s["power"]=round((s["bi_v"]/s["bi_c"])/(s["si_v"]/s["si_c"]),2)
            s["flow"]=round((s.get("bi_v",0)-s.get("si_v",0))*s["price"]/1e7,1)
            s["log"].append(f"{now_t()} دریافت زنده TSETMC")
            hit+=1
        known={s["sym"] for s in S["stocks"]}
        for r in rows:
            if r["sym"] in known: continue
            if not is_main(r): continue
            st=row_stock(r); st["code"]=r.get("code","")
            S["stocks"].append(st)
            GRP[st["sym"]]=st.get("sector") or grp_by_name(st["name"]); hit+=1
        S["lastf"]=time.time(); S["order_rev"]+=1
        try:
            _watch=set()
            for _L in S["lists"].values(): _watch.update(_L)
            _cs=(S.get("chart") or {}).get("sym")
            if _cs: _watch.add(_cs)
            if DB and _watch:
                DB.record_snapshots([(s["sym"],s.get("last") or s["price"],s.get("vol",0))
                                     for s in S["stocks"] if s["sym"] in _watch and s.get("price")])
        except Exception: pass
        check_alerts()
        return hit
    def do_fetch(silent=False):
        if TS is None or S["fetching"]: return
        S["fetching"]=True; S["srcerr"]=None; render()
        def work():
            try:
                rows=None; last=None
                for _t in range(3):
                    try:
                        rows=TS.fetch_market(); break
                    except Exception as e2:
                        last=e2; time.sleep(2)
                if rows is None: raise last
                n=apply_rows(rows); S["srcerr"]=None; S["src"]="live"
                try: S["histp"]=json.loads(TS.HIST.read_text())
                except Exception: pass
                threading.Thread(target=hist_job,daemon=True).start()
                threading.Thread(target=_crypto,daemon=True).start()
                if not silent: toast(f"TSETMC: {fa(n)} نماد به‌روز شد ✅")
            except Exception as ex:
                S["srcerr"]=str(ex)[:110]
                try:
                    rows,ts=TS.cached()
                    if rows: apply_rows(rows); S["lastf"]=ts
                except Exception: pass
                if not silent: toast("دریافت ناموفق — جزئیات: data/diag.txt ⚠")
            finally:
                S["fetching"]=False
                try: render()
                except Exception: pass
        threading.Thread(target=work,daemon=True).start()
    def _crypto():
        try:
            if XC is not None:
                coins, rate = XC.fetch_coins()
                S["coins"]=coins; S["usd_irt"]=rate
                S["order_rev"]=S.get("order_rev",0)+1
                S["crypto"]={c["name"]:(c["usd"], c["pct"]) for c in coins.values()}
                render(); return
            if TS is None: return
            S["crypto"]=TS.fetch_crypto()
            render()
        except Exception: pass
    def refresh_crypto():
        if XC is None: return
        def _w():
            try:
                coins, rate = XC.fetch_coins(force=True)
                S["coins"]=coins; S["usd_irt"]=rate
                S["order_rev"]=S.get("order_rev",0)+1
                S["crypto"]={c["name"]:(c["usd"], c["pct"]) for c in coins.values()}
                render()
            except Exception: pass
        threading.Thread(target=_w,daemon=True).start()
    def hist_job():
        if TS is None or S.get("hjob"): return
        S["hjob"]=True
        def prog(n,tot):
            S["phn"]=n
            try: render()
            except Exception: pass
        def finish():
            for st in S["stocks"]:
                h=(S.get("ph") or {}).get(st["sym"])
                if h:
                    vs=[q[2] for q in h[-30:] if q[2]>0]
                    if vs: st["avg"]=round(sum(vs)/len(vs)/1e6,2)
            S["order_rev"]=S.get("order_rev",0)+1
            try: render()
            except Exception: pass
        try:
            ph=S.setdefault("ph",{})
            prio=set()
            for _L in S["lists"].values(): prio.update(_L)
            _cs=(S.get("chart") or {}).get("sym")
            if _cs: prio.add(_cs)
            top=sorted([s for s in S["stocks"] if s.get("code") and s.get("price")],
                       key=lambda x:(x.get("value_b") or 0),reverse=True)[:60]
            pr=prio|{x["sym"] for x in top}
            allp=[(s["sym"],s.get("code","")) for s in S["stocks"]
                  if s.get("code") and s["sym"] not in ph]
            allp.sort(key=lambda p2:0 if p2[0] in pr else 1)
            if not allp: return
            # دستهٔ اول: نمادهای مهم (دیده‌بان، نمودار و ۶۰ نماد پرحجم) سریع آماده می‌شود
            S["ph"].update(TS.fetch_histories(allp[:90],workers=4))
            finish()
            rest=allp[90:]
            if rest:
                S["ph"].update(TS.fetch_histories(rest,workers=3,on_progress=prog))
                finish()
        except Exception: pass
        finally:
            S["hjob"]=False
    def parse_imp():
        t=imp.value or ""
        rows=TS._rows(t) if TS else []
        if len(rows)>=5:
            n=apply_rows(rows); S["src"]="live"; S["srcerr"]=None; S["imp"]=False
            imp.value=""; imp_err.visible=False
            threading.Thread(target=hist_job,daemon=True).start()
            toast(f"واردات دستی: {fa(n)} نماد واقعی اعمال شد ✅")
        else:
            imp_err.value=f"متن قابل تفسیر نبود ({fa(len(rows))} ردیف)."
            imp_err.visible=True; render()
    def open_src(_):
        try: page.launch_url("http://old.tsetmc.com/tsev2/data/MarketWatchPlus.aspx?h=0")
        except Exception: toast("مرورگر باز نشد — آدرس را دستی باز کنید")
    def toggle_src(_):
        if S["src"]=="seed": S["src"]="live"; do_fetch()
        else:
            S["src"]="seed"; S["stocks"]=list(STOCKS)+list(S["user"])
            S["order_rev"]+=1; render()
    def live_loop():
        while S["live"]:
            if S["src"]=="live":
                time.sleep(20)
                if not S["live"]: break
                do_fetch(silent=True)
            else:
                time.sleep(30)
                if not S["live"]: break
                do_fetch(silent=True)
    def toggle_live(_):
        S["live"]=not S["live"]
        if S["live"]: threading.Thread(target=live_loop,daemon=True).start()
        render()
    def refresh(_=None):
        S["order_rev"]+=1
        do_fetch(silent=True)
        threading.Thread(target=_crypto,daemon=True).start()
        toast(f"به‌روزرسانی شد • {now_t()}")
    def pk_search(qq):
        S["wl_q"]=qq; render()
        if TS and qq and not S.get("pkbusy"):
            loc=[x for x in S["stocks"] if qq in (x["sym"]+x["name"]).lower()]
            if len(loc)<5:
                S["pkbusy"]=True
                def _go():
                    try:
                        for r in TS.fetch_search(qq):
                            if r["sym"] and not any(x["sym"]==r["sym"] for x in S["stocks"]):
                                st2=mk(r["sym"],r["name"] or r["sym"],None,0,0,0,0,0,None,
                                       log=["جستجوی زنده TSETMC"])
                                st2["code"]=r["code"]; st2["src_tag"]="none"
                                S["stocks"].append(st2)
                                GRP[r["sym"]]=r.get("sector") or grp_by_name(r["name"])
                    except Exception: pass
                    S["order_rev"]=S.get("order_rev",0)+1
                    S["pkbusy"]=False
                    try: render()
                    except Exception: pass
                threading.Thread(target=_go,daemon=True).start()
    def open_sheet(which):
        S["wl_new"]=which=="wl_new"; S["wl_edit"]=which=="wl_edit"
        S["wl_add"]=which=="wl_add"
        if which!="chooser": S["chooser"]=None
        render()
    def open_chooser(sym):
        S["wl_new"]=False; S["wl_edit"]=False; S["wl_add"]=False
        S["chooser"]=sym; render()
    def sync_order():
        for n2 in list(S["lists"]):
            if n2 not in S["lorder"]: S["lorder"].append(n2)
        S["lorder"]=[n2 for n2 in S["lorder"] if n2 in S["lists"]]
        if S["lactive"] not in S["lists"] and S["lorder"]: S["lactive"]=S["lorder"][0]
    def name_err(name):
        if not name: return "لطفاً نام دیده‌بان را وارد نمایید."
        if len(name)<2: return "نام دیده‌بان باید حداقل دو حرف باشد."
        if len(name)>50: return "نام دیده‌بان باید حداکثر ۵۰ حرف باشد."
        if name in S["lists"]: return "نام دیده‌بان وارد شده معتبر نیست (تکراری)."
        return None
    def create_list_submit():
        err=name_err((nc_tf.value or "").strip())
        if err:
            nc_err.value=err; nc_err.visible=True; render(); return
        name=nc_tf.value.strip()
        _lcap=int((S.get("caps") or {}).get("lists",2))
        if len(S["lists"])>=_lcap:
            nc_err.value=f"سقف تعداد دیده‌بان در این پلن {fa(_lcap)} است."; nc_err.visible=True; render(); return
        S["lists"][name]=[]; sync_order()
        if nc_pin.value: S["pins"].add(name)
        S["lactive"]=name; S["wl_new"]=False
        nc_tf.value=""; nc_pin.value=False; nc_err.visible=False
        persist(); toast(f"دیده‌بان «{name}» ساخته شد ✅")
    def add_to_list(sym,name=None):
        name=name or S["lactive"]
        L=S["lists"].setdefault(name,[])
        if sym in L: return
        _caps=S.get("caps") or {}
        _cap=int(_caps.get("symbols",20))
        if len(L)>=_cap:
            toast(f"سقف هر دیده‌بان در پلن ({_caps.get('name','پایه')}) {fa(_cap)} نماد است ⚠"); return
        L.append(sym); sync_order(); persist()
    def del_from_list(sym,name=None):
        name=name or S["lactive"]
        L=S["lists"].get(name,[])
        if sym in L:
            prev=list(L); L.remove(sym)
            if S["sel"]==sym: S["sel"]=None
            persist(); toast(f"«{sym}» از «{name}» حذف شد",undo=("list",sym,prev))
    def toggle_in_list(sym,name):
        if sym in S["lists"].get(name,[]): del_from_list(sym,name)
        else: add_to_list(sym,name)
        render()
    def delete_list(name):
        pl={k:list(v) for k,v in S["lists"].items()}
        po=list(S["lorder"]); pp=set(S["pins"])
        S["lists"].pop(name,None); S["pins"].discard(name); sync_order()
        persist(); toast(f"دیده‌بان «{name}» حذف شد",undo=("lists",pl,po,pp))
    def rename_list(old,new):
        if (new or "").strip()==old:
            S["edit_name"]=None; render(); return
        err=name_err((new or "").strip())
        if err:
            toast(err); return
        new=new.strip()
        S["lists"][new]=S["lists"].pop(old)
        S["lorder"]=[new if x==old else x for x in S["lorder"]]
        if S["lactive"]==old: S["lactive"]=new
        if old in S["pins"]: S["pins"].discard(old); S["pins"].add(new)
        S["edit_name"]=None; persist(); toast(f"نام به «{new}» تغییر کرد")
    def toggle_pin(name):
        if name in S["pins"]: S["pins"].discard(name)
        else: S["pins"].add(name)
        persist(); render()
    def move_list(name,d):
        i=S["lorder"].index(name)
        j=max(0,min(len(S["lorder"])-1,i+d))
        S["lorder"][i],S["lorder"][j]=S["lorder"][j],S["lorder"][i]
        persist(); render()
    def save_note(sym):
        S["notes"][sym]=note_tf.value or ""
        persist(); toast("یادداشت ذخیره شد 📝")
    def submit_pa():
        sym=S["pa_sym"]
        try: v=float((pa_tf.value or "").replace(",","").replace("٬",""))
        except ValueError: v=-1
        if not sym or v<0:
            toast("قیمت معتبر وارد کن ⚠"); return
        _acap=int((S.get("caps") or {}).get("alerts",3))
        _nact=len([a for a in S["palerts"] if a.get("on",True)])+sum(1 for k2 in S["rules"] if S["rules"].get(k2))
        if _nact>=_acap:
            toast(f"سقف هشدارهای هم‌زمان در این پلن {fa(_acap)} است ⚠"); return
        title=(pa_title.value or "").strip() if not S["pa_auto"] else ""
        S["palerts"].append(dict(sym=sym,op=S["pa_op"],val=v,title=title,on=True))
        S["pa_sym"]=None; pa_tf.value=""; pa_title.value=""
        persist(); toast(f"هشدار قیمتی برای «{sym}» ثبت شد 🔔")
    def do_undo():
        if S["undo"]:
            if S["undo"][0]=="bulk": S["stocks"]=S["undo"][1]
            elif S["undo"][0]=="lists":
                S["lists"]={k:list(v) for k,v in S["undo"][1].items()}
                S["lorder"]=list(S["undo"][2]); S["pins"]=set(S["undo"][3])
                sync_order()
            elif S["undo"][0]=="list": S["lists"][S["lactive"]]=S["undo"][2]
            else:
                i,s=S["undo"]; S["stocks"].insert(min(i,len(S["stocks"])),s)
            S["undo"]=None; S["order_rev"]+=1; toast("بازگردانی شد ↩")
    def toggle_fav(sym):
        if sym in S["favs"]: S["favs"].discard(sym)
        else: S["favs"].add(sym)
        persist(); render()
    def cycle_sort(_):
        ks=[k for k,_ in SORTS]; S["sort"]=ks[(ks.index(S["sort"])+1)%len(ks)]
        S["order_rev"]+=1; render()
    def open_sym(sym):
        if sym not in S["recent"]: S["recent"].insert(0,sym)
        S["recent"]=S["recent"][:6]; persist()
        S.update(sel=None if S["sel"]==sym else sym); render()
    def wl_filtered():
        members=S["lists"].get(S["lactive"],[])
        idx={m:i for i,m in enumerate(members)}
        base=[s for s in S["stocks"] if s["sym"] in idx]
        if S["sort"]=="ins": return sorted(base,key=lambda s:idx[s["sym"]])
        key={"chg":lambda s:chg(s,"1d") or 0,"vol":ratio,"flow":lambda s:s["flow"],
             "week":lambda s:s.get("wflow",0)}[S["sort"]]
        return sorted(base,key=key,reverse=S["desc"])
    def pa_form(s):
        head=ft.Row(rtl=True,spacing=6,controls=[
            ft.Text(f"هشدار قیمتی • {s['sym']}",size=13,color=GOLD,
                    weight=ft.FontWeight.BOLD,expand=True),
            pill("✕",False,TXT2,lambda e:(S.update(pa_sym=None),render()))])
        oprow=ft.Row(spacing=6,rtl=True,controls=[
            pill(o,S["pa_op"]==o,BLUE,lambda e,o=o:(S.update(pa_op=o),render()))
            for o in [">","<","≥","≤"]])
        valrow=ft.Row(rtl=True,spacing=6,controls=[
            pa_tf,ft.Text(f"آخرین قیمت {S['pa_op']} {pa_tf.value or '0'}",size=11,
                          color=TXT2,expand=True)])
        autrow=ft.Row(rtl=True,spacing=6,controls=[
            ft.Text("نام‌گذاری خودکار",size=11,color=TXT2,expand=True),
            ft.Switch(value=S["pa_auto"],active_color=GREEN,
                on_change=lambda e:(S.update(pa_auto=e.control.value),render()))])
        btns=ft.Row(rtl=True,spacing=6,controls=[
            pill("ثبت هشدار",True,GREEN,lambda e:submit_pa()),
            pill("انصراف",False,RED,lambda e:(S.update(pa_sym=None),render()))])
        mine=[a for a in S["palerts"] if a["sym"]==s["sym"]]
        lst=[ft.Row(rtl=True,spacing=6,controls=[
                ft.Text(f"{a['op']} {money(a['val'])}",size=11,color=BLUE,expand=True),
                ft.Text(a["title"] or "خودکار",size=10,color=TXT2),
                ft.Container(content=ft.Icon(IC.DELETE,size=15,color=RED),padding=4,
                    on_click=lambda e,a=a:(S["palerts"].remove(a),persist(),render()))])
             for a in mine]
        return ft.Container(padding=12,border_radius=12,bgcolor=op(0.08,GOLD),
            border=ft.Border.all(1,op(0.4,GOLD)),
            content=ft.Column(spacing=8,controls=[head,oprow,valrow,autrow,pa_title,btns]+
                ([ft.Container(height=1,bgcolor=LINE)]+lst if lst else [])))
    def detail(s):
        rt=ratio(s)
        qtxt={"buy":"صف خرید","sell":"صف فروش"}.get(s["q"],"عادی")
        qcol={"buy":GREEN,"sell":RED}.get(s["q"],TXT2)
        grid=[ft.Row(spacing=6,rtl=True,controls=[
                stat("حجم امروز",dec(s["vol"],0)+" م.سهم"),
                stat("میانگین ۳۰روز",dec(s["avg"],0)+" م.سهم"),
                stat("نسبت حجم",dec(rt,1)+"×",ORANGE if rt>=2 else TXT)]),
              ft.Row(spacing=6,rtl=True,controls=[
                stat("قدرت خریدار",dec(s["power"],2) if s["power"] else "—",
                     GREEN if s["power"]>=1.3 else TXT),
                stat("پول حقیقی",("＋" if s["flow"]>=0 else "−")+dec(abs(s["flow"]),1)+" م.ت"
                     if not s.get("verified") else "مرجع ↓",
                     GREEN if s["flow"]>=0 else RED),
                stat("وضعیت صف",qtxt,qcol)])]
        if s.get("verified"):
            grid.append(ft.Row(spacing=6,rtl=True,controls=[
                stat("P/E",dec(s.get("pe",0),2),BLUE),
                stat("EPS",fa(s.get("eps",0)),BLUE),
                stat("ارزش بازار",money(s.get("cap_b",0))+" میلیارد ریال",TXT)]))
            grid.append(ft.Row(spacing=6,rtl=True,controls=[
                stat("سرانه خرید",money(s.get("buy_pc",0)),GREEN),
                stat("تعداد معاملات",money(s.get("trades",0)),TXT),
                stat("ارزش معاملات",dec(s.get("value_b",0),1)+" میلیارد ریال",TXT)]))
            if s.get("thr"):
                grid.append(ft.Row(spacing=6,rtl=True,controls=[
                    stat("حجم مبنا",fa(s.get("base",1)),TXT),
                    stat("شناور",dec(s.get("float_pct",0),0)+"٪",TXT),
                    stat("آستانه فردا",money(s["thr"][0])+" – "+money(s["thr"][1]),GOLD)]))
        grid.append(ft.Row(spacing=6,rtl=True,controls=[
            stat("پول هفتهٔ مرجع","＋"+money(s.get("wflow",0))+" م.ت",BLUE),
            stat("منبع هفته","وایت‌برد ۲۱–۲۹ آذر"+(" • "+s["wnote"] if s.get("wnote") else ""),TXT2)]))
        logs=ft.Column(spacing=3,controls=[ft.Text("• "+l,size=11,color=TXT2,
            text_align=ft.TextAlign.RIGHT) for l in s["log"][-3:]] or
            [ft.Text("رویدادی ثبت نشده",size=11,color=TXT2)])
        acts=ft.Row(spacing=6,run_spacing=6,wrap=True,rtl=True,controls=[
            pill("★ دیده‌بان‌ها",True,GOLD,lambda e,s=s:(open_chooser(s["sym"]))),
            pill("＋ لیست فعال",True,BLUE,lambda e,s=s:add_to_list(s["sym"])),
            pill("★ علاقه‌مندی" if s["sym"] in S["favs"] else "☆ علاقه‌مندی",
                 s["sym"] in S["favs"],GOLD,lambda e,s=s:toggle_fav(s["sym"])),
            pill("🔔 هشدار قیمتی",S["pa_sym"]==s["sym"],ORANGE,
                 lambda e,s=s:(S.update(pa_sym=s["sym"]),render())),
            pill("📈 نمودار",False,BLUE,lambda e,s=s:adv.open_chart(s["sym"])),
            pill("✕ بستن",False,TXT2,lambda e:(S.update(sel=None),render()))])
        note_tf.value=S["notes"].get(s["sym"],"")
        note_row=ft.Column(spacing=4,controls=[
            ft.Text("یادداشت نماد",size=11,color=TXT2),note_tf,
            pill("ثبت یادداشت",True,BLUE,lambda e,s=s:save_note(s["sym"]))])
        return ft.Column(spacing=10,controls=[
            ft.Container(height=1,bgcolor=LINE),
            spark(s,"1w",300,64,big=True)]+grid+[logs,note_row]+
            ([pa_form(s)] if S["pa_sym"]==s["sym"] else [])+[acts]+
            ([adv.fundamental_block(s)] if adv else []))
    def expandable(s,head,pad=8):
        parts=[ft.Container(padding=pad,content=head,
            on_click=lambda e,s=s:open_sym(s["sym"]))]
        if S["sel"]==s["sym"]:
            extra=[detail(s)]
            if S["pa_sym"]==s["sym"]: extra.append(pa_form(s))
            parts.append(ft.Container(padding=10,bgcolor=op(0.04,W),
                content=ft.Column(spacing=8,controls=extra)))
        return ft.Container(content=ft.Column(spacing=0,controls=parts),
            border_radius=12,bgcolor=SURF,
            border=ft.Border.all(1,op(0.4,ORANGE) if S["sel"]==s["sym"] else
                                 (op(0.35,GOLD) if s["sym"] in S["favs"] else LINE)))
    def watch_row(s):
        c=chg(s,"1d")
        last=s.get("last",s["price"]); ld=s.get("last_d",c)
        qb=s.get("qvol",0); qs=int(s["vol"]*0.4e6) if s["q"]=="sell" else 0
        dot=GREEN if s["q"]=="buy" else (RED if s["q"]=="sell" else op(0.35,W))
        tag={"live":"⛓ زنده","ref":"✓ مرجع","none":"◌ بدون داده"}[s.get("src_tag","none")]
        tcol={"live":BLUE,"ref":GREEN,"none":ORANGE}[s.get("src_tag","none")]
        symcol=ft.Row(rtl=True,spacing=6,controls=[
            ft.Container(width=8,height=8,border_radius=99,bgcolor=dot),
            ft.Column(expand=True,spacing=0,controls=[
                ft.Text(s["sym"],size=13,color=TXT,weight=ft.FontWeight.BOLD),
                ft.Text(s["name"],size=8,color=TXT2,max_lines=1),
                ft.Text(tag,size=8,color=tcol)])])
        volcol=ft.Container(width=70,content=ft.Text(money(s["vol"]*1e6),size=9,
            color=TXT2,text_align=ft.TextAlign.CENTER))
        p1=ft.Row(spacing=3,controls=[
            ft.Text(dec(abs(ld),2 if s.get("verified") else 1)+"٪",size=9,
                    color=GREEN if (ld or 0)>=0 else RED),
            ft.Text(money(last) if last else "—",size=11,color=TXT,weight=ft.FontWeight.BOLD)])
        p2=ft.Row(spacing=3,controls=[
            ft.Text(dec(abs(c),1)+"٪",size=9,color=GREEN if c>=0 else RED),
            ft.Text(money(s["price"]) if s["price"] else "—",size=10,color=TXT2)])
        pricecol=ft.Column(spacing=1,horizontal_alignment=ft.CrossAxisAlignment.END,
            controls=[p1,p2])
        qcol=ft.Column(spacing=1,horizontal_alignment=ft.CrossAxisAlignment.END,controls=[
            ft.Text(money(qs) if qs else "۰",size=9,color=RED),
            ft.Text(money(qb) if qb else "۰",size=9,color=GREEN)])
        inany=any(s["sym"] in L for L in S["lists"].values())
        acts=ft.Row(spacing=2,controls=[
            ft.Container(content=ft.Icon(IC.STAR if inany else IC.STAR_BORDER,size=15,
                color=GOLD if inany else TXT2),padding=4,
                on_click=lambda e,s=s:(open_chooser(s["sym"]))),
            ft.Container(content=ft.Icon(IC.NOTIFICATIONS,size=15,
                color=GOLD if any(a["sym"]==s["sym"] for a in S["palerts"]) else TXT2),
                padding=4,on_click=lambda e,s=s:(S.update(pa_sym=s["sym"],sel=s["sym"]),render())),
            ft.Container(content=ft.Icon(IC_EDIT,size=15,color=BLUE),padding=4,
                on_click=lambda e,s=s:(S.update(sel=s["sym"]),render())),
            ft.Container(content=ft.Icon(IC.DELETE_OUTLINE,size=15,color=RED),padding=4,
                on_click=lambda e,s=s:del_from_list(s["sym"]))])
        head=ft.Row(rtl=True,spacing=6,vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[symcol,volcol,pricecol,qcol,acts])
        return expandable(s,head)
    def audit_panel():
        mid=next((s for s in S["stocks"] if s["sym"]=="میدکو"),None)
        if not mid or not RF:
            return ft.Container(padding=20,border_radius=16,bgcolor=SURF,
                content=ft.Text("مرجع در دسترس نیست",size=13,color=TXT2))
        m=RF.MID
        rows=[
         ("آخرین معامله",money(m["last"]),money(mid.get("last",0)),mid.get("last")==m["last"]),
         ("قیمت پایانی",money(m["close"]),money(mid["price"]),abs(mid["price"]-m["close"])<1),
         ("تغییر پایانی",dec(m["close_d"],2)+"٪",dec(mid["d"],2)+"٪",abs(mid["d"]-m["close_d"])<0.01),
         ("حجم امروز (م.سهم)",dec(m["vol"],0),dec(mid["vol"],0),abs(mid["vol"]-m["vol"])<1),
         ("میانگین حجم ماه",dec(m["avg_m"],3),dec(mid["avg"],3),abs(mid["avg"]-m["avg_m"])<0.01),
         ("حجم صف خرید",money(m["q_buy"][0][1]),money(mid.get("qvol",0)),mid.get("qvol")==m["q_buy"][0][1]),
         ("قیمت صف",money(m["q_buy"][0][0]),money(mid.get("qprice",0)),mid.get("qprice")==m["q_buy"][0][0]),
         ("تعداد صف",fa(m["q_buy"][0][2]),fa(mid.get("qcount",0)),mid.get("qcount")==m["q_buy"][0][2]),
         ("سرانه خرید",money(m["buy_pc"]),money(mid.get("buy_pc",0)),mid.get("buy_pc")==m["buy_pc"]),
         ("P/E",dec(m["pe"],2),dec(mid.get("pe",0),2),abs(mid.get("pe",0)-m["pe"])<0.01),
         ("EPS",fa(m["eps"]),fa(mid.get("eps",0)),mid.get("eps")==m["eps"]),
         ("ارزش بازار (میلیارد ریال)",money(m["cap_b"]),money(mid.get("cap_b",0)),mid.get("cap_b")==m["cap_b"]),
         ("بازده ۱ماه",dec(m["tf"]["1m"],2)+"٪",dec(chg(mid,"1m"),2)+"٪",abs(chg(mid,"1m")-m["tf"]["1m"])<0.01),
         ("بازده ۱سال",dec(m["tf"]["1y"],2)+"٪",dec(chg(mid,"1y"),2)+"٪",abs(chg(mid,"1y")-m["tf"]["1y"])<0.01)]
        ok=sum(1 for r in rows if r[3])
        body=[ft.Row(rtl=True,spacing=8,controls=[
                ft.Text(f"مطابقت میدکو با tsetmc • {RF.TS}",size=13,color=TXT,
                        weight=ft.FontWeight.BOLD,expand=True),
                chip(f"{fa(ok)}/{fa(len(rows))} ✓",GREEN if ok==len(rows) else ORANGE,True)]),
              ft.Container(height=1,bgcolor=LINE)]
        for lab,ref,app,good in rows:
            body.append(ft.Row(rtl=True,spacing=6,controls=[
                ft.Text(lab,size=11,color=TXT2,expand=True),
                ft.Text(ref,size=11,color=op(0.85,GREEN)),
                ft.Text(app,size=11,color=GREEN if good else RED,weight=ft.FontWeight.BOLD),
                chip("✓" if good else "✗",GREEN if good else RED,True)]))
        body.append(ft.Container(height=1,bgcolor=LINE))
        body.append(ft.Text("هم‌گروه فلزات اساسی — پایانی مرجع vs اپ",size=12,color=TXT,
                            weight=ft.FontWeight.BOLD))
        for sym,p in RF.PEERS.items():
            st=next((x for x in S["stocks"] if x["sym"]==sym),None)
            spx=(st or {}).get("price")
            good=spx is not None and abs(spx-p[0])<1
            body.append(ft.Row(rtl=True,spacing=6,controls=[
                ft.Text(sym,size=11,color=TXT2,expand=True),
                ft.Text(money(p[0]),size=11,color=op(0.85,GREEN)),
                ft.Text(money(spx) if spx is not None else "—",size=11,
                        color=GREEN if good else RED,weight=ft.FontWeight.BOLD),
                chip("✓" if good else "✗",GREEN if good else RED,True)]))
        return ft.Container(padding=14,border_radius=16,bgcolor=SURF,
            border=ft.Border.all(1,op(0.4,GREEN)),
            content=ft.Column(spacing=7,controls=body))
    def index_card(title,val,unit,c,absv,seed):
        col=GREEN if c>=0 else RED
        trow=ft.Row(rtl=True,controls=[ft.Icon(_ic("SHOW_CHART"),size=16,color=BLUE),
            ft.Text(title,size=13,color=TXT,weight=ft.FontWeight.BOLD,expand=True)])
        chcol=ft.Column(spacing=1,horizontal_alignment=ft.CrossAxisAlignment.END,controls=[
            ft.Text(dec(abs(c),2)+"٪",size=13,color=col,weight=ft.FontWeight.BOLD),
            ft.Text(absv,size=10,color=col)])
        vrow=ft.Row(rtl=True,vertical_alignment=ft.CrossAxisAlignment.END,controls=[
            ft.Text(unit,size=10,color=TXT2),
            ft.Text(val,size=16,color=TXT,weight=ft.FontWeight.BOLD,expand=True),chcol])
        return ft.Container(padding=12,border_radius=16,bgcolor=SURF,
            border=ft.Border.all(1,LINE),content=ft.Column(spacing=6,controls=[
            trow,vrow,
            ft.Text(f"{now_t()} | {fa(datetime.now(TZT).strftime('%Y/%m/%d'))}",size=9,color=op(0.6,TXT2))]))
    def panel_item(i,fmt,fcol):
        bar=ft.Container(height=5,border_radius=3,bgcolor=op(0.12,W),
            content=ft.Container(width=max(10,min(200,int(ratio(i)/3*200))),
                height=5,border_radius=3,bgcolor=GREEN if i["d"]>=0 else RED))
        return ft.Column(spacing=2,controls=[
            ft.Row(rtl=True,controls=[ft.Icon(_ic("SHOW_CHART"),size=12,color=BLUE),
                ft.Text(i["sym"],size=12,color=BLUE,expand=True)]),
            ft.Row(rtl=True,controls=[ft.Text(fmt(i),size=11,color=fcol,expand=True)]),
            bar])
    def market_build():
        out=[ft.Row(spacing=6,scroll=ft.ScrollMode.AUTO,rtl=True,controls=[
                pill(c,S["cat"]==c,BLUE if c=="بورس" else GOLD,
                     lambda e,c=c:(S.update(cat=c),render())) for c in CATS])]
        if adv and S["cat"]=="رمز ارز":
            out+=adv.crypto_view()
            mkt_lv.controls=out
            return
        if adv and S["cat"]=="اختیار معامله":
            _lv=adv.option_view()
            out+=list(_lv.controls)
            mkt_lv.controls=out
            return
        rows=INDICES.get(S["cat"],[])
        for i,(t,v,u,c,a) in enumerate(rows):
            out.append(index_card(t,v,u,c,a,S["cat"]+t))
        segs=[ft.Container(width=int(pc*3.0),height=14,bgcolor=col,
              tooltip=f"{lab} {fa(pc)}٪") for lab,pc,col in DONUT]
        legend=ft.Row(spacing=6,run_spacing=6,wrap=True,rtl=True,
            controls=[chip(f"{lab} {fa(pc)}٪",col) for lab,pc,col in DONUT])
        out.append(ft.Container(padding=12,border_radius=16,bgcolor=SURF,
            border=ft.Border.all(1,LINE),content=ft.Column(spacing=8,controls=[
            ft.Text("ارزش معاملات انواع دارایی",size=13,color=TXT,weight=ft.FontWeight.BOLD),
            ft.Row(spacing=0,controls=segs),legend])))
        if S["cat"] not in ("بورس","فرابورس"):
            mkt_lv.controls=out
            return
        out.append(sec_title("ترین‌های بازار سهام"))
        st=[x for x in S["stocks"] if x["price"] and is_main(x)
              and "صندوق" not in (x.get("sector") or "")
              and "صندوق" not in (GRP.get(x["sym"]) or "")]
        panels=[
         ("تأثیر مثبت بر شاخص کل",sorted(st,key=lambda s:s["d"],reverse=True)[:5],
          lambda s: dec(s["d"],1)+"٪",GREEN),
         ("تأثیر منفی بر شاخص کل",sorted(st,key=lambda s:s["d"])[:5],
          lambda s: dec(s["d"],1)+"٪",RED),
         ("ارزش معاملات",sorted(st,key=lambda s:s["price"]*s["vol"],reverse=True)[:5],
          lambda s: dec(s["price"]*s["vol"]/1000,0)+" k واحد",TXT),
         ("حجم معاملات",sorted(st,key=lambda s:s["vol"],reverse=True)[:5],
          lambda s: dec(s["vol"],0)+" م سهم",TXT),
         ("حجم سفارشات خرید",[s for s in st if s["q"]=="buy"][:5],
          lambda s: money(s.get("qvol",0))+" سهم",GREEN),
         ("حجم سفارشات فروش",[s for s in st if s["q"]=="sell"][:5],
          lambda s: dec(s["vol"]*0.4,0)+" م سهم",RED),
         ("تغییر مالکیت حقیقی",sorted(st,key=lambda s:s["flow"],reverse=True)[:5],
          lambda s: ("＋" if s["flow"]>=0 else "−")+dec(abs(s["flow"]),1)+" م.ت",GREEN),
         ("تغییر مالکیت حقوقی",sorted(st,key=lambda s:s["flow"])[:5],
          lambda s: ("＋" if s["flow"]>=0 else "−")+dec(abs(s["flow"]),1)+" م.ت",RED)]
        pcards=[]
        for title,items,fmt,fcol in panels:
            if not items: continue
            body=[ft.Text(title,size=12,color=TXT,weight=ft.FontWeight.BOLD)]
            body+=[panel_item(i,fmt,fcol) for i in items]
            body.append(ft.Text("آخرین بروزرسانی: "+now_t(),size=8,color=op(0.6,TXT2)))
            pcards.append(ft.Container(width=230,padding=12,border_radius=14,bgcolor=SURF,
                border=ft.Border.all(1,LINE),content=ft.Column(spacing=8,controls=body)))
        out.append(ft.Row(spacing=10,scroll=ft.ScrollMode.AUTO,rtl=True,controls=pcards))
        out.append(sec_title("اوراق و صندوق‌ها"))
        for s in [x for x in st if x["sym"] in ("بورس","اخزا")]:
            out.append(ft.Container(padding=10,border_radius=12,bgcolor=SURF,
                border=ft.Border.all(1,LINE),content=ft.Row(rtl=True,controls=[
                    ft.Text(s["sym"]+" — "+s["name"],size=12,color=TXT,expand=True),
                    ft.Text(money(s["price"]),size=12,color=TXT),
                    chip(dec(chg(s,"1d"),1)+"٪",GREEN if chg(s,"1d")>=0 else RED)])))
        out.append(ft.Row(rtl=True,spacing=6,controls=[
            pill(f"⬇ تاریخچهٔ واقعی: {fa(len(S.get('ph',{})))} نماد",bool(S.get("ph")),GREEN,
                 lambda e:threading.Thread(target=hist_job,daemon=True).start(),
                 "دریافت تاریخچهٔ روزانه برای رشد/افت بازه‌ها")]))
        for k in ("1w","2w","3w","1m","2m","3m","6m","1y"):
            lab=tf_meta(k)[1]
            real=[x for x in st if real_ret(x["sym"],k) is not None]
            dm=not real
            vals=sorted(real,key=lambda s:real_ret(s["sym"],k),reverse=True) if real else \
                 sorted([x for x in st if x["price"]],key=lambda s:est_chg(s,k),reverse=True)
            out.append(ft.Row(rtl=True,spacing=6,controls=[
                chip(PNUM.get(k,""),BLUE,True),
                ft.Text(f"{lab} — بیشترین رشد / افت",size=13,color=TXT,
                        weight=ft.FontWeight.BOLD)]))
            out.append(ft.Text("درصد تغییر واقعی از تاریخچهٔ روزانهٔ TSETMC" if not dm else
                               f"برآورد موقت — تاریخچهٔ این بازه در حال دریافت است "
                               f"({fa(len(S.get('ph',{})))} نماد آماده)",
                               size=8,color=TXT2 if not dm else GOLD))
            for s in vals[:3]+vals[-3:]:
                if dm:
                    c=est_chg(s,k); dtxt="برآورد موقت"
                else:
                    info=ret_info(s["sym"],k) or (0,"","")
                    c=info[0]
                    dtxt=f"{fa(min(info[1],info[2]))} تا {fa(max(info[1],info[2]))}"
                head=ft.Row(rtl=True,controls=[
                    ft.Column(expand=True,spacing=0,controls=[
                        ft.Text(s["sym"],size=12,color=TXT,weight=ft.FontWeight.BOLD),
                        ft.Text(dtxt,size=8,color=TXT2)]),
                    chip("واقعی" if not dm else "برآورد",GREEN if not dm else GOLD),
                    ft.Text(dec(abs(c),1)+"٪",size=12,color=GREEN if c>=0 else RED,
                            weight=ft.FontWeight.BOLD)])
                out.append(expandable(s,head))
        mkt_lv.controls=out
    def search_build():
        recent_row.controls=[pill(r,False,BLUE,
            lambda e,r=r:(search2.__setattr__("value",r),S.update(q2=r,grp=None),render()))
            for r in S["recent"]]
        ig=[]
        for g in INDUSTRIES:
            ig.append(ft.Container(width=105,padding=10,border_radius=12,
                bgcolor=op(0.16,BLUE) if S["grp"]==g else SURF,
                border=ft.Border.all(1,op(0.6,BLUE) if S["grp"]==g else LINE),
                on_click=lambda e,g=g:(S.update(grp=g if S["grp"]!=g else None,q2=""),
                                       search2.__setattr__("value",""),render()),
                content=ft.Column(spacing=6,horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[ft.Icon(IND_IC.get(g,IC.APPS),size=22,color=TXT2),
                              ft.Text(g,size=10,color=TXT,text_align=ft.TextAlign.CENTER)])))
        ind_grid.controls=ig
        q=S["q2"].strip().lower()
        if q: res=[s for s in S["stocks"] if q in (s["sym"]+s["name"]).lower()][:100]
        elif S["grp"]: res=[s for s in S["stocks"] if GRP.get(s["sym"],"سایر")==S["grp"]]
        else: res=[]
        if q and not res and not S.get("sbusy") and TS:
            S["sbusy"]=True
            def _rs():
                try:
                    for r in TS.fetch_search(q):
                        if r["sym"] and not any(x["sym"]==r["sym"] for x in S["stocks"]):
                            st=mk(r["sym"],r["name"] or r["sym"],None,0,0,0,0,0,None,
                                  log=["جستجوی زنده TSETMC"])
                            st["code"]=r["code"]; st["src_tag"]="none"
                            S["stocks"].append(st)
                            GRP[r["sym"]]=r.get("sector") or grp_by_name(r["name"])
                except Exception: pass
                S["order_rev"]=S.get("order_rev",0)+1
                S["sbusy"]=False
                try: render()
                except Exception: pass
            threading.Thread(target=_rs,daemon=True).start()
        rows=[]
        for s in res:
            cc=chg(s,"1d")
            head=ft.Row(rtl=True,spacing=8,controls=[
                ft.Container(content=ft.Icon(IC.STAR if any(s["sym"] in L for L in S["lists"].values()) else IC.STAR_BORDER,
                    size=16,color=GOLD if any(s["sym"] in L for L in S["lists"].values()) else TXT2),padding=4,
                    on_click=lambda e,s=s:(open_chooser(s["sym"]))),
                ft.Column(expand=True,spacing=0,controls=[
                    ft.Text(s["sym"],size=14,color=TXT,weight=ft.FontWeight.BOLD),
                    ft.Text(s["name"],size=10,color=TXT2)]),
                ft.Text(money(s["price"]) if s["price"] else "—",size=13,color=TXT),
                chip(("▲" if cc>=0 else "▼")+dec(abs(cc),1)+"٪",GREEN if cc>=0 else RED)
                if s["price"] else chip("بدون داده",TXT2)])
            rows.append(expandable(s,head))
        search_lv.controls=rows or [ft.Text("…برای جستجو تایپ کن یا یک صنعت را انتخاب کن",
                                            size=12,color=TXT2)]
    def filter_build():
        fl=[ft.Text("فیلترهای هوشمند (ترکیب‌شونده)",size=13,color=TXT,weight=ft.FontWeight.BOLD)]
        for k,label,pred in FPREDS:
            n=sum(1 for s in S["stocks"] if s["price"] and is_main(s) and pred(s))
            prev=[]
            if k in S["filters"]:
                prev=[ft.Row(spacing=6,run_spacing=6,wrap=True,rtl=True,controls=[
                    chip(x["sym"],GREEN if x["d"]>=0 else RED,True)
                    for x in sorted([z for z in S["stocks"] if z["price"] and is_main(z) and pred(z)],
                                    key=lambda z:ratio(z),reverse=True)])]
            fl.append(ft.Container(padding=12,border_radius=14,bgcolor=SURF,
                border=ft.Border.all(1,op(0.6,ORANGE) if k in S["filters"] else LINE),
                on_click=lambda e,k=k,label=label:(S["filters"].symmetric_difference_update({k}),
                    S.update(order_rev=S["order_rev"]+1),
                    toast(f"{label}: {'فعال' if k in S['filters'] else 'غیرفعال'} شد — نتیجه در پایین همین تب"),
                    render()),
                content=ft.Column(spacing=6,controls=[
                    ft.Row(rtl=True,controls=[
                        ft.Text(label,size=12,color=TXT if k in S["filters"] else TXT2,expand=True),
                        chip(fa(n)+" نماد",ORANGE if k in S["filters"] else TXT2)])]+prev)))
        fl.append(ft.Text("فیلتر قیمت برای خرید",size=13,color=TXT,weight=ft.FontWeight.BOLD))
        fl.append(ft.Row(spacing=6,run_spacing=6,wrap=True,rtl=True,controls=[
            pill(l,S["price"]==pp,GOLD,
                 lambda e,pp=pp:(S.update(price=pp,order_rev=S["order_rev"]+1),render()))
            for pp,l in [(0,"همه"),(10000,"۱۰هزار+"),(20000,"۲۰هزار+"),(50000,"۵۰هزار+")]]))
        fl.append(ft.Row(rtl=True,spacing=6,controls=[
            ft.Text("آستانهٔ حجم مشکوک (× میانگین):",size=11,color=TXT2,expand=True),
            fvol_tf,pill("اعمال",True,BLUE,lambda e:apply_fvol())]))
        if adv: fl+=adv.filter_ui()
        preds=[p for k,_,p in FPREDS if k in S["filters"]]
        _act=bool(S["filters"] or S["price"] or S.get("fconds"))
        res=[s for s in S["stocks"] if s["price"] and is_main(s) and all(p(s) for p in preds)
             and (adv.filter_match(s) if adv else True)] if _act else []
        fl.append(sec_title(f"نتایج فیلترها: {fa(len(res))} نماد"))
        for s2 in sorted(res,key=lambda z:ratio(z),reverse=True):
            cc=chg(s2,"1d")
            head=ft.Row(rtl=True,spacing=8,controls=[
                ft.Column(expand=True,spacing=0,controls=[
                    ft.Text(s2["sym"],size=13,color=TXT,weight=ft.FontWeight.BOLD),
                    ft.Text(s2["name"],size=9,color=TXT2)]),
                ft.Text(money(s2["price"]),size=12,color=TXT),
                chip(("▲" if cc>=0 else "▼")+dec(abs(cc),1)+"٪",GREEN if cc>=0 else RED)])
            fl.append(expandable(s2,head))
        if _act and not res:
            fl.append(ft.Text("نمادی با این ترکیب نیست",size=11,color=TXT2))
        filter_lv.controls=fl
    def send_notify(subject, body):
        cfg=S.get("notify") or {}
        if NOTIFY is None: return
        if not ((cfg.get("email") or {}).get("host") or (cfg.get("sms") or {}).get("key")): return
        def w():
            res=NOTIFY.notify_all(cfg, subject, body)
            bad=[m for _c,ok,m in res if not ok]
            if bad:
                try: toast("اعلان بیرونی ناموفق: "+bad[0][:60])
                except Exception: pass
        threading.Thread(target=w,daemon=True).start()
    def alert_build():
        rr=[]
        ntf=S.setdefault("notify", {})
        em=ntf.setdefault("email", dict(host="", port="587", user="", **{"pass": ""}, to=""))
        sm=ntf.setdefault("sms", dict(provider="kavenegar", key="", sender="", to=""))
        opened=bool(S.get("notify_open"))
        configured=bool(em.get("host") or sm.get("key"))
        rr.append(ft.Text("قوانین هشدار خودکار", size=12, color=TXT, weight=ft.FontWeight.BOLD))
        for k,label,_p in RULES:
            on=bool(S["rules"].get(k))
            rr.append(ft.Container(padding=ft.Padding(10,3,10,3),border_radius=10,
                bgcolor=SURF if on else op(0.03,W),border=ft.Border.all(1,LINE),
                content=ft.Row(rtl=True,spacing=8,controls=[
                    ft.Text(label,size=11,color=TXT if on else TXT2,expand=True),
                    ft.Switch(value=on,active_color=GREEN,scale=0.85,
                              on_change=lambda e,k=k:(S["rules"].__setitem__(k,e.control.value),
                              S.update(seen=set()),persist(),render()))])))
        rr.append(ft.Container(padding=10,border_radius=12,bgcolor=SURF,border=ft.Border.all(1,LINE),
            content=ft.Row(rtl=True,spacing=6,controls=[
                ft.Column(expand=True,spacing=0,controls=[
                    ft.Text("اعلان بیرونی (ایمیل / پیامک)",size=11,color=TXT,weight=ft.FontWeight.BOLD),
                    ft.Text("هشدارهای قیمتی به کانال‌های تنظیم‌شده هم فرستاده می‌شوند." if configured
                            else "هنوز تنظیم نشده؛ هشدار فقط داخل اپ می‌ماند.",size=8,color=TXT2)]),
                chip("تنظیم‌شده" if configured else "تنظیم‌نشده", GREEN if configured else TXT2),
                pill("تنظیمات" if not opened else "بستن", opened, BLUE,
                     lambda e:(S.update(notify_open=not opened),render()))])))
        if opened:
            def tf(hint, val, wh, key, bag, pw=False, num=False):
                return ft.TextField(hint_text=hint, value=val or "", width=wh, border_radius=10, filled=True,
                                    fill_color=SURF, border_color=LINE, text_size=11, color=TXT,
                                    password=pw, content_padding=8, hint_style=ft.TextStyle(color=TXT2),
                                    keyboard_type=ft.KeyboardType.NUMBER if num else None,
                                    on_change=lambda e, k=key, b=bag: b.__setitem__(k, e.control.value or ""))
            def save_ntf(_):
                em["port"]=str(em.get("port") or "587")
                persist()
                toast("تنظیمات اعلان ذخیره شد ✅")
            def test_ntf(_):
                if NOTIFY is None:
                    toast("ماژول اعلان بارگذاری نشد"); return
                def w():
                    res=NOTIFY.notify_all(S.get("notify") or {}, "تست اعلان BourseView",
                                          f"این یک پیام آزمایشی از BourseView است — {now_t()}")
                    if not res:
                        msg="هیچ کانالی تنظیم نشده است"
                    else:
                        msg=" • ".join(("ایمیل" if c=="email" else "پیامک")+(" ✅" if ok else " ❌ "+m[:40]) for c,ok,m in res)
                    try: toast(msg)
                    except Exception: pass
                threading.Thread(target=w,daemon=True).start()
            rr.append(ft.Container(padding=10,border_radius=12,bgcolor=op(0.05,W),border=ft.Border.all(1,LINE),
                content=ft.Column(spacing=6,controls=[
                    ft.Text("ایمیل (SMTP)", size=10, color=GOLD, weight=ft.FontWeight.BOLD),
                    ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
                        tf("سرور SMTP مثل smtp.gmail.com", em.get("host"), 170, "host", em),
                        tf("پورت", em.get("port"), 60, "port", em, num=True),
                        tf("نام کاربری", em.get("user"), 130, "user", em),
                        tf("رمز / App Password", em.get("pass"), 130, "pass", em, pw=True),
                        tf("گیرنده (کاما برای چند نفره)", em.get("to"), 210, "to", em)]),
                    ft.Text("پیامک (کاوه‌نگار / ملی‌پیامک)", size=10, color=GOLD, weight=ft.FontWeight.BOLD),
                    ft.Row(spacing=6, rtl=True, controls=[
                        pill("کاوه‌نگار", sm.get("provider")=="kavenegar", BLUE,
                             lambda e:(sm.update(provider="kavenegar"),render())),
                        pill("ملی‌پیامک", sm.get("provider")=="melipayamak", BLUE,
                             lambda e:(sm.update(provider="melipayamak"),render()))]),
                    ft.Row(spacing=5, run_spacing=5, wrap=True, rtl=True, controls=[
                        tf("API Key پنل", sm.get("key"), 150, "key", sm, pw=True),
                        tf("شماره فرستنده", sm.get("sender"), 100, "sender", sm),
                        tf("شماره گیرنده مثل 0912…", sm.get("to"), 130, "to", sm)]),
                    ft.Row(rtl=True, spacing=6, controls=[
                        pill("💾 ذخیره", True, GREEN, save_ntf),
                        pill("📨 ارسال آزمایشی", False, BLUE, test_ntf),
                        ft.Text("رمزها فقط روی همین دستگاه می‌مانند.", size=8, color=TXT2, expand=True)])])))
        rules_col.controls=rr
        al=[]
        for a in S["alerts"]:
            al.append(ft.Container(padding=10,border_radius=12,bgcolor=SURF,
                border=ft.Border.all(1,op(0.4,GREEN)),content=ft.Row(rtl=True,controls=[
                ft.Text(a["t"],size=10,color=TXT2),
                ft.Text(a["sym"],size=12,color=TXT,weight=ft.FontWeight.BOLD),
                ft.Text(a["label"],size=11,color=GREEN,expand=True)])))
        alert_lv.controls=al or [ft.Column(spacing=8,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,controls=[
            ft.Icon(_ic("NOTIFICATIONS_ACTIVE"),size=40,color=op(0.3,TXT2)),
            ft.Text("هشداری تعریف نشده است",size=13,color=TXT2),
            ft.Text("از بالا یک قانون روشن کن یا در واچ لیست 🔔 هر نماد هشدار قیمتی بگذار",
                    size=11,color=TXT2)])]
    def apply_fvol():
        try: S["fvol"]=max(0.5,float((fvol_tf.value or "2").replace("٬",".").replace(",",".")))
        except ValueError: S["fvol"]=2.0
        fvol_tf.value=str(S["fvol"]); render()
    def more_view():
        def card(title,sub,icn,col,click):
            return ft.Container(width=158,padding=11,border_radius=14,bgcolor=SURF,
                border=ft.Border.all(1,LINE),on_click=click,
                content=ft.Column(spacing=3,controls=[
                    ft.Icon(icn,size=22,color=col),
                    ft.Text(title,size=12,color=TXT,weight=ft.FontWeight.BOLD,max_lines=1),
                    ft.Text(sub,size=8,color=TXT2,max_lines=1)]))
        def go(i):
            return lambda e:(S.update(tab=i,audit=False),render())
        cards=[
         card("جستجو و نماد","جستجو و صفحهٔ نماد",_ic("SEARCH"),BLUE,go(4)),
         card("فیلتر هوشمند","سازندهٔ فیلتر بدون کد",_ic("FILTER_ALT"),BLUE,go(6)),
         card("پرتفوی","گزارش سود و زیان سهام",_ic("WORK","BUSINESS_CENTER"),GREEN,go(7)),
         card("هشدارها","قوانین و کانال اعلان",_ic("NOTIFICATIONS"),ORANGE,go(8)),
         card("اخبار و بولتن","RSS و بولتن روزانه",_ic("NEWSPAPER","ARTICLE"),GOLD,go(3)),
         card("نقشهٔ بازار","نقشهٔ چندلایه",_ic("MAP","MAP_OUTLINED"),BLUE,
              lambda e:(S.update(tab=0,map_on=True,audit=False),render())),
         card("اختیار معامله","زنجیره + یونانی‌ها",_ic("CANDLESTICK_CHART","SHOW_CHART"),GOLD,go(10)),
         card("رمز ارز","دلاری و ریالی",_ic("CURRENCY_BITCOIN","MONETIZATION_ON"),ORANGE,go(11)),
         card("صنایع","فیلتر و رتبه‌بندی صنایع",_ic("FACTORY","BUSINESS"),GREEN,go(12)),
         card("تولید و فروش","گزارش‌های کدال",_ic("ASSESSMENT","DESCRIPTION"),GOLD,go(13)),
        ]
        return ft.Column(spacing=10,controls=[
            sec_title("همهٔ بخش‌ها"),
            ft.Row(spacing=8,run_spacing=8,wrap=True,rtl=True,controls=cards),
            sec_title("ابزارها"),
            ft.Row(spacing=6,run_spacing=6,wrap=True,rtl=True,controls=[
                pill("پلن‌ها",bool(S.get("plan_open")),GOLD,lambda e:(S.update(plan_open=not S.get("plan_open")),render())),
                pill("تست اتصال 🩺",bool(S.get("diag_open")),BLUE,lambda e:(S.update(diag_open=not S.get("diag_open")),render())),
                pill("همگام‌سازی داده 📥",S["imp"],BLUE,lambda e:(S.update(imp=not S["imp"]),render())),
                pill("صحت‌سنجی مرجع",bool(S.get("audit")),GREEN,lambda e:(S.update(audit=not S.get("audit")),render())),
                pill("🔄 به‌روزرسانی",False,ORANGE,refresh)])])
    _tc={}
    def _sig(tab):
        caps=(S.get("caps") or {}).get("key")
        base=[tab,S.get("order_rev"),S.get("sel"),repr(S.get("lists")),repr(S.get("lorder")),
              repr(S.get("pins")),caps,S.get("src"),S.get("fetching"),S.get("srcerr"),
              S.get("live"),S.get("chooser"),S.get("mtf"),S.get("audit"),len(S["stocks"])]
        if tab==0:
            base+=[S.get("cat"),S.get("map_on"),S.get("map_layer"),len(S.get("ph") or {})]
        elif tab==1:
            base+=[repr(S.get("chart")),len(S.get("ph") or {}),len(S.get("adjust_ev") or {}),
                   repr(S.get("recent"))]
        elif tab==2:
            g=S.get("gold") or {}
            base+=[g.get("_ts"),S.get("gold_busy"),S.get("gold_err"),repr(S.get("gold_scn")),
                   repr(S.get("gold_form")),S.get("gold_fund_mode"),S.get("pg_rev"),id(g)]
        elif tab==3:
            base+=[S.get("news_busy"),S.get("news_err"),len(S.get("news") or []),
                   S.get("news_ts"),S.get("news_mode")]
        elif tab==4:
            base+=[S.get("q2"),S.get("grp"),repr(S.get("recent")),S.get("pkbusy")]
        elif tab==5:
            base+=[S.get("lactive"),S.get("sort"),S.get("desc"),S.get("wl_new"),S.get("wl_edit"),
                   S.get("wl_add"),S.get("wl_q"),S.get("edit_name"),S.get("pkbusy"),
                   S.get("pa_sym"),S.get("pa_op"),S.get("pa_auto"),repr(S.get("notes"))]
        elif tab==6:
            base+=[repr(S.get("filters")),S.get("price"),S.get("fvol"),repr(S.get("fconds")),
                   S.get("fcomb"),S.get("ff"),S.get("fo"),S.get("fv"),S.get("f_ind"),
                   repr(S.get("saved_filters"))]
        elif tab==7:
            base+=[repr(S.get("pf_form")),S.get("pf_sym"),S.get("pf_rev")]
        elif tab==8:
            base+=[repr(S.get("rules")),len(S["alerts"]),repr(S.get("notify_open")),
                   repr(S.get("notify"))]
        elif tab==9:
            base+=[S.get("plan_open"),S.get("diag_open"),S.get("imp"),S.get("diag_busy"),
                   repr(S.get("diag_res"))]
        elif tab==10:
            base+=[S.get("opt_busy"),id(S.get("opt")),S.get("opt_ua"),S.get("opt_exp"),
                   S.get("opt_err")]
        elif tab==11:
            base+=[id(S.get("coins")),S.get("coin_sel"),S.get("coin_rial"),
                   repr(S.get("coin_hist"))[:3000],S.get("usd_irt")]
        elif tab==12:
            base+=[S.get("ind_sel")]
        elif tab==13:
            base+=[S.get("ps_sym"),repr(S.get("codal")),repr(S.get("codal_busy"))]
        return hash(tuple(str(x) for x in base))
    def _render():
        sync_order()
        ms,mc=market()
        market_pill.content=ft.Row(spacing=5,controls=[
            ft.Container(width=7,height=7,border_radius=99,bgcolor=mc),
            ft.Text(f"{ms} • {WD[datetime.now(TZT).weekday()]} {now_t()}",size=10,color=TXT2)])
        if S["fetching"]: src_lbl,src_col="…در حال دریافت",BLUE
        elif S["src"]=="live" and S["srcerr"]: src_lbl,src_col="TSETMC ⚠ آفلاین",RED
        elif S["src"]=="live": src_lbl,src_col="TSETMC ⛓",BLUE
        else: src_lbl,src_col="منبع: نمونه/مرجع",GOLD
        sl=dict(SORTS)[S["sort"]]
        tools_row.controls=[
            pill(src_lbl,S["src"]=="live",src_col,toggle_src,"تغییر منبع داده"),
            pill("● زنده" if S["live"] else "○ زنده",S["live"],GREEN,toggle_live)]
        wl_chips.controls=[pill(f"{name} ({fa(len(L))})",S["lactive"]==name,ORANGE,
            lambda e,n=name:(S.update(lactive=n,sel=None),render()))
            for name,L in S["lists"].items()]+[
            pill("＋ لیست",S["newlist"],BLUE,
                 lambda e:(S.update(newlist=not S["newlist"]),render()))]
        chb=[]
        cs=S["chooser"]
        if cs:
            for nm in S["lorder"]:
                L=S["lists"].get(nm,[])
                inc=cs in L
                chb.append(ft.Row(rtl=True,spacing=6,controls=[
                    ft.Container(content=ft.Icon(IC_CHECKC if inc else IC_ADDC,
                        size=18,color=GREEN if inc else TXT2),padding=4,
                        on_click=lambda e,nm=nm,sym=cs:toggle_in_list(sym,nm)),
                    ft.Text(("📌 " if nm in S["pins"] else "")+nm,size=12,color=TXT,expand=True),
                    ft.Text(fa(len(L))+f" / {fa((S.get('caps') or {}).get('symbols', 300))}",size=10,color=TXT2)]))
        chb.append(ft.Container(padding=8,border_radius=10,bgcolor=SURF,
            border=ft.Border.all(1,LINE),
            on_click=lambda e:(S.update(chooser=None),open_sheet("wl_new")),
            content=ft.Row(rtl=True,controls=[
                ft.Icon(IC_ADDC,size=16,color=TXT2),
                ft.Text("افزودن به دیده‌بان جدید",size=12,color=TXT,expand=True)])))
        ch_box.controls=chb
        fb=[]
        if S["imp"]: fb.append(imp_form)
        if adv:
            if S.get("plan_open"):
                _ps=adv.plan_sheet()
                if _ps.visible: fb.append(_ps)
            if S.get("diag_open"):
                _dg=adv.diag_sheet()
                if _dg.visible: fb.append(_dg)
        forms_box.visible=bool(fb)
        forms_box.controls=fb
        if S["wl_new"]:
            e2=name_err((nc_tf.value or "").strip())
            nc_err.value=e2 or ""; nc_err.visible=bool(e2)
        _tab=S["tab"]; _sgv=_sig(_tab); _hit=_tc.get(_tab)
        if _hit and _hit[0]==_sgv and not S["audit"]:
            scr=_hit[1]
        elif S["audit"]:
            scr=ft.ListView(expand=True,spacing=8,padding=ft.Padding(8,8,8,6),controls=[
                ft.Row(rtl=True,controls=[pill("→ بازگشت",False,TXT2,lambda e:(S.update(audit=False),render()))]),
                audit_panel()])
        elif _tab==0:
            market_build()
            scr=ft.Column(expand=True,spacing=8,controls=[tools_row,
                adv.map_bar() if adv else ft.Container(),
                adv.map_view() if (adv and S.get("map_on")) else mkt_lv])
        elif S["tab"]==1:
            scr=ft.Column(expand=True,spacing=8,controls=[adv.chart_tab()])
        elif S["tab"]==2:
            scr=ft.Column(expand=True,spacing=8,controls=[adv.gold_tab()])
        elif S["tab"]==3:
            scr=ft.Column(expand=True,spacing=8,controls=[adv.news_view()])
        elif _tab==4:
            search_build()
            has_res=bool(S["q2"].strip()) or bool(S["grp"])
            scr=ft.Column(expand=True,spacing=8,controls=[
                ft.Container(padding=10,border_radius=999,bgcolor=SURF,
                    border=ft.Border.all(1,LINE),content=search2),
                pill("⛓ همگام‌سازی از TSETMC / مرورگر",S["imp"],BLUE,
                     lambda e:(S.update(imp=not S["imp"]),render()))]
                + ([pill("✕ بازگشت به صنایع",True,ORANGE,
                     lambda e:(S.update(grp=None,q2=""),
                               search2.__setattr__("value",""),render())),
                    sec_title(f"نتایج: {S['grp'] or S['q2']}"),search_lv] if has_res else
                   [recent_row,sec_title("صنایع منتخب"),ind_grid]))
        elif _tab==5:
            sync_order()
            def hcell(label,key):
                act=S["sort"]==key
                return ft.Container(padding=4,
                    on_click=lambda e,key=key:(S.update(
                        sort=key,desc=(not S["desc"]) if act else True),render()),
                    content=ft.Row(spacing=3,controls=[
                        ft.Text(label,size=10,color=TXT if act else TXT2,
                                weight=ft.FontWeight.BOLD),
                        ft.Text("▼" if (act and S["desc"]) else ("▲" if act else ""),
                                size=8,color=ORANGE)]))
            hdr=ft.Container(padding=10,bgcolor=op(0.06,W),border=BB,
                content=ft.Row(rtl=True,controls=[
                    ft.Text("نماد",size=10,color=TXT2,weight=ft.FontWeight.BOLD),
                    hcell("حجم","vol"),
                    hcell("آخرین / پایانی","chg"),
                    ft.Text("عرضه/تقاضا",size=10,color=TXT2)]))
            pb=[(s.get("buy_pc") or s["power"]*40000) for s in wl_filtered() if s["price"]]
            power=ft.Container(padding=10,border_radius=12,bgcolor=SURF,
                border=ft.Border.all(1,LINE),content=ft.Row(rtl=True,controls=[
                ft.Text("قدرت خرید",size=11,color=TXT2,expand=True),
                ft.Text(money(sum(pb)/len(pb))+" ریال" if pb else "—",size=12,
                        color=GREEN,weight=ft.FontWeight.BOLD)]))
            chips=[]
            for nm in S["lorder"]:
                chips.append(pill(("📌 " if nm in S["pins"] else "")+nm,
                    S["lactive"]==nm,ORANGE if nm in S["pins"] else BLUE,
                    lambda e,nm=nm:(S.update(lactive=nm,sel=None),render())))
            chips.append(ft.Container(content=ft.Icon(IC_ADDC,size=18,color=TXT2),
                padding=6,border_radius=10,bgcolor=SURF,border=ft.Border.all(1,LINE),
                on_click=lambda e:open_sheet("wl_new"),tooltip="دیده‌بان جدید"))
            chips.append(ft.Container(content=ft.Icon(IC_EDIT,size=18,color=TXT2),
                padding=6,border_radius=10,bgcolor=SURF,border=ft.Border.all(1,LINE),
                on_click=lambda e:open_sheet("wl_edit"),tooltip="ویرایش دیده‌بان‌ها"))
            chips.append(ft.Container(content=ft.Icon(IC.SEARCH,size=18,color=TXT2),
                padding=6,border_radius=10,bgcolor=SURF,border=ft.Border.all(1,LINE),
                on_click=lambda e:open_sheet("wl_add"),tooltip="افزودن نماد به دیده‌بان"))
            wrows=[watch_row(s) for s in wl_filtered()]
            if wrows:
                body=[hdr]+wrows
            else:
                body=[ft.Container(padding=28,border_radius=16,bgcolor=SURF,
                    border=ft.Border.all(1,LINE),
                    content=ft.Column(spacing=10,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,controls=[
                        ft.Icon(IC.STAR_BORDER,size=36,color=op(0.4,TXT2)),
                        ft.Text("نمادی در این دیده‌بان نیست",size=13,color=TXT2),
                        ft.Text("برای افزودن نماد از دکمه زیر استفاده کنید",size=11,color=TXT2),
                        pill("＋ افزودن نماد",True,GREEN,
                             lambda e:open_sheet("wl_add"))]))]
            watch_lv.controls=body
            wl_add.content.controls[0].value=f"افزودن نماد به دیده‌بان «{S['lactive']}»"
            qq=(S["wl_q"] or "").strip().lower()
            src=[x for x in S["stocks"] if x["price"] and is_main(x)]
            if qq: src=[x for x in src if qq in (x["sym"]+x["name"]).lower()]
            def grp_of(x):
                if x["sym"].endswith("ح"): return "حق تقدم"
                g=GRP.get(x["sym"],"سایر")
                return "صندوق/اوراق" if "صندوق" in g else "سهام"
            cur=set(S["lists"].get(S["lactive"],[]))
            pk_rows=[]
            if S.get("pkbusy"):
                pk_rows.append(ft.Row(alignment=ft.MainAxisAlignment.CENTER,
                    controls=[ft.ProgressRing(width=22,height=22)]))
            for g in ("سهام","حق تقدم","صندوق/اوراق"):
                items=[x for x in src if grp_of(x)==g][: (60 if qq else 12)]
                if not items: continue
                pk_rows.append(ft.Container(padding=4,bgcolor=op(0.06,W),
                    content=ft.Text(g,size=11,color=TXT2,weight=ft.FontWeight.BOLD)))
                for x in items:
                    inc=x["sym"] in cur
                    pk_rows.append(ft.Container(padding=6,border_radius=10,bgcolor=SURF,
                        border=ft.Border.all(1,LINE),
                        content=ft.Row(rtl=True,controls=[
                            ft.Container(content=ft.Icon(
                                IC_CHECKC if inc else IC_ADDC,
                                size=18,color=GREEN if inc else TXT2),padding=4,
                                on_click=lambda e,x=x:toggle_in_list(x["sym"],S["lactive"])),
                            ft.Column(expand=True,spacing=0,controls=[
                                ft.Text(x["sym"],size=12,color=TXT,weight=ft.FontWeight.BOLD),
                                ft.Text(x["name"],size=9,color=TXT2,max_lines=1)]),
                            ft.Text(money(x["price"]),size=11,color=TXT)])))
            pk_list.controls=pk_rows or [ft.Text("نتیجه‌ای نیست",size=11,color=TXT2)]
            ed=[]
            for nm in S["lorder"]:
                if S["edit_name"]==nm:
                    rtf=ft.TextField(value=nm,border_radius=8,filled=True,fill_color=SURF,
                        border_color=LINE,text_size=12,color=TXT,expand=True,content_padding=8)
                    ed.append(ft.Row(rtl=True,spacing=6,controls=[rtf,
                        ft.Container(content=ft.Icon(IC.CHECK,size=16,color=GREEN),padding=4,
                            on_click=lambda e,nm=nm,rtf=rtf:rename_list(nm,rtf.value)),
                        ft.Container(content=ft.Icon(IC.CLOSE,size=16,color=RED),padding=4,
                            on_click=lambda e:(S.update(edit_name=None),render()))]))
                else:
                    ed.append(ft.Row(rtl=True,spacing=4,controls=[
                        ft.Container(content=ft.Icon(IC_MENU,size=16,color=op(0.5,TXT2)),padding=4),
                        ft.Text(("📌 " if nm in S["pins"] else "")+nm,size=12,color=TXT,expand=True),
                        ft.Container(content=ft.Icon(IC_EDIT,size=16,color=BLUE),padding=4,
                            on_click=lambda e,nm=nm:(S.update(edit_name=nm),render())),
                        ft.Container(content=ft.Icon(IC_PIN,size=16,
                            color=GOLD if nm in S["pins"] else TXT2),padding=4,
                            on_click=lambda e,nm=nm:toggle_pin(nm)),
                        ft.Container(content=ft.Icon(IC_UP,size=14,color=TXT2),padding=3,
                            on_click=lambda e,nm=nm:move_list(nm,-1)),
                        ft.Container(content=ft.Icon(IC_DOWN,size=14,color=TXT2),padding=3,
                            on_click=lambda e,nm=nm:move_list(nm,1)),
                        ft.Container(content=ft.Icon(IC.DELETE_OUTLINE,size=16,color=RED),padding=4,
                            on_click=lambda e,nm=nm:delete_list(nm))]))
            wl_edit_box.controls=ed
            wl_create.visible=S["wl_new"]; wl_edit.visible=S["wl_edit"]
            wl_add.visible=S["wl_add"]; wl_chooser.visible=bool(S["chooser"])
            sheets=[c for c,v in ((wl_create,S["wl_new"]),(wl_edit,S["wl_edit"]),
                                    (wl_add,S["wl_add"]),(wl_chooser,bool(S["chooser"]))) if v]
            scr=ft.Column(expand=True,spacing=8,controls=[
                ft.Row(rtl=True,vertical_alignment=ft.CrossAxisAlignment.CENTER,controls=[
                    ft.Row(spacing=6,run_spacing=6,wrap=True,expand=True,rtl=True,controls=chips)])]
                +sheets+[watch_lv,power,footer])
        elif _tab==6:
            filter_build()
            scr=filter_lv
        elif S["tab"]==7:
            scr=ft.Column(expand=True,spacing=8,controls=[adv.portfolio_view()])
        elif _tab==8:
            alert_build()
            scr=ft.Column(expand=True,spacing=8,controls=[rules_col,
                ft.Container(height=1,bgcolor=LINE),alert_lv])
        elif _tab==9:
            scr=ft.ListView(expand=True,spacing=10,padding=ft.Padding(2,2,2,6),controls=[more_view()])
        elif S["tab"] in (10,11,12,13):
            backrow=ft.Row(rtl=True,controls=[pill("→ بازگشت به منو",False,TXT2,
                lambda e:(S.update(tab=9),render()))])
            body=(adv.option_view() if S["tab"]==10 else adv.crypto_view() if S["tab"]==11
                  else adv.industry_view() if S["tab"]==12 else adv.prodsale_view())
            if isinstance(body,ft.ListView):
                body.controls=[backrow]+list(body.controls); scr=body
            else:
                scr=ft.ListView(expand=True,spacing=8,padding=ft.Padding(2,2,2,6),controls=[backrow]+list(body))
        else:
            alert_build()
            scr=ft.Column(expand=True,spacing=8,controls=[rules_col,
                ft.Container(height=1,bgcolor=LINE),alert_lv])
        if not (_hit and _hit[0]==_sgv and not S["audit"]):
            _tc[_tab]=(_sgv,scr)
        if S["chooser"] and _tab!=5:
            scr=ft.Column(expand=True,spacing=8,controls=[wl_chooser,scr])
        if content.content is not scr:
            content.content=scr
        build_nav()
        if S["src"]=="live":
            lt=fa(time.strftime("%H:%M",time.localtime(S["lastf"]))) if S["lastf"] else "—"
            footer.text=(f"منبع: TSETMC/واردات • {fa(len(S['stocks']))} نماد • دریافت {lt}"
                         + f" • تاریخچهٔ واقعی: {fa(len(S.get('ph',{})))} نماد"
                         + (f" • ⚠ {S['srcerr']}" if S["srcerr"] else ""))
        else:
            footer.text="سبز=مرجع تأییدشده • کهربایی=نمونه • نسخهٔ ۴٫۰"
        if S["toast"]:
            tr=[ft.Text(S["toast"],size=12,color=TXT,expand=True)]
            if S["undo"]: tr.append(pill("↩ بازگردانی",True,GOLD,lambda e:do_undo()))
            toast_box.content=ft.Row(rtl=True,controls=tr)
            toast_box.visible=True; toast_box.opacity=1
        else:
            toast_box.opacity=0; toast_box.visible=False
        page.update()
    def ensure_hist(sym):
        if TS is None: return
        st=next((x for x in S["stocks"] if x["sym"]==sym),None)
        if not st or not st.get("code") or (S.get("ph") or {}).get(sym): return
        busy=S.setdefault("hb",set())
        if sym in busy: return
        busy.add(sym)
        def w():
            try:
                h=TS.fetch_history(st["code"])
                if h:
                    S.setdefault("ph",{})[sym]=h[-400:]
                    S["order_rev"]=S.get("order_rev",0)+1
                    try: TS.PH.write_text(json.dumps(S["ph"],ensure_ascii=False))
                    except Exception: pass
                    render()
            except Exception: pass
            finally:
                busy.discard(sym)
        threading.Thread(target=w,daemon=True).start()
    _MAIN_THREAD=threading.current_thread()
    try:
        _LOOP=asyncio.get_running_loop()
    except Exception:
        _LOOP=None
    _rlk=threading.RLock(); _pending=[False]
    def _render_safe():
        try:
            _render()
        except Exception as ex:
            import traceback
            tb=traceback.format_exc()
            try:
                Path("data/crash.log").write_text(tb,encoding="utf-8")
            except Exception: pass
            content.content=ft.ListView(padding=10,spacing=8,controls=[
                ft.Text("⚠ خطای رندر — جزئیات کامل در data/crash.log",size=12,color=RED,
                        weight=ft.FontWeight.BOLD),
                ft.Text(str(ex),size=11,color=RED),
                ft.Text(tb[-1800:],size=9,color=TXT2)])
            try: build_nav()
            except Exception: pass
            try: page.update()
            except Exception: pass
    def _later():
        with _rlk:
            if not _pending[0]: return
            _pending[0]=False
        _render_safe()
    def render():
        if threading.current_thread() is _MAIN_THREAD or _LOOP is None:
            with _rlk: _pending[0]=False
            _render_safe()
            return
        # از تردهای پس‌زمینه: چند درخواست پشت سر هم به یک رندر تبدیل می‌شود
        with _rlk:
            if _pending[0]: return
            _pending[0]=True
        try:
            _LOOP.call_soon_threadsafe(lambda: _LOOP.call_later(0.12,_later))
        except Exception:
            _later()
    adv=None
    if ADV:
        try:
            adv=ADV.Advanced(dict(S=S,page=page,render=render,toast=toast,persist=persist,
                TS=TS,RF=RF,fa=fa,money=money,dec=dec,op=op,pill=pill,chip=chip,
                sec_title=sec_title,stat=stat,_ic=_ic,IC=IC,BB=BB,SURF=SURF,LINE=LINE,
                TXT=TXT,TXT2=TXT2,GREEN=GREEN,ORANGE=ORANGE,RED=RED,GOLD=GOLD,BLUE=BLUE,W=W,
                chg=chg,is_main=is_main,ratio=ratio,real_ret=real_ret,GRP=GRP,
                INDUSTRIES=INDUSTRIES,ensure_hist=ensure_hist,refresh_crypto=refresh_crypto))
        except Exception as _ex:
            Path("data/crash.log").write_text("adv init: "+repr(_ex),encoding="utf-8")
            adv=None
    logo=ft.Container(width=34,height=34,border_radius=10,
        gradient=ft.LinearGradient(begin=ft.Alignment(-1,-1),end=ft.Alignment(1,1),
            colors=[ORANGE,GOLD,GREEN]),
        shadow=[ft.BoxShadow(blur_radius=12,color=op(0.28,ORANGE),offset=ft.Offset(0,4))],
        alignment=ft.Alignment(0,0),
        content=ft.Text("ب",size=17,color="#0A111F",weight=ft.FontWeight.BOLD))
    def ib(icon,tip,click,color=TXT2):
        return ft.Container(content=ft.Icon(icon,size=19,color=color),padding=9,
            border_radius=11,bgcolor=SURF,border=ft.Border.all(1,LINE),
            on_click=click,tooltip=tip)
    header=ft.Column(spacing=6,controls=[
        ft.Row(rtl=True,spacing=8,controls=[logo,
            ft.Column(expand=True,spacing=0,controls=[
                ft.Text("BourseView",size=16,color=TXT,weight=ft.FontWeight.BOLD,max_lines=1),
                ft.Text("نسخهٔ پلاتینیوم • تحلیل‌گر بورس تهران",size=9,color=TXT2,max_lines=1)]),
            ib(IC.REFRESH,"به‌روزرسانی",refresh,ORANGE),
            ib(_ic("TUNE","SETTINGS"),"منو و ابزارها",
               lambda e:(S.update(tab=9,audit=False),render()),BLUE)]),
        ft.Row(rtl=True,spacing=6,controls=[market_pill]+([adv.plan_chip()] if adv else []))])
    inner=ft.Column(expand=True,spacing=8,
        controls=[header,forms_box,content,toast_box,nav])
    root=ft.Container(expand=True,padding=ft.Padding(12,10,12,4),
        gradient=ft.LinearGradient(begin=ft.Alignment(-1,-1),end=ft.Alignment(1,1),
            colors=[BG,BG2,BG]),
        content=ft.Row(expand=True,alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[ft.Container(expand=True,content=inner)]))
    page.add(root)
    try:
        S["histp"]=json.loads(TS.HIST.read_text())
    except Exception: pass
    try:
        S["ph"]=json.loads(TS.PH.read_text())
    except Exception: pass
    threading.Thread(target=hist_job,daemon=True).start()
    threading.Thread(target=_crypto,daemon=True).start()
    try:
        _cr,_cts=TS.cached()
        if _cr:
            apply_rows(_cr); S["lastf"]=_cts; S["src"]="live"
    except Exception: pass
    threading.Thread(target=lambda: do_fetch(silent=True),daemon=True).start()
    def _retry_loop():
        while True:
            time.sleep(45)
            try:
                if S["src"]!="live": do_fetch(silent=True)
                elif not S.get("ph") and TS:
                    threading.Thread(target=hist_job,daemon=True).start()
            except Exception: pass
    threading.Thread(target=_retry_loop,daemon=True).start()
    render()
ft.run(main, view=ft.AppView.WEB_BROWSER, host=os.environ.get("BV_HOST", "0.0.0.0"),
       port=int(os.environ.get("BV_PORT", "8551")), no_cdn=True)
