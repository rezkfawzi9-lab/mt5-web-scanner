import os
import json
import urllib.request
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template_string
import pandas as pd

app = Flask(__name__)
API_KEY = "ضع_مفتاح_TwelveData_هنا"

SYMBOLS = {
    "XAUUSD (Spot)": "XAU/USD",
    "Brent Oil": "BRENT",
    "Apple (AAPL)": "AAPL",
    "EURUSD": "EUR/USD",
    "GBPUSD": "GBP/USD",
    "BTCUSD": "BTC/USD"
}
HISTORY = []
SEEN = set()

HTML = """<!DOCTYPE html>
<html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Live Spot Scalping Scanner</title>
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
<div class="top"><div><h1>Live Spot 5M Scalping Scanner</h1><p class="sub" id="upd">Real-Time Spot Feed | Updated: {{now}} UTC</p></div>
<button onclick="snd=true;this.innerText='Sound Active';this.style.color='#4ade80'" id="btn">Enable Sound</button></div>
<div class="wrap"><table><thead><tr><th>Asset</th><th>Live Spot Price</th><th>EMA(20)</th><th>Order Flow</th><th>Liquidity</th><th>RSI(14)</th><th>MACD</th><th>Signal</th></tr></thead>
<tbody id="mb">{% for r in data %}<tr><td><b>{{r.name}}</b></td><td>{{r.price}}</td><td class="{{r.tc}}">{{r.trend}}</td><td>{{r.flow}}</td><td>{{r.liq}}</td><td>{{r.rsi}}</td><td class="{{r.mc}}">{{r.macd}}</td><td><span class="{{r.sig}}">{{r.sig}}</span></td></tr>{% endfor %}</tbody></table></div>
<h2>Instant Spot Signals Log</h2>
<div class="wrap"><table><thead><tr><th>Time (UTC)</th><th>Asset</th><th>Signal</th><th>Entry Price</th><th>Order Flow</th><th>RSI(14)</th></tr></thead>
<tbody id="hb">{% for h in hist %}<tr><td>{{h.t}}</td><td><b>{{h.s}}</b></td><td><span class="{{h.sig}}">{{h.sig}}</span></td><td>{{h.p}}</td><td>{{h.f}}</td><td>{{h.r}}</td></tr>{% else %}<tr><td colspan="6" style="color:#94a3b8">Scanning real-time spot candles...</td></tr>{% endfor %}</tbody></table></div>
<script>
let snd=false, cnt={{hist|length}};
function beep(){if(!snd)return;try{let c=new(window.AudioContext||window.webkitAudioContext)(),o=c.createOscillator();o.frequency.value=950;o.connect(c.destination);o.start();o.stop(c.currentTime+0.25)}catch(e){}}
setInterval(async()=>{try{let r=await(await fetch('/api')).json();document.getElementById('upd').innerText='Real-Time Spot Feed | Updated: '+r.now+' UTC';
document.getElementById('mb').innerHTML=r.data.map(x=>`<tr><td><b>${x.name}</b></td><td>${x.price}</td><td class="${x.tc}">${x.trend}</td><td>${x.flow}</td><td>${x.liq}</td><td>${x.rsi}</td><td class="${x.mc}">${x.macd}</td><td><span class="${x.sig}">${x.sig}</span></td></tr>`).join('');
if(r.hist.length>0){if(r.hist.length>cnt)beep();cnt=r.hist.length;document.getElementById('hb').innerHTML=r.hist.map(x=>`<tr><td>${x.t}</td><td><b>${x.s}</b></td><td><span class="${x.sig}">${x.sig}</span></td><td>${x.p}</td><td>${x.f}</td><td>${x.r}</td></tr>`).join('')}}catch(e){}},15000);
</script></body></html>"""

def get_td_candles(symbol):
    url = f"https://twelvedata.com{symbol}&interval=5min&outputsize=40&apikey={API_KEY}"
    req = urllib.request.urlopen(url, timeout=10)
    data = json.loads(req.read().decode())
    if "values" not in data:
        return None
    df = pd.DataFrame(data["values"][::-1])
    for col in ["open", "high", "low", "close"]:
        df[col] = df[col].astype(float)
    df["volume"] = df["volume"].astype(float) if "volume" in df.columns else 0.0
    return df

