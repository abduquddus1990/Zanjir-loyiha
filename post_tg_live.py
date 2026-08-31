import os
import sys

base_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(base_dir)
os.chdir(base_dir)

from modules.multi_publisher import MultiPlatformPublisher

p = MultiPlatformPublisher()

# Sample ready video in output folder
output_dir = os.path.join(base_dir, "output")
v_files = [f for f in os.listdir(output_dir) if f.endswith(".mp4") and not f.endswith("_cover.jpg")]
video_name = v_files[0] if v_files else "sample.mp4"
video_path = os.path.join(output_dir, video_name)
cover_path = video_path.replace(".mp4", "_cover.jpg")
title = "Liverpool vs Barcelona 🔥 UCL Iconic Moments"

print(f"✈️ Telegram kanalga video joylanmoqda: {video_path}...")
res = p.post_to_telegram_channel(video_path, title, thumb_path=cover_path)
print(f"🎉 Telegram natijasi: {res}")
