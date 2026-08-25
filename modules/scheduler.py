import os
import sys
import time
import json
import asyncio
from datetime import datetime

from modules.database import VideoDatabase
from modules.channel_scraper import ChannelScraper
from modules.shorts_uniquifier import ShortsUniquifier
from modules.youtube_uploader import YouTubeUploader
from modules.telegram_sender import TelegramSender
from modules.multi_publisher import MultiPlatformPublisher

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Har doim loyiha papkasida ishlash
project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_dir:
    os.chdir(project_dir)

class DailyScheduler:
    def __init__(self, config_path="config.json"):
        self.config_path = config_path
        self.config = self._load_config()
        
        self.db = VideoDatabase()
        self.scraper = ChannelScraper(db=self.db)
        self.uniquifier = ShortsUniquifier(
            downloads_dir=self.config.get("downloads_dir", "downloads"),
            output_dir=self.config.get("output_dir", "output"),
            music_dir=self.config.get("music_dir", "music"),
            watermark=self.config.get("watermark", "@retrofootball_official")
        )
        self.uploader = YouTubeUploader()
        self.telegram = TelegramSender(
            bot_token=self.config.get("telegram_bot_token"),
            chat_id=self.config.get("telegram_chat_id", "358795989")
        )
        self.multi_publisher = MultiPlatformPublisher()
        self.daily_schedule = self.config.get("daily_schedule", ["09:00", "13:00", "18:00", "21:00"])
        self.source_channel = self.config.get("source_channel_url", "https://www.youtube.com/@ronaldoreacts/shorts")
        self.last_triggered_slot = None

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def sync_and_prepare_shorts(self, count=5):
        """Manba kanalidan yangi shortslarni olib, oldindan tahrirlab bazaga 'ready' qilib qo'yadi"""
        print(f"\n🔄 [Auto-Sync] @ronaldoreacts kanalidan yangi videolar tekshirilmoqda...")
        new_items = self.scraper.fetch_channel_shorts(self.source_channel, limit=count * 2)
        
        prepared = 0
        for item in new_items:
            if prepared >= count:
                break
            vid_id = item["id"]
            url = item["url"]
            title = item["title"]

            if self.db.is_processed(vid_id):
                continue

            print(f"\n⚡ Yangi video tahrirlanmoqda: {title} ({url})")
            try:
                raw_path, v_title = self.uniquifier.download_short(url)
                final_path, cover_img = self.uniquifier.process_and_uniquify(raw_path, v_title)
                
                # Bazaga kiritish
                self.db.add_processed_video(vid_id, v_title, url, final_path)
                prepared += 1
                print(f"✅ Video tahrirlandi va navbatga qo'yildi: {final_path}")
            except Exception as e:
                print(f"⚠️ Videoni tahrirlashda xatolik: {e}")

        stats = self.db.get_stats()
        print(f"📊 Baza holati: Jami {stats['total']} ta, Navbatda {stats['ready_in_queue']} ta, Joylangan {stats['uploaded']} ta")

    def publish_next_short(self):
        """Navbatdagi tayyor videoni YouTube va Telegram kanalga bir vaqtda e'lon qiladi"""
        next_video = self.db.get_next_queued_video()
        if not next_video:
            print("⚠️ Navbatda tayyor video qolmagan! Avtomatik yangilarini yuklaymiz...")
            self.sync_and_prepare_shorts(count=3)
            next_video = self.db.get_next_queued_video()

        if not next_video:
            print("❌ Manba kanalida boshqa yangi video topilmadi!")
            return

        vid_id = next_video["video_id"]
        title = next_video["title"]
        file_path = next_video["processed_file"]
        cover_path = file_path.replace(".mp4", "_cover.jpg")

        print(f"\n🚀 [Publish Slot] Multi-Platform E'lon qilish boshlandi: {title}")
        
        # 1. YouTube kanaliga yuklash
        yt_id = self.uploader.upload_short(file_path, title)
        
        # 2. Telegram kanaliga (@retrofootball_official) joylash
        self.multi_publisher.post_to_telegram_channel(file_path, title, thumb_path=cover_path)

        # 3. Bazada holatini yangilash
        self.db.mark_as_uploaded(vid_id)

        # 4. Shaxsiy botingizga hisobot yuborish
        yt_link = f"https://youtube.com/shorts/{yt_id}" if yt_id else "YouTube ga tayyor"
        caption = (
            f"🎯 <b>Reja bo'yicha e'lon qilindi!</b>\n\n"
            f"⚽ <b>{title}</b>\n"
            f"📺 YouTube: {yt_link}\n"
            f"✈️ Telegram: https://t.me/retrofootball_official\n"
            f"📁 Fayl: <code>{os.path.basename(file_path)}</code>"
        )
        self.telegram.send_video(file_path, caption=caption, thumb_path=cover_path)
        print(f"✅ Barcha tarmoqlarga e'lon qilindi: {title}")

    def run_scheduler_loop(self):
        """24/7 orqa fonda vaqtlarni kuzatib boruvchi sikl"""
        print("=" * 70)
        print("⏰ KUNLIK REJALI MULTI-PLATFORM JOYLOVCHI (SCHEDULER) ISHGA TUSHDI")
        print(f"📌 Belgilangan vaqtlar: {', '.join(self.daily_schedule)}")
        print(f"📺 Manba kanali: {self.source_channel}")
        print(f"✈️ Telegram kanal: @retrofootball_official")
        print("=" * 70)

        # Boshlanishida zaxiraga 4-5 ta tayyorlab qo'yish
        self.sync_and_prepare_shorts(count=4)

        while True:
            now_str = datetime.now().strftime("%H:%M")
            
            if now_str in self.daily_schedule and self.last_triggered_slot != now_str:
                print(f"\n🔔 Belgilangan vaqt keldi: {now_str}! Video e'lon qilinmoqda...")
                self.last_triggered_slot = now_str
                self.publish_next_short()
                
            time.sleep(25)

if __name__ == "__main__":
    scheduler = DailyScheduler()
    scheduler.run_scheduler_loop()
