# بارگذاری plans.json و بررسی سقف‌های پلن (پایه/نقره‌ای/طلایی/پلاتینیوم + ۳ روز هدیه)
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "plans.json").read_text(encoding="utf-8"))
PLANS = CFG["plans"]
TRIAL_DAYS = CFG.get("trial_days", 3)
TRIAL_PLAN = CFG.get("trial_plan", "gold")
ORDER = ["free", "silver", "gold", "platinum"]


def raw_caps(key):
    return dict(PLANS.get(key) or PLANS["free"])


def effective(key, trial_start=None, now=None):
    """پلن مؤثر: اگر trial_start داده شده و هنوز داخل ۳ روز اول باشیم، پلن هدیه."""
    now = now or datetime.now(timezone.utc)
    if trial_start:
        try:
            left = TRIAL_DAYS - (now - trial_start).total_seconds() / 86400.0
        except Exception:
            left = 0
        if left > 0:
            caps = raw_caps(TRIAL_PLAN)
            caps["trial_left_days"] = int(left) + 1
            caps["trial"] = True
            caps["key"] = TRIAL_PLAN
            return caps
    caps = raw_caps(key if key in PLANS else "free")
    caps["trial_left_days"] = 0
    caps["trial"] = False
    caps["key"] = key if key in PLANS else "free"
    return caps


def allowed(caps, feature):
    if caps is None:
        return False
    if feature in ("lists", "symbols", "alerts", "multichart", "replay", "save_analyses"):
        return caps.get(feature, 0)
    return bool(caps.get(feature))


def fmt_price(n):
    try:
        return f"{int(n):,}"
    except Exception:
        return str(n)
