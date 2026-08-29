import os
import sys
import subprocess

base_dir = r"C:\Zanjir-loyiha"
sys.path.append(base_dir)
os.chdir(base_dir)

from modules.shorts_uniquifier import ShortsUniquifier
from modules.multi_publisher import MultiPlatformPublisher

stadium_bg = os.path.join(base_dir, "assets", "stadium_bg.jpg")
music_file = os.path.join(base_dir, "music", "04_stadium_ambient_anthem.mp3")
out_test = os.path.join(base_dir, "output", "milan_inter_perfect.mp4")
out_cover = os.path.join(base_dir, "output", "milan_inter_perfect_cover.jpg")

url = "https://youtube.com/shorts/BkAYVbN3wik?si=QT-ANJxqFWTLFfmS"
uniquifier = ShortsUniquifier()

print("📥 1. AC Milan vs Inter Milan roligi yuklab olinmoqda...")
raw_video, video_title = uniquifier.download_short(url)
print(f"✅ Video yuklab olindi: {video_title}")

# Windows va Linux shriftlarini tanlash
font_bold = r"C\:/Windows/Fonts/arialbd.ttf"
if not os.path.exists(r"C:\Windows\Fonts\arialbd.ttf"):
    font_bold = r"C\:/Windows/Fonts/seguisb.ttf"

line1 = "AC MILAN vs INTER MILAN"
line2 = "SERIE-A 2010/11 • CLASSIC DERBY"

# Aniq parametrlar:
# 1. Orqa fon: stadium_bg (1080x1920) yorqin va tiniq ko'rinadi
# 2. O'rta video: 1080x1260 o'lchamda markazda (y=330)
# 3. Tepa sarlavha: 2 qatorli qalin shrift (Oq va Sariq)
# 4. Pastda: @retrofootball_official
# 5. Ovoz: Sharhlovchi = 0.80, Musiqa = 0.30

filter_complex = (
    f"[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[bg];"
    f"[0:v]setpts=PTS/1.035,scale=1080:1260:force_original_aspect_ratio=increase,crop=1080:1260,"
    f"eq=contrast=1.06:brightness=0.01:saturation=1.08[fg];"
    f"[bg][fg]overlay=0:330[comp];"
    f"[comp]drawtext=text='{line1}':fontfile='{font_bold}':fontcolor=white:fontsize=48:"
    f"x=(w-text_w)/2:y=100:box=1:boxcolor=black@0.70:boxborderw=14:shadowcolor=black@0.8:shadowx=3:shadowy=3,"
    f"drawtext=text='{line2}':fontfile='{font_bold}':fontcolor=#FFE600:fontsize=32:"
    f"x=(w-text_w)/2:y=180:box=1:boxcolor=black@0.70:boxborderw=10:shadowcolor=black@0.8:shadowx=2:shadowy=2,"
    f"drawtext=text='@retrofootball_official':fontfile='{font_bold}':fontcolor=#FFE600:fontsize=38:"
    f"x=(w-text_w)/2:y=h-190:box=1:boxcolor=black@0.75:boxborderw=14:shadowcolor=black@0.8:shadowx=3:shadowy=3[v_out];"
    f"[0:a]atempo=1.035,volume=0.80[orig_a];"
    f"[2:a]volume=0.30[music_a];"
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
    "-b:v", "3000k",
    "-maxrate", "3500k",
    "-bufsize", "4500k",
    "-c:a", "aac",
    "-b:a", "128k",
    "-shortest",
    out_test
]

print("🎨 2. Mukammal video render qilinmoqda (Stadion foni + Yangi shrift + Ovoz 0.80 / 0.30)...")
subprocess.run(cmd, check=True)
print(f"✅ Video tayyorlandi: {out_test}")

# Oblozka
subprocess.run(f'ffmpeg -y -i "{out_test}" -ss 00:00:04 -vframes 1 "{out_cover}"', shell=True)

# 3. Telegram kanalga to'g'ridan-to'g'ri joylash
print("✈️ 3. Telegram kanalga joylanmoqda...")
p = MultiPlatformPublisher()
ok, file_id = p.post_to_telegram_channel(out_test, "Classic Match Derby | AC Milan vs Inter Milan | Serie-A 2010/11", thumb_path=out_cover)
print(f"🎉 Telegram Natijasi: {ok}, File ID: {file_id}")
