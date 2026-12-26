"""Writes docs/data.json: the read-only snapshot the GitHub Pages dashboard (docs/index.html) reads.

Run by GitHub Actions after the bot. Same data as the local /api/state and /api/bot,
plus the trade log. Fake-money data only: no secrets, no order controls.
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import server as S  # noqa: E402


def read_csv(name):
    path = os.path.join(HERE, name)
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main():
    state = S.state_with_equity()
    tickers = sorted({r["ticker"] for r in state["rows"]})
    try:
        # Diagnose empty news: try one feed directly and print any error.
        import urllib.parse, urllib.request
        q = urllib.parse.urlencode({"s": tickers[0], "region": "US", "lang": "en-US"})
        req = urllib.request.Request(f"https://feeds.finance.yahoo.com/rss/2.0/headline?{q}", headers=S.UA)
        with urllib.request.urlopen(req, timeout=20) as r:
            print("news feed status", r.status, len(r.read()), "bytes")
        news = S.news(tickers)
        print("news items", len(news))
    except Exception as e:  # news must not break the snapshot
        print(f"news failed: {e}")
        news = []
    out = {
        "state": state,
        "bot": S.bot_info(),
        "trades": read_csv("trades.csv")[-200:],
        "news": news,
    }
    os.makedirs(os.path.join(HERE, "docs"), exist_ok=True)
    with open(os.path.join(HERE, "docs", "data.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=str)
        f.write("\n")
    print(f"snapshot: total {state['total']:.2f}, {len(state['rows'])} rows")


if __name__ == "__main__":
    main()
