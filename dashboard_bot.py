import os
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template_string
import yfinance as yf
import pandas as pd

app = Flask(__name__)
SYMBOLS = {
    "XAUUSD (Gold)": ["GC=F", "XAUUSD=X", "GLD"],
    "Brent Oil": ["BZ=F"],
    "EURUSD": ["EURUSD=X"],
    "GBPUSD": ["GBPUSD=X"],
    "BTCUSD": ["BTC-USD"]
}
HISTORY = []
SEEN = set()

HTML = """<!DOCTYPE html>
<html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Live 5M Scalping Scanner</title>
<style>
body{font-family:Arial,sans-serif;background:#0f172a;color:#f8fafc;padding:20px;margin:0}
.top{max-width:1050px;margin:0 auto 20px;display:flex;justify-content:space-between;align-items:center}
h1{color:#38bdf8;margin:0;font-size:22px} .sub{color:#94a3b8;font-size:13px;margin:4px 0 0}
button{background:#1e293b;color:#38bdf8;border:1px solid #38bdf8;padding:8px 14px;border-radius:6px;cursor:pointer;font-weight:bold}
.wrap{overflow-x:auto;max-width:1050px;margin:0 auto 25px;border-radius:10px}
table{width:100%;border-collapse:collapse;background:#1e293b}
th,td{padding:13px;text-align:center;border-bottom:1px solid #334155;font-size:14px}
th{background:#0284c7;color:#fff}
.BUY{background:#16a34a;color:#fff;padding:5px 14px;border-radius:6px;font-weight:bold}
.SELL{background:#dc2626;color:#fff;padding:5px 14px;border-radius:6px;font-weight:bold}
.WAIT{background:#475569;color:#e2e8f0;padding:5px 14px;border-radius:6px}
.bull{color:#4ade80;font-weight:bold} .bear{color:#f87171;font-weight:bold}
h2{text-align:center;color:#facc15;font-size:18px;margin-bottom:10px}
</style></head><body>
<div class="top"><div><h1>Live 5M Scalping Scanner</h1><p class="sub" id="upd">Live Candle Mode | Updated: {{now}} UTC</p></div>
<button onclick="snd=true;this.innerText='Sound Active';this.style.color='#4ade80'" id="btn">Enable Sound</button></div>
<div class="wrap"><table><thead><tr><th>Asset</th><th>Live Price</th><th>EMA(20)</th><th>Order Flow</th><th>Liquidity</th><th>RSI(14)</th><th>MACD</th><th>Signal</th></tr></thead>
<tbody id="mb">{% for r in data %}<tr><td><b>{{r.name}}</b></td><td>{{r.price}}</td><td class="{{r.tc}}">{{r.trend}}</td><td>{{r.flow}}</td><td>{{r.liq}}</td><td>{{r.rsi}}</td><td class="{{r.mc}}">{{r.macd}}</td><td><span class="{{r.sig}}">{{r.sig}}</span></td></tr>{% endfor %}</tbody></table></div>
<h2>Instant Scalping Signals Log</h2>
<div class="wrap"><table><thead><tr><th>Time (UTC)</th><th>Asset</th><th>Signal</th><th>Entry Price</th><th>Order Flow</th><th>RSI(14)</th></tr></thead>
<tbody id="hb">{% for h in hist %}<tr><td>{{h.t}}</td><td><b>{{h.s}}</b></td><td><span class="{{h.sig}}">{{h.sig}}</span></td><td>{{h.p}}</td><td>{{h.f}}</td><td>{{h.r}}</td></tr>{% else %}<tr><td colspan="6" style="color:#94a3b8">Scanning live forming candles...</td></tr>{% endfor %}</tbody></table></div>
<script>
let snd=false, cnt={{hist|length}};
function beep(){if(!snd)return;try{let c=new(window.AudioContext||window.webkitAudioContext)(),o=c.createOscillator();o.frequency.value=950;o.connect(c.destination);o.start();o.stop(c.currentTime+0.25)}catch(e){}}
setInterval(async()=>{try{let r=await(await fetch('/api')).json();document.getElementById('upd').innerText='Live Candle Mode | Updated: '+r.now+' UTC';
document.getElementById('mb').innerHTML=r.data.map(x=>`<tr><td><b>${x.name}</b></td><td>${x.price}</td><td class="${x.tc}">${x.trend}</td><td>${x.flow}</td><td>${x.liq}</td><td>${x.rsi}</td><td class="${x.mc}">${x.macd}</td><td><span class="${x.sig}">${x.sig}</span></td></tr>`).join('');
if(r.hist.length>0){if(r.hist.length>cnt)beep();cnt=r.hist.length;document.getElementById('hb').innerHTML=r.hist.map(x=>`<tr><td>${x.t}</td><td><b>${x.s}</b></td><td><span class="${x.sig}">${x.sig}</span></td><td>${x.p}</td><td>${x.f}</td><td>${x.r}</td></tr>`).join('')}}catch(e){}},4000);
</script></body></html>"""

