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
out_test = os.path.join(base_dir, "output", "derby_perfect.mp4")
out_frame = os.path.join(base_dir, "output", "derby_perfect_frame.jpg")

url = "https://youtube.com/shorts/BkAYVbN3wik?si=QT-ANJxqFWTLFfmS"
uniquifier = ShortsUniquifier()

print("📥 1. AC Milan vs Inter roligi yuklab olinmoqda...")
raw_video, video_title = uniquifier.download_short(url)

# Windows va Linux shriftlari
font_bold = r"C\:/Windows/Fonts/arialbd.ttf"
if not os.path.exists(r"C:\Windows\Fonts\arialbd.ttf"):
    font_bold = r"C\:/Windows/Fonts/seguisb.ttf"

# FFmpeg filtri:
# 1. Tepadagi fon: Kubok va stadion projektor chiroqlari yaqqol ko'rinadi (scale va crop)
# 2. Pastdagi maydon: 35% yumshoq shaffof (darkened / transparent overlay)
# 3. 'odet ftball' logosi delogo orqali to'liq tozalanadi
# 4. Asl klublar (Milan va Inter) emblemalari 100% ochiq qoladi (kesilmaydi)
# 5. Ovoz: Sharhlovchi = 0.80, Musiqa = 0.30

filter_complex = (
    # Orqa fon (Kubok va chiroqlar tepada ko'rinadi, pastki maydon qoraytirilgan va shaffof)
    f"[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920:0:150,"
    f"eq=brightness=-0.12:contrast=1.12[bg];"
    # Asl video (Klublar emblemalari to'liq ko'rinadi, 'odet ftball' tozalanadi)
    f"[0:v]delogo=x=430:y=680:w=140:h=35:show=0,"
    f"setpts=PTS/1.035,scale=1080:1440:force_original_aspect_ratio=increase,crop=1080:1440,"
    f"eq=contrast=1.06:brightness=0.01:saturation=1.08[fg];"
    f"[bg][fg]overlay=0:240[comp];"
    # Pastki qismni yumshoq qoraytirilgan shaffof maysazor qilish va brending
    f"[comp]drawtext=text='@retrofootball_official':fontfile='{font_bold}':fontcolor=#FFE600:fontsize=36:"
    f"x=(w-text_w)/2:y=h-180:box=1:boxcolor=black@0.65:boxborderw=12:shadowcolor=black@0.7:shadowx=2:shadowy=2[v_out];"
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

print("🎨 2. Video mukammal formatda render qilinmoqda...")
subprocess.run(cmd, check=True)
print(f"✅ Video render qilindi: {out_test}")

# Namuna kadr
subprocess.run(f'ffmpeg -y -i "{out_test}" -ss 00:00:04 -vframes 1 "{out_frame}"', shell=True)
print(f"🖼 Namuna kadr: {out_frame}")

# Telegram kanalga joylash
print("✈️ 3. Telegram kanalga joylanmoqda...")
p = MultiPlatformPublisher()
ok, file_id = p.post_to_telegram_channel(out_test, "Classic Match Derby | AC Milan vs Inter Milan | Serie-A 2010/11", thumb_path=out_frame)
print(f"🎉 Telegram Natijasi: {ok}")
