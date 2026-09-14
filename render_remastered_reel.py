import os, cv2, numpy as np, subprocess
from PIL import Image, ImageDraw, ImageFont

base_dir = r"C:\Zanjir-loyiha"
in_video = os.path.join(base_dir, "downloads", "instagram_reels", "DdCWAZrugn5.mp4")
out_video = os.path.join(base_dir, "output", "retro_keane_son_goal_2020.mp4")
overlay_png = os.path.join(base_dir, "downloads", "instagram_reels", "text_overlay.png")

# 1. Create transparent text overlay PNG (1080x1920)
overlay = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
draw = ImageDraw.Draw(overlay)

font_title = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 46)
font_sub = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 44)
font_brand = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 26)

milky_white = (252, 248, 240, 255)
gold_accent = (255, 215, 60, 255)

lines = [
    ("Kichik bola o'yin oldidan to'pni olib qochdi,", milky_white),
    ("bo'sh darvozaga gol urdi va", milky_white),
    ("butun stadion olqishladi!", gold_accent)
]

start_y = 155
for line_text, color in lines:
    bbox = draw.textbbox((0, 0), line_text, font=font_title)
    text_w = bbox[2] - bbox[0]
    draw.text(((1080 - text_w) / 2, start_y), line_text, font=font_title, fill=color)
    start_y += 74

draw.text((1080/2, 1600), "@retrofootball_official", font=font_brand, fill=(190, 190, 190, 200), anchor="mm")
overlay.save(overlay_png)
print("Overlay PNG created:", overlay_png)

# 2. Render with FFmpeg
cmd = [
    "ffmpeg", "-y",
    "-i", in_video,
    "-i", overlay_png,
    "-filter_complex", "[0:v]crop=1080:1072:0:848,pad=1080:1920:0:424:black[bg];[bg][1:v]overlay=0:0[v]",
    "-map", "[v]",
    "-map", "0:a?",
    "-c:v", "libx264",
    "-preset", "fast",
    "-crf", "18",
    "-pix_fmt", "yuv420p",
    "-c:a", "aac",
    "-b:a", "192k",
    out_video
]
subprocess.run(cmd, check=True)
print("Remastered video rendered successfully:", out_video)

# Generate Cover Thumbnail
cover_path = out_video.replace(".mp4", "_cover.jpg")
subprocess.run(["ffmpeg", "-y", "-ss", "00:00:05", "-i", out_video, "-vframes", "1", "-q:v", "2", cover_path], check=True)
print("Cover thumbnail generated:", cover_path)
