"""Start- und Stopp-Meldung (ntfy), wenn sich das Handelsfenster öffnet oder schließt.

Der Zustand steht in window_state.txt ("open" oder "closed"). Gesendet wird nur beim Wechsel.
Der Zustand wird erst gespeichert, wenn die Meldung angekommen ist. Schlägt sie fehl,
versucht der nächste Lauf sie erneut.
"""
import datetime as dt
import os
import pathlib
import time
import urllib.request
from zoneinfo import ZoneInfo

import market

STATE = pathlib.Path("window_state.txt")
BERLIN = ZoneInfo("Europe/Berlin")
WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


def next_window_start(now):
    for k in range(0, 10):
        d = now.date() + dt.timedelta(days=k)
        s = market.session(d)
        if s and s[0] - market.MARGIN > now:
            return s[0] - market.MARGIN
    return None


def decide(now, was):
    """Return (new_state, title, body, tags) if the window changed, otherwise None."""
    s = market.session(now.date())
    is_open = market.in_bot_window(now)
    state = "open" if is_open else "closed"
    if state == was:
        return None
    if is_open:
        end = (s[1] + market.MARGIN).astimezone(BERLIN)
        return (state, "Paper-Depot: Bot gestartet",
                f"Handelsfenster offen bis {end:%H:%M} Uhr deutsch "
                f"({(s[1] + market.MARGIN):%H:%M} New York). "
                "Der Bot prüft die Regeln alle 10 Minuten.", "arrow_forward")
    start = next_window_start(now)
    local = start.astimezone(BERLIN)
    return (state, "Paper-Depot: Bot gestoppt",
            "Handelsfenster geschlossen. Nächster Start "
            f"{WEEKDAYS[local.weekday()]} {local:%H:%M} Uhr deutsch "
            f"({start.astimezone(market.NY):%H:%M} New York).", "stop_sign")


def send(title, body, tags):
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        print("NTFY_TOPIC not set, no message sent")
        return False
    for attempt in range(6):
        req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=body.encode("utf-8"),
                                     headers={"Title": title, "Tags": tags})
        try:
            urllib.request.urlopen(req, timeout=20).read()
            return True
        except Exception as e:
            print(f"notification attempt {attempt + 1} failed: {e}")
            time.sleep(60)
    return False


def main():
    was = STATE.read_text().strip() if STATE.exists() else "closed"
    result = decide(dt.datetime.now(market.NY), was)
    if result is None:
        print(f"window unchanged ({was})")
        return
    state, title, body, tags = result
    print(f"window changed {was} -> {state}: {title}")
    if send(title, body, tags):
        STATE.write_text(state + "\n")
    else:
        print("message not delivered, state kept so the next run retries")


if __name__ == "__main__":
    main()
