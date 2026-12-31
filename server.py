"""Trading dashboard server for the fake-money portfolio. Listens on 127.0.0.1 only.

  python3 server.py          then open http://127.0.0.1:8765
"""
import csv
import email.utils
import json
import os
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dashboard as D  # noqa: E402
import market  # noqa: E402
import paper as P  # noqa: E402

PORT = 8765
STARTED = time.time()
LAST_PING = [0.0]  # last heartbeat from an open dashboard window
EQUITY = os.path.join(HERE, "equity.csv")
UA = {"User-Agent": "Mozilla/5.0"}
_cache = {}
_pool = ThreadPoolExecutor(max_workers=8)


def cached(key, seconds, fn):
    now = time.time()
    hit = _cache.get(key)
    if hit and now - hit[0] < seconds:
        return hit[1]
    val = fn()
    _cache[key] = (now, val)
    return val


def yahoo_chart(ticker, rng="5d", interval="1d"):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
           f"?range={rng}&interval={interval}")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        res = json.load(r)["chart"]["result"][0]
    return res


def quote(ticker):
    def fetch():
        meta = yahoo_chart(ticker, "5d", "1d")["meta"]
        px = float(meta["regularMarketPrice"])
        prev = float(meta.get("chartPreviousClose") or meta.get("previousClose") or px)
        return {"ticker": ticker, "price": px, "prev": prev,
                "change": px - prev, "change_pct": (px / prev - 1) * 100 if prev else 0.0}
    return cached(("q", ticker), 60, fetch)


def quotes_for(tickers):
    out = []
    for q in _pool.map(lambda t: _safe(quote, t), tickers):
        if q:
            out.append(q)
    return out


def _safe(fn, *args):
    try:
        return fn(*args)
    except Exception:
        return None


RANGES = {"1m": ("1mo", "1d"), "6m": ("6mo", "1d"), "1y": ("1y", "1d"), "5y": ("5y", "1wk")}


def history(ticker, key):
    rng, interval = RANGES.get(key, RANGES["6m"])

    def fetch():
        res = yahoo_chart(ticker, rng, interval)
        ts = res.get("timestamp", [])
        closes = res["indicators"]["quote"][0].get("close", [])
        pts = [{"t": t, "c": c} for t, c in zip(ts, closes) if c is not None]
        return {"ticker": ticker, "range": key, "points": pts}
    return cached(("h", ticker, key), 300, fetch)


def news(tickers):
    # One feed per ticker, so every item knows which stock it belongs to.
    def ticker_news(t):
        def fetch():
            q = urllib.parse.urlencode({"s": t, "region": "US", "lang": "en-US"})
            req = urllib.request.Request(f"https://feeds.finance.yahoo.com/rss/2.0/headline?{q}", headers=UA)
            with urllib.request.urlopen(req, timeout=20) as r:
                root = ET.fromstring(r.read())
            return [{"ticker": t, "title": it.findtext("title", ""), "link": it.findtext("link", ""),
                     "date": it.findtext("pubDate", "")} for it in root.iter("item")][:8]
        return cached(("n1", t), 300, fetch)

    items = []
    for got in _pool.map(lambda t: _safe(ticker_news, t) or [], tickers):
        items.extend(got)

    def when(i):
        try:
            return email.utils.parsedate_to_datetime(i["date"]).timestamp()
        except Exception:
            return 0.0
    items.sort(key=when, reverse=True)
    # One article often appears in several ticker feeds: show it once, with all its tickers.
    merged = {}
    for it in items:
        key = " ".join(it["title"].lower().split())
        if key in merged:
            if it["ticker"] not in merged[key]["tickers"]:
                merged[key]["tickers"].append(it["ticker"])
        else:
            merged[key] = {"tickers": [it["ticker"]], "title": it["title"], "link": it["link"], "date": it["date"]}
    return list(merged.values())[:150]


