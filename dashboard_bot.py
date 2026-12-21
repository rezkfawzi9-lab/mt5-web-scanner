import os
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template_string
import yfinance as yf
import pandas as pd

app = Flask(__name__)
SYMBOLS = {
    "XAUUSD (Gold)": "GC=F",
    "Brent Oil": "BZ=F",
    "Apple (AAPL)": "AAPL",
    "EURUSD": "EURUSD=X",
    "GBPUSD": "GBPUSD=X",
    "BTCUSD": "BTC-USD"
}
HISTORY = []
SEEN = set()

HTML = """<!DOCTYPE html>
<html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Live 5M Scalping + TP/SL</title>
<style>
body{font-family:Arial,sans-serif;background:#0f172a;color:#f8fafc;padding:20px;margin:0}
.top{max-width:1200px;margin:0 auto 20px;display:flex;justify-content:space-between;align-items:center}
h1{color:#38bdf8;margin:0;font-size:22px} .sub{color:#94a3b8;font-size:13px;margin:4px 0 0}
button{background:#1e293b;color:#38bdf8;border:1px solid #38bdf8;padding:8px 14px;border-radius:6px;cursor:pointer;font-weight:bold}
.wrap{overflow-x:auto;max-width:1200px;margin:0 auto 25px;border-radius:10px}
table{width:100%;border-collapse:collapse;background:#1e293b}
th,td{padding:12px 10px;text-align:center;border-bottom:1px solid #334155;font-size:13px}
th{background:#0284c7;color:#fff}
.BUY{background:#16a34a;color:#fff;padding:5px 10px;border-radius:6px;font-weight:bold}
.SELL{background:#dc2626;color:#fff;padding:5px 10px;border-radius:6px;font-weight:bold}
.WAIT{background:#475569;color:#e2e8f0;padding:5px 10px;border-radius:6px}
.bull{color:#4ade80;font-weight:bold} .bear{color:#f87171;font-weight:bold}
.tp{color:#4ade80;font-weight:bold} .sl{color:#f87171;font-weight:bold}
h2{text-align:center;color:#facc15;font-size:18px;margin-bottom:10px}
</style></head><body>
<div class="top"><div><h1>Live 5M Scalping Scanner + Precision Targets</h1><p class="sub" id="upd">Timeframe: 5M | ATR & Liquidity Targets | Updated: {{now}} UTC</p></div>
<button onclick="snd=true;this.innerText='Sound Active';this.style.color='#4ade80'" id="btn">Enable Sound</button></div>
<div class="wrap"><table><thead><tr><th>Asset</th><th>Price</th><th>EMA(20)</th><th>Order Flow</th><th>Liquidity</th><th>RSI</th><th>Signal</th><th>Stop Loss</th><th>TP 1 (1:1.5)</th><th>TP 2 (1:2.5)</th></tr></thead>
<tbody id="mb">{% for r in data %}<tr><td><b>{{r.name}}</b></td><td>{{r.price}}</td><td class="{{r.tc}}">{{r.trend}}</td><td>{{r.flow}}</td><td>{{r.liq}}</td><td>{{r.rsi}}</td><td><span class="{{r.sig}}">{{r.sig}}</span></td><td class="sl">{{r.sl}}</td><td class="tp">{{r.tp1}}</td><td class="tp">{{r.tp2}}</td></tr>{% endfor %}</tbody></table></div>
<h2>Confirmed 5M Scalping Signals & Targets</h2>
<div class="wrap"><table><thead><tr><th>Time (UTC)</th><th>Asset</th><th>Signal</th><th>Entry</th><th>Stop Loss</th><th>TP 1</th><th>TP 2</th><th>Order Flow</th></tr></thead>
<tbody id="hb">{% for h in hist %}<tr><td>{{h.t}}</td><td><b>{{h.s}}</b></td><td><span class="{{h.sig}}">{{h.sig}}</span></td><td>{{h.p}}</td><td class="sl">{{h.sl}}</td><td class="tp">{{h.tp1}}</td><td class="tp">{{h.tp2}}</td><td>{{h.f}}</td></tr>{% else %}<tr><td colspan="8" style="color:#94a3b8">Scanning 5M charts for precision scalping setups...</td></tr>{% endfor %}</tbody></table></div>
<script>
let snd=false, cnt={{hist|length}};
function beep(){if(!snd)return;try{let c=new(window.AudioContext||window.webkitAudioContext)(),o=c.createOscillator();o.frequency.value=920;o.connect(c.destination);o.start();o.stop(c.currentTime+0.25)}catch(e){}}
setInterval(async()=>{try{let r=await(await fetch('/api')).json();document.getElementById('upd').innerText='Timeframe: 5M | ATR & Liquidity Targets | Updated: '+r.now+' UTC';
document.getElementById('mb').innerHTML=r.data.map(x=>`<tr><td><b>${x.name}</b></td><td>${x.price}</td><td class="${x.tc}">${x.trend}</td><td>${x.flow}</td><td>${x.liq}</td><td>${x.rsi}</td><td><span class="${x.sig}">${x.sig}</span></td><td class="sl">${x.sl}</td><td class="tp">${x.tp1}</td><td class="tp">${x.tp2}</td></tr>`).join('');
if(r.hist.length>0){if(r.hist.length>cnt)beep();cnt=r.hist.length;document.getElementById('hb').innerHTML=r.hist.map(x=>`<tr><td>${x.t}</td><td><b>${x.s}</b></td><td><span class="${x.sig}">${x.sig}</span></td><td>${x.p}</td><td class="sl">${x.sl}</td><td class="tp">${x.tp1}</td><td class="tp">${x.tp2}</td><td>${x.f}</td></tr>`).join('')}}catch(e){}},5000);
</script></body></html>"""