def scan():
    out = []
    for name, sym in SYMBOLS.items():
        try:
            df = get_td_candles(sym)
            if df is None or len(df) < 30: continue
            df['ema'] = df['close'].ewm(span=20, adjust=False).mean()
            d = df['close'].diff()
            rs = d.where(d > 0, 0).rolling(14).mean() / (-d.where(d < 0, 0)).rolling(14).mean()
            df['rsi'] = 100 - (100 / (1 + rs))
            df['macd'] = df['close'].ewm(span=8, adjust=False).mean() - df['close'].ewm(span=17, adjust=False).mean()
            df['msig'] = df['macd'].ewm(span=5, adjust=False).mean()
            df['vavg'] = df['volume'].rolling(15).mean()

            c, p = df.iloc[-1], df.iloc[-2]
            rng = c['high'] - c['low']
            bp = (c['close'] - c['low']) / rng if rng > 0 else 0.5
            sp = (c['high'] - c['close']) / rng if rng > 0 else 0.5
            vr = round(c['volume'] / c['vavg'], 2) if c['vavg'] > 0 else 1.0
            hliq = vr > 1.15 or c['volume'] == 0
            sw_l = c['low'] < df['low'].iloc[-8:-1].min() and c['close'] > df['low'].iloc[-8:-1].min()
            sw_h = c['high'] > df['high'].iloc[-8:-1].max() and c['close'] < df['high'].iloc[-8:-1].max()

            up = c['close'] > c['ema']
            mb = c['macd'] > c['msig'] and (c['macd'] - c['msig']) >= (p['macd'] - p['msig'])
            ms = c['macd'] < c['msig'] and (c['macd'] - c['msig']) <= (p['macd'] - p['msig'])

            sig = "BUY" if (up and (sw_l or hliq) and bp >= 0.65 and 40 <= c['rsi'] <= 68 and mb) else ("SELL" if (not up and (sw_h or hliq) and sp >= 0.65 and 32 <= c['rsi'] <= 60 and ms) else "WAIT")
            dec = 5 if "USD" in sym and "XAU" not in sym and "BTC" not in sym else 2
            pr, rv = round(float(c['close']), dec), round(float(c['rsi']), 2)
            fl = f"Buy {int(bp*100)}%" if bp >= 0.5 else f"Sell {int(sp*100)}%"
            lq = "Sweep" if (sw_l or sw_h) else (f"Vol {vr}x" if vr > 1.15 else "Normal")

            if sig in ["BUY", "SELL"] and f"{name}_{c['datetime']}_{sig}" not in SEEN:
                SEEN.add(f"{name}_{c['datetime']}_{sig}")
                HISTORY.insert(0, {"t": datetime.now(timezone.utc).strftime("%H:%M:%S"), "s": name, "sig": sig, "p": pr, "f": fl, "r": rv})
                if len(HISTORY) > 20: HISTORY.pop()

            out.append({"name": name, "price": pr, "trend": "Above" if up else "Below", "tc": "bull" if up else "bear", "flow": fl, "liq": lq, "rsi": rv, "macd": "Bull" if mb else ("Bear" if ms else "Flat"), "mc": "bull" if mb else ("bear" if ms else ""), "sig": sig})
        except Exception:
            out.append({"name": name, "price": "Check API Key", "trend": "-", "tc": "", "flow": "-", "liq": "-", "rsi": "-", "macd": "-", "mc": "", "sig": "WAIT"})
    return out

@app.route("/")
def home():
    return render_template_string(HTML, data=scan(), hist=HISTORY, now=datetime.now(timezone.utc).strftime("%H:%M:%S"))

@app.route("/api")
def api():
    return jsonify({"data": scan(), "hist": HISTORY, "now": datetime.now(timezone.utc).strftime("%H:%M:%S")})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
