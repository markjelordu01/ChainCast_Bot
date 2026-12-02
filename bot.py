from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
import asyncio
import feedparser
import requests
import os
import re
from urllib.parse import urlsplit
from dotenv import load_dotenv
load_dotenv()

# KEYS
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
JUNE_API_KEY = os.getenv("JUNE_API_KEY")

# GET CRYPTO NEWS
def get_crypto_news():
    feed = feedparser.parse("https://cointelegraph.com/rss")
    entries = feed.entries[:3]

    news = ""
    for entry in entries:
        news += f"{entry.title}\n{entry.summary}\n\n"
    
    return news

# GET FOREX NEWS
def get_forex_news():
    feed = feedparser.parse("https://www.forexlive.com/feed/")
    entries = feed.entries[:3]

    if not entries:
        return "No forex news available right now."
    
    news = ""
    for entry in entries:
        news += f"{entry.title}\n{entry.summary}\n\n"

    return news

async def forexnews(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("💱 Fetching latest forex news...\n")

    news = await asyncio.to_thread(get_forex_news)
    summary = await asyncio.to_thread(summarize, news, mode="forex")

    summary = summary.replace("**", "")
    summary = clean_format(summary)
    await update.message.reply_text(summary[:4000])

#SUMMARIZE
def summarize(text, mode="crypto"):

    if mode == "crypto":
        intro = "You are a crypto market analyst."
    else:
        intro = "You are a forex market analyst."

    try:
        response = requests.post(
            "https://api.blockchain.info/ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {JUNE_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "blockchain/june",
                "messages": [
                    {"role": "system", "content": intro},
                    {"role": "user", "content": text}
                ]
            },
            timeout=15
        )

        result = response.json()
        return result["choices"][0]["message"]["content"]

    except requests.exceptions.Timeout:
        return "⏱️ AI is taking too long. Try again."

    except Exception as e:
        print("ERROR:", e)
        return "⚠️ Error System Response"

