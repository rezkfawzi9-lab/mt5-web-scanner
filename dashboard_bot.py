import os
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

SYMBOLS = ["XAUUSD", "BRENT", "EURUSD", "GBPUSD", "BTCUSD"]
LATEST_STATE = {
    s: {"name": s, "price": "Waiting TV...", "ob_type": "Listening...", "ob_cls": "", "zone": "-", "impulse": "TradingView", "sig": "WAIT", "sig_cls": "WAIT"}
    for s in SYMBOLS
}
HISTORY = []
SIG_COUNTER = 0

@app.route("/webhook", methods=["POST"])
def webhook():
    global SIG_COUNTER
    try:
        data = request.get_json(force=True, silent=True) or {}
        raw_sym = str(data.get("symbol", "UNKNOWN")).upper()
        sig = str(data.get("signal", "BUY")).upper()
        price = str(data.get("price", "-"))
        zone = str(data.get("zone", "TradingView OB"))

        matched_sym = raw_sym
        for s in SYMBOLS:
            if s in raw_sym:
                matched_sym = s
                break

        is_buy = "BUY" in sig or "BULL" in sig or "LONG" in sig
        clean_sig = "BUY" if is_buy else "SELL"
        cls = "BUY" if is_buy else "SELL"
        ob_txt = "Bullish OB (TV)" if is_buy else "Bearish OB (TV)"
        ob_cls = "bull" if is_buy else "bear"

        SIG_COUNTER += 1
        now_utc = datetime.now(timezone.utc).strftime("%H:%M:%S")

        LATEST_STATE[matched_sym] = {
            "name": matched_sym,
            "price": price,
            "ob_type": ob_txt,
            "ob_cls": ob_cls,
            "zone": zone,
            "impulse": "TV Instant",
            "sig": clean_sig,
            "sig_cls": cls
        }

        HISTORY.insert(0, {
            "id": SIG_COUNTER,
            "t": now_utc,
            "s": matched_sym,
            "sig": clean_sig,
            "cls": cls,
            "p": price,
            "info": f"{ob_txt} | Zone: {zone}"
        })
        if len(HISTORY) > 30:
            HISTORY.pop()

        return jsonify({"status": "ok", "id": SIG_COUNTER}), 200
    except Exception as e:
        return jsonify({"status": "error", "msg": str(e)}), 400

@app.route("/")
def home():
    return render_template("index.html", data=list(LATEST_STATE.values()), hist=HISTORY, sig_id=SIG_COUNTER, now=datetime.now(timezone.utc).strftime("%H:%M:%S"))

@app.route("/api")
def api():
    return jsonify({"data": list(LATEST_STATE.values()), "hist": HISTORY, "sig_id": SIG_COUNTER, "now": datetime.now(timezone.utc).strftime("%H:%M:%S")})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
