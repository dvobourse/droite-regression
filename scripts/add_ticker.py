"""Ajoute UNE valeur : tickers.csv + historique (sbf120.json) + score qualité (quality.json). Lancé par le workflow « Ajouter une valeur »."""
import csv, json, os, re, sys, datetime as dt
import yfinance as yf
from quality import compute, LABELS

t = os.environ.get("TICKER", "").strip().upper()
name = re.sub(r'[",\r\n]', "", os.environ.get("NAME", "")).strip()[:60] or t
if not re.fullmatch(r"[A-Z0-9][A-Z0-9.\-=^]{0,14}", t):
    sys.exit(f"::error::Ticker invalide : {t!r}")

tk = yf.Ticker(t)
h = tk.history(period="max", interval="1wk", auto_adjust=False)
if h is None or len(h) < 52:
    sys.exit(f"::error::{t} : moins de 52 semaines d'historique chez Yahoo (ticker incorrect ou trop récent)")
col = "Adj Close" if "Adj Close" in h else "Close"
h = h[[col]].dropna(); h = h[h[col] > 0]
h = h[h.index >= h.index[-1] - dt.timedelta(days=25 * 365)]
days = [int(i.tz_localize(None).timestamp() // 86400) if i.tzinfo else int(i.timestamp() // 86400) for i in h.index]
entry = {"n": name, "d": days, "p": [round(float(v), 4) for v in h[col]]}

def load(path, default):
    try: return json.load(open(path, encoding="utf-8"))
    except Exception: return default

today = dt.date.today().isoformat()
P = load("data/sbf120.json", {"updated": today, "source": "Yahoo Finance (Adj Close, hebdo)", "failed": [], "stocks": {}})
P["stocks"][t] = entry; P["failed"] = [x for x in P.get("failed", []) if x != t]
json.dump(P, open("data/sbf120.json", "w", encoding="utf-8"), separators=(",", ":"))

try:
    info = {}
    try: info = tk.info
    except Exception: pass
    res = compute(tk.financials, tk.balance_sheet, tk.cashflow, info)
    Q = load("data/quality.json", {"updated": today, "source": "Yahoo Finance (états annuels)", "labels": LABELS, "failed": [], "q": {}})
    Q["q"][t] = res; Q["failed"] = [x for x in Q.get("failed", []) if x != t]
    json.dump(Q, open("data/quality.json", "w", encoding="utf-8"), separators=(",", ":"))
    print("qualité :", res["s"], "/", res["of"])
except Exception as e:
    print("qualité non calculée :", e)

txt = open("data/tickers.csv", encoding="utf-8").read() if os.path.exists("data/tickers.csv") else "ticker,name\n"
if t not in [r["ticker"].strip().upper() for r in csv.DictReader(txt.splitlines())]:
    if not txt.endswith("\n"): txt += "\n"
    open("data/tickers.csv", "w", encoding="utf-8").write(txt + f"{t},{name}\n")
print(f"OK {t} ({name}) : {len(days)} points depuis {h.index[0].date()}")
