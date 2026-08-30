import os
import sys

base_dir = r"C:\Zanjir-loyiha"
sys.path.append(base_dir)
os.chdir(base_dir)

from modules.shorts_uniquifier import ShortsUniquifier
from modules.multi_publisher import MultiPlatformPublisher
from modules.database import VideoDatabase

uniquifier = ShortsUniquifier()
publisher = MultiPlatformPublisher()
db = VideoDatabase()

# Mutlaqo yangi rolik: Real Madrid vs Barcelona (Super Copa Clasico)
fresh_url = "https://www.youtube.com/shorts/2ShaPLyWQXA"
video_id = "2ShaPLyWQXA"

print(f"📥 [1/3] Mutlaqo yangi rolik yuklab olinmoqda: {fresh_url}...")
raw_path, title = uniquifier.download_short(fresh_url)
print(f"✅ Yangi video yuklab olindi: {title}")

print("⚡ [2/3] Mukammal andozada tahrirlanmoqda...")
final_path, cover_path = uniquifier.process_and_uniquify(raw_path, title)
print(f"🎉 Tahrirlandi: {final_path}")

print("🚀 [3/3] Barcha tarmoqlarga e'lon qilinmoqda (YouTube, Telegram, Instagram)...")
results = publisher.publish_to_all_platforms(final_path, title, thumb_path=cover_path)
print(f"📊 Natijalar: {results}")

# Bazaga qo'shish
db.add_processed_video(video_id, title, fresh_url, final_path)
db.mark_as_uploaded(video_id)
print("✅ Bazaga muvaffaqiyatli saqlandi!")
