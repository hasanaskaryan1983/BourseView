# کانال‌های اعلان بیرونی: ایمیل (SMTP) و پیامک (کاوه‌نگار / ملی‌پیامک)
# تنظیمات از اپ گرفته می‌شود؛ هیچ کلید یا رمزی در کد نیست.
import smtplib
import ssl
from email.message import EmailMessage
import httpx


def send_email(cfg, subject, body):
    """ارسال ایمیل با SMTP. cfg: host, port, user, pass, to (چند نشانی با کاما).
    خروجی: (ok, message)."""
    host = (cfg.get("host") or "").strip()
    to = [x.strip() for x in (cfg.get("to") or "").replace(";", ",").split(",") if x.strip()]
    user = (cfg.get("user") or "").strip()
    pwd = cfg.get("pass") or ""
    try:
        port = int(cfg.get("port") or 587)
    except Exception:
        port = 587
    if not host or not to:
        return False, "تنظیمات ایمیل ناقص است (سرور و گیرنده لازم است)"
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = user or "bourseview@localhost"
    msg["To"] = ", ".join(to)
    msg.set_content(body)
    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=15, context=ssl.create_default_context()) as s:
                if user:
                    s.login(user, pwd)
                s.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=15) as s:
                s.ehlo()
                try:
                    s.starttls(context=ssl.create_default_context())
                    s.ehlo()
                except Exception:
                    pass  # سرور بدون TLS (مثلاً SMTP داخلی)
                if user:
                    s.login(user, pwd)
                s.send_message(msg)
        return True, "ایمیل ارسال شد"
    except Exception as e:
        return False, "خطای ایمیل: " + type(e).__name__ + ": " + str(e)[:70]


def send_sms(cfg, text):
    """ارسال پیامک با پنل کاوه‌نگار (پیش‌فرض) یا ملی‌پیامک. cfg: provider, key, sender, to.
    خروجی: (ok, message)."""
    prov = (cfg.get("provider") or "kavenegar").strip().lower()
    key = (cfg.get("key") or "").strip()
    to = (cfg.get("to") or "").strip()
    sender = (cfg.get("sender") or "").strip()
    if not key or not to:
        return False, "تنظیمات پیامک ناقص است (کلید پنل و شماره گیرنده لازم است)"
    try:
        if prov == "melipayamak":
            r = httpx.post("https://console.melipayamak.com/api/send/simple/" + key,
                           json=dict(from_=sender, to=to, text=text), timeout=15)
        else:
            r = httpx.get("https://api.kavenegar.com/v1/" + key + "/sms/send.json",
                          params=dict(receptor=to, message=text, sender=sender), timeout=15)
        if r.status_code >= 400:
            return False, f"خطای پیامک: HTTP {r.status_code} " + (r.text or "")[:60]
        try:
            j = r.json()
            if isinstance(j, dict) and j.get("return") and str(j["return"].get("status")) not in ("200", "1"):
                return False, "خطای پنل پیامک: " + str(j["return"].get("message") or j["return"].get("status"))[:70]
        except Exception:
            pass
        return True, "پیامک ارسال شد"
    except Exception as e:
        return False, "خطای پیامک: " + type(e).__name__ + ": " + str(e)[:70]


def notify_all(cfg, subject, body):
    """ارسال به کانال‌هایی که کاربر انتخاب کرده است.
    کلیدها: use_email (پیش‌فرض روشن اگر ایمیل تنظیم باشد)، use_sms (پیش‌فرض روشن اگر پیامک تنظیم باشد).
    خروجی: list[(channel, ok, message)]"""
    out = []
    cfg = cfg or {}
    em = cfg.get("email") or {}
    sm = cfg.get("sms") or {}
    want_email = em.get("use", cfg.get("use_email", True))
    want_sms = sm.get("use", cfg.get("use_sms", True))
    if want_email and em.get("host"):
        ok, m = send_email(em, subject, body)
        out.append(("email", ok, m))
    if want_sms and sm.get("key"):
        ok, m = send_sms(sm, subject + "\n" + body)
        out.append(("sms", ok, m))
    return out
