import os
import sys
from modules.shorts_uniquifier import ShortsUniquifier
from modules.telegram_sender import TelegramSender
import json

base_dir = r"C:\Zanjir-loyiha"
with open(os.path.join(base_dir, "config.json"), "r", encoding="utf-8") as f:
    config = json.load(f)

uniquifier = ShortsUniquifier(
    downloads_dir=os.path.join(base_dir, "downloads"),
    output_dir=os.path.join(base_dir, "output"),
    music_dir=os.path.join(base_dir, "music"),
    watermark="RF"
)

raw_video = os.path.join(base_dir, "downloads", "test_ft2005.mp4")
title = "Barcelona vs Manchester United | UCL 18/19 Quarter-finals"

print(f"🎬 [TEST RENDER] Video yangi layout bilan montaj qilinmoqda: {title}...")
processed_file, cover_file = uniquifier.process_and_uniquify(raw_video, title)
print(f"🎉 RENDER TUGADI: {processed_file}")

# Telegram bot orqali shaxsiy test chatga (358795989) yuborish
bot_token = config.get("telegram_bot_token")
test_chat_id = "358795989"

print(f"🚀 [Telegram Test] Video sinov uchun botga yuborilmoqda (Chat ID: {test_chat_id})...")
tg = TelegramSender(bot_token=bot_token, chat_id=test_chat_id)
caption = f"⚽ <b>{title}</b>\n\n🎯 <b>Yangi Video Dizayn Sinovi:</b>\n- Jamoalar logolari va o'yin hisobi ekranning pastki qismiga o'tkazildi\n- Sariq yozuv o'rniga burchakda shaffof 'RF' logotipi joylandi\n- @FT2005xc va boshqa logolar tozalab yo'qotildi\n- 1080p Full HD + Sho'x 808-bass musiqa"
success = tg.send_video(processed_file, caption=caption, thumb_path=cover_file)

if success:
    print("✅ TEST VIDEO TELEGRAM BOTINGIZGA YUBORILDI!")
else:
    print("⚠️ Telegramga yuborishda xatolik yuz berdi.")
