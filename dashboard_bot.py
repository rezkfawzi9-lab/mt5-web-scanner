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
<title>ICT Institutional 5M Scanner</title>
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
<div class="top"><div><h1>ICT Institutional 5M Scanner</h1><p class="sub" id="upd">Liquidity Sweep + MSS + FVG | Updated: {{now}} UTC</p></div>
<button onclick="enableSound()" id="btn">Enable Sound (2 Rings)</button></div>
<div class="wrap"><table><thead><tr><th>Asset</th><th>Live Price</th><th>Liquidity Sweep</th><th>Structure (MSS)</th><th>FVG Imbalance</th><th>ICT Signal</th></tr></thead>
<tbody id="mb">{% for r in data %}<tr><td><b>{{r.name}}</b></td><td>{{r.price}}</td><td class="{{r.lc}}">{{r.liq}}</td><td class="{{r.mc}}">{{r.mss}}</td><td class="{{r.fc}}">{{r.fvg}}</td><td><span class="{{r.sig}}">{{r.sig}}</span></td></tr>{% endfor %}</tbody></table></div>
<h2>Confirmed ICT Setups Log</h2>
<div class="wrap"><table><thead><tr><th>Time (UTC)</th><th>Asset</th><th>Signal</th><th>Entry Price</th><th>Liquidity</th><th>FVG</th></tr></thead>
<tbody id="hb">{% for h in hist %}<tr><td>{{h.t}}</td><td><b>{{h.s}}</b></td><td><span class="{{h.sig}}">{{h.sig}}</span></td><td>{{h.p}}</td><td>{{h.l}}</td><td>{{h.f}}</td></tr>{% else %}<tr><td colspan="6" style="color:#94a3b8">Waiting for ICT Liquidity Sweep + MSS + FVG...</td></tr>{% endfor %}</tbody></table></div>
<script>
let snd=false, cnt={{hist|length}}, audioCtx=null;
function playDoubleBeep(){
    if(!snd)return;
    try{
        if(!audioCtx || audioCtx.state==='closed'){audioCtx=new(window.AudioContext||window.webkitAudioContext)();}
        if(audioCtx.state==='suspended'){audioCtx.resume();}
        [0, 0.28].forEach((delay, idx)=>{
            let o=audioCtx.createOscillator(), g=audioCtx.createGain();
            o.type='sine';
            o.frequency.setValueAtTime(idx===0?880:1175, audioCtx.currentTime+delay);
            g.gain.setValueAtTime(0.3, audioCtx.currentTime+delay);
            g.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime+delay+0.22);
            o.connect(g); g.connect(audioCtx.destination);
            o.start(audioCtx.currentTime+delay);
            o.stop(audioCtx.currentTime+delay+0.23);
        });
    }catch(e){}
}
function enableSound(){
    snd=true;
    document.getElementById('btn').innerText='2-Ring Sound Active';
    document.getElementById('btn').style.color='#4ade80';
    playDoubleBeep();
    if(navigator.wakeLock){navigator.wakeLock.request('screen').catch(()=>{});}
}
setInterval(()=>{if(snd && audioCtx && audioCtx.state==='suspended'){audioCtx.resume();}}, 30000);
setInterval(async()=>{try{let r=await(await fetch('/api')).json();document.getElementById('upd').innerText='Liquidity Sweep + MSS + FVG | Updated: '+r.now+' UTC';
document.getElementById('mb').innerHTML=r.data.map(x=>`<tr><td><b>${x.name}</b></td><td>${x.price}</td><td class="${x.lc}">${x.liq}</td><td class="${x.mc}">${x.mss}</td><td class="${x.fc}">${x.fvg}</td><td><span class="${x.sig}">${x.sig}</span></td></tr>`).join('');
if(r.hist.length>0){if(r.hist.length>cnt)playDoubleBeep();cnt=r.hist.length;document.getElementById('hb').innerHTML=r.hist.map(x=>`<tr><td>${x.t}</td><td><b>${x.s}</b></td><td><span class="${x.sig}">${x.sig}</span></td><td>${x.p}</td><td>${x.l}</td><td>${x.f}</td></tr>`).join('')}}catch(e){}},4000);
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
                out.append({"name": name, "price": "Unavailable", "liq": "-", "lc": "", "mss": "-", "mc": "", "fvg": "-", "fc": "", "sig": "WAIT"})
                continue

            c1, c2, c3 = df.iloc[-3], df.iloc[-2], df.iloc[-1]
            prev_low = df['Low'].iloc[-15:-3].min()
            prev_high = df['High'].iloc[-15:-3].max()
            recent_lows = df['Low'].iloc[-6:-1].min()
            recent_highs = df['High'].iloc[-6:-1].max()

            ssl_swept = recent_lows < prev_low and c3['Close'] > prev_low
            bsl_swept = recent_highs > prev_high and c3['Close'] < prev_high

            bull_mss = c3['Close'] > df['High'].iloc[-6:-1].max()
            bear_mss = c3['Close'] < df['Low'].iloc[-6:-1].min()

            bull_fvg = c3['Low'] > c1['High'] and c2['Close'] > c2['Open']
            bear_fvg = c3['High'] < c1['Low'] and c2['Close'] < c2['Open']

            sig = "BUY" if (ssl_swept and bull_mss and bull_fvg) else ("SELL" if (bsl_swept and bear_mss and bear_fvg) else "WAIT")
            dec = 5 if "USD" in used_tk and "XAU" not in used_tk and "BTC" not in used_tk else 2
            pr = round(float(c3['Close']), dec)

            liq_txt = "SSL Swept" if ssl_swept else ("BSL Swept" if bsl_swept else "Building")
            liq_cls = "bull" if ssl_swept else ("bear" if bsl_swept else "")
            mss_txt = "Bullish MSS" if bull_mss else ("Bearish MSS" if bear_mss else "Neutral")
            mss_cls = "bull" if bull_mss else ("bear" if bear_mss else "")
            fvg_txt = "Bullish FVG" if bull_fvg else ("Bearish FVG" if bear_fvg else "None")
            fvg_cls = "bull" if bull_fvg else ("bear" if bear_fvg else "")

            if sig in ["BUY", "SELL"] and f"{name}_{df.index[-1]}_{sig}" not in SEEN:
                SEEN.add(f"{name}_{df.index[-1]}_{sig}")
                HISTORY.insert(0, {"t": datetime.now(timezone.utc).strftime("%H:%M:%S"), "s": name, "sig": sig, "p": pr, "l": liq_txt, "f": fvg_txt})
                if len(HISTORY) > 20: HISTORY.pop()

            out.append({"name": name, "price": pr, "liq": liq_txt, "lc": liq_cls, "mss": mss_txt, "mc": mss_cls, "fvg": fvg_txt, "fc": fvg_cls, "sig": sig})
        except Exception:
            out.append({"name": name, "price": "Error", "liq": "-", "lc": "", "mss": "-", "mc": "", "fvg": "-", "fc": "", "sig": "WAIT"})
    return out

@app.route("/")
def home():
    return render_template_string(HTML, data=scan(), hist=HISTORY, now=datetime.now(timezone.utc).strftime("%H:%M:%S"))

@app.route("/api")
def api():
    return jsonify({"data": scan(), "hist": HISTORY, "now": datetime.now(timezone.utc).strftime("%H:%M:%S")})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
