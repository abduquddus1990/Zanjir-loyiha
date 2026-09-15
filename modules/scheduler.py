import os
import sys
import time
import json
import sqlite3
from datetime import datetime

project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_dir and project_dir not in sys.path:
    sys.path.insert(0, project_dir)
if project_dir:
    os.chdir(project_dir)

from modules.database import VideoDatabase
from modules.channel_scraper import ChannelScraper
from modules.shorts_uniquifier import ShortsUniquifier
from modules.telegram_sender import TelegramSender
from modules.multi_publisher import MultiPlatformPublisher
from modules.instagram_direct_uploader import InstagramDirectUploader
from modules.youtube_uploader import YouTubeUploader
from modules.channel_mirror import ChannelMirror
from modules.daily_photo_poster import DailyPhotoPoster
from modules.retro_footbally_pipeline import RetroFootballyPipeline
from modules.clean_football_pipeline import CleanFootballPipeline

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class DailyScheduler:
    def __init__(self, config_path="config.json"):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.base_dir = base_dir
        self.config_path = config_path if os.path.isabs(config_path) else os.path.join(base_dir, config_path)
        self.config = self._load_config()
        
        self.db = VideoDatabase()
        self.scraper = ChannelScraper(db=self.db)
        self.uniquifier = ShortsUniquifier(
            downloads_dir=self.config.get("downloads_dir", "downloads"),
            output_dir=self.config.get("output_dir", "output"),
            music_dir=self.config.get("music_dir", "music"),
            watermark="retrofootball_official"
        )
        self.telegram = TelegramSender(
            bot_token=self.config.get("telegram_bot_token"),
            chat_id=self.config.get("telegram_chat_id", "358795989")
        )
        self.multi_publisher = MultiPlatformPublisher(config_path=self.config_path)
        self.youtube_uploader = YouTubeUploader()
        self.instagram_uploader = InstagramDirectUploader(config_path=self.config_path)
        self.mirror = ChannelMirror(config_path=self.config_path)
        self.photo_poster = DailyPhotoPoster(config_path=self.config_path)
        self.retro_footbally = RetroFootballyPipeline(base_dir=self.base_dir)
        self.clean_pipeline = CleanFootballPipeline(base_dir=self.base_dir)

        self.video_schedule = self.config.get("daily_video_schedule", ["11:00", "19:00"])
        self.photo_schedule_time = self.config.get("daily_photo_schedule", "14:30")
        self.current_day_str = datetime.now().strftime("%Y-%m-%d")
        self.executed_slots_today = set()

        # Dastur ishga tushganda bugun o'tib ketgan barcha vaqtlarni darhol qulflash (Restartda video otilmasligi uchun)
        now_time = datetime.now().strftime("%H:%M")
        for v_slot in self.video_schedule:
            if now_time >= v_slot:
                self.executed_slots_today.add(f"{self.current_day_str}_video_{v_slot}")
        if now_time >= self.photo_schedule_time:
            self.executed_slots_today.add(f"{self.current_day_str}_photo_{self.photo_schedule_time}")
        if now_time >= "07:00":
            self.executed_slots_today.add(f"{self.current_day_str}_extra_0700")
            
        self.mirror_interval_minutes = self.config.get("mirror_interval_minutes", 105)
        self.mirror_interval_seconds = self.mirror_interval_minutes * 60
        self.last_mirror_check = time.time()
        self.last_reels_check = time.time() - 3600 # First check soon

        self.koinot_schedule = self.config.get("koinot_schedule", ["07:00", "19:00"])
        self.koinot_db_path = os.path.join(self.base_dir, "data", "koinot_queue.db")
        self.koinot_uploader = InstagramDirectUploader(config_path=self.config_path, account_key="koinot_instagram")
        for k_slot in self.koinot_schedule:
            if now_time >= k_slot:
                self.executed_slots_today.add(f"{self.current_day_str}_koinot_{k_slot}")

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def ensure_clean_video_queue(self, min_queue_size=2, refill_count=4):
        """Yangi toza kanallardan (ReF logotipi bilan) navbatni to'ldiradi"""
        try:
            with sqlite3.connect(self.clean_pipeline.db_path, timeout=30.0) as conn:
                c = conn.cursor()
                c.execute("SELECT COUNT(*) FROM clean_football_posts WHERE status = 'ready'")
                available = c.fetchone()[0]
                
            if available < min_queue_size:
                print(f"\n⚡ [ReF Avto-Navbat] Toza videolar navbatida kam qoldi ({available} ta). Yangi {refill_count} ta video tayyorlanmoqda...", flush=True)
                shorts = self.clean_pipeline.fetch_latest_shorts(limit_per_channel=refill_count)
                added = 0
                for s in shorts:
                    if added >= refill_count:
                        break
                    try:
                        self.clean_pipeline.prepare_single_video(s)
                        added += 1
                    except Exception as e:
                        print(f"⚠️ Video tayyorlash xatoligi: {e}", flush=True)
        except Exception as e:
            print(f"⚠️ ensure_clean_video_queue xatoligi: {e}", flush=True)

    def publish_dual_session_rotation(self, slot_name: str):
        """
        11:00 va 19:00 da 2 ta videoni 3 ta platformada o'zaro almashtirib e'lon qilish:
        - 1-seans (11:00):
          * Telegram & YouTube: Video A
          * Instagram Reels: Video B
        - 2-seans (19:00):
          * Telegram & YouTube: Video B
          * Instagram Reels: Video A
        """
        print(f"\n=======================================================", flush=True)
        print(f"🚀 [{slot_name} Seansi] ReF Videolari 3 Ta Tarmoqda Rotatsiya Qilinmoqda...", flush=True)
        print(f"=======================================================", flush=True)

        self.ensure_clean_video_queue(min_queue_size=2, refill_count=4)

        with sqlite3.connect(self.clean_pipeline.db_path, timeout=30.0) as conn:
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            
            # Agar 11:00 bo'lsa: 2 ta yangi 'ready' videoni olamiz (Video A va Video B)
            if slot_name == "11:00" or slot_name.startswith("11:"):
                c.execute("SELECT * FROM clean_football_posts WHERE status = 'ready' ORDER BY created_at ASC LIMIT 2")
                rows = c.fetchall()
                if len(rows) < 2:
                    print("⚠️ Rotatsiya uchun yetarli video topilmadi (kamida 2 ta kerak)!", flush=True)
                    return
                video_a = dict(rows[0])
                video_b = dict(rows[1])
                
                # 11:00 da: YouTube & TG ga Video A, Instagramga Video B
                print(f"📺 [11:00 Seansi - YouTube & TG] Video A: {video_a['uzbek_title']}", flush=True)
                try:
                    self.youtube_uploader.upload_short(video_a['stamped_video_path'], video_a['uzbek_title'], video_a['caption'])
                    self.multi_publisher.post_to_telegram_channel(video_a['stamped_video_path'], video_a['caption'], thumb_path=video_a['cover_image_path'])
                    c.execute("UPDATE clean_football_posts SET tg_posted_at = CURRENT_TIMESTAMP, yt_posted_at = CURRENT_TIMESTAMP, status = 'in_rotation' WHERE video_id = ?", (video_a['video_id'],))
                    conn.commit()
                    print("✅ Video A YouTube va Telegramga muvaffaqiyatli joylandi!", flush=True)
                except Exception as e:
                    print(f"⚠️ Video A yuklash xatoligi: {e}", flush=True)

                print(f"📸 [11:00 Seansi - Instagram Reels] Video B: {video_b['uzbek_title']}", flush=True)
                try:
                    self.instagram_uploader.upload_reel(video_b['stamped_video_path'], video_b['caption'], thumb_path=video_b['cover_image_path'])
                    c.execute("UPDATE clean_football_posts SET ig_posted_at = CURRENT_TIMESTAMP, status = 'in_rotation' WHERE video_id = ?", (video_b['video_id'],))
                    conn.commit()
                    print("✅ Video B Instagram Reels'ga muvaffaqiyatli joylandi!", flush=True)
                except Exception as e:
                    print(f"⚠️ Video B Instagram yuklash xatoligi: {e}", flush=True)

            else: # 19:00 seansi
                # 19:00 da: 11:00 da 'in_rotation' bo'lgan Video A va Video B ni o'rinlarini almashtirib joylaymiz
                c.execute("SELECT * FROM clean_football_posts WHERE status = 'in_rotation' ORDER BY created_at ASC LIMIT 2")
                rows = c.fetchall()
                if len(rows) >= 2:
                    vid1 = dict(rows[0])
                    vid2 = dict(rows[1])
                    video_b = vid1 if not vid1['tg_posted_at'] else vid2
                    video_a = vid1 if not vid1['ig_posted_at'] else vid2
                else:
                    c.execute("SELECT * FROM clean_football_posts WHERE status = 'ready' ORDER BY created_at ASC LIMIT 2")
                    rows = c.fetchall()
                    if len(rows) < 2:
                        print("⚠️ 19:00 seansi uchun video yetarli emas!", flush=True)
                        return
                    video_b = dict(rows[0])
                    video_a = dict(rows[1])

                print(f"📺 [19:00 Seansi - YouTube & TG] Video B: {video_b['uzbek_title']}", flush=True)
                try:
                    self.youtube_uploader.upload_short(video_b['stamped_video_path'], video_b['uzbek_title'], video_b['caption'])
                    self.multi_publisher.post_to_telegram_channel(video_b['stamped_video_path'], video_b['caption'], thumb_path=video_b['cover_image_path'])
                    c.execute("UPDATE clean_football_posts SET tg_posted_at = CURRENT_TIMESTAMP, yt_posted_at = CURRENT_TIMESTAMP, status = 'completed' WHERE video_id = ?", (video_b['video_id'],))
                    conn.commit()
                    print("✅ Video B YouTube va Telegramga muvaffaqiyatli joylandi!", flush=True)
                except Exception as e:
                    print(f"⚠️ Video B yuklash xatoligi: {e}", flush=True)

                print(f"📸 [19:00 Seansi - Instagram Reels] Video A: {video_a['uzbek_title']}", flush=True)
                try:
                    self.instagram_uploader.upload_reel(video_a['stamped_video_path'], video_a['caption'], thumb_path=video_a['cover_image_path'])
                    c.execute("UPDATE clean_football_posts SET ig_posted_at = CURRENT_TIMESTAMP, status = 'completed' WHERE video_id = ?", (video_a['video_id'],))
                    conn.commit()
                    print("✅ Video A Instagram Reels'ga muvaffaqiyatli joylandi!", flush=True)
                except Exception as e:
                    print(f"⚠️ Video A Instagram yuklash xatoligi: {e}", flush=True)

        print(f"🎉 [{slot_name}] Dual-Seans Rotatsiyasi Muvaffaqiyatli Yakunlandi!\n", flush=True)

    def publish_koinot_sari_post(self, slot_name: str):
        """Koinot Sari uchun navbatdagi kosmik videoni Instagram Reels'ga joylaydi"""
        print(f"\n🌌 [{slot_name} Seansi] @koinot_sari Instagram Reels tekshirilmoqda...", flush=True)
        if not os.path.exists(self.koinot_db_path):
            print("⚠️ Koinot Sari navbat bazasi topilmadi!", flush=True)
            return

        with sqlite3.connect(self.koinot_db_path) as conn:
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            c.execute("""
                SELECT * FROM koinot_posts 
                WHERE status = 'queued' 
                ORDER BY id ASC LIMIT 1
            """)
            row = c.fetchone()
            if not row:
                print("ℹ️ @koinot_sari uchun navbatda yangi video yo'q.", flush=True)
                return

            post = dict(row)
            video_path = post["video_path"]
            caption = post["caption"]
            title = post["video_title"]

            if not os.path.exists(video_path):
                print(f"⚠️ Video fayli topilmadi: {video_path}", flush=True)
                return

            print(f"🚀 [Instagram @koinot_sari] Reels yuklanmoqda: {title}...", flush=True)
            try:
                res = self.koinot_uploader.upload_reel(video_path, caption)
                if res:
                    c.execute("""
                        UPDATE koinot_posts 
                        SET status = 'posted', uploaded_at = CURRENT_TIMESTAMP 
                        WHERE id = ?
                    """, (post["id"],))
                    conn.commit()
                    print(f"🎉 @koinot_sari Reels muvaffaqiyatli nashr etildi! (Media ID: {res})", flush=True)
                else:
                    print("⚠️ @koinot_sari upload_reel natija qaytarmadi.", flush=True)
            except Exception as e:
                print(f"⚠️ @koinot_sari yuklashda xatolik: {e}", flush=True)

    def run_scheduler_loop(self):
        """24/7 orqa fonda barcha kanallar seanslarini boshqaruvchi sikl"""
        print("=" * 70, flush=True)
        print("⏰ 24/7 DUAL-SEANS ROTATSION SCHEDULER ISHGA TUSHDI", flush=True)
        print(f"📌 Asosiy Video Seanslari (Kuniga 2 ta): {', '.join(self.video_schedule)} (11:00 va 19:00)", flush=True)
        print(f"🎨 Mualliflik Logotipi: Variant 5 'ReF' (Top-Right Floating 3D Wordmark)", flush=True)
        print(f"📺 11:00 Seansi: TG & YT -> Video A | Instagram Reels -> Video B", flush=True)
        print(f"📸 19:00 Seansi: TG & YT -> Video B | Instagram Reels -> Video A", flush=True)
        print(f"🔄 Telegram Mirror: 24/7 Muntazam rejim (Oraliq: {self.mirror_interval_minutes} daqiqa)", flush=True)
        print(f"🎬 Instagram @retro_footbally Monitor: Har 2 soatda", flush=True)
        print("=" * 70, flush=True)

        self.ensure_clean_video_queue(min_queue_size=2, refill_count=4)

        while True:
            now = datetime.now()
            today_str = now.strftime("%Y-%m-%d")
            time_str = now.strftime("%H:%M")

            if today_str != self.current_day_str:
                self.current_day_str = today_str
                self.executed_slots_today.clear()
                print(f"🌅 Yangi kun boshlandi: {today_str}. Slotlar yangilandi!", flush=True)

            # 1. Asosiy Video seanslari (11:00 va 19:00)
            for v_slot in self.video_schedule:
                slot_key = f"{today_str}_video_{v_slot}"
                if time_str >= v_slot and slot_key not in self.executed_slots_today:
                    print(f"\n🔔 [Avto-Trigger] {v_slot} dual-seans rotatsiyasi vaqti keldi!", flush=True)
                    self.executed_slots_today.add(slot_key)
                    self.publish_dual_session_rotation(v_slot)

            # 2. Kunlik Retro Rasm seansi (14:30)
            photo_slot_key = f"{today_str}_photo_{self.photo_schedule_time}"
            if time_str >= self.photo_schedule_time and photo_slot_key not in self.executed_slots_today:
                self.executed_slots_today.add(photo_slot_key)
                try:
                    self.photo_poster.post_daily_photo(custom_caption="Inflatsiya? 🧐")
                except Exception as e:
                    print(f"⚠️ Daily Photo xatoligi: {e}", flush=True)

            # 3. Telegram mirror postlari (24/7 sinxronlash)
            if time.time() - self.last_mirror_check >= self.mirror_interval_seconds:
                self.last_mirror_check = time.time()
                try:
                    count = self.mirror.sync_new_posts(max_posts=1)
                    if count > 0:
                        print(f"✅ [Telegram Mirror] {count} ta yangi post kanalga joylandi.", flush=True)
                except Exception as e:
                    print(f"⚠️ Telegram Mirror xatoligi: {e}", flush=True)

            # 4. Koinot Sari seanslari (Har kuni 07:00 va 19:00)
            for k_slot in self.koinot_schedule:
                k_slot_key = f"{today_str}_koinot_{k_slot}"
                if time_str >= k_slot and k_slot_key not in self.executed_slots_today:
                    print(f"\n🚀 [Avto-Trigger] @koinot_sari {k_slot} seansi vaqti keldi!", flush=True)
                    self.executed_slots_today.add(k_slot_key)
                    try:
                        self.publish_koinot_sari_post(k_slot)
                    except Exception as e:
                        print(f"⚠️ @koinot_sari post yuklash xatoligi: {e}", flush=True)

            time.sleep(30)

if __name__ == "__main__":
    scheduler = DailyScheduler()
    scheduler.run_scheduler_loop()
