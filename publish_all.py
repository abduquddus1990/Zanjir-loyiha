import os
import sys
import time
import json
import sqlite3
from datetime import datetime

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

project_dir = os.path.dirname(os.path.abspath(__file__))
if project_dir:
    os.chdir(project_dir)

from modules.youtube_uploader import YouTubeUploader
from modules.multi_publisher import MultiPlatformPublisher
from modules.telegram_sender import TelegramSender
from modules.database import VideoDatabase

def publish_all_videos():
    print("=" * 70, flush=True)
    print("🚀 BARCHA TAYYOR VIDEOLARNI YOUTUBE VA TELEGRAMGA YUKLASH", flush=True)
    print("=" * 70, flush=True)

    output_dir = "output"
    uploader = YouTubeUploader()
    multi_publisher = MultiPlatformPublisher()
    db = VideoDatabase()

    video_files = sorted([
        f for f in os.listdir(output_dir) 
        if f.startswith("retro_20260824_1") and f.endswith(".mp4")
    ])

    total = len(video_files)
    print(f"📁 Yuklash uchun jami {total} ta tayyor video topildi.\n", flush=True)

    success_yt = 0
    success_tg = 0

    for i, v_file in enumerate(video_files, 1):
        vid_id = v_file.split('.')[0]
        
        # Agar oldin yuklangan bo'lsa
        if db.is_uploaded(vid_id):
            print(f"⏩ [{i}/{total}] Allaqachon yuklangan, o'tkazildi: {v_file}", flush=True)
            continue

        v_path = os.path.join(output_dir, v_file)
        cover_path = v_path.replace(".mp4", "_cover.jpg")
        if not os.path.exists(cover_path):
            cover_path = ""

        # Title aniqlash
        title = "Retro Football Iconic Match #shorts"
        try:
            with sqlite3.connect("data/shorts_database.db", timeout=30.0) as conn:
                c = conn.cursor()
                c.execute("SELECT title FROM processed_videos WHERE processed_file LIKE ?", (f"%{v_file}%",))
                row = c.fetchone()
                if row and row[0]:
                    title = row[0]
        except Exception:
            pass

        print(f"\n▶️ [{i}/{total}] E'lon qilinmoqda: {title}", flush=True)
        print(f"📁 Fayl: {v_file}", flush=True)

        # 1. YouTube Shorts ga yuklash
        yt_id = None
        try:
            yt_id = uploader.upload_short(v_path, title)
            if yt_id:
                success_yt += 1
                print(f"📺 YouTube: https://youtube.com/shorts/{yt_id}", flush=True)
        except Exception as e:
            print(f"⚠️ YouTube yuklashda xatolik: {e}", flush=True)

        # 2. Telegram kanalga (@retrofootball_official) joylash
        tg_ok = False
        try:
            tg_ok = multi_publisher.post_to_telegram_channel(v_path, title, thumb_path=cover_path)
            if tg_ok:
                success_tg += 1
        except Exception as e:
            print(f"⚠️ Telegram kanalga joylashda xatolik: {e}", flush=True)

        # Baza holatini yangilash
        try:
            db.mark_as_uploaded(vid_id)
        except Exception as e:
            print(f"⚠️ DB yangilash ogohlantirish: {e}", flush=True)

        print(f"✅ [{i}/{total}] Muvaffaqiyatli yakunlandi.", flush=True)
        
        if i < total:
            print("⏳ 8 soniya tanaffus...", flush=True)
            time.sleep(8)

    print("\n" + "=" * 70, flush=True)
    print("🎉 BARCHA YUKLASHLAR YAKUNLANDI!", flush=True)
    print(f"📺 YouTube ga yuklandi: {success_yt}", flush=True)
    print(f"✈️ Telegram kanalga joylandi: {success_tg}", flush=True)
    print("=" * 70, flush=True)

if __name__ == "__main__":
    publish_all_videos()
