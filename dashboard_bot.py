import os
from datetime import datetime
from flask import Flask, render_template_string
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
    <meta http-equiv="refresh" content="15">
    <title>Pro Trading Signal Scanner</title>
    <style>
        body { font-family: Arial, sans-serif; background-color: #0f172a; color: #f8fafc; padding: 20px; margin: 0; }
        h1 { text-align: center; color: #38bdf8; margin-bottom: 5px; }
        p.sub { text-align: center; color: #94a3b8; margin-bottom: 25px; font-size: 14px; }
        .table-wrap { overflow-x: auto; max-width: 1050px; margin: 0 auto 30px auto; border-radius: 10px; }
        table { width: 100%; border-collapse: collapse; background: #1e293b; }
        th, td { padding: 14px; text-align: center; border-bottom: 1px solid #334155; font-size: 14px; }
        th { background-color: #0284c7; color: white; }
        .BUY { background-color: #16a34a; color: white; padding: 5px 12px; border-radius: 6px; font-weight: bold; }
        .SELL { background-color: #dc2626; color: white; padding: 5px 12px; border-radius: 6px; font-weight: bold; }
        .WAIT { background-color: #475569; color: #e2e8f0; padding: 5px 12px; border-radius: 6px; }
        .bull { color: #4ade80; font-weight: bold; }
        .bear { color: #f87171; font-weight: bold; }
        h2 { text-align: center; color: #facc15; font-size: 18px; margin-bottom: 12px; }
    </style>
</head>
<body>
    <h1>Live Web Trading Scanner</h1>
    <p class="sub">Updated: {{ now }} UTC | Auto-refreshes every 15s</p>
    
    <div class="table-wrap">
        <table>
            <tr>
                <th>Symbol</th>
                <th>Current Price</th>
                <th>Order Flow</th>
                <th>Liquidity</th>
                <th>RSI (14)</th>
                <th>MACD</th>
                <th>Signal</th>
            </tr>
            {% for row in data %}
            <tr>
                <td><strong>{{ row.name }}</strong></td>
                <td>{{ row.price }}</td>
                <td>{{ row.flow }}</td>
                <td>{{ row.liquidity }}</td>
                <td>{{ row.rsi }}</td>
                <td class="{{ row.macd_cls }}">{{ row.macd_txt }}</td>
                <td><span class="{{ row.signal }}">{{ row.signal }}</span></td>
            </tr>
            {% endfor %}
        </table>
    </div>

    <h2>Recent Confirmed Signals History</h2>
    <div class="table-wrap">
        <table>
            <tr>
                <th>Time (UTC)</th>
                <th>Symbol</th>
                <th>Signal</th>
                <th>Entry Price</th>
                <th>Order Flow</th>
                <th>RSI (14)</th>
            </tr>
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
        </table>
    </div>
</body>
</html>
"""

def scan_market():
    results = []
    for name, ticker in SYMBOLS.items():
        try:
            df = yf.download(ticker, period="2d", interval="5m", progress=False)
            if df is None or len(df) < 50:
                continue

            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)

            delta = df['Close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            df['rsi'] = 100 - (100 / (1 + rs))

            ema12 = df['Close'].ewm(span=12, adjust=False).mean()
            ema26 = df['Close'].ewm(span=26, adjust=False).mean()
            df['macd'] = ema12 - ema26
            df['macd_signal'] = df['macd'].ewm(span=9, adjust=False).mean()
            df['vol_avg'] = df['Volume'].rolling(window=20).mean()

            curr = df.iloc[-2]
            candle_time = str(df.index[-2])
            candle_range = curr['High'] - curr['Low']
            buy_pressure = (curr['Close'] - curr['Low']) / candle_range if candle_range > 0 else 0.5
            sell_pressure = (curr['High'] - curr['Close']) / candle_range if candle_range > 0 else 0.5

            vol_ratio = round(curr['Volume'] / curr['vol_avg'], 2) if curr['vol_avg'] > 0 else 1.0
            high_liq = vol_ratio > 1.3 or curr['Volume'] == 0

            recent_low = df['Low'].iloc[-12:-2].min()
            recent_high = df['High'].iloc[-12:-2].max()
            swept_low = curr['Low'] < recent_low and curr['Close'] > recent_low
            swept_high = curr['High'] > recent_high and curr['Close'] < recent_high

            macd_bull = curr['macd'] > curr['macd_signal']
            signal = "WAIT"
            if (swept_low or high_liq) and buy_pressure >= 0.65 and curr['rsi'] < 45 and macd_bull:
                signal = "BUY"
            elif (swept_high or high_liq) and sell_pressure >= 0.65 and curr['rsi'] > 55 and not macd_bull:
                signal = "SELL"

            flow_text = f"Buy {int(buy_pressure*100)}%" if buy_pressure >= 0.5 else f"Sell {int(sell_pressure*100)}%"
            liq_text = "High Sweep/Vol" if (swept_low or swept_high or vol_ratio > 1.3) else "Normal"
            price_val = round(float(curr['Close']), 5)
            rsi_val = round(float(curr['rsi']), 2)

            if signal in ["BUY", "SELL"]:
                key = f"{name}_{candle_time}_{signal}"
                if key not in RECORDED_KEYS:
                    RECORDED_KEYS.add(key)
                    SIGNAL_HISTORY.insert(0, {
                        "time": datetime.utcnow().strftime("%H:%M:%S"),
                        "symbol": name,
                        "signal": signal,
                        "price": price_val,
                        "flow": flow_text,
                        "rsi": rsi_val
                    })
                    if len(SIGNAL_HISTORY) > 15:
                        SIGNAL_HISTORY.pop()

            results.append({
                "name": name,
                "price": price_val,
                "flow": flow_text,
                "liquidity": liq_text,
                "rsi": rsi_val,
                "macd_txt": "Bullish" if macd_bull else "Bearish",
                "macd_cls": "bull" if macd_bull else "bear",
                "signal": signal
            })
        except Exception:
            results.append({
                "name": name, "price": "Error", "flow": "-",
                "liquidity": "-", "rsi": "-", "macd_txt": "-",
                "macd_cls": "", "signal": "WAIT"
            })
    return results

@app.route("/")
def index():
    market_data = scan_market()
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    return render_template_string(HTML_TEMPLATE, data=market_data, history=SIGNAL_HISTORY, now=now_str)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
