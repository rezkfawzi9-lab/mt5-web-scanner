import os
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template_string
import yfinance as yf
import pandas as pd

app = Flask(__name__)
SYMBOLS = {
    "XAUUSD": ["GC=F", "XAUUSD=X", "GLD"],
    "Brent Oil": ["BZ=F"],
    "EURUSD": ["EURUSD=X"],
    "GBPUSD": ["GBPUSD=X"],
    "BTCUSD": ["BTC-USD"]
}
TIMEFRAMES = ["5m", "15m"]
HISTORY = []
SEEN = set()

HTML = """<!DOCTYPE html>
<html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Reversal Sniper Scanner (5M & 15M)</title>
<style>
body{font-family:Arial,sans-serif;background:#0f172a;color:#f8fafc;padding:15px;margin:0}
.top{max-width:1250px;margin:0 auto 15px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px}
h1{color:#38bdf8;margin:0;font-size:21px} .sub{color:#94a3b8;font-size:12px;margin:3px 0 0}
button{background:#1e293b;color:#38bdf8;border:1px solid #38bdf8;padding:8px 14px;border-radius:6px;cursor:pointer;font-weight:bold}
.wrap{overflow-x:auto;max-width:1250px;margin:0 auto 22px;border-radius:10px}
table{width:100%;border-collapse:collapse;background:#1e293b}
th,td{padding:11px 8px;text-align:center;border-bottom:1px solid #334155;font-size:13px}
th{background:#0284c7;color:#fff}
.BUY{background:#16a34a;color:#fff;padding:4px 10px;border-radius:5px;font-weight:bold}
.SELL{background:#dc2626;color:#fff;padding:4px 10px;border-radius:5px;font-weight:bold}
.EARLY_BUY{background:#0d9488;color:#fff;padding:4px 9px;border-radius:5px;font-weight:bold;font-size:12px}
.EARLY_SELL{background:#d97706;color:#fff;padding:4px 9px;border-radius:5px;font-weight:bold;font-size:12px}
.WAIT{background:#475569;color:#e2e8f0;padding:4px 10px;border-radius:5px}
.bull{color:#4ade80;font-weight:bold} .bear{color:#f87171;font-weight:bold} .warn{color:#facc15;font-weight:bold}
h2{text-align:center;color:#facc15;font-size:17px;margin-bottom:10px}
</style></head><body>
<div class="top"><div><h1>🎯 Reversal Sniper Scanner (5M & 15M)</h1><p class="sub" id="upd">Liquidity • Order Block • Vol Delta • Pivots • RSI Div • Candles | {{now}} UTC</p></div>
<button onclick="enableSound()" id="btn">Enable Sound</button></div>
<div class="wrap"><table><thead><tr><th>Asset</th><th>TF</th><th>Price</th><th>Pivot Zone</th><th>Order Block</th><th>Liquidity</th><th>Vol Delta</th><th>Candle</th><th>RSI / Div</th><th>Signal</th></tr></thead>
<tbody id="mb">{% for r in data %}<tr><td><b>{{r.name}}</b></td><td><b>{{r.tf}}</b></td><td>{{r.price}}</td><td class="{{r.pc}}">{{r.piv}}</td><td class="{{r.oc}}">{{r.ob}}</td><td class="{{r.lc}}">{{r.liq}}</td><td>{{r.vd}}</td><td>{{r.cnd}}</td><td class="{{r.rc}}">{{r.rsi}}</td><td><span class="{{r.sig_cls}}">{{r.sig}}</span></td></tr>{% endfor %}</tbody></table></div>
<h2>Reversal & Early Alert Log</h2>
<div class="wrap"><table><thead><tr><th>Time (UTC)</th><th>Asset</th><th>TF</th><th>Alert Type</th><th>Price</th><th>Confluence Details</th></tr></thead>
<tbody id="hb">{% for h in hist %}<tr><td>{{h.t}}</td><td><b>{{h.s}}</b></td><td>{{h.tf}}</td><td><span class="{{h.cls}}">{{h.sig}}</span></td><td>{{h.p}}</td><td>{{h.info}}</td></tr>{% else %}<tr><td colspan="6" style="color:#94a3b8">Scanning 5M & 15M reversal zones...</td></tr>{% endfor %}</tbody></table></div>
<script>
let snd=false, cnt={{hist|length}}, audioCtx=null;
function playSingleBeep(){
    if(!snd)return;
    try{
        if(!audioCtx || audioCtx.state==='closed'){audioCtx=new(window.AudioContext||window.webkitAudioContext)();}
        if(audioCtx.state==='suspended'){audioCtx.resume();}
        let o=audioCtx.createOscillator(), g=audioCtx.createGain();
        o.type='sine'; o.frequency.setValueAtTime(880, audioCtx.currentTime);
        g.gain.setValueAtTime(0.3, audioCtx.currentTime);
        g.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime+0.25);
        o.connect(g); g.connect(audioCtx.destination);
        o.start(); o.stop(audioCtx.currentTime+0.26);
    }catch(e){}
}
function enableSound(){
    snd=true;
    document.getElementById('btn').innerText='Sound Active';
    document.getElementById('btn').style.color='#4ade80';
    playSingleBeep();
    if(navigator.wakeLock){navigator.wakeLock.request('screen').catch(()=>{});}
}
setInterval(()=>{if(snd && audioCtx && audioCtx.state==='suspended'){audioCtx.resume();}}, 30000);
setInterval(async()=>{try{let r=await(await fetch('/api')).json();document.getElementById('upd').innerText='Liquidity • Order Block • Vol Delta • Pivots • RSI Div • Candles | '+r.now+' UTC';
document.getElementById('mb').innerHTML=r.data.map(x=>`<tr><td><b>${x.name}</b></td><td><b>${x.tf}</b></td><td>${x.price}</td><td class="${x.pc}">${x.piv}</td><td class="${x.oc}">${x.ob}</td><td class="${x.lc}">${x.liq}</td><td>${x.vd}</td><td>${x.cnd}</td><td class="${x.rc}">${x.rsi}</td><td><span class="${x.sig_cls}">${x.sig}</span></td></tr>`).join('');
if(r.hist.length>0){if(r.hist.length>cnt)playSingleBeep();cnt=r.hist.length;document.getElementById('hb').innerHTML=r.hist.map(x=>`<tr><td>${x.t}</td><td><b>${x.s}</b></td><td>${x.tf}</td><td><span class="${x.cls}">${x.sig}</span></td><td>${x.p}</td><td>${x.info}</td></tr>`).join('')}}catch(e){}},5000);
</script></body></html>"""

