"""Writes docs/data.json: the read-only snapshot the static viewer (docs/index.html) shows.

Run by GitHub Actions after the bot. Contains only fake-money portfolio data.
No secrets, no order controls.
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dashboard as D  # noqa: E402


def read_csv(name):
    path = os.path.join(HERE, name)
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main():
    st = D.state()
    trades = read_csv("trades.csv")[-50:]
    equity = read_csv("equity.csv")[-400:]
    try:
        with open(os.path.join(HERE, "bot_status.json")) as f:
            bot_status = json.load(f)
    except (OSError, ValueError):
        bot_status = {}
    try:
        with open(os.path.join(HERE, "bot.json")) as f:
            enabled = bool(json.load(f).get("enabled"))
    except (OSError, ValueError):
        enabled = False

    out = {
        "fetched": st["fetched"],
        "cash": round(st["cash"], 2),
        "total": round(st["total"], 2),
        "start": st["start"],
        "return_pct": round(st["return_pct"], 2),
        "rows": [
            {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()}
            for r in st["rows"]
        ],
        "trades": trades,
        "equity": equity,
        "bot": {"enabled": enabled, **bot_status},
    }
    os.makedirs(os.path.join(HERE, "docs"), exist_ok=True)
    with open(os.path.join(HERE, "docs", "data.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"snapshot: total {out['total']:.2f}, {len(out['rows'])} rows")


if __name__ == "__main__":
    main()
