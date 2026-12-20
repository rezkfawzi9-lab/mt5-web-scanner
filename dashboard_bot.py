import os
import time
import threading
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template_string
import yfinance as yf
import pandas as pd

app = Flask(__name__)

SYMBOLS = {
    "XAUUSD (Gold)": "GC=F",
    "EURUSD": "EURUSD=X",
    "GBPUSD": "GBPUSD=X",
    "BTCUSD": "BTC-USD"
}

LIVE_MARKET = []
SIGNAL_HISTORY = []
RECORDED_KEYS = set()
LAST_UPDATE = "Connecting..."

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Live Institutional Scanner</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, sans-serif; background-color: #0b0e11; color: #eaecef; padding: 20px; margin: 0; }
        .top-bar { display: flex; justify-content: space-between; align-items: center; max-width: 1100px; margin: 0 auto 20px auto; border-bottom: 1px solid #2b3139; padding-bottom: 15px; flex-wrap: wrap; gap: 10px; }
        h1 { color: #f0b90b; margin: 0; font-size: 22px; }
        .live-badge { background: rgba(14, 203, 129, 0.15); color: #0ecb81; padding: 6px 14px; border-radius: 20px; font-size: 13px; font-weight: bold; display: flex; align-items: center; gap: 8px; }
        .dot { height: 9px; width: 9px; background-color: #0ecb81; border-radius: 50%; display: inline-block; animation: pulse 1.2s infinite; }
        @keyframes pulse { 0% { opacity: 1; } 50% { opacity: 0.2; } 100% { opacity: 1; } }
        .table-wrap { overflow-x: auto; max-width: 1100px; margin: 0 auto 30px auto; border-radius: 10px; border: 1px solid #2b3139; }
        table { width: 100%; border-collapse: collapse; background: #181a20; }
        th, td { padding: 14px; text-align: center; border-bottom: 1px solid #2b3139; font-size: 14px; }
        th { background-color: #1e2329; color: #848e9c; font-weight: 600; }
        .BUY { background-color: #0ecb81; color: #000; padding: 5px 14px; border-radius: 6px; font-weight: bold; }
        .SELL { background-color: #f6465d; color: #fff; padding: 5px 14px; border-radius: 6px; font-weight: bold; }
        .WAIT { background-color: #2b3139; color: #848e9c; padding: 5px 14px; border-radius: 6px; }
        .bull { color: #0ecb81; font-weight: bold; }
        .bear { color: #f6465d; font-weight: bold; }
        h2 { max-width: 1100px; margin: 0 auto 12px auto; color: #f0b90b; font-size: 18px; }
        .sound-btn { background: #2b3139; color: #eaecef; border: none; padding: 6px 12px; border-radius: 6px; cursor: pointer; font-size: 12px; }
    </style>
</head>
<body>
    <div class="top-bar">
        <h1>Real-Time Liquidity & Order Flow Scanner</h1>
        <div style="display:flex; gap:10px; align-items:center;">
            <button class="sound-btn" onclick="enableAudio()" id="audio-btn">Enable Sound Alert</button>
            <div class="live-badge"><span class="dot"></span> <span id="status-txt">LIVE STREAM</span></div>
        </div>
    </div>
    
    <div class="table-wrap">
        <table>
            <thead>
                <tr>
                    <th>Symbol</th>
                    <th>Live Price</th>
                    <th>Trend (EMA50)</th>
                    <th>Order Flow</th>
                    <th>Liquidity</th>
                    <th>RSI (14)</th>
                    <th>MACD</th>
                    <th>Signal</th>
                </tr>
            </thead>
            <tbody id="market-body"></tbody>
        </table>
    </div>

    <h2>Confirmed High-Accuracy Signals Log</h2>
    <div class="table-wrap">
        <table>
            <thead>
                <tr>
                    <th>Time (UTC)</th>
                    <th>Symbol</th>
                    <th>Signal</th>
                    <th>Entry Price</th>
                    <th>Order Flow</th>
                    <th>RSI (14)</th>
                </tr>
            </thead>
            <tbody id="history-body">
                <tr><td colspan="6" style="color: #848e9c;">Scanning live market conditions...</td></tr>
            </tbody>
        </table>
    </div>

    <script>
        let audioAllowed = false;
        let lastHistoryCount = 0;

        function enableAudio() {
            audioAllowed = true;
            document.getElementById('audio-btn').innerText = 'Sound Active';
            document.getElementById('audio-btn').style.color = '#0ecb81';
        }

        function playBeep() {
            if (!audioAllowed) return;
            try {
                const ctx = new (window.AudioContext || window.webkitAudioContext)();
                const osc = ctx.createOscillator();
                osc.type = 'sine';
                osc.frequency.setValueAtTime(880, ctx.currentTime);
                osc.connect(ctx.destination);
                osc.start();
                osc.stop(ctx.currentTime + 0.25);
            } catch (e) {}
        }

        async function updateLiveFeed() {
            try {
                const res = await fetch('/api/live');
                const payload = await res.json();
                document.getElementById('status-txt').innerText = 'LIVE • ' + payload.updated + ' UTC';

                const mBody = document.getElementById('market-body');
                mBody.innerHTML = '';
                payload.market.forEach(row => {
                    mBody.innerHTML += `
                        <tr>
                            <td><strong>${row.name}</strong></td>
                            <td style="font-weight:bold; color:#fff;">${row.price}</td>
                            <td class="${row.trend_cls}">${row.trend}</td>
                            <td>${row.flow}</td>
                            <td>${row.liquidity}</td>
                            <td>${row.rsi}</td>
                            <td class="${row.macd_cls}">${row.macd_txt}</td>
                            <td><span class="${row.signal}">${row.signal}</span></td>
                        </tr>
                    `;
                });

                const hBody = document.getElementById('history-body');
                if (payload.history.length > 0) {
                    if (payload.history.length > lastHistoryCount && lastHistoryCount !== 0) {
                        playBeep();
                    }
                    lastHistoryCount = payload.history.length;
                    hBody.innerHTML = '';
                    payload.history.forEach(item => {
                        hBody.innerHTML += `
                            <tr>
                                <td>${item.time}</td>
                                <td><strong>${item.symbol}</strong></td>
                                <td><span class="${item.signal}">${item.signal}</span></td>
                                <td>${item.price}</td>
                                <td>${item.flow}</td>
                                <td>${item.rsi}</td>
                            </tr>
                        `;
                    });
                }
            } catch (e) {}
        }

        updateLiveFeed();
        setInterval(updateLiveFeed, 3000);
    </script>
</body>
</html>
"""

def analyze_ticker(name, ticker):
    df = yf.download(ticker, period="2d", interval="5m", progress=False)
    if df is None or len(df) < 55:
        return None

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df['ema50'] = df['Close'].ewm(span=50, adjust=False).mean()

    delta = df['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['rsi'] = 100 - (100 / (1 + rs))

    ema12 = df['Close'].ewm(span=12, adjust=False).mean()
    ema26 = df['Close'].ewm(span=26, adjust=False).mean()
    df['macd'] = ema12 - ema26
    df['macd_signal'] = df['macd'].ewm(span=9, adjust=False).mean()
    df['macd_hist'] = df['macd'] - df['macd_signal']
    df['vol_avg'] = df['Volume'].rolling(window=20).mean()

    live = df.iloc[-1]
    closed = df.iloc[-2]
    prev_closed = df.iloc[-3]
    candle_time = str(df.index[-2])

    candle_range = closed['High'] - closed['Low']
    buy_pressure = (closed['Close'] - closed['Low']) / candle_range if candle_range > 0 else 0.5
    sell_pressure = (closed['High'] - closed['Close']) / candle_range if candle_range > 0 else 0.5

    vol_ratio = round(closed['Volume'] / closed['vol_avg'], 2) if closed['vol_avg'] > 0 else 1.0
    high_liq = vol_ratio > 1.25 or closed['Volume'] == 0

    recent_low = df['Low'].iloc[-12:-2].min()
    recent_high = df['High'].iloc[-12:-2].max()
    swept_low = closed['Low'] < recent_low and closed['Close'] > recent_low
    swept_high = closed['High'] > recent_high and closed['Close'] < recent_high

    uptrend = closed['Close'] > closed['ema50']
    macd_bull = closed['macd'] > closed['macd_signal'] and closed['macd_hist'] > prev_closed['macd_hist']
    macd_bear = closed['macd'] < closed['macd_signal'] and closed['macd_hist'] < prev_closed['macd_hist']

    signal = "WAIT"
    if uptrend and (swept_low or high_liq) and buy_pressure >= 0.65 and (35 <= closed['rsi'] <= 58) and macd_bull:
        signal = "BUY"
    elif (not uptrend) and (swept_high or high_liq) and sell_pressure >= 0.65 and (42 <= closed['rsi'] <= 65) and macd_bear:
        signal = "SELL"

    flow_text = f"Buy {int(buy_pressure*100)}%" if buy_pressure >= 0.5 else f"Sell {int(sell_pressure*100)}%"
    liq_text = "Liquidity Sweep" if (swept_low or swept_high) else (f"High Vol ({vol_ratio}x)" if vol_ratio > 1.25 else "Normal")
    live_price = round(float(live['Close']), 5)
    rsi_val = round(float(closed['rsi']), 2)

    if signal in ["BUY", "SELL"]:
        key = f"{name}_{candle_time}_{signal}"
        if key not in RECORDED_KEYS:
            RECORDED_KEYS.add(key)
            SIGNAL_HISTORY.insert(0, {
                "time": datetime.now(timezone.utc).strftime("%H:%M:%S"),
                "symbol": name,
                "signal": signal,
                "price": live_price,
                "flow": flow_text,
                "rsi": rsi_val
            })
            if len(SIGNAL_HISTORY) > 20:
                SIGNAL_HISTORY.pop()

    return {
        "name": name,
        "price": live_price,
        "trend": "Uptrend" if uptrend else "Downtrend",
        "trend_cls": "bull" if uptrend else "bear",
        "flow": flow_text,
        "liquidity": liq_text,
        "rsi": rsi_val,
        "macd_txt": "Strong Bull" if macd_bull else ("Strong Bear" if macd_bear else "Weak/Flat"),
        "macd_cls": "bull" if macd_bull else ("bear" if macd_bear else ""),
        "signal": signal
    }

def background_worker():
    global LIVE_MARKET, LAST_UPDATE
    while True:
        batch = []
        for name, ticker in SYMBOLS.items():
            try:
                res = analyze_ticker(name, ticker)
                if res:
                    batch.append(res)
            except Exception:
                pass
        if batch:
            LIVE_MARKET = batch
            LAST_UPDATE = datetime.now(timezone.utc).strftime("%H:%M:%S")
        time.sleep(3)

threading.Thread(target=background_worker, daemon=True).start()

@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route("/api/live")
def api_live():
    return jsonify({
        "updated": LAST_UPDATE,
        "market": LIVE_MARKET,
        "history": SIGNAL_HISTORY
    })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
