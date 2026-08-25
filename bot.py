import os
import requests
import pandas as pd
from flask import Flask
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

BOT_TOKEN = os.environ.get("BOT_TOKEN")

app = Flask(__name__)

@app.route("/")
def home():
    return "ToolTrader VN đang chạy!"

def get_signal(symbol="BTCUSDT", interval="15m"):
    url = "https://api.binance.com/api/v3/klines"
    params = {
        "symbol": symbol,
        "interval": interval,
        "limit": 100
    }

    data = requests.get(url, params=params, timeout=10).json()

    df = pd.DataFrame(data, columns=[
        "time", "open", "high", "low", "close", "volume",
        "close_time", "quote_volume", "trades",
        "buy_base", "buy_quote", "ignore"
    ])

    df["close"] = df["close"].astype(float)

    # EMA
    df["ema9"] = df["close"].ewm(span=9).mean()
    df["ema21"] = df["close"].ewm(span=21).mean()

    # RSI
    delta = df["close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss
    df["rsi"] = 100 - (100 / (1 + rs))

    last = df.iloc[-1]

    buy_score = 0
    sell_score = 0

    if last["ema9"] > last["ema21"]:
        buy_score += 1
    else:
        sell_score += 1

    if last["rsi"] < 30:
        buy_score += 1
    elif last["rsi"] > 70:
        sell_score += 1

    total = buy_score + sell_score

    if total == 0:
        buy_probability = 50
        sell_probability = 50
    else:
        buy_probability = round(buy_score / total * 100)
        sell_probability = 100 - buy_probability

    if buy_probability > sell_probability:
        signal = "🟢 MUA"
    elif sell_probability > buy_probability:
        signal = "🔴 BÁN"
    else:
        signal = "⚪ CHỜ"

    return signal, buy_probability, sell_probability, last["close"], last["rsi"]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 TOOLTRADER VN\n\n"
        "Dùng:\n"
        "/predict BTCUSDT\n\n"
        "Ví dụ:\n"
        "/predict BTCUSDT\n"
        "/predict ETHUSDT"
    )


async def predict(update: Update, context: ContextTypes.DEFAULT_TYPE):
    symbol = "BTCUSDT"

    if context.args:
        symbol = context.args[0].upper()

    try:
        signal, buy, sell, price, rsi = get_signal(symbol)

        message = (
            f"📊 {symbol}\n\n"
            f"💰 Giá: {price:.4f}\n"
            f"📈 RSI: {rsi:.2f}\n\n"
            f"🟢 Xác suất MUA: {buy}%\n"
            f"🔴 Xác suất BÁN: {sell}%\n\n"
            f"👉 Tín hiệu: {signal}\n\n"
            f"⚠️ Đây chỉ là tín hiệu phân tích, không đảm bảo lợi nhuận."
        )

        await update.message.reply_text(message)

    except Exception as e:
        await update.message.reply_text(
            f"❌ Không lấy được dữ liệu cho {symbol}.\n"
            f"Hãy kiểm tra mã coin."
        )


def run_bot():
    application = Application.builder().token(BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("predict", predict))

    application.run_polling()


if __name__ == "__main__":
    import threading

    threading.Thread(target=run_bot, daemon=True).start()

    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 10000))
    )