def equity_points():
    if not os.path.exists(EQUITY):
        return []
    with open(EQUITY, newline="") as f:
        return [{"t": r["time"], "v": float(r["total"])} for r in csv.DictReader(f)]


MAX_EQUITY_POINTS = 500


def record_equity(total):
    pts = equity_points()
    now = time.strftime("%Y-%m-%d %H:%M")
    if pts and pts[-1]["t"][:15] == now[:15]:
        return
    # Keep only the newest MAX_EQUITY_POINTS rows.
    rows = [(p["t"], f"{p['v']:.2f}") for p in pts[-(MAX_EQUITY_POINTS - 1):]]
    rows.append((now, f"{total:.2f}"))
    with open(EQUITY, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time", "total"])
        w.writerows(rows)


def cost_basis():
    """Average-cost book from trades.csv: avg cost per open share and realized P&L per ticker."""
    book = {}
    if not os.path.exists(P.TRADES):
        return book
    with open(P.TRADES, newline="") as f:
        for r in csv.DictReader(f):
            b = book.setdefault(r["ticker"], {"shares": 0.0, "avg": 0.0, "realized": 0.0})
            n, px = float(r["shares"]), float(r["price"])
            if r["action"] == "BUY":
                b["avg"] = (b["shares"] * b["avg"] + n * px) / (b["shares"] + n)
                b["shares"] += n
            else:
                b["realized"] += n * (px - b["avg"])
                b["shares"] -= n
    return book


def trade_history():
    """Every order from trades.csv, newest first. SELL rows carry the realized P&L of that sale (average cost)."""
    out, avg, shares = [], {}, {}
    if not os.path.exists(P.TRADES):
        return out
    with open(P.TRADES, newline="") as f:
        for r in csv.DictReader(f):
            t, n, px = r["ticker"], float(r["shares"]), float(r["price"])
            row = {"time": r["time"], "ticker": t, "action": r["action"], "shares": n,
                   "price": px, "value": float(r["value"]), "cost": None, "realized": None}
            if r["action"] == "BUY":
                held = shares.get(t, 0.0)
                avg[t] = (held * avg.get(t, 0.0) + n * px) / (held + n)
                shares[t] = held + n
            else:
                row["cost"] = avg.get(t, 0.0)
                row["realized"] = n * (px - row["cost"])
                shares[t] = shares.get(t, 0.0) - n
            out.append(row)
    return out[::-1]


def state_with_equity():
    s = D.state()
    s["trades"] = trade_history()
    s["market"] = market.status()
    s["equity"] = equity_points()
    s["quotes"] = {q["ticker"]: q for q in quotes_for(sorted({r["ticker"] for r in s["rows"]}))}
    book = cost_basis()
    unreal = realized = invested = 0.0
    for r in s["rows"]:
        b = book.get(r["ticker"], {"avg": 0.0, "realized": 0.0})
        r["avg_cost"] = b["avg"] if r["shares"] else 0.0
        r["pnl"] = r["shares"] * (r["price"] - b["avg"]) if r["shares"] else 0.0
        r["pnl_pct"] = (r["price"] / b["avg"] - 1) * 100 if r["shares"] and b["avg"] else 0.0
        unreal += r["pnl"]
        invested += r["shares"] * b["avg"]
        realized += b["realized"]
    s["pnl_unrealized"] = unreal
    s["pnl_realized"] = realized
    s["invested_cost"] = invested
    return s


# Cloud mode: GitHub Actions runs the bot (bot_run.py) on a schedule. This server shows the
# state, sends manual orders and switches bot.json. Every change is committed and pushed.
LOCK = threading.Lock()
BOT_FILE = os.path.join(HERE, "bot.json")
STATUS_FILE = os.path.join(HERE, "bot_status.json")
SYNC_FILES = ("portfolio.csv", "trades.csv", "bot.json")


def read_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def bot_info():
    cfg = read_json(BOT_FILE, {})
    st = read_json(STATUS_FILE, {})
    return {"enabled": bool(cfg.get("enabled")), "last_run": st.get("last_run"),
            "orders": st.get("orders"), "note": st.get("note"), "window": market.in_bot_window()}


def git(*args):
    return subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True, timeout=120)


