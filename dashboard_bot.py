import os
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template
import yfinance as yf
import pandas as pd

app = Flask(__name__)
SYMBOLS = {"XAUUSD": ["GC=F", "XAUUSD=X", "GLD"], "Brent Oil": ["BZ=F"], "EURUSD": ["EURUSD=X"], "GBPUSD": ["GBPUSD=X"], "BTCUSD": ["BTC-USD"]}
TIMEFRAMES = ["5m", "15m"]
HISTORY, SEEN = [], set()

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
                ph, pl, pc_val = df['High'].iloc[-25:-1].max(), df['Low'].iloc[-25:-1].min(), df['Close'].iloc[-2]
                pp = (ph + pl + pc_val) / 3
                r1, s1 = (2 * pp) - pl, (2 * pp) - ph
                near_s1 = abs(pr - s1) <= (ph - pl) * 0.12 or pr <= s1
                near_r1 = abs(pr - r1) <= (ph - pl) * 0.12 or pr >= r1
                piv_txt = "S1 Supp" if near_s1 else ("R1 Res" if near_r1 else "Mid")
                piv_cls = "bull" if near_s1 else ("bear" if near_r1 else "")
                bull_ob, bear_ob = False, False
                for i in range(-12, -3):
                    bar, nxt = df.iloc[i], df.iloc[i+1]
                    if bar['Close'] < bar['Open'] and (nxt['Close'] - nxt['Open']) > abs(bar['Close'] - bar['Open']) * 1.5 and bar['Low'] <= pr <= bar['High']:
                        bull_ob = True
                    if bar['Close'] > bar['Open'] and (nxt['Open'] - nxt['Close']) > abs(bar['Close'] - bar['Open']) * 1.5 and bar['Low'] <= pr <= bar['High']:
                        bear_ob = True
                ob_txt = "Bull OB" if bull_ob else ("Bear OB" if bear_ob else "None")
                ob_cls = "bull" if bull_ob else ("bear" if bear_ob else "")
                sw_l = c['Low'] < df['Low'].iloc[-15:-1].min() and c['Close'] > df['Low'].iloc[-15:-1].min()
                sw_h = c['High'] > df['High'].iloc[-15:-1].max() and c['Close'] < df['High'].iloc[-15:-1].max()
                liq_txt = "SSL" if sw_l else ("BSL" if sw_h else "Norm")
                liq_cls = "bull" if sw_l else ("bear" if sw_h else "")
                rng = c['High'] - c['Low']
                bp = (c['Close'] - c['Low']) / rng if rng > 0 else 0.5
                sp = (c['High'] - c['Close']) / rng if rng > 0 else 0.5
                vd = int((bp - sp) * 100)
                vr = round(c['Volume'] / c['vavg'], 2) if c['vavg'] > 0 else 1.0
                vd_txt = f"{'+' if vd>0 else ''}{vd}% ({vr}x)"
                body = abs(c['Close'] - c['Open'])
                b_pin = (min(c['Open'], c['Close']) - c['Low']) > body * 1.8 and bp > 0.55
                s_pin = (c['High'] - max(c['Open'], c['Close'])) > body * 1.8 and sp > 0.55
                b_eng = c['Close'] > c['Open'] and p['Close'] < p['Open'] and c['Close'] >= p['Open']
                s_eng = c['Close'] < c['Open'] and p['Close'] > p['Open'] and c['Close'] <= p['Open']
                cnd_txt = "Bull Pin/Eng" if (b_pin or b_eng) else ("Bear Pin/Eng" if (s_pin or s_eng) else "Neut")
                rv = round(float(c['rsi']), 1)
                b_div = c['Low'] < df['Low'].iloc[-10:-2].min() and rv > df['rsi'].iloc[-10:-2].min() and rv < 42
                s_div = c['High'] > df['High'].iloc[-10:-2].max() and rv < df['rsi'].iloc[-10:-2].max() and rv > 58
                rsi_txt = f"{rv} (B-Div)" if b_div else (f"{rv} (S-Div)" if s_div else f"{rv}")
                rsi_cls = "bull" if (b_div or rv <= 32) else ("bear" if (s_div or rv >= 68) else "")
                b_pts = sum([near_s1, bull_ob, sw_l, vd >= 25, (b_pin or b_eng), (b_div or rv <= 35)])
                s_pts = sum([near_r1, bear_ob, sw_h, vd <= -25, (s_pin or s_eng), (s_div or rv >= 65)])
                sig, sig_cls = "WAIT", "WAIT"
                if b_pts >= 4 and (b_pin or b_eng or vd >= 30):
                    sig, sig_cls = "BUY", "BUY"
                elif s_pts >= 4 and (s_pin or s_eng or vd <= -30):
                    sig, sig_cls = "SELL", "SELL"
                elif b_pts == 3 and (near_s1 or bull_ob or sw_l or b_div):
                    sig, sig_cls = "EARLY BUY", "EARLY_BUY"
                elif s_pts == 3 and (near_r1 or bear_ob or sw_h or s_div):
                    sig, sig_cls = "EARLY SELL", "EARLY_SELL"
                if sig != "WAIT" and f"{name}_{tf}_{df.index[-1]}_{sig}" not in SEEN:
                    SEEN.add(f"{name}_{tf}_{df.index[-1]}_{sig}")
                    HISTORY.insert(0, {"t": datetime.now(timezone.utc).strftime("%H:%M:%S"), "s": name, "tf": tf.upper(), "sig": sig, "cls": sig_cls, "p": pr, "info": f"{piv_txt} | {ob_txt} | {liq_txt} | {cnd_txt} | RSI:{rv}"})
                    if len(HISTORY) > 25:
                        HISTORY.pop()
                out.append({"name": name, "tf": tf.upper(), "price": pr, "piv": piv_txt, "pc": piv_cls, "ob": ob_txt, "oc": ob_cls, "liq": liq_txt, "lc": liq_cls, "vd": vd_txt, "cnd": cnd_txt, "rsi": rsi_txt, "rc": rsi_cls, "sig": sig, "sig_cls": sig_cls})
            except Exception:
                out.append({"name": name, "tf": tf.upper(), "price": "-", "piv": "-", "pc": "", "ob": "-", "oc": "", "liq": "-", "lc": "", "vd": "-", "cnd": "-", "rsi": "-", "rc": "", "sig": "WAIT", "sig_cls": "WAIT"})
    return out

@app.route("/")
def home():
    return render_template("index.html", data=scan(), hist=HISTORY, now=datetime.now(timezone.utc).strftime("%H:%M:%S"))

@app.route("/api")
def api():
    return jsonify({"data": scan(), "hist": HISTORY, "now": datetime.now(timezone.utc).strftime("%H:%M:%S")})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
