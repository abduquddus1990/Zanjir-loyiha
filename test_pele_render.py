import os
import sys
import subprocess

base_dir = r"C:\Zanjir-loyiha"
sys.path.append(base_dir)
os.chdir(base_dir)

pele_bg = os.path.join(base_dir, "assets", "pele_bg.jpg")
raw_video = os.path.join(base_dir, "downloads", "source_match.mp4")
music_file = os.path.join(base_dir, "music", "01_modern_chill_trap.mp3")
out_test = os.path.join(base_dir, "output", "test_pele_design.mp4")
out_frame = os.path.join(base_dir, "output", "test_pele_frame.jpg")

font_path = r"C\:/Windows/Fonts/impact.ttf"
if not os.path.exists(r"C:\Windows\Fonts\impact.ttf"):
    font_path = r"C\:/Windows/Fonts/seguisb.ttf"

title_text = "ARGENTINA vs MEXICO | WORLD CUP 2010"

# Complex FFmpeg Filter
filter_complex = (
    f"[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
    f"boxblur=4:1,eq=brightness=-0.30:contrast=1.15[bg];"
    f"[0:v]setpts=PTS/1.035,scale=1080:-2,"
    f"eq=contrast=1.05:brightness=0.01:saturation=1.08[fg];"
    f"[bg][fg]overlay=(W-w)/2:(H-h)/2[comp];"
    f"[comp]drawtext=text='{title_text}':fontfile='{font_path}':fontcolor=white:fontsize=46:"
    f"x=(w-text_w)/2:y=170:box=1:boxcolor=black@0.70:boxborderw=18:shadowcolor=black@0.8:shadowx=3:shadowy=3,"
    f"drawtext=text='@retrofootball_official':fontfile='{font_path}':fontcolor=#FFE600:fontsize=36:"
    f"x=(w-text_w)/2:y=h-210:box=1:boxcolor=black@0.65:boxborderw=12:shadowcolor=black@0.7:shadowx=2:shadowy=2[v_out];"
    f"[0:a]atempo=1.035,volume=0.95[orig_a];"
    f"[2:a]volume=0.20[music_a];"
    f"[orig_a][music_a]amix=inputs=2:duration=first:dropout_transition=2[a_out]"
)

cmd = [
    "ffmpeg", "-y",
    "-i", raw_video,
    "-loop", "1", "-i", pele_bg,
    "-stream_loop", "-1", "-i", music_file,
    "-filter_complex", filter_complex,
    "-map", "[v_out]",
    "-map", "[a_out]",
    "-c:v", "libx264",
    "-preset", "veryfast",
    "-b:v", "3000k",
    "-c:a", "aac",
    "-t", "15",
    out_test
]

print("🎨 Pelé dizayni va yangi shrift bilan 15 soniyalik video render qilinmoqda...")
subprocess.run(cmd, check=True)
print(f"✅ Video tayyor: {out_test}")

# Extract sample frame
subprocess.run(f'ffmpeg -y -i "{out_test}" -ss 00:00:03 -vframes 1 "{out_frame}"', shell=True)
print(f"🖼 Namuna kadr saqlandi: {out_frame}")