def sync_push(message):
    """Commit manual changes, rebase on the bot's latest commits, push. Caller holds LOCK."""
    files = [f for f in SYNC_FILES if os.path.exists(os.path.join(HERE, f))]
    if files:
        git("add", *files)
    if git("diff", "--cached", "--quiet").returncode == 0:
        return "nichts zu speichern"
    git("commit", "-m", message)
    if git("pull", "--rebase").returncode != 0:
        git("rebase", "--abort")
        return "Konflikt beim Abgleich, bitte im Repo prüfen"
    if git("push").returncode != 0:
        return "Push fehlgeschlagen"
    return "im Repo gespeichert"


def pull_loop():
    while True:
        with LOCK:
            if git("pull", "--rebase", "--autostash").returncode != 0:
                git("rebase", "--abort")
        time.sleep(60)


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj))

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(url.query)
        try:
            if url.path == "/":
                with open(os.path.join(HERE, "ui.html"), "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            if url.path == "/api/state":
                return self._json(200, state_with_equity())
            if url.path == "/api/history":
                return self._json(200, history(qs["ticker"][0], qs.get("range", ["6m"])[0]))
            if url.path == "/api/news":
                tickers = [t for t in qs.get("tickers", [""])[0].split(",") if t]
                return self._json(200, {"items": news(tickers) if tickers else []})
            if url.path == "/api/ping":
                LAST_PING[0] = time.time()
                return self._json(200, {"ok": True})
            if url.path == "/api/bot":
                return self._json(200, bot_info())
            if url.path == "/api/watch":
                return self._json(200, {"quotes": quotes_for(sorted(D.read_targets().keys()))})
            self._send(404, "not found", "text/plain")
        except Exception as e:
            self._json(500, {"error": str(e)})

    def do_POST(self):
        if self.path == "/api/bye":
            # Sent when the dashboard window closes. The Dock app's server stops at once.
            self._json(200, {"ok": True})
            if os.environ.get("PD_WATCHDOG"):
                threading.Timer(0.5, lambda: os._exit(0)).start()
            return
        try:
            if self.path == "/api/trade":
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                with LOCK:
                    res = D.trade(body["ticker"], body["action"], float(body["shares"]))
                    res["sync"] = sync_push(f"manual: {body['action']} {body['shares']} {body['ticker']}")
                return self._json(200, res)
            if self.path == "/api/apply":
                with LOCK:
                    res = D.apply_all()
                    res["sync"] = sync_push("manual: apply suggestions")
                return self._json(200, res)
            if self.path == "/api/bot":
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                with LOCK:
                    with open(BOT_FILE, "w") as f:
                        json.dump({"enabled": bool(body.get("enabled"))}, f)
                        f.write("\n")
                    sync = sync_push("manual: bot " + ("on" if body.get("enabled") else "off"))
                return self._json(200, {**bot_info(), "sync": sync})
            self._send(404, "not found", "text/plain")
        except Exception as e:
            self._json(400, {"ok": False, "error": str(e)})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"Dashboard: http://127.0.0.1:{PORT}  (Strg+C beendet)")
    threading.Thread(target=pull_loop, daemon=True).start()
    if os.environ.get("PD_WATCHDOG"):
        # Started by the Dock app: stop when no dashboard window has sent a heartbeat for a while.
        idle_limit = int(os.environ.get("PD_IDLE_SECONDS", "60"))
        def watchdog():
            last = time.time()
            while True:
                time.sleep(10)
                # A big jump means the Mac was asleep: give the window a fresh grace period.
                if time.time() - last > 30:
                    LAST_PING[0] = time.time()
                last = time.time()
                if time.time() - max(LAST_PING[0], STARTED) > idle_limit:
                    print("no dashboard window open, stopping")
                    os._exit(0)
        threading.Thread(target=watchdog, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
