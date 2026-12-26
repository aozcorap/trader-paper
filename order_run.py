"""One manual action from the GitHub Pages dashboard, run by .github/workflows/order.yml.

Same logic as the local server: buy/sell one ticker, apply all rule suggestions, or switch the bot.
Paper only (fake money).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dashboard as D  # noqa: E402

action = os.environ.get("ACTION", "")
if action in ("buy", "sell"):
    res = D.trade(os.environ["TICKER"], "BUY" if action == "buy" else "SELL", float(os.environ["SHARES"]))
    print("trade:", res)
elif action == "apply":
    res = D.apply_all()
    print("apply:", len(res["trades"]), "orders")
elif action == "bot":
    enabled = os.environ.get("ENABLED", "false") == "true"
    with open(os.path.join(HERE, "bot.json"), "w") as f:
        json.dump({"enabled": enabled}, f)
        f.write("\n")
    print("bot enabled:", enabled)
else:
    sys.exit(f"unknown action: {action!r}")
