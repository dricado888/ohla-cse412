"""Small helpers shared by the routes and templates."""
from decimal import Decimal
from functools import wraps

from flask import flash, redirect, session, url_for

DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]

VENDOR_TYPES = {
    "food_truck": "Food truck", "cart": "Cart", "stall": "Stall",
    "stand": "Stand", "pop_up": "Pop-up",
}
MARKET_TYPES = {"farmers_market": "Farmers market", "flea_market": "Flea market", "event": "Event"}
PAYMENT_METHODS = {"card": "Card", "tap": "Tap to pay", "p2p": "Venmo / Zelle", "cash": "Cash"}

# order status flow: what "next step" means for each status
NEXT_STATUS = {"placed": "preparing", "preparing": "ready", "ready": "picked_up"}
NEXT_LABEL = {"placed": "Start preparing", "preparing": "Mark ready", "ready": "Mark picked up"}


def qty(value):
    """60.00 -> 60, 2.50 -> 2.5 (like trim_scale in SQL)."""
    if value is None:
        return ""
    d = Decimal(value).normalize()
    return f"{d:f}"


def t12(t):
    """09:00 -> 9:00 AM"""
    return t.strftime("%I:%M %p").lstrip("0") if t else ""


def t12s(t):
    """Short time for opening hours: 09:00 -> 9 AM, 07:30 -> 7:30 AM"""
    if not t:
        return ""
    return (t.strftime("%I %p") if t.minute == 0 else t.strftime("%I:%M %p")).lstrip("0")


def day_range(days):
    """[1, 2, 3, 4, 5] -> 'Mon to Fri', [0, 6] -> 'Sat and Sun', [6] -> 'Sat' (weeks start on Monday)"""
    days = sorted(days, key=lambda d: (d - 1) % 7)
    pos = [(d - 1) % 7 for d in days]
    names = [DAYS[d][:3] for d in days]
    if len(days) > 2 and pos == list(range(pos[0], pos[-1] + 1)):
        return f"{names[0]} to {names[-1]}"
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def weekly_hours(rows):
    """Group operating_hours rows that share the same times:
    'Mon to Fri, 11 AM to 3 PM'."""
    groups = {}
    for r in rows:
        groups.setdefault((r["open_time"], r["close_time"]), []).append(r["day_of_week"])
    return [f"{day_range(sorted(days))}, {t12s(o)} to {t12s(c)}"
            for (o, c), days in sorted(groups.items(), key=lambda g: min((d - 1) % 7 for d in g[1]))]


def market_hours(m):
    """When a market runs: weekly on the start date's weekday, or every day of a dated event."""
    times = f"{t12s(m['m_open'])} to {t12s(m['m_close'])}"
    if m["m_end"] is None:
        return f"{DAYS[(m['m_start'].weekday() + 1) % 7]}s, {times}"
    start, end = m["m_start"], m["m_end"]
    if start == end:
        return f"{start.strftime('%b')} {start.day}, {times}"
    to = f"{end.day}" if start.month == end.month else f"{end.strftime('%b')} {end.day}"
    return f"{start.strftime('%b')} {start.day} to {to}, {times}"


def open_status(s):
    """('open' or 'closed', text) for one row of the location status query in customer.py."""
    if s is None:
        return "closed", "No set hours"
    now = s["now_la"]
    if s["open_until"]:
        return "open", f"Open now, until {t12s(s['open_until'].time())}"
    nxt = s["next_open"]
    if nxt:
        days = (nxt.date() - now.date()).days
        day_name = DAYS[(nxt.weekday() + 1) % 7]
        when = ("today" if days == 0 else "tomorrow" if days == 1
                else f"next {day_name}" if days == 7 else day_name)
        return "closed", f"Closed now, opens {when} at {t12s(nxt.time())}"
    if s["m_end"] and s["m_end"] < now.date():
        return "closed", f"Closed, the market ended {s['m_end'].strftime('%b')} {s['m_end'].day}"
    if s["m_start"] and s["m_start"] > now.date():
        return "closed", f"Closed, the market starts {s['m_start'].strftime('%b')} {s['m_start'].day}"
    return "closed", "No set hours"


def dt(d):
    """2026-10-02 12:30 -> Oct 2, 12:30 PM"""
    return f"{d.strftime('%b')} {d.day}, {t12(d)}" if d else ""


def money(value):
    return f"${Decimal(value or 0):,.2f}"


def stock_label(quantity, visibility):
    """How a customer sees stock, following the listing's visibility."""
    if quantity is None or Decimal(quantity) <= 0:
        return "Sold out"
    if visibility == "exact":
        return f"{qty(quantity)} left"
    if visibility == "approximate":
        return "Only a few left" if Decimal(quantity) < 10 else "In stock"
    return ""  # hidden: show nothing


def to_decimal(text):
    """Parse a form number; returns None if it isn't one."""
    try:
        return Decimal(str(text).strip())
    except Exception:
        return None


def login_required(mode):
    """Only lets the request through when signed in and in the given mode."""
    def wrap(view):
        @wraps(view)
        def inner(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if session.get("mode") != mode:
                flash(f"Switch to the {mode} view to open that page.", "error")
                return redirect(url_for("home"))
            return view(*args, **kwargs)
        return inner
    return wrap
