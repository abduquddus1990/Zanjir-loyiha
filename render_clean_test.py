import os
import subprocess
import random
import json
from modules.telegram_sender import TelegramSender

base_dir = r"C:\Zanjir-loyiha"
raw_video = os.path.join(base_dir, "downloads", "test_epicfoot.mp4")
output_video = os.path.join(base_dir, "output", "test_clean_style.mp4")
cover_file = os.path.join(base_dir, "output", "test_clean_style_cover.jpg")

music_files = [os.path.join(base_dir, "music", f) for f in os.listdir(os.path.join(base_dir, "music")) if f.endswith(('.mp3', '.wav'))]
chosen_music = random.choice(music_files)

# Font
font_path = r"C\:/Windows/Fonts/arialbd.ttf"
speed = 1.035

# Filter: To'liq toza 9:16 kadr, mikro-zoom, tiniq ranglar va yuqori burchakda shaffof 'RF'
filter_complex = (
    f"[0:v]setpts=PTS/{speed},scale=1.03*iw:1.03*ih,crop=iw/1.03:ih/1.03,"
    f"eq=contrast=1.06:brightness=0.01:saturation=1.08,"
    f"drawtext=text='RF':fontfile='{font_path}':fontcolor=white@0.45:fontsize=46:"
    f"x=w-110:y=60:shadowcolor=black@0.4:shadowx=2:shadowy=2[v_out];"
    f"[0:a]atempo={speed},volume=0.80[orig_a];"
    f"[1:a]volume=0.30[music_a];"
    f"[orig_a][music_a]amix=inputs=2:duration=first:dropout_transition=2[a_out]"
)

cmd = [
    "ffmpeg", "-y",
    "-i", raw_video,
    "-stream_loop", "-1", "-i", chosen_music,
    "-filter_complex", filter_complex,
    "-map", "[v_out]", "-map", "[a_out]",
    "-c:v", "libx264", "-preset", "veryfast",
    "-b:v", "3000k", "-maxrate", "3600k", "-bufsize", "5000k",
    "-c:a", "aac", "-b:a", "128k",
    "-shortest", output_video
]

print("🎬 Toza kadrli video render qilinmoqda...")
subprocess.run(cmd, check=True)
print("🎉 Render yakunlandi!")

# Oblozka cover
subprocess.run(["ffmpeg", "-y", "-i", output_video, "-ss", "00:00:03", "-vframes", "1", cover_file], check=True)

# Telegram test chatga yuborish
with open(os.path.join(base_dir, "config.json"), "r", encoding="utf-8") as f:
    config = json.load(f)

tg = TelegramSender(bot_token=config.get("telegram_bot_token"), chat_id="358795989")
caption = (
    "🔥 <b>Cardiff City vs Manchester United 2013</b>\n\n"
    "🎯 <b>Toza va Tabiiy Kadr Sinovi:</b>\n"
    "- Tepa va pastda hech qanday bo'lingan chiziqlarsiz toza 9:16 to'liq kadr\n"
    "- Jamoalar logolari bevosita yashil maydon ustida\n"
    "- O'ng yuqorida shaffof 'RF' belgisi\n"
    "- 808-bass musiqa + jonli sharhlovchi ovozi"
)
success = tg.send_video(output_video, caption=caption, thumb_path=cover_file)
if success:
    print("✅ TEST VIDEO TELEGRAM BOTINGIZGA YUBORILDI!")
else:
    print("⚠️ Xatolik yuz berdi")
