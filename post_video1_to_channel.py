# -*- coding: utf-8 -*-
import os
import requests
import json

token = __import__("json").load(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "config.json"), encoding="utf-8"))["telegram_bot_token"]
channel = "@retrofootball_official"

video_url = "https://instagram.ftas7-2.fna.fbcdn.net/o1/v/t2/f2/m86/AQM3KsbGdRRaNI9hpumhvY8-t5fn0TrxZkb0xzC8-Ig6j"
f_name = "/tmp/reel1_zidan_channel.mp4"

print("Downloading video 1 on VPS...")
r = requests.get(video_url, stream=True, timeout=30)
with open(f_name, "wb") as f:
    for chunk in r.iter_content(chunk_size=65536):
        f.write(chunk)

caption = (
    "🏆 <b>Zidan Braziliyaga qarshi — JCH-2006 Chorak finali</b> ✨\n\n"
    "Zinedin Zidan 2006-yilgi Jahon Chempionati chorak finalida futbol tarixidagi eng ajoyib individual o‘yinlaridan birini namoyish etgan edi. Fransiya 1:0 hisobida g‘alaba qozongan ushbu bahs Zidanning haqiqiy mahorat darsi sifatida esda qolgan — u o‘yin tempini to‘liq nazorat qildi, maydon markazida hukmronlik o‘rnatdi va Terri Anrining yagona goliga ajoyib assistentlik qildi.\n\n"
    "🔥 <b>Futbol olamining eng sara va afsonaviy lahzalari!</b>\n\n"
    "<b>Bizni kuzatib boring:</b>\n"
    "📺 <a href=\"https://youtube.com/@retrofootball_official\">YouTube</a> | 📸 <a href=\"https://instagram.com/retrofootball_official\">Instagram</a>\n"
    "📘 <a href=\"https://facebook.com/retrofootballofficial\">Facebook</a> | ✈️ <a href=\"https://t.me/retrofootball_official\">Telegram</a>"
)

print(f"Posting video 1 to {channel}...")
send_url = f"https://api.telegram.org/bot{token}/sendVideo"
with open(f_name, "rb") as vf:
    data = {
        "chat_id": channel,
        "caption": caption[:1024],
        "parse_mode": "HTML",
        "supports_streaming": True
    }
    res = requests.post(send_url, data=data, files={"video": vf}, timeout=120).json()
    print("Channel Post Result:", res.get("ok"), res.get("description", "Success"), "Message ID:", res.get("result", {}).get("message_id"))

if os.path.exists(f_name):
    os.remove(f_name)

print("POST_1_COMPLETE")
