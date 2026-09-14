import os
import subprocess
import json
from modules.telegram_sender import TelegramSender

base_dir = r"C:\Zanjir-loyiha"
inp = os.path.join(base_dir, "output", "test_auto_crests.mp4")
out = os.path.join(base_dir, "output", "test_auto_crests_compressed.mp4")
cover = os.path.join(base_dir, "output", "test_auto_crests_cover.jpg")

print("⚙️ Video siqilmoqda (Telegram 50MB limitiga moslash)...")
subprocess.run([
    "ffmpeg", "-y", "-i", inp,
    "-c:v", "libx264", "-preset", "veryfast",
    "-b:v", "1850k", "-maxrate", "2200k", "-bufsize", "3000k",
    "-c:a", "copy", out
], check=True)

size_mb = os.path.getsize(out) / (1024 * 1024)
print(f"🎉 Siqish tayyor: {size_mb:.2f} MB")

with open(os.path.join(base_dir, "config.json"), "r", encoding="utf-8") as f:
    config = json.load(f)

tg = TelegramSender(bot_token=config.get("telegram_bot_token"), chat_id="358795989")
caption = (
    "✨ <b>Barcelona vs Manchester United 2019</b>\n\n"
    "🎯 <b>Yagona Avtomatik Brending Sinovi:</b>\n"
    "- Boshqa kanallardagi eski/xira sarlavhalar olib tashlangan\n"
    "- Maydon ustida HD rasmiy klub logolari (Barcelona & Man United)\n"
    "- 1080p toza kadr (bo'lingan chiziqlar yoki xira dog'larsiz)\n"
    "- O'ng yuqorida shaffof 'RF' belgisi"
)
print("🚀 Telegramga yuborilmoqda...")
success = tg.send_video(out, caption=caption, thumb_path=cover)
if success:
    print("✅ TEST VIDEO TELEGRAMGA YUBORILDI!")
else:
    print("⚠️ Xatolik")
