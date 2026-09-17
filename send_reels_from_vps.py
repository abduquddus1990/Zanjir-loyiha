# -*- coding: utf-8 -*-
import os
import requests
import json

token = __import__("json").load(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "config.json"), encoding="utf-8"))["telegram_bot_token"]
chat_id = "358795989"

posts = [
    {
        "url": "https://instagram.ftas7-2.fna.fbcdn.net/o1/v/t2/f2/m86/AQM3KsbGdRRaNI9hpumhvY8-t5fn0TrxZkb0xzC8-Ig6j",
        "name": "reel1_zidan.mp4",
        "caption": (
            "🏆 <b>Zidan Braziliyaga qarshi — JCH-2006 Chorak finali</b> ✨\n\n"
            "Zinedin Zidan 2006-yilgi Jahon Chempionati chorak finalida futbol tarixidagi eng ajoyib individual o‘yinlaridan birini namoyish etgan edi. Fransiya 1:0 hisobida g‘alaba qozongan ushbu bahs Zidanning haqiqiy mahorat darsi sifatida esda qolgan — u o‘yin tempini to‘liq nazorat qildi, maydon markazida hukmronlik o‘rnatdi va Terri Anrining yagona goliga ajoyib assistentlik qildi.\n\n"
            "#futbol #zinedinezidane #france #brazil #worldcup2006 #retrofootball"
        )
    },
    {
        "url": "https://instagram.ftas6-1.fna.fbcdn.net/o1/v/t2/f2/m86/AQPsoAJf3T9b6QbehbvMLy7IxH7-L3OnvDfMgDtZZoTGJ",
        "name": "reel2_fifa93.mp4",
        "caption": (
            "🎮 <b>1993-yil 15-iyulda FIFA seriyasidagi ilk o‘yin — FIFA International Soccer chiqdi.</b>\n\n"
            "Uning eng qiziqarli va kulgili jihatlaridan biri sariq yoki qizil kartochka ko‘rsatish paytida hakamning o‘zini tutishi bo‘lgan.\n\n"
            "Qoidabuzarni jazolash uchun hakam avval uni maydonda quvib yetishi kerak edi. Agar qochishda davom etilsa, hakam ortingizdan tinimsiz yugurar, kartochkani esa ko‘rsatishga ulgurolmasdi. Geymerlar buni tezda futbol videoo‘yinlari tarixidagi eng mashhur xato (bag)lardan biriga aylantirishdi.\n\n"
            "Bu sun'iy intellektning cheklovi bo‘lsa-da, «hakamning quvishi» butun bir avlod uchun afsonaviy xotiraga aylandi. Keyinchalik dasturchilar buni to‘g‘rilashdi va FIFA tarixidagi eng nostaljik lahzalardan biri bo‘lib qoldi."
        )
    }
]

for idx, p in enumerate(posts, 1):
    f_name = f"/tmp/{p['name']}"
    print(f"Downloading reel {idx} on VPS...")
    r = requests.get(p["url"], stream=True, timeout=30)
    with open(f_name, "wb") as f:
        for chunk in r.iter_content(chunk_size=65536):
            f.write(chunk)
    
    print(f"Sending reel {idx} to Telegram (chat_id: {chat_id})...")
    send_url = f"https://api.telegram.org/bot{token}/sendVideo"
    with open(f_name, "rb") as vf:
        data = {
            "chat_id": chat_id,
            "caption": p["caption"][:1024],
            "parse_mode": "HTML",
            "supports_streaming": True
        }
        res = requests.post(send_url, data=data, files={"video": vf}, timeout=120).json()
        print(f"Result {idx}:", res.get("ok"), res.get("description", "Success"))
    
    if os.path.exists(f_name):
        os.remove(f_name)

print("ALL_DONE_SUCCESSFULLY")
