import yfinance as yf
import pandas as pd
import ta
import time
import requests
import os
from datetime import datetime

# ============================================
# TELEGRAM SETTINGS
# ============================================

BOT_TOKEN = "YOUR_NEW_BOT_TOKEN"
CHAT_ID = "7525675923"

# ============================================
# FOREX PAIRS
# ============================================

PAIRS = {
    "EURUSD=X": "EUR/USD",
    "GBPUSD=X": "GBP/USD",
    "USDJPY=X": "USD/JPY",
    "AUDUSD=X": "AUD/USD",
    "GC=F": "GOLD"
}

# ============================================
# TELEGRAM FUNCTION
# ============================================

def send_telegram(message):

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    data = {
        "chat_id": CHAT_ID,
        "text": message
    }

    requests.post(url, data=data)

# ============================================
# LAST SIGNAL STORAGE
# ============================================

SIGNAL_FILE = "last_signals.txt"

if not os.path.exists(SIGNAL_FILE):

    with open(SIGNAL_FILE, "w") as f:
        f.write("")

def load_last_signals():

    signals = {}

    with open(SIGNAL_FILE, "r") as f:

        for line in f.readlines():

            if ":" in line:

                pair, signal = line.strip().split(":")
                signals[pair] = signal

    return signals

def save_last_signal(pair, signal):

    signals = load_last_signals()

    signals[pair] = signal

    with open(SIGNAL_FILE, "w") as f:

        for p, s in signals.items():
            f.write(f"{p}:{s}\n")

# ============================================
# GET MARKET DATA
# ============================================

def get_data(pair):

    df = yf.download(
        pair,
        period="2d",
        interval="1m",
        auto_adjust=True,
        progress=False
    )

    if df.empty:
        return None

    df.dropna(inplace=True)

    # SAFE COLUMN FIXES
    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    # Convert DataFrame columns to Series
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]

    if isinstance(high, pd.DataFrame):
        high = high.iloc[:, 0]

    if isinstance(low, pd.DataFrame):
        low = low.iloc[:, 0]

    # RSI
    df["rsi"] = ta.momentum.RSIIndicator(close).rsi()

    # MACD
    macd = ta.trend.MACD(close)

    df["macd"] = macd.macd()
    df["macd_signal"] = macd.macd_signal()

    # EMA 50
    df["ema50"] = ta.trend.EMAIndicator(
        close,
        window=50
    ).ema_indicator()

    # EMA 200
    df["ema200"] = ta.trend.EMAIndicator(
        close,
        window=200
    ).ema_indicator()

    # ATR
    atr_indicator = ta.volatility.AverageTrueRange(
        high=high,
        low=low,
        close=close,
        window=14
    )

    df["atr"] = atr_indicator.average_true_range()

    return (df, close)

# ============================================
# AI SIGNAL LOGIC
# ============================================

def check_signal(pair):

    data = get_data(pair)

    if data is None:
        return None

    df, close = data

    last = df.iloc[-1]

    # SAFE VALUES
    close_price = close.iloc[-1].item()

    rsi = last["rsi"].item()
    macd_value = last["macd"].item()
    macd_signal = last["macd_signal"].item()

    ema50 = last["ema50"].item()
    ema200 = last["ema200"].item()

    atr = last["atr"].item()

    # ====================================
    # AI SCORING SYSTEM
    # ====================================

    buy_score = 0
    sell_score = 0

    # TREND
    if ema50 > ema200:
        buy_score += 30
    else:
        sell_score += 30

    # RSI
    if rsi < 55:
        buy_score += 25

    if rsi > 45:
        sell_score += 25

    # MACD
    if macd_value > macd_signal:
        buy_score += 45

    if macd_value < macd_signal:
        sell_score += 45

    # ====================================
    # SIGNAL DECISION
    # ====================================

    signal = None
    confidence = 0

    if buy_score >= 60:
        signal = "BUY"
        confidence = buy_score

    elif sell_score >= 60:
        signal = "SELL"
        confidence = sell_score

    # ====================================
    # TAKE PROFIT / STOP LOSS
    # ====================================

    tp = None
    sl = None

    if signal == "BUY":

        sl = close_price - (atr * 1.5)
        tp = close_price + (atr * 3)

    elif signal == "SELL":

        sl = close_price + (atr * 1.5)
        tp = close_price - (atr * 3)

    return {
        "signal": signal,
        "price": round(close_price, 5),
        "rsi": round(rsi, 2),
        "confidence": confidence,
        "tp": round(tp, 5) if tp else None,
        "sl": round(sl, 5) if sl else None
    }

# ============================================
# MAIN BOT LOOP
# ============================================

print("===================================")
print("AI FOREX BOT STARTED")
print("FAST SCALPING MODE ENABLED")
print("Scanning Every 30 Seconds...")
print("===================================")

while True:

    try:

        last_signals = load_last_signals()

        for pair_symbol, pair_name in PAIRS.items():

            try:

                result = check_signal(pair_symbol)

                if result is None:
                    print(f"No data for {pair_name}")
                    continue

                signal = result["signal"]

                print(
                    f"{pair_name} | "
                    f"Price: {result['price']} | "
                    f"RSI: {result['rsi']} | "
                    f"Signal: {signal}"
                )

                if signal is not None:

                    previous_signal = last_signals.get(pair_name)

                    if previous_signal != signal:

                        message = f"""
🔥 AI FOREX SIGNAL 🔥

📈 Pair: {pair_name}

🟢 Signal: {signal}

💰 Entry: {result['price']}

🎯 Take Profit: {result['tp']}

🛑 Stop Loss: {result['sl']}

📊 RSI: {result['rsi']}

🤖 Confidence: {result['confidence']}%

⏰ Timeframe: 1M

🕒 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""

                        send_telegram(message)

                        print("SIGNAL SENT TO TELEGRAM")

                        save_last_signal(pair_name, signal)

                    else:
                        print("Duplicate signal skipped")

                else:
                    print("No signal")

            except Exception as pair_error:

                print(f"ERROR IN {pair_name}: {pair_error}")

    except Exception as e:

        print("MAIN ERROR:", e)

    print("Waiting 30 seconds...\n")

    # CHECK EVERY 30 SECONDS
    time.sleep(30)