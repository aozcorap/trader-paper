"""Local dashboard for the fake-money portfolio. Listens on 127.0.0.1 only.

  python3 dashboard.py          then open http://127.0.0.1:8765
"""
import csv
import json
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paper as P  # noqa: E402

PORT = 8765
CACHE_SECONDS = 60
_price_cache = {}


def cached_price(ticker):
    now = time.time()
    hit = _price_cache.get(ticker)
    if hit and now - hit[0] < CACHE_SECONDS:
        return hit[1]
    px = P.price(ticker)
    _price_cache[ticker] = (now, px)
    return px


def read_targets():
    with open(P.TARGETS, newline="") as f:
        return {r["ticker"]: float(r["weight"]) for r in csv.DictReader(f)}


def state():
    holdings = P.read_portfolio()
    cash = holdings.pop("CASH", 0.0)
    targets = read_targets()
    tickers = sorted(set(targets) | set(holdings))
    # Fetch in parallel: 30 sequential Yahoo calls took about 15 seconds.
    with ThreadPoolExecutor(max_workers=8) as pool:
        prices = dict(zip(tickers, pool.map(cached_price, tickers)))
    total = cash + sum(holdings.get(t, 0.0) * prices[t] for t in tickers)
    total_w = sum(targets.values()) or 1.0
    rows = []
    for t in tickers:
        px = prices[t]
        shares = holdings.get(t, 0.0)
        # Same rule as paper.py rebalance: share of total value per target weight.
        goal = math.floor(total * (targets.get(t, 0.0) / total_w) / px) if t in targets else 0
        delta = goal - int(shares)
        rows.append({
            "ticker": t,
            "shares": shares,
            "price": px,
            "value": shares * px,
            "actual_pct": shares * px / total * 100 if total else 0,
            "target_pct": targets.get(t, 0.0) / total_w * 100,
            "suggest_action": "BUY" if delta > 0 else "SELL" if delta < 0 else "",
            "suggest_shares": abs(delta),
        })
    return {
        "cash": cash,
        "total": total,
        "start": P.START_CASH,
        "return_pct": (total / P.START_CASH - 1) * 100,
        "rows": rows,
        "fetched": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def trade(ticker, action, shares):
    ticker = ticker.upper().strip()
    if action not in ("BUY", "SELL"):
        raise ValueError("action must be BUY or SELL")
    if shares <= 0 or shares != int(shares):
        raise ValueError("shares must be a whole number above zero")
    shares = int(shares)
    holdings = P.read_portfolio()
    cash = holdings.pop("CASH", 0.0)
    px = P.price(ticker)
    have = holdings.get(ticker, 0.0)
    if action == "BUY":
        cost = shares * px
        if cost > cash:
            raise ValueError(f"nicht genug Bargeld: {shares} x {px:.2f} = {cost:.2f}, Bargeld {cash:.2f}")
        cash -= cost
        holdings[ticker] = have + shares
    else:
        if shares > have:
            raise ValueError(f"du hältst nur {have:g} {ticker}")
        cash += shares * px
        holdings[ticker] = have - shares
        if holdings[ticker] == 0:
            del holdings[ticker]
    holdings["CASH"] = cash
    P.write_portfolio(holdings)
    P.log_trade(ticker, action, shares, px, cash)
    return {"ok": True, "ticker": ticker, "action": action, "shares": shares, "price": px, "cash": cash}


def apply_all():
    """Apply every rule suggestion: all sells first, then all buys, capped by cash."""
    done = []
    s = state()
    for r in s["rows"]:
        if r["suggest_action"] == "SELL" and r["suggest_shares"] > 0:
            done.append(trade(r["ticker"], "SELL", r["suggest_shares"]))
    s = state()
    for r in s["rows"]:
        if r["suggest_action"] == "BUY" and r["suggest_shares"] > 0:
            affordable = math.floor(s["cash"] / r["price"])
            n = min(r["suggest_shares"], affordable)
            if n > 0:
                done.append(trade(r["ticker"], "BUY", n))
                s["cash"] -= n * r["price"]
    return {"ok": True, "trades": done}


PAGE = """<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Paper-Depot</title>
<style>
  :root{--bg:#f5f6f8;--card:#fff;--ink:#16181d;--muted:#6b7280;--line:#e5e7eb;
        --green:#0f7b4b;--red:#b42318;--blue:#1d4ed8}
  *{box-sizing:border-box}
  body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
       background:var(--bg);color:var(--ink);font-size:14px}
  header{display:flex;justify-content:space-between;align-items:center;gap:16px;
         padding:20px 28px;background:var(--card);border-bottom:1px solid var(--line)}
  h1{font-size:18px;margin:0;font-weight:600}
  .tag{display:inline-block;margin-left:8px;padding:2px 8px;border-radius:999px;
       background:#eef2ff;color:var(--blue);font-size:12px;font-weight:500}
  .meta{color:var(--muted);font-size:12px;margin-top:4px}
  main{padding:24px 28px;max-width:1100px}
  .cards{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-bottom:20px}
  .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px}
  .label{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.04em}
  .value{font-size:24px;font-weight:600;margin-top:6px;font-variant-numeric:tabular-nums}
  .panel{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
  .panel-head{display:flex;justify-content:space-between;align-items:center;padding:14px 18px;
              border-bottom:1px solid var(--line)}
  .panel-head h2{font-size:14px;margin:0;font-weight:600}
  table{width:100%;border-collapse:collapse}
  th,td{padding:10px 14px;text-align:right;border-bottom:1px solid var(--line);
        font-variant-numeric:tabular-nums;white-space:nowrap}
  th{font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);font-weight:500;
     background:#fafbfc}
  th:first-child,td:first-child{text-align:left}
  tr:last-child td{border-bottom:none}
  .ticker{font-weight:600}
  .pill{display:inline-block;padding:2px 8px;border-radius:6px;font-size:12px;font-weight:500}
  .pill.buy{background:#e8f6ef;color:var(--green)} .pill.sell{background:#fdecea;color:var(--red)}
  .pill.none{color:var(--muted)}
  input{width:64px;padding:5px 6px;border:1px solid var(--line);border-radius:6px;font:inherit;text-align:right}
  button{font:inherit;font-size:13px;padding:6px 12px;border-radius:8px;border:1px solid var(--line);
         background:#fff;cursor:pointer;margin-left:4px}
  button:hover{background:#f3f4f6}
  button.primary{background:var(--ink);color:#fff;border-color:var(--ink);padding:8px 16px}
  button.primary:hover{background:#2b2f38}
  .buy-btn{color:var(--green)} .sell-btn{color:var(--red)}
  .msg{margin-top:14px;font-size:13px;color:var(--muted);min-height:18px}
  .pos{color:var(--green)} .neg{color:var(--red)}
  .note{margin-top:16px;color:var(--muted);font-size:12px;line-height:1.5}
  @media(max-width:760px){.cards{grid-template-columns:1fr}}
</style></head><body>
<header>
  <div>
    <h1>Paper-Depot <span class="tag">Spielgeld</span></h1>
    <div class="meta" id="meta">lädt…</div>
  </div>
  <button class="primary" onclick="applyAll()">Alle Vorschläge übernehmen</button>
</header>
<main>
  <div class="cards">
    <div class="card"><div class="label">Gesamtwert</div><div class="value" id="total">–</div></div>
    <div class="card"><div class="label">Bargeld</div><div class="value" id="cash">–</div></div>
    <div class="card"><div class="label">Rendite seit Start</div><div class="value" id="ret">–</div></div>
  </div>
  <div class="panel">
    <div class="panel-head"><h2>Positionen und Regelvorschläge</h2><span class="meta">Ziel = Gewicht aus targets.csv</span></div>
    <table>
      <thead><tr><th>Ticker</th><th>Stück</th><th>Kurs</th><th>Wert</th><th>Anteil</th><th>Ziel</th><th>Vorschlag</th><th>Eigene Order</th></tr></thead>
      <tbody id="rows"></tbody>
    </table>
  </div>
  <div class="msg" id="msg"></div>
  <div class="note">Simulation mit Spielgeld. Es gibt keine Verbindung zu einem Broker und keine echten Orders.
    Die Vorschläge sind eine Rechenregel auf die Zielgewichte, keine Anlageempfehlung.</div>
</main>
<script>
const fmt = n => n.toLocaleString('de-DE',{minimumFractionDigits:2,maximumFractionDigits:2});
const fmt0 = n => n.toLocaleString('de-DE');
let last = null;

async function load(){
  const s = await (await fetch('/api/state')).json();
  if (s.error) { document.getElementById('meta').textContent = 'Fehler: '+s.error; return; }
  last = s;
  document.getElementById('total').textContent = fmt(s.total)+' $';
  document.getElementById('cash').textContent = fmt(s.cash)+' $';
  const ret = document.getElementById('ret');
  ret.textContent = (s.return_pct>=0?'+':'')+s.return_pct.toFixed(2)+' %';
  ret.className = 'value '+(s.return_pct>=0?'pos':'neg');
  document.getElementById('meta').textContent = 'Kurse vom '+s.fetched+' (Yahoo Finance, max. 1 Min. alt)';
  const tb = document.getElementById('rows'); tb.innerHTML = '';
  if (!s.rows.length) {
    tb.innerHTML = '<tr><td colspan="8" style="text-align:left;color:var(--muted)">Keine Positionen. Alles liegt als Bargeld.</td></tr>';
  }
  for (const row of s.rows){
    const tr = document.createElement('tr');
    const sug = row.suggest_action
      ? `<span class="pill ${row.suggest_action==='BUY'?'buy':'sell'}">${row.suggest_action==='BUY'?'Kaufen':'Verkaufen'} ${fmt0(row.suggest_shares)}</span>`
      : '<span class="pill none">–</span>';
    tr.innerHTML = `<td class="ticker">${row.ticker}</td><td>${fmt0(row.shares)}</td><td>${fmt(row.price)}</td>
      <td>${fmt(row.value)}</td><td>${row.actual_pct.toFixed(1)} %</td><td>${row.target_pct.toFixed(1)} %</td>
      <td>${sug}</td>
      <td><input type="number" min="1" step="1" value="1" id="q-${row.ticker}">
        <button class="buy-btn" onclick="order('${row.ticker}','BUY')">Kaufen</button>
        <button class="sell-btn" onclick="order('${row.ticker}','SELL')">Verkaufen</button></td>`;
    tb.appendChild(tr);
  }
}

function say(text){ document.getElementById('msg').textContent = text; }

async function order(ticker, action){
  const shares = Number(document.getElementById('q-'+ticker).value);
  const j = await (await fetch('/api/trade',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({ticker,action,shares})})).json();
  say(j.ok ? `Simuliert: ${action==='BUY'?'Kauf':'Verkauf'} ${shares} ${ticker} zu ${fmt(j.price)} $`
           : 'Fehler: '+j.error);
  load();
}

async function applyAll(){
  const n = last ? last.rows.filter(r => r.suggest_action).length : 0;
  if (!n) { say('Keine Vorschläge offen.'); return; }
  if (!confirm(`${n} Vorschläge ausführen? Zuerst alle Verkäufe, dann alle Käufe (im Spielgeld).`)) return;
  const j = await (await fetch('/api/apply',{method:'POST'})).json();
  say(j.ok ? `${j.trades.length} simulierte Orders ausgeführt.` : 'Fehler: '+j.error);
  load();
}

load(); setInterval(load, 60000);
</script></body></html>
"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif self.path == "/api/state":
            try:
                self._send(200, json.dumps(state()), "application/json")
            except Exception as e:
                self._send(500, json.dumps({"error": str(e)}), "application/json")
        else:
            self._send(404, "not found", "text/plain")

    def do_POST(self):
        try:
            if self.path == "/api/trade":
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                result = trade(body["ticker"], body["action"], float(body["shares"]))
            elif self.path == "/api/apply":
                result = apply_all()
            else:
                return self._send(404, "not found", "text/plain")
            self._send(200, json.dumps(result), "application/json")
        except Exception as e:
            self._send(400, json.dumps({"ok": False, "error": str(e)}), "application/json")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"Dashboard: http://127.0.0.1:{PORT}  (Strg+C beendet)")
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
