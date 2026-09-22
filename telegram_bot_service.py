import os
import sys

# ESKIRGAN: telegram_admin_bot.py bu faylning vazifasini (va boshqa ko'p narsani)
# o'z ichiga oladi hamda xavfsizroq (faqat egasiga javob beradi). Buni qo'lda ishga
# tushirmang - xuddi shu bot tokenidan foydalanadi, ikkalasi bir vaqtda ishlasa
# Telegram getUpdates konflikt beradi (409).

# Windows konsolida emojilar xatolik bermasligi uchun UTF-8
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr.encoding != 'utf-8':
    sys.stderr.reconfigure(encoding='utf-8')

# Har doim loyiha papkasida ishlashni ta'minlash
project_dir = os.path.dirname(os.path.abspath(__file__))
if project_dir:
    os.chdir(project_dir)

import json
import asyncio
import time
import requests
from main import process_shorts_pipeline, load_config

def start_telegram_bot_polling():
    config = load_config("config.json")
    bot_token = config.get("telegram_bot_token")
    if not bot_token:
        print("❌ config.json da telegram_bot_token topilmadi!")
        return

    print("🤖 Telegram Bot xizmati ishga tushdi (@YoutubeZanjirBot)...")
    print("👉 Endi Telegramda botga to'g'ridan-to'g'ri YouTube Shorts havolasini yuborishingiz mumkin!")
    
    last_update_id = None
    
    while True:
        try:
            url = f"https://api.telegram.org/bot{bot_token}/getUpdates"
            params = {"timeout": 30}
            if last_update_id:
                params["offset"] = last_update_id + 1
                
            res = requests.get(url, params=params, timeout=40).json()
            
            if res.get("ok"):
                for update in res.get("result", []):
                    last_update_id = update["update_id"]
                    msg = update.get("message", {})
                    text = msg.get("text", "").strip()
                    chat_id = str(msg.get("chat", {}).get("id", ""))
                    username = msg.get("from", {}).get("username", "user")

                    if not text:
                        continue

                    # Chat ID ni yangilash
                    config["telegram_chat_id"] = chat_id
                    with open("config.json", "w", encoding="utf-8") as f:
                        json.dump(config, f, indent=2)

                    if text == "/start":
                        welcome_msg = (
                            "👋 Assalomu alaykum!\n\n"
                            "Menga futbol <b>YouTube Shorts</b> havolasini yuboring.\n"
                            "Men uni 3 soniyada algoritmlar aniqlay olmaydigan qilib (Micro-Speed, Micro-Zoom, Ranglar, Fon musiqasi) va <b>@retrofootball_official</b> brendi bilan tayyorlab beraman!"
                        )
                        requests.post(f"https://api.telegram.org/bot{bot_token}/sendMessage", data={
                            "chat_id": chat_id,
                            "text": welcome_msg,
                            "parse_mode": "HTML"
                        })
                        print(f"👤 Foydalanuvchi: @{username} (Chat ID: {chat_id})")

                    elif "youtube.com" in text or "youtu.be" in text:
                        notify_msg = "⏳ Shorts qabul qilindi! Qayta ishlash boshlandi (taxminan 3-5 soniya)..."
                        requests.post(f"https://api.telegram.org/bot{bot_token}/sendMessage", data={
                            "chat_id": chat_id,
                            "text": notify_msg
                        })
                        print(f"🎬 Shorts qabul qilindi: {text} (@{username})")
                        
                        try:
                            asyncio.run(process_shorts_pipeline(text))
                        except Exception as err:
                            err_msg = f"⚠️ Xatolik yuz berdi: {err}"
                            requests.post(f"https://api.telegram.org/bot{bot_token}/sendMessage", data={
                                "chat_id": chat_id,
                                "text": err_msg
                            })
                            print(err_msg)

        except Exception as e:
            time.sleep(3)

if __name__ == "__main__":
    start_telegram_bot_polling()