#COMMAND
async def cryptonews(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("📡 Fetching latest crypto news...\n")

    news = await asyncio.to_thread(get_crypto_news)
    summary = await asyncio.to_thread(summarize, news)

    #CLEAN OUTPUT
    summary = summary.replace("**", "")
    summary = clean_format(summary)
    await update.message.reply_text(summary[:4000])

#Bullish
async def bullish(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("📈 Finding bullish signals...\n")

    news = await asyncio.to_thread(get_crypto_news)
    
    prompt = f"""
From this news, extract only BULLISH signals.

Format:
- Asset:
- Reason:
- Confidence (Low/Medium/High)

News:
{news}
"""
    result = await asyncio.to_thread(summarize, prompt, mode="crypto")
    result = result.replace("**", "")
    result = clean_format(result)

    await update.message.reply_text(result[:4000])

#Bearish
async def bearish(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("📉 Finding bearish signals...\n")

    news = await asyncio.to_thread(get_crypto_news)
    
    prompt = f"""
From this news, extract only BEARISH signals.

Format:
- Asset:
- Reason:
- Confidence (Low/Medium/High)
News:
{news}
"""
    result = await asyncio.to_thread(summarize, prompt, mode="crypto")
    result = result.replace("**", "")
    result = clean_format(result)

    await update.message.reply_text(result[:4000])

#BTC
async def btc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🪙 Analyzing Bitcoin...\n")

    news = await asyncio.to_thread(get_crypto_news)

    prompt = f"""
Analyze Bitcoin (BTC) based on this news.

Format:
- Trend: (Bullish/Bearish/Neutral)
- Key Drivers:
- Short-term Outlook:

News:
{news}
"""
    result = await asyncio.to_thread(summarize, prompt, mode="crypto")
    result = result.replace("**", "")
    result = clean_format(result)

    await update.message.reply_text(result[:4000])

#GOLD
async def gold(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🥇 Analyzing Gold (XAUUSD)...\n")

    news = await asyncio.to_thread(get_forex_news)

    prompt = f"""
Analyze Gold (XAUUSD) based on this news.

Format:
- Trend: (Bullish/Bearish/Neutral)
- Key Drivers:
- Outlook:

News:
{news}
"""
    result = await asyncio.to_thread(summarize, prompt, mode="forex")
    result = result.replace("**", "")
    result = clean_format(result)

    await update.message.reply_text(result[:4000])
#START MESSAGE
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = """
🤖 Welcome to ChainCast Bot!

Available Commands:

📰 /cryptonews - Latest crypto news  
💱 /forexnews - Latest forex news  

📈 /bullish - Bullish signals  
📉 /bearish - Bearish signals  

🪙 /btc - Bitcoin analysis  
🥇 /gold - Gold (XAUUSD) analysis  

ℹ️ /help - Show commands again
"""

    await update.message.reply_text(message)

#HELP
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = """
📖 Command Guide:

/cryptonews → AI summary of crypto news  
/forexnews → AI summary of forex news  

/bullish → Extract bullish opportunities  
/bearish → Extract bearish signals  

/btc → Bitcoin trend & outlook  
/gold → Gold (XAUUSD) analysis  

/start → To start the bot and see welcome message 
"""

    await update.message.reply_text(message)

def clean_format(text):
    # remove HTML
    text = text.replace("<br>", "\n")
    text = text.replace("|", "")

    # remove markdown bold
    text = text.replace("**", "")

    # normalize bullets
    text = text.replace("•", "▪️")
    text = text.replace("- ", "▪️ ")

    # spacing fix
    text = text.replace("\n\n\n", "\n\n")

    # SECTION STYLING
    text = text.replace("Key Points:", "\n📌 Key Points:")
    text = text.replace("Sentiment:", "\n📊 Sentiment:")
    text = text.replace("Why it matters:", "\n💡 Why it matters:")
    text = text.replace("Trend:", "\n📈 Trend:")
    text = text.replace("Outlook:", "\n🔮 Outlook:")

    # SIGNAL FORMAT
    text = text.replace("Asset:", "\n📌 Asset:")
    text = text.replace("Reason:", "\n🧠 Reason:")
    text = text.replace("Confidence:", "\n📊 Confidence:")

    # ADD LINE SEPARATOR 
    text = text.replace("\n1.", "\n━━━━━━━━━━━━━━\n\n1.")
    text = text.replace("\n2.", "\n━━━━━━━━━━━━━━\n\n2.")
    text = text.replace("\n3.", "\n━━━━━━━━━━━━━━\n\n3.")

    return text.strip()


def build_application():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("cryptonews", cryptonews))
    app.add_handler(CommandHandler("forexnews", forexnews))
    app.add_handler(CommandHandler("bullish", bullish))
    app.add_handler(CommandHandler("bearish", bearish))
    app.add_handler(CommandHandler("btc", btc))
    app.add_handler(CommandHandler("gold", gold))
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    return app


def main():
    for name, value in (("TELEGRAM_TOKEN", TELEGRAM_TOKEN), ("JUNE_API_KEY", JUNE_API_KEY)):
        if not value or not value.strip():
            raise ValueError(f"Missing {name}. Set it in .env or Render Environment.")

    public_url = (os.getenv("WEBHOOK_URL") or os.getenv("RENDER_EXTERNAL_URL", "")).strip().rstrip("/")
    if os.getenv("RENDER_SERVICE_TYPE") == "web" and not public_url:
        raise ValueError("Set WEBHOOK_URL to this service's public HTTPS URL.")

    if public_url:
        parsed_url = urlsplit(public_url)
        if (
            parsed_url.scheme != "https"
            or not parsed_url.hostname
            or parsed_url.path
            or parsed_url.query
            or parsed_url.fragment
            or parsed_url.username
            or parsed_url.password
        ):
            raise ValueError("WEBHOOK_URL must be an HTTPS base URL, without a path or credentials.")
        secret = os.getenv("WEBHOOK_SECRET", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", secret):
            raise ValueError("Set WEBHOOK_SECRET to 1-256 letters, digits, underscores, or hyphens.")
        port = int(os.getenv("PORT", "10000"))
        if not 1 <= port <= 65535:
            raise ValueError("PORT must be between 1 and 65535.")

        app = build_application()
        print("Starting ChainCast in webhook mode...", flush=True)
        app.run_webhook(
            listen="0.0.0.0",
            port=port,
            url_path="telegram",
            webhook_url=f"{public_url}/telegram",
            secret_token=secret,
        )
    else:
        app = build_application()
        print("Starting ChainCast in local polling mode...", flush=True)
        app.run_polling()


if __name__ == "__main__":
    main()
