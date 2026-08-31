import os
import sys
import time
import json
import random
from datetime import datetime

from modules.database import VideoDatabase
from modules.channel_scraper import ChannelScraper
from modules.shorts_uniquifier import ShortsUniquifier
from modules.telegram_sender import TelegramSender
from modules.multi_publisher import MultiPlatformPublisher
from modules.instagram_direct_uploader import InstagramDirectUploader
from modules.youtube_uploader import YouTubeUploader

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_dir:
    os.chdir(project_dir)

class DailyScheduler:
    def __init__(self, config_path="config.json"):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.config_path = config_path if os.path.isabs(config_path) else os.path.join(base_dir, config_path)
        self.config = self._load_config()
        
        self.db = VideoDatabase()
        self.scraper = ChannelScraper(db=self.db)
        self.uniquifier = ShortsUniquifier(
            downloads_dir=self.config.get("downloads_dir", "downloads"),
            output_dir=self.config.get("output_dir", "output"),
            music_dir=self.config.get("music_dir", "music"),
            watermark=self.config.get("watermark", "@retrofootball_official")
        )
        self.telegram = TelegramSender(
            bot_token=self.config.get("telegram_bot_token"),
            chat_id=self.config.get("telegram_chat_id", "358795989")
        )
        self.multi_publisher = MultiPlatformPublisher(config_path=self.config_path)
        self.youtube_uploader = YouTubeUploader()
        self.instagram_uploader = InstagramDirectUploader(config_path=self.config_path)

        self.video_schedule = self.config.get("daily_video_schedule", ["08:00", "18:00", "21:00", "23:30"])
        self.source_channels = self.config.get("source_channels", [
            "https://youtube.com/@ronaldoreacts/shorts",
            "https://youtube.com/@golazogoal616/shorts"
        ])
        self.current_day_str = datetime.now().strftime("%Y-%m-%d")
        self.executed_slots_today = set()
        self.rotation_state = 0

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def sync_and_prepare_shorts(self, count=2):
        """Zaxirada tayyor video kam qolganda yangilarini navbatga qo'yadi"""
        print(f"\n🔄 [Auto-Sync] Yangi videolar tekshirilmoqda...", flush=True)
        new_items = self.scraper.fetch_multiple_channels_shorts(self.source_channels, limit_per_channel=count)
        
        prepared = 0
        for item in new_items:
            if prepared >= count:
                break
            vid_id = item["id"]
            url = item["url"]
            title = item["title"]

            if self.db.is_processed(vid_id):
                continue

            print(f"\n⚡ Yangi video tahrirlanmoqda: {title} ({url})", flush=True)
            try:
                raw_path, v_title = self.uniquifier.download_short(url)
                final_path, cover_img = self.uniquifier.process_and_uniquify(raw_path, v_title)
                
                self.db.add_processed_video(vid_id, v_title, url, final_path)
                prepared += 1
                print(f"✅ Video tahrirlandi va navbatga qo'yildi: {final_path}", flush=True)
            except Exception as e:
                print(f"⚠️ Videoni tahrirlashda xatolik: {e}", flush=True)

        stats = self.db.get_stats()
        print(f"📊 Baza holati: Jami {stats['total']} ta, Navbatda {stats['ready_in_queue']} ta, Joylangan {stats['uploaded']} ta", flush=True)

    def publish_rotational_video_session(self, slot_name: str):
        """
        Rotatsion video seansi:
        - 1-Manba videosi: YouTube & Telegram ga
        - 2-Manba videosi: Instagram Reels & Facebook ga
        Keyingi seansda teskarisi bo'ladi!
        """
        print(f"\n🚀 [{slot_name} Seansi] Rotatsion video e'lon qilish boshlandi (Rotatsiya: {self.rotation_state})...", flush=True)
        
        queued = self.db.get_two_distinct_queued_videos()
        if len(queued) < 2:
            self.sync_and_prepare_shorts(count=3)
            queued = self.db.get_two_distinct_queued_videos()

        if not queued:
            print("❌ E'lon qilish uchun tayyor video topilmadi!", flush=True)
            return

        v1 = queued[0]
        v2 = queued[1] if len(queued) > 1 else queued[0]

        # Rotatsiya: Har bir seansda platformalarga almashinib chiqadi
        if self.rotation_state % 2 == 0:
            yt_video = v1
            ig_video = v2
        else:
            yt_video = v2
            ig_video = v1

        # 1. YouTube & Telegram
        if yt_video:
            f_path = yt_video["processed_file"]
            title = yt_video["title"]
            c_path = f_path.replace(".mp4", "_cover.jpg")
            print(f"📺 [YouTube & TG] {title} e'lon qilinmoqda...", flush=True)
            try:
                yt_id = self.youtube_uploader.upload_short(f_path, title)
                self.multi_publisher.post_to_telegram_channel(f_path, title, thumb_path=c_path)
                self.db.mark_as_uploaded(yt_video["video_id"])
            except Exception as e:
                print(f"⚠️ YouTube/TG xatoligi: {e}", flush=True)

        # 2. Instagram & Facebook Reels
        if ig_video:
            f_path = ig_video["processed_file"]
            title = ig_video["title"]
            c_path = f_path.replace(".mp4", "_cover.jpg")
            clean_caption = (
                f"⚽ {title.replace('#shorts', '').strip()}\n\n"
                f"🔥 Futbol tarixidagi eng mashhur va afsonaviy lahzalarni qayta his eting!\n\n"
                f"Follow us for more:\n"
                f"📺 YouTube: {self.config.get('youtube_channel')}\n"
                f"📸 Instagram: {self.config.get('instagram_account')}\n"
                f"✈️ Telegram: https://t.me/retrofootball_official\n"
                f"📘 Facebook: {self.config.get('facebook_page')}\n\n"
                f"#shorts #reels #football #retrofootball #soccer #epl #ucl #goals #legendary"
            )
            print(f"📸 [Instagram & FB] {title} e'lon qilinmoqda...", flush=True)
            try:
                ig_id = self.instagram_uploader.upload_reel(f_path, clean_caption, thumb_path=c_path)
                self.db.mark_as_uploaded(ig_video["video_id"])
            except Exception as e:
                print(f"⚠️ Instagram xatoligi: {e}", flush=True)

        self.rotation_state += 1
        print(f"✅ [{slot_name}] Barcha tarmoqlarga rotatsion e'lon qilish yakunlandi!", flush=True)

    def run_scheduler_loop(self):
        """24/7 orqa fonda faqat video seanslarini boshqaruvchi sikl"""
        print("=" * 70, flush=True)
        print("⏰ KUNLIK 4-VIDEO MULTI-PLATFORM ROTATSION SCHEDULER ISHGA TUSHDI", flush=True)
        print(f"📌 Video Seanslari (Kuniga 4 ta): {', '.join(self.video_schedule)}", flush=True)
        print(f"📺 YouTube: @retrofootball_official", flush=True)
        print(f"📸 Instagram & FB: @retrofootball_official", flush=True)
        print(f"✈️ Telegram kanal: @retrofootball_official", flush=True)
        print("=" * 70, flush=True)

        while True:
            now = datetime.now()
            today_str = now.strftime("%Y-%m-%d")
            time_str = now.strftime("%H:%M")

            # Yangi kunda slotlarni qayta tozalash
            if today_str != self.current_day_str:
                self.current_day_str = today_str
                self.executed_slots_today.clear()
                print(f"🌅 Yangi kun boshlandi: {today_str}. Slotlar yangilandi!", flush=True)

            # Video seanslari (08:00, 18:00, 21:00, 23:30)
            for v_slot in self.video_schedule:
                slot_key = f"{today_str}_video_{v_slot}"
                if time_str >= v_slot and slot_key not in self.executed_slots_today:
                    print(f"\n🔔 [Avto-Trigger] {v_slot} video seansi vaqti keldi!", flush=True)
                    self.executed_slots_today.add(slot_key)
                    self.publish_rotational_video_session(v_slot)

            time.sleep(20)

if __name__ == "__main__":
    scheduler = DailyScheduler()
    scheduler.run_scheduler_loop()
