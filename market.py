"""US stock market hours (NYSE regular session) and the bot's trading window.

The bot trades only from 15 minutes before the open to 15 minutes after the close,
on trading days. Holidays and early closes are listed below; extend the lists each year.
"""
import datetime as dt
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
OPEN = dt.time(9, 30)
CLOSE = dt.time(16, 59)  # Vorgabe des Nutzers; reguläres NYSE-Ende wäre 16:00
MARGIN = dt.timedelta(minutes=15)

# NYSE full-day closures (observed dates).
HOLIDAYS = {
    2026: {"2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25",
           "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25"},
    2027: {"2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
           "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"},
}
# Early closes at 13:00 New York time.
EARLY_CLOSE = {"2026-11-27", "2026-12-24"}


def is_trading_day(d):
    return d.weekday() < 5 and d.isoformat() not in HOLIDAYS.get(d.year, set())


def session(d):
    """(open, close) as New York datetimes for a trading day, otherwise None."""
    if not is_trading_day(d):
        return None
    close = dt.time(13, 0) if d.isoformat() in EARLY_CLOSE else CLOSE
    return dt.datetime.combine(d, OPEN, NY), dt.datetime.combine(d, close, NY)


def status(now=None):
    """Is the market open right now, and when is the next open or close."""
    now = now or dt.datetime.now(NY)
    for k in range(0, 10):
        s = session(now.date() + dt.timedelta(days=k))
        if not s:
            continue
        opens, closes = s
        if now < opens:
            return {"open": False, "next": "open", "at": opens.isoformat()}
        if now < closes:
            return {"open": True, "next": "close", "at": closes.isoformat()}
    return {"open": False, "next": None, "at": None}


def in_bot_window(now=None):
    """True from 15 minutes before the open until 15 minutes after the close."""
    now = now or dt.datetime.now(NY)
    s = session(now.date())
    if not s:
        return False
    opens, closes = s
    return opens - MARGIN <= now <= closes + MARGIN


def seconds_until_next_window(now=None, max_seconds=18000):
    """How long a sleeping chain link should wait: 9 min inside the window,
    otherwise the time until the next window opens (capped at 5 h per link)."""
    now = now or dt.datetime.now(NY)
    if in_bot_window(now):
        return 540
    for k in range(0, 10):
        d = now.date() + dt.timedelta(days=k)
        s = session(d)
        if not s:
            continue
        start = s[0] - MARGIN
        if start > now:
            return min(int((start - now).total_seconds()), max_seconds)
    return max_seconds