def fetch_df(tk_list):
    for tk in tk_list:
        try:
            df = yf.download(tk, period="5d", interval="5m", progress=False)
            if df is not None and len(df) >= 25:
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                return df, tk
        except Exception:
            pass
    return None, tk_list[0]

def scan():
    out = []
    for name, tk_list in SYMBOLS.items():
        try:
            df, used_tk = fetch_df(tk_list)
            if df is None:
                out.append({"name": name, "price": "Unavailable", "trend": "-", "tc": "", "flow": "-", "liq": "-", "rsi": "-", "macd": "-", "mc": "", "sig": "WAIT"})
                continue

            df['ema'] = df['Close'].ewm(span=20, adjust=False).mean()
            d = df['Close'].diff()
            rs = d.where(d > 0, 0).rolling(14).mean() / (-d.where(d < 0, 0)).rolling(14).mean()
            df['rsi'] = 100 - (100 / (1 + rs))
            df['macd'] = df['Close'].ewm(span=8, adjust=False).mean() - df['Close'].ewm(span=17, adjust=False).mean()
            df['msig'] = df['macd'].ewm(span=5, adjust=False).mean()
            df['vavg'] = df['Volume'].rolling(15).mean()

            c = df.iloc[-1]
            rng = c['High'] - c['Low']
            bp = (c['Close'] - c['Low']) / rng if rng > 0 else 0.5
            sp = (c['High'] - c['Close']) / rng if rng > 0 else 0.5
            vr = round(c['Volume'] / c['vavg'], 2) if c['vavg'] > 0 else 1.0
            hliq = vr > 1.15 or c['Volume'] == 0
            sw_l = c['Low'] < df['Low'].iloc[-8:-1].min() and c['Close'] > df['Low'].iloc[-8:-1].min()
            sw_h = c['High'] > df['High'].iloc[-8:-1].max() and c['Close'] < df['High'].iloc[-8:-1].max()

            up = c['Close'] > c['ema']
            mb = c['macd'] > c['msig']
            ms = c['macd'] < c['msig']

            sig = "BUY" if (up and (sw_l or hliq) and bp >= 0.62 and 40 <= c['rsi'] <= 68 and mb) else ("SELL" if (not up and (sw_h or hliq) and sp >= 0.62 and 32 <= c['rsi'] <= 62 and ms) else "WAIT")
            dec = 5 if "USD" in used_tk and "XAU" not in used_tk and "BTC" not in used_tk else 2
            pr, rv = round(float(c['Close']), dec), round(float(c['rsi']), 2)
            fl = f"Buy {int(bp*100)}%" if bp >= 0.5 else f"Sell {int(sp*100)}%"
            lq = "Sweep" if (sw_l or sw_h) else (f"Vol {vr}x" if vr > 1.15 else "Normal")

            if sig in ["BUY", "SELL"] and f"{name}_{df.index[-1]}_{sig}" not in SEEN:
                SEEN.add(f"{name}_{df.index[-1]}_{sig}")
                HISTORY.insert(0, {"t": datetime.now(timezone.utc).strftime("%H:%M:%S"), "s": name, "sig": sig, "p": pr, "f": fl, "r": rv})
                if len(HISTORY) > 20: HISTORY.pop()

            out.append({"name": name, "price": pr, "trend": "Above" if up else "Below", "tc": "bull" if up else "bear", "flow": fl, "liq": lq, "rsi": rv, "macd": "Bull" if mb else "Bear", "mc": "bull" if mb else "bear", "sig": sig})
        except Exception:
            out.append({"name": name, "price": "Error", "trend": "-", "tc": "", "flow": "-", "liq": "-", "rsi": "-", "macd": "-", "mc": "", "sig": "WAIT"})
    return out

@app.route("/")
def home():
    return render_template_string(HTML, data=scan(), hist=HISTORY, now=datetime.now(timezone.utc).strftime("%H:%M:%S"))

@app.route("/api")
def api():
    return jsonify({"data": scan(), "hist": HISTORY, "now": datetime.now(timezone.utc).strftime("%H:%M:%S")})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
