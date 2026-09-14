import os
import subprocess
import random
import json
from modules.telegram_sender import TelegramSender

base_dir = r"C:\Zanjir-loyiha"
raw_video = os.path.join(base_dir, "downloads", "test_ft2005.mp4")
logo1 = os.path.join(base_dir, "assets", "logos", "barcelona.png")
logo2 = os.path.join(base_dir, "assets", "logos", "manchester_united.png")
output_video = os.path.join(base_dir, "output", "test_perfect_clean.mp4")
cover_file = os.path.join(base_dir, "output", "test_perfect_clean_cover.jpg")

music_files = [os.path.join(base_dir, "music", f) for f in os.listdir(os.path.join(base_dir, "music")) if f.endswith(('.mp3', '.wav'))]
chosen_music = random.choice(music_files)

font_path = r"C\:/Windows/Fonts/arialbd.ttf"
speed = 1.035

# Filter Complex:
# 1. Tepadagi va pastdagi barcha begona qismlarni butunlay kesib (crop), toza maydonni 1080x1920 ga masshtablash
# 2. @FT2005xc yozuvini to'liq yo'qotish (delogo)
# 3. Maydon ustiga HD rasmiy klub logolari, VS va o'yin nomini joylash
# 4. O'ng yuqorida shaffof RF logotipi
filter_complex = (
    f"[0:v]crop=1080:1280:0:430,scale=1080:1920,delogo=x=600:y=1600:w=360:h=85:show=0,"
    f"setpts=PTS/{speed},eq=contrast=1.06:brightness=0.01:saturation=1.08[main];"
    f"[1:v]scale=210:210[logo_left];"
    f"[2:v]scale=210:210[logo_right];"
    f"[main][logo_left]overlay=160:1440[s1];"
    f"[s1][logo_right]overlay=710:1440[s2];"
    f"[s2]drawtext=text='VS':fontfile='{font_path}':fontcolor=white:fontsize=52:x=(w-text_w)/2:y=1520:shadowcolor=black@0.8:shadowx=3:shadowy=3,"
    f"drawtext=text='Barcelona vs Manchester United 2019':fontfile='{font_path}':fontcolor=#FFE600:fontsize=36:x=(w-text_w)/2:y=1730:shadowcolor=black@0.8:shadowx=2:shadowy=2,"
    f"drawtext=text='RF':fontfile='{font_path}':fontcolor=white@0.45:fontsize=44:x=w-110:y=60:shadowcolor=black@0.4:shadowx=2:shadowy=2[v_out];"
    f"[0:a]atempo={speed},volume=0.80[orig_a];"
    f"[3:a]volume=0.30[music_a];"
    f"[orig_a][music_a]amix=inputs=2:duration=first:dropout_transition=2[a_out]"
)

cmd = [
    "ffmpeg", "-y",
    "-i", raw_video,
    "-i", logo1,
    "-i", logo2,
    "-stream_loop", "-1", "-i", chosen_music,
    "-filter_complex", filter_complex,
    "-map", "[v_out]", "-map", "[a_out]",
    "-c:v", "libx264", "-preset", "veryfast",
    "-b:v", "1850k", "-maxrate", "2200k", "-bufsize", "3000k",
    "-c:a", "aac", "-b:a", "128k",
    "-shortest", output_video
]

print("🎬 Mukammal toza video render qilinmoqda...")
subprocess.run(cmd, check=True)
print("🎉 Render tayyor!")

# Oblozka
subprocess.run(["ffmpeg", "-y", "-i", output_video, "-ss", "00:00:08", "-vframes", "1", cover_file], check=True)

# Telegram test botga yuborish
with open(os.path.join(base_dir, "config.json"), "r", encoding="utf-8") as f:
    config = json.load(f)

tg = TelegramSender(bot_token=config.get("telegram_bot_token"), chat_id="358795989")
caption = (
    "✨ <b>Barcelona vs Manchester United 2019</b>\n\n"
    "🎯 <b>100% Toza va Mukammal Format:</b>\n"
    "- Pastdagi xira/gradient qism va @FT2005xc yozuvi to'liq yo'qotildi\n"
    "- Tepadagi eski hisob olib tashlandi, butun kadr 1080p toza maydon\n"
    "- Maydon markazida HD rasmiy klub logolari (Barcelona & Man United)\n"
    "- O'ng yuqorida shaffof 'RF' logotipi"
)
print("🚀 Telegramga yuborilmoqda...")
success = tg.send_video(output_video, caption=caption, thumb_path=cover_file)
if success:
    print("✅ TEST VIDEO TELEGRAMGA YUBORILDI!")
else:
    print("⚠️ Xatolik")
