import os
import sys
import time
import requests

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

token = __import__("json").load(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "config.json"), encoding="utf-8"))["telegram_bot_token"]
chat_id = "@retrofootball_official"

# Barcha postlarning sarlavhalari xaritasi
TITLES_MAP = {
    6: "Barcelona vs Real Madrid | La Liga 2024/25",
    7: "Manchester United vs Manchester City | EPL 2023/24",
    10: "Liverpool vs Chelsea | UCL 2008/09",
    11: "Inter Milan vs Arsenal | UCL 2003/04",
    12: "Italy vs Argentina | Finalissima 2022",
    13: "Chelsea vs Manchester United | EPL 2011/12",
    14: "Germany vs Italy | Euro 2012",
    15: "Real Madrid vs Manchester City | UCL 2023/24",
    16: "Barcelona vs Real Madrid | La Liga 2024/25",
    17: "Argentina vs Mexico | World Cup 2010",
    18: "Manchester United vs Manchester City | EPL 2023/24",
    19: "Cristiano Ronaldo vs Sweden | World Cup Playoff 2013",
    20: "Chelsea vs Barcelona | UCL 2011/12 Semifinal",
    21: "Real Madrid vs Juventus | UCL 2017 Final",
    22: "Lionel Messi vs Bayern Munich | UCL 2014/15",
    23: "AC Milan vs Liverpool | UCL 2005 Istanbul Final",
    24: "Liverpool vs Chelsea | UCL 2008/09",
    25: "Inter Milan vs Arsenal | UCL 2003/04",
    26: "Italy vs Argentina | Finalissima 2022",
    27: "Manchester United vs Chelsea | UCL 2007/08 Final",
    28: "Germany vs Italy | Euro 2012",
    29: "Manchester United vs Bayern Munich | UCL 2013/14",
    30: "Real Madrid vs Manchester City | UCL 2023/24",
    31: "Barcelona vs Real Madrid | La Liga 2024/25",
    32: "Argentina vs Mexico | World Cup 2010",
    33: "Chelsea vs Manchester United | EPL 2011/12",
    34: "Juventus vs Lyon | Champions League Round of 16",
    35: "Paris Saint-Germain vs Bayern Munich | 2019/20 Champions League Final"
}

def update_all_captions():
    print("=" * 70)
    print("✨ TELEGRAM KANALIDAGI BARCHA POSTLAR TAVSIFINI YANGILASH")
    print("=" * 70)

    success_count = 0

    for msg_id in range(1, 45):
        title = TITLES_MAP.get(msg_id, "Retro Football Iconic Match")
        
        new_caption = (
            f"⚽ <b>{title}</b>\n\n"
            f"🔥 Relive the most iconic and legendary football moments!\n\n"
            f"<b>Follow us:</b>\n"
            f'📺 <a href="https://youtube.com/@retrofootball_official">YouTube</a>\n'
            f'📸 <a href="https://instagram.com/retrofootball_official">Instagram</a>\n'
            f'📘 <a href="https://www.facebook.com/share/18ksBCaQxR/">Facebook</a>\n'
            f'✈️ <a href="https://t.me/retrofootball_official">Telegram</a>'
        )

        url = f"https://api.telegram.org/bot{token}/editMessageCaption"
        try:
            res = requests.post(url, data={
                "chat_id": chat_id,
                "message_id": msg_id,
                "caption": new_caption,
                "parse_mode": "HTML"
            }, timeout=10).json()

            if res.get("ok"):
                success_count += 1
                print(f"✅ [Post ID: {msg_id}] Tavsif muvaffaqiyatli yangilandi: {title}")
            else:
                desc = res.get("description", "")
                if "message is not modified" in desc:
                    print(f"⏩ [Post ID: {msg_id}] Allaqachon yangilangan.")
        except Exception as e:
            print(f"⚠️ [Post ID: {msg_id}] Xatolik: {e}")

        time.sleep(0.3)

    print("=" * 70)
    print(f"🎉 BARCHA POSTLAR TAVSIFI YANGILANDI! Jami yangilangan postlar: {success_count}")
    print("=" * 70)

if __name__ == "__main__":
    update_all_captions()
