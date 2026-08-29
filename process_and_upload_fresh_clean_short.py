import os
import sys

base_dir = r"C:\Zanjir-loyiha"
sys.path.append(base_dir)
os.chdir(base_dir)

from modules.shorts_uniquifier import ShortsUniquifier
from modules.youtube_uploader import YouTubeUploader
from modules.database import VideoDatabase

uniquifier = ShortsUniquifier()
uploader = YouTubeUploader()
db = VideoDatabase()

# Manba videosi: Golazo Goal kanalidan yangi video (yoki yangi link)
url = "https://youtube.com/shorts/BkAYVbN3wik?si=QT-ANJxqFWTLFfmS"
vid_id = "BkAYVbN3wik"

print("📥 1. Yangi rolik yuklab olinmoqda...")
raw_path, title = uniquifier.download_short(url)
print(f"✅ Yuklandi: {title}")

print("⚡ 2. To'liq 9:16 toza kadrda tahrirlanmoqda...")
final_path, cover_path = uniquifier.process_and_uniquify(raw_path, title)
print(f"🎉 Tahrirlandi: {final_path}")

print("🚀 3. YouTube Shorts ga yuklanmoqda...")
yt_id = uploader.upload_short(final_path, title)
print(f"🎉 YUKLANDI! Havola: https://youtube.com/shorts/{yt_id}")

db.add_processed_video(vid_id, title, url, final_path)
db.mark_as_uploaded(vid_id)
