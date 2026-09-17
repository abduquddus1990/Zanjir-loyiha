import requests

bot_token = __import__("json").load(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "config.json"), encoding="utf-8"))["telegram_bot_token"]
channel = "@retrofootball_official"

new_caption = (
    "🇧🇷🇳🇬 Roberto Karlos Nvakvo Kanu bilan qarama-qarshilikda.😆\n\n"
    "🔥 <b>Futbol olamining eng sara va afsonaviy lahzalari!</b>\n\n"
    "<b>Bizni kuzatib boring:</b>\n"
    '📺 <a href="https://youtube.com/@retrofootball_official">YouTube</a> | 📸 <a href="https://instagram.com/retrofootball_official">Instagram</a>\n'
    '📘 <a href="https://facebook.com/retrofootballofficial">Facebook</a> | ✈️ <a href="https://t.me/retrofootball_official">Telegram</a>'
)

for mid in range(70, 110):
    r = requests.post(f"https://api.telegram.org/bot{bot_token}/editMessageCaption", data={
        "chat_id": channel,
        "message_id": mid,
        "caption": new_caption,
        "parse_mode": "HTML"
    }).json()
    if r.get("ok"):
        print(f"✅ Post {mid} caption muvaffaqiyatli yangilandi!")
        break
