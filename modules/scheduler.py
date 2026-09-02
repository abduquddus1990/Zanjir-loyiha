import os
import sys
import time
import json
from datetime import datetime

from modules.database import VideoDatabase
from modules.channel_scraper import ChannelScraper
from modules.shorts_uniquifier import ShortsUniquifier
from modules.telegram_sender import TelegramSender
from modules.multi_publisher import MultiPlatformPublisher
from modules.instagram_direct_uploader import InstagramDirectUploader
from modules.youtube_uploader import YouTubeUploader
from modules.channel_mirror import ChannelMirror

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
        self.mirror = ChannelMirror(config_path=self.config_path)

        self.video_schedule = self.config.get("daily_video_schedule", ["08:00", "18:00", "21:00", "23:30"])
        self.current_day_str = datetime.now().strftime("%Y-%m-%d")
        self.executed_slots_today = set()
        # Dastur ishga tushganda bugun o'tib ketgan barcha vaqtlarni darhol qulflash (Restartda video otilmasligi uchun)
        now_time = datetime.now().strftime("%H:%M")
        for v_slot in self.video_schedule:
            if now_time >= v_slot:
                self.executed_slots_today.add(f"{self.current_day_str}_video_{v_slot}")
        print(f"🔒 [Boshlang'ich Holat] Bugungi o'tib ketgan slotlar muhrlandi: {self.executed_slots_today}", flush=True)
        self.last_mirror_check = time.time()

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def publish_staggered_session(self, slot_name: str):
        """
        1-VARIANT: 1-Seans Oralig'i Bilan O'rin Almashish
        - YouTube & Telegram: Yangi Premyera video oladi (Video N)
        - Instagram & Facebook: Oldingi seansda YouTubeda chiqqan videoni oladi (Video N-1)
        """
        print(f"\n=======================================================", flush=True)
        print(f"🚀 [{slot_name} Seansi] 1-Seans Oralig'i Bilan Video E'lon Qilish Boshlandi...", flush=True)
        print(f"=======================================================", flush=True)

        # 1. YouTube & Telegram (Yangi Premyera)
        yt_video = self.db.get_next_for_youtube()
        if yt_video:
            f_path = yt_video["processed_file"]
            title = yt_video["title"]
            vid_id = yt_video["video_id"]
            c_path = f_path.replace(".mp4", "_cover.jpg")
            print(f"\n📺 [YouTube & TG Premyera] {title} e'lon qilinmoqda...", flush=True)
            try:
                self.youtube_uploader.upload_short(f_path, title)
                self.multi_publisher.post_to_telegram_channel(f_path, title, thumb_path=c_path)
                self.db.mark_youtube_uploaded(vid_id)
                print(f"✅ [YouTube & TG] Video muvaffaqiyatli premyera qilindi!", flush=True)
            except Exception as e:
                print(f"⚠️ YouTube/TG xatoligi: {e}", flush=True)
        else:
            print("ℹ️ YouTube & TG uchun yangi video navbati bo'sh!", flush=True)

        # 2. Instagram & Facebook Reels (1-seans oldingi video)
        ig_video = self.db.get_next_for_instagram()
        if ig_video:
            f_path = ig_video["processed_file"]
            title = ig_video["title"]
            vid_id = ig_video["video_id"]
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
            print(f"\n📸 [Instagram & FB Rotatsiya] {title} e'lon qilinmoqda...", flush=True)
            try:
                self.instagram_uploader.upload_reel(f_path, clean_caption, thumb_path=c_path)
                self.db.mark_instagram_uploaded(vid_id)
                print(f"✅ [Instagram & FB] Video muvaffaqiyatli e'lon qilindi!", flush=True)
            except Exception as e:
                print(f"⚠️ Instagram xatoligi: {e}", flush=True)
        else:
            print("ℹ️ Instagram & FB uchun navbatdagi video topilmadi!", flush=True)

        stats = self.db.get_stats()
        print(f"\n📊 Baza Statistikasi: Jami {stats['total']} ta, Navbatda {stats['in_rotation_queue']} ta, To'liq yakunlangan {stats['completed']} ta", flush=True)
        print(f"✅ [{slot_name}] 1-Seans oralig'idagi rotatsiya muvaffaqiyatli yakunlandi!\n", flush=True)

    def run_scheduler_loop(self):
        """24/7 orqa fonda faqat video seanslarini boshqaruvchi sikl"""
        print("=" * 70, flush=True)
        print("⏰ 1-VARIANT ROTATSION SCHEDULER ISHGA TUSHDI (1-Seans Oralig'i Bilan)", flush=True)
        print(f"📌 Video Seanslari (Kuniga 4 ta): {', '.join(self.video_schedule)}", flush=True)
        print(f"📺 YouTube & TG: Premyera o'yinlar", flush=True)
        print(f"📸 Instagram & FB: 1-seans oralig'idagi o'yinlar", flush=True)
        print(f"🔄 Telegram Mirror: @retrocupfootball -> @retrofootball_official (Har 30 daqiqada)", flush=True)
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

            # 1. Asosiy Video seanslari (08:00, 18:00, 21:00, 23:30)
            for v_slot in self.video_schedule:
                slot_key = f"{today_str}_video_{v_slot}"
                if time_str >= v_slot and slot_key not in self.executed_slots_today:
                    print(f"\n🔔 [Avto-Trigger] {v_slot} video seansi vaqti keldi (1-Variant Rotatsiya)!", flush=True)
                    self.executed_slots_today.add(slot_key)
                    self.publish_staggered_session(v_slot)

            # 2. Telegram kanal postlarini avtomatik sinxronlash (Har 30 daqiqada)
            if time.time() - self.last_mirror_check > 1800:
                self.last_mirror_check = time.time()
                try:
                    self.mirror.sync_new_posts(max_posts=2)
                except Exception as e:
                    print(f"⚠️ Telegram Mirror xatoligi: {e}", flush=True)

            time.sleep(20)

if __name__ == "__main__":
    scheduler = DailyScheduler()
    scheduler.run_scheduler_loop()
