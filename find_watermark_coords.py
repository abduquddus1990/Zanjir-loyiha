import os
import subprocess

raw_video = r"C:\Zanjir-loyiha\downloads\source_match.mp4"
out_frame = r"C:\Zanjir-loyiha\output\raw_frame_check.jpg"

if os.path.exists(raw_video):
    # Kadrni olib saqlash
    subprocess.run(f'ffmpeg -y -i "{raw_video}" -ss 00:00:05 -vframes 1 "{out_frame}"', shell=True)
    print(f"Kadr saqlandi: {out_frame}")
