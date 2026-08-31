import json
import requests
import time

config_file = r"C:\Zanjir-loyiha\config.json"
with open(config_file, "r", encoding="utf-8") as f:
    config = json.load(f)

bot_token = config.get("telegram_bot_token")
channel = config.get("telegram_channel", "@retrofootball_official")
yt_ch = config.get("youtube_channel", "https://youtube.com/@retrofootball_official")
ig_ch = config.get("instagram_account", "https://instagram.com/retrofootball_official")
fb_ch = config.get("facebook_page", "https://facebook.com/retrofootball")

def update_previous_posts():
    print(f"🔄 Telegram kanal ({channel}) avvalgi postlari tavsifini yangilash boshlandi...")
    api_url = f"https://api.telegram.org/bot{bot_token}/editMessageCaption"

    tg_clean = channel.lstrip("@")
    updated_count = 0
    for msg_id in range(45, 60):
        # Shablon
        new_caption = (
            f"⚽ <b>Retro Football Afsonalari</b>\n\n"
            f"🔥 Futbol tarixidagi eng mashhur va afsonaviy lahzalarni qayta his eting!\n\n"
            f"<b>Follow us:</b>\n"
            f'📺 <a href="{yt_ch}">YouTube</a>\n'
            f'📸 <a href="{ig_ch}">Instagram</a>\n'
            f'📘 <a href="{fb_ch}">Facebook</a>\n'
            f'✈️ <a href="https://t.me/{tg_clean}">Telegram</a>'
        )

        data = {
            "chat_id": channel,
            "message_id": msg_id,
            "caption": new_caption,
            "parse_mode": "HTML"
        }
        res = requests.post(api_url, data=data).json()
        if res.get("ok"):
            print(f"✅ Post ID {msg_id} tavsifi muvaffaqiyatli yangilandi!")
            updated_count += 1
        else:
            desc = res.get("description", "")
            # Agar xabar video bo'lmasa yoki topilmasa
            if "message is not modified" not in desc.lower() and "message to edit not found" not in desc.lower():
                print(f"ℹ️ Post ID {msg_id}: {desc}")
        time.sleep(0.3)

    print(f"\n🎉 Jami {updated_count} ta avvalgi post tavsifi o'zbek tiliga yangilandi!")

if __name__ == "__main__":
    update_previous_posts()
