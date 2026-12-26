"""Paper-trading simulation with fake money. No broker, no real orders.

Commands:
  python3 paper.py init                 start with 10,000 fake dollars
  python3 paper.py rebalance            move the fake portfolio to targets.csv
  python3 paper.py status               show holdings and value at current prices
"""
import csv
import json
import math
import os
import sys
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
PORTFOLIO = os.path.join(HERE, "portfolio.csv")
TARGETS = os.path.join(HERE, "targets.csv")
TRADES = os.path.join(HERE, "trades.csv")
START_CASH = 10000.0


def price(ticker):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=1d&interval=1d"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.load(r)
    return float(data["chart"]["result"][0]["meta"]["regularMarketPrice"])


def read_portfolio():
    with open(PORTFOLIO, newline="") as f:
        rows = {r["ticker"]: float(r["shares"]) for r in csv.DictReader(f)}
    return rows


def write_portfolio(holdings):
    with open(PORTFOLIO, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ticker", "shares"])
        for t, s in holdings.items():
            w.writerow([t, round(s, 6)])


def log_trade(ticker, action, shares, px, cash_after):
    new = not os.path.exists(TRADES)
    with open(TRADES, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "ticker", "action", "shares", "price", "value", "cash_after"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), ticker, action,
                    shares, f"{px:.2f}", f"{shares * px:.2f}", f"{cash_after:.2f}"])


def init():
    if os.path.exists(PORTFOLIO):
        sys.exit("portfolio.csv exists. Delete it first if you want to restart.")
    write_portfolio({"CASH": START_CASH})
    print(f"Started with {START_CASH:,.2f} fake dollars.")


def rebalance():
    holdings = read_portfolio()
    cash = holdings.pop("CASH", 0.0)
    with open(TARGETS, newline="") as f:
        targets = [(r["ticker"], float(r["weight"])) for r in csv.DictReader(f)]
    total_w = sum(w for _, w in targets)
    prices = {t: price(t) for t, _ in targets}
    for t in holdings:
        if t not in prices:
            prices[t] = price(t)
    value = cash + sum(holdings[t] * prices[t] for t in holdings)
    goal = {t: math.floor(value * (w / total_w) / prices[t]) for t, w in targets}

    # Sells first, so the cash is there for the buys.
    for t in list(holdings):
        want = goal.get(t, 0)
        have = holdings[t]
        if have > want:
            sell = have - want
            cash += sell * prices[t]
            holdings[t] = want
            log_trade(t, "SELL", sell, prices[t], cash)
    for t, want in goal.items():
        have = holdings.get(t, 0)
        if want > have:
            buy = min(want - have, math.floor(cash / prices[t]))
            if buy > 0:
                cash -= buy * prices[t]
                holdings[t] = have + buy
                log_trade(t, "BUY", buy, prices[t], cash)
    holdings = {t: s for t, s in holdings.items() if s > 0}
    holdings["CASH"] = cash
    write_portfolio(holdings)
    print(f"Rebalanced. Value before: {value:,.2f}. Cash left: {cash:,.2f}.")


def status():
    holdings = read_portfolio()
    cash = holdings.pop("CASH", 0.0)
    total = cash
    print(f"{'ticker':8}{'shares':>10}{'price':>12}{'value':>14}")
    for t, s in holdings.items():
        px = price(t)
        total += s * px
        print(f"{t:8}{s:>10.2f}{px:>12.2f}{s * px:>14.2f}")
    print(f"{'CASH':8}{'':>10}{'':>12}{cash:>14.2f}")
    print(f"Total: {total:,.2f}  ({(total / START_CASH - 1) * 100:+.2f} % vs start)")


if __name__ == "__main__":
    cmds = {"init": init, "rebalance": rebalance, "status": status}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    cmds[sys.argv[1]]()