def fetch_df(tk_list, tf):
    for tk in tk_list:
        try:
            df = yf.download(tk, period="5d", interval=tf, progress=False)
            if df is not None and len(df) >= 35:
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                return df, tk
        except Exception:
            pass
    return None, tk_list[0]

def scan():
    out = []
    for name, tk_list in SYMBOLS.items():
        for tf in TIMEFRAMES:
            try:
                df, used_tk = fetch_df(tk_list, tf)
                if df is None:
                    out.append({"name": name, "tf": tf.upper(), "price": "-", "piv": "-", "pc": "", "ob": "-", "oc": "", "liq": "-", "lc": "", "vd": "-", "cnd": "-", "rsi": "-", "rc": "", "sig": "WAIT", "sig_cls": "WAIT"})
                    continue

                d = df['Close'].diff()
                rs = d.where(d > 0, 0).rolling(14).mean() / (-d.where(d < 0, 0)).rolling(14).mean()
                df['rsi'] = 100 - (100 / (1 + rs))
                df['vavg'] = df['Volume'].rolling(20).mean()

                c, p = df.iloc[-1], df.iloc[-2]
                dec = 5 if "USD" in used_tk and "XAU" not in used_tk and "BTC" not in used_tk else 2
                pr = round(float(c['Close']), dec)

                # 1. Pivot Points (last 24 bars H/L/C)
                ph, pl, pc_val = df['High'].iloc[-25:-1].max(), df['Low'].iloc[-25:-1].min(), df['Close'].iloc[-2]
                pp = (ph + pl + pc_val) / 3
                r1, s1 = (2 * pp) - pl, (2 * pp) - ph
                near_s1 = abs(pr - s1) <= (ph - pl) * 0.12 or pr <= s1
                near_r1 = abs(pr - r1) <= (ph - pl) * 0.12 or pr >= r1
                piv_txt = "At S1 Support" if near_s1 else ("At R1 Resist" if near_r1 else "Mid Zone")
                piv_cls = "bull" if near_s1 else ("bear" if near_r1 else "")

                # 2. Order Block Detection (last strong displacement candle)
                bull_ob, bear_ob = False, False
                for i in range(-12, -3):
                    bar, nxt = df.iloc[i], df.iloc[i+1]
                    if bar['Close'] < bar['Open'] and (nxt['Close'] - nxt['Open']) > abs(bar['Close'] - bar['Open']) * 1.5:
                        if bar['Low'] <= pr <= bar['High']: bull_ob = True
                    if bar['Close'] > bar['Open'] and (nxt['Open'] - nxt['Close']) > abs(bar['Close'] - bar['Open']) * 1.5:
                        if bar['Low'] <= pr <= bar['High']: bear_ob = True
                ob_txt = "Bull OB" if bull_ob else ("Bear OB" if bear_ob else "None")
                ob_cls = "bull" if bull_ob else ("bear" if bear_ob else "")

                # 3. Liquidity Sweep
                sw_l = c['Low'] < df['Low'].iloc[-15:-1].min() and c['Close'] > df['Low'].iloc[-15:-1].min()
                sw_h = c['High'] > df['High'].iloc[-15:-1].max() and c['Close'] < df['High'].iloc[-15:-1].max()
                liq_txt = "SSL Swept" if sw_l else ("BSL Swept" if sw_h else "Normal")
                liq_cls = "bull" if sw_l else ("bear" if sw_h else "")

                # 4. Volume Delta & Buying/Selling Pressure
                rng = c['High'] - c['Low']
                bp = (c['Close'] - c['Low']) / rng if rng > 0 else 0.5
                sp = (c['High'] - c['Close']) / rng if rng > 0 else 0.5
                vol_delta = int((bp - sp) * 100)
                vr = round(c['Volume'] / c['vavg'], 2) if c['vavg'] > 0 else 1.0
                vd_txt = f"{'+' if vol_delta>0 else ''}{vol_delta}% ({vr}x)"

                # 5. Reversal Candlestick Patterns
                body = abs(c['Close'] - c['Open'])
                l_wick = min(c['Open'], c['Close']) - c['Low']
                u_wick = c['High'] - max(c['Open'], c['Close'])
                bull_pin = l_wick > body * 1.8 and bp > 0.55
                bear_pin = u_wick > body * 1.8 and sp > 0.55
                bull_eng = c['Close'] > c['Open'] and p['Close'] < p['Open'] and c['Close'] >= p['Open']
                bear_eng = c['Close'] < c['Open'] and p['Close'] > p['Open'] and c['Close'] <= p['Open']
                cnd_txt = "Bull Pin/Eng" if (bull_pin or bull_eng) else ("Bear Pin/Eng" if (bear_pin or bear_eng) else "Neutral")

                # 6. RSI & Divergence
                rv = round(float(c['rsi']), 1)
                bull_div = c['Low'] < df['Low'].iloc[-10:-2].min() and rv > df['rsi'].iloc[-10:-2].min() and rv < 42
                bear_div = c['High'] > df['High'].iloc[-10:-2].max() and rv < df['rsi'].iloc[-10:-2].max() and rv > 58
                rsi_txt = f"{rv} (Bull Div)" if bull_div else (f"{rv} (Bear Div)" if bear_div else f"{rv}")