def scan():
    out = []
    for name, tk in SYMBOLS.items():
        try:
            df = yf.download(tk, period="2d", interval="5m", progress=False)
            if df is None or len(df) < 35: continue
            if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.get_level_values(0)
            df['ema'] = df['Close'].ewm(span=20, adjust=False).mean()
            d = df['Close'].diff()
            rs = d.where(d > 0, 0).rolling(14).mean() / (-d.where(d < 0, 0)).rolling(14).mean()
            df['rsi'] = 100 - (100 / (1 + rs))
            df['macd'] = df['Close'].ewm(span=8, adjust=False).mean() - df['Close'].ewm(span=17, adjust=False).mean()
            df['msig'] = df['macd'].ewm(span=5, adjust=False).mean()
            df['vavg'] = df['Volume'].rolling(20).mean()
            tr = pd.concat([df['High'] - df['Low'], (df['High'] - df['Close'].shift()).abs(), (df['Low'] - df['Close'].shift()).abs()], axis=1).max(axis=1)
            df['atr'] = tr.rolling(14).mean()

            live, c, p = df.iloc[-1], df.iloc[-2], df.iloc[-3]
            rng = c['High'] - c['Low']
            bp = (c['Close'] - c['Low']) / rng if rng > 0 else 0.5
            sp = (c['High'] - c['Close']) / rng if rng > 0 else 0.5
            vr = round(c['Volume'] / c['vavg'], 2) if c['vavg'] > 0 else 1.0
            hliq = vr > 1.20 or c['Volume'] == 0
            sw_l = c['Low'] < df['Low'].iloc[-10:-2].min() and c['Close'] > df['Low'].iloc[-10:-2].min()
            sw_h = c['High'] > df['High'].iloc[-10:-2].max() and c['Close'] < df['High'].iloc[-10:-2].max()
            up = c['Close'] > c['ema']
            mb = c['macd'] > c['msig'] and (c['macd'] - c['msig']) >= (p['macd'] - p['msig'])
            ms = c['macd'] < c['msig'] and (c['macd'] - c['msig']) <= (p['macd'] - p['msig'])

            sig = "BUY" if (up and (sw_l or hliq) and bp >= 0.62 and 42 <= c['rsi'] <= 65 and mb) else ("SELL" if (not up and (sw_h or hliq) and sp >= 0.62 and 35 <= c['rsi'] <= 58 and ms) else "WAIT")
            dec = 5 if "USD" in tk and "BTC" not in tk else 2
            pr = round(float(live['Close']), dec)
            atr = float(c['atr']) if pd.notna(c['atr']) else abs(c['High'] - c['Low'])

            sl_txt, tp1_txt, tp2_txt = "-", "-", "-"
            if sig == "BUY":
                swing_low = float(df['Low'].iloc[-8:-1].min())
                sl_val = min(swing_low, pr - atr * 0.8) - (atr * 0.2)
                risk = max(pr - sl_val, atr * 0.5)
                sl_txt = round(pr - risk, dec)
                tp1_txt = round(pr + risk * 1.5, dec)
                tp2_txt = round(pr + risk * 2.5, dec)
            elif sig == "SELL":
                swing_high = float(df['High'].iloc[-8:-1].max())
                sl_val = max(swing_high, pr + atr * 0.8) + (atr * 0.2)
                risk = max(sl_val - pr, atr * 0.5)
                sl_txt = round(pr + risk, dec)
                tp1_txt = round(pr - risk * 1.5, dec)
                tp2_txt = round(pr - risk * 2.5, dec)

            fl = f"Buy {int(bp*100)}%" if bp >= 0.5 else f"Sell {int(sp*100)}%"
            lq = "Sweep" if (sw_l or sw_h) else (f"Vol {vr}x" if vr > 1.20 else "Normal")
            rv = round(float(c['rsi']), 2)

            if sig in ["BUY", "SELL"] and f"{name}_{df.index[-2]}_{sig}" not in SEEN:
                SEEN.add(f"{name}_{df.index[-2]}_{sig}")
                HISTORY.insert(0, {"t": datetime.now(timezone.utc).strftime("%H:%M:%S"), "s": name, "sig": sig, "p": pr, "sl": sl_txt, "tp1": tp1_txt, "tp2": tp2_txt, "f": fl})
                if len(HISTORY) > 20: HISTORY.pop()

            out.append({"name": name, "price": pr, "trend": "Above" if up else "Below", "tc": "bull" if up else "bear", "flow": fl, "liq": lq, "rsi": rv, "sig": sig, "sl": sl_txt, "tp1": tp1_txt, "tp2": tp2_txt})
        except Exception:
            out.append({"name": name, "price": "Loading...", "trend": "-", "tc": "", "flow": "-", "liq": "-", "rsi": "-", "sig": "WAIT", "sl": "-", "tp1": "-", "tp2": "-"})
    return out

@app.route("/")
def home():
    return render_template_string(HTML, data=scan(), hist=HISTORY, now=datetime.now(timezone.utc).strftime("%H:%M:%S"))

@app.route("/api")
def api():
    return jsonify({"data": scan(), "hist": HISTORY, "now": datetime.now(timezone.utc).strftime("%H:%M:%S")})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
