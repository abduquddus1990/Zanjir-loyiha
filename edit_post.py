import os
import sys
import requests

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

token = __import__("json").load(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "config.json"), encoding="utf-8"))["telegram_bot_token"]
chat_id = "@retrofootball_official"
msg_id = 35

new_caption = (
    "⚽ <b>Paris Saint-Germain vs Bayern Munich | 2019/20 Champions League, Final</b>\n\n"
    "🔥 Relive the most iconic and legendary football moments!\n\n"
    "<b>Follow us:</b>\n"
    '📺 <a href="https://youtube.com/@retrofootball_official">YouTube</a>\n'
    '📸 <a href="https://instagram.com/retrofootball_official">Instagram</a>\n'
    '📘 <a href="https://www.facebook.com/share/18ksBCaQxR/">Facebook</a>\n'
    '✈️ <a href="https://t.me/retrofootball_official">Telegram</a>'
)

url = f"https://api.telegram.org/bot{token}/editMessageCaption"
res = requests.post(url, data={
    "chat_id": chat_id,
    "message_id": msg_id,
    "caption": new_caption,
    "parse_mode": "HTML"
}).json()

print("Result:", res)
