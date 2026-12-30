import os
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template
import yfinance as yf
import pandas as pd

app = Flask(__name__)
SYMBOLS = {"XAUUSD": ["GC=F", "XAUUSD=X", "GLD"], "Brent Oil": ["BZ=F"], "EURUSD": ["EURUSD=X"], "GBPUSD": ["GBPUSD=X"], "BTCUSD": ["BTC-USD"]}
TIMEFRAMES = ["5m", "15m", "30m", "1h", "4h"]
HISTORY, SEEN = [], set()
SIG_COUNTER = 0

def fetch_df(tk_list, tf):
    per = "5d" if tf in ["5m", "15m"] else ("1mo" if tf in ["30m", "1h"] else "3mo")
    inv = "1h" if tf == "4h" else tf
    for tk in tk_list:
        try:
            df = yf.download(tk, period=per, interval=inv, progress=False)
            if df is not None and len(df) >= 20:
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                if tf == "4h":
                    df = df.resample("4h").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
                if len(df) >= 10:
                    return df, tk
        except Exception:
            pass
    return None, tk_list[0]

def detect_fresh_ob(df, used_tk):
    dec = 5 if "USD" in used_tk and "XAU" not in used_tk and "BTC" not in used_tk else 2
    ob_bar = df.iloc[-2]
    imp_bar = df.iloc[-1]
    pr = round(float(imp_bar['Close']), dec)

    ob_body = abs(ob_bar['Close'] - ob_bar['Open'])
    imp_body = abs(imp_bar['Close'] - imp_bar['Open'])
    min_move = (df['High'] - df['Low']).rolling(10).mean().iloc[-2] * 0.6

    is_bull_ob = (
        ob_bar['Close'] < ob_bar['Open'] and
        imp_bar['Close'] > imp_bar['Open'] and
        imp_body >= max(ob_body * 1.5, min_move) and
        imp_bar['Close'] > ob_bar['High']
    )

    is_bear_ob = (
        ob_bar['Close'] > ob_bar['Open'] and
        imp_bar['Close'] < imp_bar['Open'] and
        imp_body >= max(ob_body * 1.5, min_move) and
        imp_bar['Close'] < ob_bar['Low']
    )

    ob_low = round(float(ob_bar['Low']), dec)
    ob_high = round(float(ob_bar['High']), dec)
    zone_txt = f"{ob_low} - {ob_high}"
    ratio = round(imp_body / ob_body, 1) if ob_body > 0 else 2.0

    sig, sig_cls, ob_type, ob_cls = "WAIT", "WAIT", "Scanning...", ""
    if is_bull_ob:
        sig, sig_cls, ob_type, ob_cls = "BUY", "BUY", "Bullish OB Formed", "bull"
    elif is_bear_ob:
        sig, sig_cls, ob_type, ob_cls = "SELL", "SELL", "Bearish OB Formed", "bear"

    return {
        "price": pr,
        "ob_type": ob_type,
        "ob_cls": ob_cls,
        "zone": zone_txt,
        "impulse": f"{ratio}x Candle",
        "sig": sig,
        "sig_cls": sig_cls,
        "ts": str(df.index[-1])
    }

def scan():
    global SIG_COUNTER
    out = []
    for name, tk_list in SYMBOLS.items():
        best_row = None
        for tf in TIMEFRAMES:
            try:
                df, used_tk = fetch_df(tk_list, tf)
                if df is None:
                    continue
                res = detect_fresh_ob(df, used_tk)
                if best_row is None:
                    best_row = res
                if res["sig"] in ["BUY", "SELL"]:
                    best_row = res
                    key = f"{name}_{tf}_{res['ts']}_{res['sig']}"
                    if key not in SEEN:
                        SEEN.add(key)
                        SIG_COUNTER += 1
                        HISTORY.insert(0, {
                            "id": SIG_COUNTER,
                            "t": datetime.now(timezone.utc).strftime("%H:%M:%S"),
                            "s": name,
                            "sig": res["sig"],
                            "cls": res["sig_cls"],
                            "p": res["price"],
                            "info": f"{res['ob_type']} | Zone: {res['zone']} | Impulse: {res['impulse']}"
                        })
                        if len(HISTORY) > 30:
                            HISTORY.pop()
                    break
            except Exception:
                pass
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
