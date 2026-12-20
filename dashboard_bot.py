import os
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

SIGNAL_HISTORY = []
RECORDED_KEYS = set()

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Live Web Trading Scanner</title>
    <style>
        body { font-family: Arial, sans-serif; background-color: #0f172a; color: #f8fafc; padding: 20px; margin: 0; }
        .header { max-width: 1050px; margin: 0 auto 20px auto; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; }
        h1 { color: #38bdf8; margin: 0; font-size: 24px; }
        .sub { color: #94a3b8; font-size: 13px; margin: 4px 0 0 0; }
        .sound-btn { background: #1e293b; color: #38bdf8; border: 1px solid #38bdf8; padding: 8px 14px; border-radius: 6px; cursor: pointer; font-weight: bold; }
        .table-wrap { overflow-x: auto; max-width: 1050px; margin: 0 auto 30px auto; border-radius: 10px; }
        table { width: 100%; border-collapse: collapse; background: #1e293b; }
        th, td { padding: 14px; text-align: center; border-bottom: 1px solid #334155; font-size: 14px; }
        th { background-color: #0284c7; color: white; }
        .BUY { background-color: #16a34a; color: white; padding: 5px 14px; border-radius: 6px; font-weight: bold; }
        .SELL { background-color: #dc2626; color: white; padding: 5px 14px; border-radius: 6px; font-weight: bold; }
        .WAIT { background-color: #475569; color: #e2e8f0; padding: 5px 14px; border-radius: 6px; }
        .bull { color: #4ade80; font-weight: bold; }
        .bear { color: #f87171; font-weight: bold; }
        h2 { text-align: center; color: #facc15; font-size: 18px; margin-bottom: 12px; }
    </style>
</head>
<body>
    <div class="header">
        <div>
            <h1>Live Web Trading Scanner</h1>
            <p class="sub" id="last-upd">Updated: {{ now }} UTC | Smooth Live Feed</p>
        </div>
        <button class="sound-btn" onclick="enableAudio()" id="audio-btn">Enable Sound Alert</button>
    </div>
    
    <div class="table-wrap">
        <table>
            <thead>
                <tr>
                    <th>Symbol</th>
                    <th>Current Price</th>
                    <th>Trend (EMA50)</th>
                    <th>Order Flow</th>
                    <th>Liquidity</th>
                    <th>RSI (14)</th>
                    <th>MACD</th>
                    <th>Signal</th>
                </tr>
            </thead>
            <tbody id="market-body">
                {% for row in data %}
                <tr>
                    <td><strong>{{ row.name }}</strong></td>
                    <td>{{ row.price }}</td>
                    <td class="{{ row.trend_cls }}">{{ row.trend }}</td>
                    <td>{{ row.flow }}</td>
                    <td>{{ row.liquidity }}</td>
                    <td>{{ row.rsi }}</td>
                    <td class="{{ row.macd_cls }}">{{ row.macd_txt }}</td>
                    <td><span class="{{ row.signal }}">{{ row.signal }}</span></td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
    </div>

    <h2>Recent Confirmed Signals History</h2>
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
                {% for item in history %}
                <tr>
                    <td>{{ item.time }}</td>
                    <td><strong>{{ item.symbol }}</strong></td>
                    <td><span class="{{ item.signal }}">{{ item.signal }}</span></td>
                    <td>{{ item.price }}</td>
                    <td>{{ item.flow }}</td>
                    <td>{{ item.rsi }}</td>
                </tr>
                {% else %}
                <tr><td colspan="6" style="color: #94a3b8;">No signals triggered yet. Waiting for confirmation...</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>

    <script>
        let audioAllowed = false;
        let lastCount = {{ history|length }};

        function enableAudio() {
            audioAllowed = true;
            document.getElementById('audio-btn').innerText = 'Sound Active';
            document.getElementById('audio-btn').style.color = '#4ade80';
            document.getElementById('audio-btn').style.borderColor = '#4ade80';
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

        async function refreshData() {
            try {
                const res = await fetch('/api/scan');
                const payload = await res.json();
                document.getElementById('last-upd').innerText = 'Updated: ' + payload.now + ' UTC | Smooth Live Feed';

                const mBody = document.getElementById('market-body');
                mBody.innerHTML = '';
                payload.data.forEach(row => {
                    mBody.innerHTML += `
                        <tr>
                            <td><strong>${row.name}</strong></td>
                            <td>${row.price}</td>
                            <td class="${row.trend_cls}">${row.trend}</td>
                            <td>${row.flow}</td>
                            <td>${row.liquidity}</td>
                            <td>${row.rsi}</td>
                            <td class="${row.macd_cls}">${row.macd_txt}</td>
                            <td><span class="${row.signal}">${row.signal}</span></td>
                        </tr>
                    `;
                });

                if (payload.history.length > 0) {
                    if (payload.history.length > lastCount) playBeep();
                    lastCount = payload.history.length;
                    const hBody = document.getElementById('history-body');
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

        setInterval(refreshData, 5000);
    </script>
</body>
</html>
"""

def scan_market():
    results = []
    for name, ticker in SYMBOLS.items():
        try:
            df = yf.download(ticker, period="2d", interval="5m", progress=False)
            if df is None or len(df) < 55:
                continue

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
