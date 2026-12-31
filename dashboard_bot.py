import os
import json
import urllib.request
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template
import yfinance as yf
import pandas as pd

app = Flask(__name__)
SYMBOLS = ["XAUUSD", "BRENT", "EURUSD", "GBPUSD", "BTCUSD"]
TIMEFRAMES = ["15m", "1h", "4h"]
HISTORY, SEEN = [], set()
SIG_COUNTER = 0

def get_cc_df(fsym, tf):
    ep = "histominute" if tf == "15m" else "histohour"
    agg = 15 if tf == "15m" else (4 if tf == "4h" else 1)
    base = "https://" + "min-api." + "https://cryptocompare.com"
    url = f"{base}{ep}?fsym={fsym}&tsym=USD&limit=30&aggregate={agg}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = json.loads(urllib.request.urlopen(req, timeout=8).read().decode())["Data"]["Data"]
    df = pd.DataFrame(raw)
    df = df.rename(columns={"open": "Open", "high": "High", "low": "Low", "close": "Close", "volumefrom": "Volume"})
    df.index = pd.to_datetime(df["time"], unit="s")
    return df

def fetch_df(name, tf):
    try:
        if name == "XAUUSD":
            return get_cc_df("PAXG", tf), 2
        if name == "BTCUSD":
            return get_cc_df("BTC", tf), 2
    except Exception:
        pass

    try:
        tk_map = {"XAUUSD": "GC=F", "BTCUSD": "BTC-USD", "BRENT": "BZ=F", "EURUSD": "EURUSD=X", "GBPUSD": "GBPUSD=X"}
        tk = tk_map.get(name, f"{name}=X")
        per = "5d" if tf == "15m" else ("1mo" if tf == "1h" else "3mo")
        inv = "1h" if tf == "4h" else tf
        df = yf.download(tk, period=per, interval=inv, progress=False)
        if df is not None and len(df) >= 15:
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            if tf == "4h":
                df = df.resample("4h").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
            dec = 2 if name in ["XAUUSD", "BTCUSD", "BRENT"] else 5
            return df, dec
    except Exception:
        pass
    return None, 2

def detect_fresh_ob(df, dec):
    ob_bar, imp_bar = df.iloc[-2], df.iloc[-1]
    pr = round(float(imp_bar['Close']), dec)
    ob_body = abs(ob_bar['Close'] - ob_bar['Open'])
    imp_body = abs(imp_bar['Close'] - imp_bar['Open'])
    min_move = (df['High'] - df['Low']).rolling(10).mean().iloc[-2] * 0.6

    is_bull = ob_bar['Close'] < ob_bar['Open'] and imp_bar['Close'] > imp_bar['Open'] and imp_body >= max(ob_body * 1.5, min_move) and imp_bar['Close'] > ob_bar['High']
    is_bear = ob_bar['Close'] > ob_bar['Open'] and imp_bar['Close'] < imp_bar['Open'] and imp_body >= max(ob_body * 1.5, min_move) and imp_bar['Close'] < ob_bar['Low']

    zone_txt = f"{round(float(ob_bar['Low']), dec)} - {round(float(ob_bar['High']), dec)}"
    ratio = round(imp_body / ob_body, 1) if ob_body > 0 else 2.0

    sig, sig_cls, ob_type, ob_cls = "WAIT", "WAIT", "Scanning Live...", ""
    if is_bull:
        sig, sig_cls, ob_type, ob_cls = "BUY", "BUY", "Bullish OB Formed", "bull"
    elif is_bear:
        sig, sig_cls, ob_type, ob_cls = "SELL", "SELL", "Bearish OB Formed", "bear"

    return {"price": pr, "ob_type": ob_type, "ob_cls": ob_cls, "zone": zone_txt, "impulse": f"{ratio}x Candle", "sig": sig, "sig_cls": sig_cls, "ts": str(df.index[-1])}

def scan():
    global SIG_COUNTER
    out = []
    for name in SYMBOLS:
        best_row = None
        for tf in TIMEFRAMES:
            df, dec = fetch_df(name, tf)
            if df is None or len(df) < 12:
                continue
            res = detect_fresh_ob(df, dec)
            if best_row is None:
                best_row = res
            if res["sig"] in ["BUY", "SELL"]:
                best_row = res
                key = f"{name}_{tf}_{res['ts']}_{res['sig']}"
                if key not in SEEN:
                    SEEN.add(key)
                    SIG_COUNTER += 1
                    HISTORY.insert(0, {"id": SIG_COUNTER, "t": datetime.now(timezone.utc).strftime("%H:%M:%S"), "s": name, "sig": res["sig"], "cls": res["sig_cls"], "p": res["price"], "info": f"{res['ob_type']} | Zone: {res['zone']} | Impulse: {res['impulse']}"})
                    if len(HISTORY) > 30:
                        HISTORY.pop()
                break
        if best_row:
            best_row["name"] = name
            out.append(best_row)
        else:
            out.append({"name": name, "price": "-", "ob_type": "-", "ob_cls": "", "zone": "-", "impulse": "-", "sig": "WAIT", "sig_cls": "WAIT"})
    return out

@app.route("/")
def home():
    return render_template("index.html", data=scan(), hist=HISTORY, sig_id=SIG_COUNTER, now=datetime.now(timezone.utc).strftime("%H:%M:%S"))

@app.route("/api")
def api():
    return jsonify({"data": scan(), "hist": HISTORY, "sig_id": SIG_COUNTER, "now": datetime.now(timezone.utc).strftime("%H:%M:%S")})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
