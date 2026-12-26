"""Headless paper bot, run by GitHub Actions. Paper only: no broker, no real orders.

It applies the same rule as the dashboard button, but only when bot.json says enabled.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dashboard as D  # noqa: E402
import market  # noqa: E402
import server as S  # noqa: E402


def write_status(data):
    with open(os.path.join(HERE, "bot_status.json"), "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def main():
    with open(os.path.join(HERE, "bot.json")) as f:
        enabled = bool(json.load(f).get("enabled"))
    stamp = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    if not enabled:
        print("bot is off, nothing to do")
        return
    if not market.in_bot_window():
        print("outside the trading window (30 min before open to 30 min after close), nothing to do")
        return
    result = D.apply_all()
    orders = len(result["trades"])
    S.record_equity(D.state()["total"])
    write_status({"last_run": stamp, "orders": orders, "note": "ok"})
    print(f"{stamp}: {orders} orders")


if __name__ == "__main__":
    main()
