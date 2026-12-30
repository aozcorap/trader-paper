"""Headless paper bot, run by GitHub Actions. Paper only: no broker, no real orders.

It applies the same rule as the dashboard button, but only when bot.json says enabled.
"""
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dashboard as D  # noqa: E402
import market  # noqa: E402
import server as S  # noqa: E402


def write_status(data):
    with open(os.path.join(HERE, "bot_status.json"), "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def notify(trade, avg_before):
    """Push one order to the ntfy topic (phone app). Skipped if NTFY_TOPIC is not set.
    A sell also gets its realized P&L against the average cost held before this run."""
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        return
    verb = "Kauf" if trade["action"] == "BUY" else "Verkauf"
    body = f"{trade['shares']:g}x {trade['ticker']} zu {trade['price']:.2f} $ (Spielgeld)"
    if trade["action"] == "SELL" and avg_before:
        realized = trade["shares"] * (trade["price"] - avg_before)
        pct = (trade["price"] / avg_before - 1) * 100
        body += f"\nRealisiert: {realized:+.2f} $ ({pct:+.1f} %) gegen Einstand {avg_before:.2f} $"
    req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=body.encode("utf-8"),
                                 headers={"Title": f"Paper-Depot: {verb}", "Tags": "chart_with_upwards_trend"})
    try:
        urllib.request.urlopen(req, timeout=10).read()
    except Exception as e:  # a failed push must not stop the bot
        print(f"notification failed: {e}")


def main():
    with open(os.path.join(HERE, "bot.json")) as f:
        enabled = bool(json.load(f).get("enabled"))
    stamp = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    if not enabled:
        print("bot is off, nothing to do")
        return
    if not market.in_bot_window():
        print("outside the trading window (15 min before open to 15 min after close), nothing to do")
        return
    book = S.cost_basis()  # average cost before this run's orders
    result = D.apply_all()
    orders = len(result["trades"])
    for t in result["trades"]:
        notify(t, book.get(t["ticker"], {}).get("avg", 0.0))
    S.record_equity(D.state()["total"])
    write_status({"last_run": stamp, "orders": orders, "note": "ok"})
    print(f"{stamp}: {orders} orders")


if __name__ == "__main__":
    main()
