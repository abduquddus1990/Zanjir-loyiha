import os
import subprocess

base_dir = r"C:\Zanjir-loyiha"
stadium_bg = os.path.join(base_dir, "assets", "stadium_bg.jpg")
raw_video = os.path.join(base_dir, "downloads", "Classic Match Derby _ AC MILAN vs INTER MILAN _ Seri -A 2010_11.mp4")
if not os.path.exists(raw_video):
    raw_video = os.path.join(base_dir, "downloads", "source_match.mp4")

out_test = os.path.join(base_dir, "output", "delogo_verified.mp4")
out_frame = os.path.join(base_dir, "output", "delogo_verified_frame.jpg")

font_bold = r"C\:/Windows/Fonts/arialbd.ttf"
if not os.path.exists(r"C:\Windows\Fonts\arialbd.ttf"):
    font_bold = r"C\:/Windows/Fonts/seguisb.ttf"

# FFmpeg filtri:
# 1. Klublar bayroqlari to'liq ko'rinsin (scale=1080:-2, overlay=(W-w)/2:(H-h)/2)
# 2. 'adet ftball' yozuvi delogo orqali 100% tozalansin
# 3. Pastki fon shaffof bo'lsin
# 4. Tepadagi kubok va stadion chiroqlari ko'rinsin

filter_complex = (
    f"[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920:0:150,"
    f"eq=brightness=-0.12:contrast=1.12[bg];"
    f"[0:v]setpts=PTS/1.035,scale=1080:-2,"
    f"eq=contrast=1.06:brightness=0.01:saturation=1.08[fg];"
    f"[bg][fg]overlay=(W-w)/2:(H-h)/2[comp];"
    f"[comp]delogo=x=640:y=1350:w=240:h=75:show=0,"
    f"drawtext=text='@retrofootball_official':fontfile='{font_bold}':fontcolor=#FFE600:fontsize=36:"
    f"x=(w-text_w)/2:y=h-180:box=1:boxcolor=black@0.65:boxborderw=12:shadowcolor=black@0.7:shadowx=2:shadowy=2[v_out];"
    f"[0:a]atempo=1.035,volume=0.80[orig_a];"
    f"[2:a]volume=0.30[music_a];"
    f"[orig_a][music_a]amix=inputs=2:duration=first:dropout_transition=2[a_out]"
)

music_file = os.path.join(base_dir, "music", "04_stadium_ambient_anthem.mp3")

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
    "-c:a", "aac",
    "-b:a", "128k",
    "-t", "10",
    out_test
]

print("🎨 Sinov render qilinmoqda...")
subprocess.run(cmd, check=True)
print(f"✅ Video tayyor: {out_test}")

# Kadrni olish
subprocess.run(f'ffmpeg -y -i "{out_test}" -ss 00:00:04 -vframes 1 "{out_frame}"', shell=True)
print(f"🖼 Kadr saqlandi: {out_frame}")
