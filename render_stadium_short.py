import os
import sys
import subprocess

base_dir = r"C:\Zanjir-loyiha"
sys.path.append(base_dir)
os.chdir(base_dir)

# 1. Eski test fayllarni o'chirish
for old_f in ["output/test_pele_design.mp4", "output/test_pele_frame.jpg", "assets/pele_bg.jpg"]:
    p = os.path.join(base_dir, old_f)
    if os.path.exists(p):
        try:
            os.remove(p)
        except Exception:
            pass

# 2. Yangi video tanlash
stadium_bg = os.path.join(base_dir, "assets", "stadium_bg.jpg")
raw_video = os.path.join(base_dir, "downloads", "source_match.mp4")
music_file = os.path.join(base_dir, "music", "04_stadium_ambient_anthem.mp3")
out_test = os.path.join(base_dir, "output", "retro_stadium_action.mp4")
out_cover = os.path.join(base_dir, "output", "retro_stadium_action_cover.jpg")

font_path = r"C\:/Windows/Fonts/impact.ttf"
if not os.path.exists(r"C:\Windows\Fonts\impact.ttf"):
    font_path = r"C\:/Windows/Fonts/seguisb.ttf"

title_text = "ICONIC UCL MOMENTS | CLASSIC FOOTBALL"

# Katta kadr (Video balandligi 1440px gacha kattalashtirilgan, ekranning 80% qismini to'liq egallaydi)
filter_complex = (
    f"[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
    f"eq=brightness=-0.15:contrast=1.10[bg];"
    f"[0:v]setpts=PTS/1.035,"
    f"scale=1080:1440:force_original_aspect_ratio=increase,crop=1080:1440,"
    f"eq=contrast=1.06:brightness=0.01:saturation=1.09[fg];"
    f"[bg][fg]overlay=0:240[comp];"
    f"[comp]drawtext=text='{title_text}':fontfile='{font_path}':fontcolor=white:fontsize=46:"
    f"x=(w-text_w)/2:y=120:box=1:boxcolor=black@0.75:boxborderw=18:shadowcolor=black@0.8:shadowx=3:shadowy=3,"
    f"drawtext=text='@retrofootball_official':fontfile='{font_path}':fontcolor=#FFE600:fontsize=36:"
    f"x=(w-text_w)/2:y=h-170:box=1:boxcolor=black@0.70:boxborderw=12:shadowcolor=black@0.7:shadowx=2:shadowy=2[v_out];"
    f"[0:a]atempo=1.035,volume=0.95[orig_a];"
    f"[2:a]volume=0.20[music_a];"
    f"[orig_a][music_a]amix=inputs=2:duration=first:dropout_transition=2[a_out]"
)

cmd = [
    "ffmpeg", "-y",
    "-i", raw_video,
    "-loop", "1", "-i", stadium_bg,
    "-stream_loop", "-1", "-i", music_file,
    "-filter_complex", filter_complex,
    "-map", "[v_out]",
    "-map", "[a_out]",
    "-c:v", "libx264",
    "-preset", "veryfast",
    "-b:v", "3500k",
    "-c:a", "aac",
    "-b:a", "128k",
    "-t", "20",
    out_test
]

print("🏟 Katta kadrli va zamonaviy stadion fonli yangi video render qilinmoqda...")
subprocess.run(cmd, check=True)
print(f"✅ Video muvaffaqiyatli tayyorlandi: {out_test}")

# Oblozka
subprocess.run(f'ffmpeg -y -i "{out_test}" -ss 00:00:04 -vframes 1 "{out_cover}"', shell=True)

# YouTube Shorts ga yuklash
print("🚀 YouTube Shorts ga yuklanmoqda...")
from modules.youtube_uploader import YouTubeUploader
u = YouTubeUploader()
yt_id = u.upload_short(out_test, "Iconic UCL Match Moments 🔥 Classic Football #shorts")
print(f"🎉 YouTube Havolasi: https://youtube.com/shorts/{yt_id}")
