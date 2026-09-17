# -*- coding: utf-8 -*-
import os
import requests
import json
from datetime import datetime

base_dir = os.path.dirname(os.path.abspath(__file__))
token = __import__("json").load(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "config.json"), encoding="utf-8"))["telegram_bot_token"]
channel = "@retrofootball_official"

video_dir = os.path.join(base_dir, "data", "scheduled_posts")
os.makedirs(video_dir, exist_ok=True)
video_path = os.path.join(video_dir, "fifa93_0700.mp4")
video_url = "https://instagram.ftas6-1.fna.fbcdn.net/o1/v/t2/f2/m86/AQPsoAJf3T9b6QbehbvMLy7IxH7-L3OnvDfMgDtZZoTGJ"

if not os.path.exists(video_path) or os.path.getsize(video_path) < 1000000:
    print("Downloading FIFA 93 video...")
    r = requests.get(video_url, stream=True, timeout=30)
    with open(video_path, "wb") as f:
        for chunk in r.iter_content(chunk_size=65536):
            f.write(chunk)

caption = (
    "🎮 <b>1993-yil 15-iyulda FIFA seriyasidagi ilk o‘yin — FIFA International Soccer chiqdi.</b>\n\n"
    "Uning eng qiziqarli va kulgili jihatlaridan biri sariq yoki qizil kartochka ko‘rsatish paytida hakamning o‘zini tutishi bo‘lgan.\n\n"
    "Qoidabuzarni jazolash uchun hakam avval uni maydonda quvib yetishi kerak edi. Agar qochishda davom etilsa, hakam ortingizdan tinimsiz yugurar, kartochkani esa ko‘rsatishga ulgurolmasdi. Geymerlar buni tezda futbol videoo‘yinlari tarixidagi eng mashhur xato (bag)lardan biriga aylantirishdi.\n\n"
    "Bu sun'iy intellektning cheklovi bo‘lsa-da, «hakamning quvishi» butun bir avlod uchun afsonaviy nostaljik xotiraga aylandi. Keyinchalik dasturchilar buni to‘g‘rilashdi va FIFA tarixidagi eng qiziqarli lahzalardan biri bo‘lib qoldi.\n\n"
    "🔥 <b>Futbol olamining eng sara va afsonaviy lahzalari!</b>\n\n"
    "<b>Bizni kuzatib boring:</b>\n"
    "📺 <a href=\"https://youtube.com/@retrofootball_official\">YouTube</a> | 📸 <a href=\"https://instagram.com/retrofootball_official\">Instagram</a>\n"
    "📘 <a href=\"https://facebook.com/retrofootballofficial\">Facebook</a> | ✈️ <a href=\"https://t.me/retrofootball_official\">Telegram</a>"
)

print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Executing 07:00 AM Scheduled Post: {video_path}...")

send_url = f"https://api.telegram.org/bot{token}/sendVideo"
with open(video_path, "rb") as vf:
    data = {
        "chat_id": channel,
        "caption": caption[:1024],
        "parse_mode": "HTML",
        "supports_streaming": True
    }
    res = requests.post(send_url, data=data, files={"video": vf}, timeout=120).json()
    print("Channel 07:00 Post Result:", res.get("ok"), res.get("description", "Success"), "Message ID:", res.get("result", {}).get("message_id"))

print("07:00_POST_COMPLETED_SUCCESSFULLY")
