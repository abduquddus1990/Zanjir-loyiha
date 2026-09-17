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
from modules.koinot_pipeline import KoinotPipeline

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
        self.koinot_pipeline = KoinotPipeline(base_dir=self.base_dir)
        self.queue_check_interval = 3 * 3600
        self.last_queue_check = 0.0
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
                c.execute("SELECT COUNT(*) FROM clean_football_posts WHERE status IN ('ready', 'in_rotation')")
                available = c.fetchone()[0]
                
            if available < min_queue_size:
                print(f"\n⚡ [ReF Avto-Navbat] Toza videolar navbatida kam qoldi ({available} ta). Yangi {refill_count} ta video tayyorlanmoqda...", flush=True)
                shorts = self.clean_pipeline.fetch_latest_shorts(limit_per_channel=15)
                added = 0
                for s in shorts:
                    if added >= refill_count:
                        break
                    try:
                        prepared = self.clean_pipeline.prepare_single_video(s)
                        added += 1
                        self._send_admin_preview(
                            prepared["video_path"],
                            "⚽ Navbatga qo'shildi (ReF)\n\n"
                            f"📌 EN: {prepared['english_title']}\n📌 UZ: {prepared['uzbek_title']}\n"
                            f"⏱ {prepared['duration']:.0f}s\n\n🎙 Sharh:\n"
                            + "\n".join(f"{n['start']}s — {n['text']}" for n in prepared["narration"]),
                            prepared["cover_path"])
                    except Exception as e:
                        print(f"⚠️ Video tayyorlash xatoligi: {e}", flush=True)
                        if "Gemini javob bermadi" in str(e):
                            break
        except Exception as e:
            print(f"⚠️ ensure_clean_video_queue xatoligi: {e}", flush=True)

    def _send_admin_preview(self, video_path: str, caption: str, thumb_path: str = "") -> None:
        """Tayyorlangan videoni nashrdan oldin admin chatiga ko'rib chiqish uchun yuboradi (xato bo'lsa jarayon to'xtamaydi)."""
        try:
            self.telegram.send_video(video_path, caption=caption[:1000], thumb_path=thumb_path)
        except Exception as e:
            print(f"⚠️ Admin preview yuborilmadi: {e}", flush=True)

    def ensure_koinot_queue(self):
        try:
            added = self.koinot_pipeline.ensure_queue(min_queued=4, max_new=2)
            if added:
                with sqlite3.connect(self.koinot_db_path, timeout=30.0) as conn:
                    rows = conn.execute(
                        "SELECT video_path, video_title, scheduled_for FROM koinot_posts WHERE status = 'queued' ORDER BY scheduled_for DESC LIMIT ?",
                        (added,)).fetchall()
                for path, title, slot in rows:
                    self._send_admin_preview(path, f"🪐 Koinot Sari navbatiga qo'shildi\n\n📌 {title}\n🗓 {slot}")
        except Exception as e:
            print(f"⚠️ Koinot navbatini to'ldirish xatoligi: {e}", flush=True)

    def _publish_youtube_and_telegram(self, conn, video: dict) -> None:
        """Video'ni YouTube va Telegram'ga joylaydi. Har bir platforma faqat HAQIQIY muvaffaqiyatda belgilanadi
        va avval joylangan platformaga qayta yuklanmaydi (YouTube dublikatlaridan himoya)."""
        c = conn.cursor()
        if not video.get('yt_posted_at'):
            # YouTube: to'liq inglizcha (sarlavha, tavsif, teglar) + inglizcha AI sharhi qo'shilgan versiya
            yt_id = self.youtube_uploader.upload_short(
                video['stamped_video_path'], video.get('english_title') or video['uzbek_title'],
                video.get('youtube_description') or video['caption'], tags=video.get('tags'))
            if yt_id:
                c.execute("UPDATE clean_football_posts SET yt_posted_at = CURRENT_TIMESTAMP WHERE video_id = ?", (video['video_id'],))
                conn.commit()
                print(f"✅ YouTube: {video.get('english_title')} (https://youtube.com/shorts/{yt_id})", flush=True)
            else:
                print(f"⚠️ YouTube yuklash muvaffaqiyatsiz: {video['video_id']} (keyingi seansda qayta uriniladi)", flush=True)
        if not video.get('tg_posted_at'):
            # Telegram kanaliga manba videosi HECH QANDAY o'zgarishsiz (asl ovoz, asl uzunlik) joylanadi
            tg_source = video.get('raw_video_path') if video.get('raw_video_path') and os.path.exists(video['raw_video_path']) \
                else video['stamped_video_path']
            tg_ok, _ = self.multi_publisher.post_to_telegram_channel(
                tg_source, video['uzbek_title'], thumb_path=video['cover_image_path'])
            if tg_ok:
                c.execute("UPDATE clean_football_posts SET tg_posted_at = CURRENT_TIMESTAMP WHERE video_id = ?", (video['video_id'],))
                conn.commit()
                print("✅ Telegram kanalga joylandi", flush=True)
            else:
                print(f"⚠️ Telegram joylash muvaffaqiyatsiz: {video['video_id']}", flush=True)
        self._refresh_rotation_status(conn, video['video_id'])

    def _publish_instagram(self, conn, video: dict) -> None:
        c = conn.cursor()
        if not video.get('ig_posted_at'):
            ig_id = self.instagram_uploader.upload_reel(video['stamped_video_path'], video['caption'], thumb_path=video['cover_image_path'])
            if ig_id:
                c.execute("UPDATE clean_football_posts SET ig_posted_at = CURRENT_TIMESTAMP WHERE video_id = ?", (video['video_id'],))
                conn.commit()
                print(f"✅ Instagram Reels: {video['uzbek_title']}", flush=True)
            else:
                print(f"⚠️ Instagram yuklash muvaffaqiyatsiz: {video['video_id']}", flush=True)
        self._refresh_rotation_status(conn, video['video_id'])

    def _refresh_rotation_status(self, conn, video_id: str) -> None:
        c = conn.cursor()
        c.execute("""
            UPDATE clean_football_posts SET status = CASE
                WHEN yt_posted_at IS NOT NULL AND tg_posted_at IS NOT NULL AND ig_posted_at IS NOT NULL THEN 'completed'
                WHEN yt_posted_at IS NOT NULL OR tg_posted_at IS NOT NULL OR ig_posted_at IS NOT NULL THEN 'in_rotation'
                ELSE status END
            WHERE video_id = ?
        """, (video_id,))
        conn.commit()

    def _pick_video(self, conn, missing_column: str, exclude_id: str = None) -> dict | None:
        """Avval rotatsiyadagi (shu platformaga hali chiqmagan) videoni, bo'lmasa yangi 'ready' videoni tanlaydi."""
        c = conn.cursor()
        for status in ("in_rotation", "ready"):
            c.execute(f"""
                SELECT * FROM clean_football_posts
                WHERE status = ? AND {missing_column} IS NULL AND video_id != ?
                ORDER BY created_at ASC LIMIT 1
            """, (status, exclude_id or ""))
            row = c.fetchone()
            if row:
                return dict(row)
        return None

    def publish_dual_session_rotation(self, slot_name: str):
        """
        Har seansda: YouTube & TG -> bitta video, Instagram Reels -> boshqa video.
        Rotatsiyadagi videolar ustuvor: 11:00 da IG'ga chiqqan video 19:00 da YouTube/TG'ga chiqadi va aksincha.
        """
        print(f"\n=======================================================", flush=True)
        print(f"🚀 [{slot_name} Seansi] ReF Videolari 3 Ta Tarmoqda Rotatsiya Qilinmoqda...", flush=True)
        print(f"=======================================================", flush=True)

        self.ensure_clean_video_queue(min_queue_size=2, refill_count=4)

        with sqlite3.connect(self.clean_pipeline.db_path, timeout=30.0) as conn:
            conn.row_factory = sqlite3.Row
            yt_video = self._pick_video(conn, "yt_posted_at")
            ig_video = self._pick_video(conn, "ig_posted_at", exclude_id=yt_video["video_id"] if yt_video else None)

            if not yt_video and not ig_video:
                print("⚠️ Seans uchun tayyor video topilmadi!", flush=True)
                return

            if yt_video:
                print(f"📺 [{slot_name} - YouTube & TG] {yt_video['uzbek_title']}", flush=True)
                try:
                    self._publish_youtube_and_telegram(conn, yt_video)
                except Exception as e:
                    print(f"⚠️ YouTube/TG xatoligi: {e}", flush=True)

            if ig_video:
                print(f"📸 [{slot_name} - Instagram Reels] {ig_video['uzbek_title']}", flush=True)
                try:
                    self._publish_instagram(conn, ig_video)
                except Exception as e:
                    print(f"⚠️ Instagram xatoligi: {e}", flush=True)

        print(f"🎉 [{slot_name}] Dual-Seans Rotatsiyasi Yakunlandi!\n", flush=True)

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
                  AND (scheduled_for IS NULL OR scheduled_for <= ?)
                ORDER BY scheduled_for ASC, id ASC LIMIT 1
            """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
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

    def _acquire_single_instance_lock(self):
        """Ikkinchi scheduler nusxasi ishga tushsa, bir slotda 2 marta post chiqmasligi uchun darhol to'xtaydi."""
        import socket
        self._instance_lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self._instance_lock.bind(("127.0.0.1", 47651))
        except OSError:
            print("⛔ Scheduler allaqachon ishlab turibdi (port 47651 band). Ikkinchi nusxa to'xtatildi.", flush=True)
            sys.exit(1)

    def run_scheduler_loop(self):
        """24/7 orqa fonda barcha kanallar seanslarini boshqaruvchi sikl"""
        self._acquire_single_instance_lock()
        print("=" * 70, flush=True)
        print("⏰ 24/7 DUAL-SEANS ROTATSION SCHEDULER ISHGA TUSHDI", flush=True)
        print(f"📌 Asosiy Video Seanslari (Kuniga 2 ta): {', '.join(self.video_schedule)} (11:00 va 19:00)", flush=True)
        print(f"🎨 Mualliflik Logotipi: Variant 5 'ReF' (Top-Right Floating 3D Wordmark)", flush=True)
        print(f"🔁 Har seans: TG & YT -> bitta video | Instagram Reels -> boshqa video (rotatsiya)", flush=True)
        print(f"🔄 Telegram Mirror: 24/7 Muntazam rejim (Oraliq: {self.mirror_interval_minutes} daqiqa)", flush=True)
        print("=" * 70, flush=True)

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
                    self.photo_poster.post_daily_photo()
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

            # 3.5 Navbatlarni oldindan to'ldirish (har 3 soatda, seans vaqtida emas - Gemini sekin bo'lsa ham post kechikmaydi)
            if time.time() - self.last_queue_check >= self.queue_check_interval:
                self.last_queue_check = time.time()
                self.ensure_clean_video_queue(min_queue_size=3, refill_count=2)
                self.ensure_koinot_queue()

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
