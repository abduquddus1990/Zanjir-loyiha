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
from modules.ufc_pipeline import UFCPipeline
from modules.facebook_uploader import FacebookPageUploader
from modules.bot_controls import read_controls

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
        # Rasmiy Graph API tokeni bo'lsa (koinot_instagram.graph_access_token) - login/cookie'siz shu orqali yuklanadi
        from modules.instagram_graph_uploader import InstagramGraphUploader
        _graph = InstagramGraphUploader(config_path=self.config_path, account_key="koinot_instagram")
        if _graph.configured:
            self.koinot_uploader = _graph
            print("🔑 @koinotsari Instagram: rasmiy Graph API orqali yuklanadi", flush=True)
        self.koinot_pipeline = KoinotPipeline(base_dir=self.base_dir)
        self.koinot_youtube_uploader = YouTubeUploader(
            config_path=self.config_path, token_file="koinot_youtube_token.pickle", channel_type="koinot"
        )
        self.veritas_youtube_uploader = YouTubeUploader(
            config_path=self.config_path, token_file="veritas_youtube_token.pickle", channel_type="veritas"
        )
        self.facebook_uploader = FacebookPageUploader(config_path=self.config_path)
        if self.facebook_uploader.enabled:
            self.facebook_uploader.check()
        self.cross_platform_gap_hours = int(self.config.get('cross_platform_gap_hours', 6))
        self.queue_check_interval = int(self.config.get('queue_check_interval_hours', 6)) * 3600
        self.slot_retry_minutes = int(self.config.get('slot_retry_minutes', 12))
        self.slot_retry_at = {}  # slot_key -> keyingi urinish vaqti (tarmoq uzilsa seans yo'qolmasligi uchun)
        self.last_queue_check = 0.0
        for k_slot in self.koinot_schedule:
            if now_time >= k_slot:
                self.executed_slots_today.add(f"{self.current_day_str}_koinot_{k_slot}")

        self.veritas_schedule = self.config.get("veritas_schedule", ["07:00", "19:00"])
        for v_slot in self.veritas_schedule:
            if now_time >= v_slot:
                self.executed_slots_today.add(f"{self.current_day_str}_veritas_{v_slot}")

        self.carousel_schedule = self.config.get("koinot_carousel_schedule", ["12:00"])
        for c_slot in self.carousel_schedule:
            if now_time >= c_slot:
                self.executed_slots_today.add(f"{self.current_day_str}_carousel_{c_slot}")

        self.ufc_schedule = self.config.get("ufc_schedule", ["07:00", "20:00"])
        self.ufc_db_path = os.path.join(self.base_dir, "data", "ufc_queue.db")
        self.ufc_uploader = InstagramDirectUploader(config_path=self.config_path, account_key="ufc_instagram")
        self.ufc_pipeline = UFCPipeline(base_dir=self.base_dir)
        for u_slot in self.ufc_schedule:
            if now_time >= u_slot:
                self.executed_slots_today.add(f"{self.current_day_str}_ufc_{u_slot}")

        # Instagram reels -> RetroFootball YouTube (tarjimasiz qayta joylash)
        from modules.ig_repost import IGRepostYouTube
        self.ig_repost = IGRepostYouTube(base_dir=self.base_dir, youtube_uploader=self.youtube_uploader)
        self.ig_repost_schedule = self.config.get("ig_repost_schedule", ["11:00", "19:00"])
        for r_slot in self.ig_repost_schedule:
            if now_time >= r_slot:
                self.executed_slots_today.add(f"{self.current_day_str}_repost_{r_slot}")

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _slot_ready(self, slot_key: str) -> bool:
        """Slot hali bajarilmagan va (muvaffaqiyatsiz urinishdan keyin) qayta urinish vaqti kelgan bo'lsa True."""
        if slot_key in self.executed_slots_today:
            return False
        return time.time() >= self.slot_retry_at.get(slot_key, 0)

    def _slot_result(self, slot_key: str, ok: bool) -> None:
        """Seans muvaffaqiyatli bo'lsagina yopiladi; aks holda (masalan internet uzilsa) qayta uriniladi."""
        if ok:
            self.executed_slots_today.add(slot_key)
            self.slot_retry_at.pop(slot_key, None)
        else:
            self.slot_retry_at[slot_key] = time.time() + self.slot_retry_minutes * 60
            print(f"🔁 Seans muvaffaqiyatsiz - {self.slot_retry_minutes} daqiqadan keyin qayta uriniladi ({slot_key})", flush=True)

    def complete_missing_metadata(self, max_items: int = 2) -> int:
        """Gemini kvotasi tugagani uchun matnlari to'liq bo'lmay qolgan videolarni yakunlaydi.
        Bunday videolar nashrga chiqmaydi (tanlovda english_title talab qilinadi)."""
        done = 0
        try:
            with sqlite3.connect(self.clean_pipeline.db_path, timeout=30.0) as conn:
                rows = conn.execute("""SELECT video_id, raw_title, source_channel FROM clean_football_posts
                                       WHERE status IN ('ready', 'review')
                                         AND (english_title IS NULL OR youtube_description IS NULL)
                                       ORDER BY created_at LIMIT ?""", (max_items,)).fetchall()
            for vid, title, channel in rows:
                try:
                    prepared = self.clean_pipeline.prepare_single_video(
                        {"video_id": vid, "title": title, "channel": channel,
                         "url": f"https://www.youtube.com/shorts/{vid}"}, force=True)
                    done += 1
                    self._send_admin_preview(prepared["video_path"],
                                             f"⚽ Matnlari yakunlandi\n\n📌 EN: {prepared['english_title']}",
                                             prepared["cover_path"])
                except Exception as e:
                    print(f"⚠️ {vid} matnlari hali yakunlanmadi: {e}", flush=True)
                    if "Gemini javob bermadi" in str(e):
                        break
        except Exception as e:
            print(f"⚠️ complete_missing_metadata xatoligi: {e}", flush=True)
        return done

    def ensure_clean_video_queue(self, min_queue_size=2, refill_count=4):
        """Yangi toza kanallardan (ReF logotipi bilan) navbatni to'ldiradi"""
        self.complete_missing_metadata()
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
                if not added:
                    self._alert_once(
                        "low_retro",
                        f"⚠️ @retrofootball (ReF): navbatda {available} ta video qoldi, manba kanallardan yangi video "
                        f"qo'shilmadi ({len(shorts)} ta nomzod topildi).\n"
                        f"Manbalar tugagan bo'lishi mumkin - clean_football manba kanallariga yangisini qo'shing.")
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
            added = self.koinot_pipeline.ensure_queue(min_queued=10, max_new=5)  # 5 kunlik zaxira (har doim navbat to'la)
            if added:
                with sqlite3.connect(self.koinot_db_path, timeout=30.0) as conn:
                    rows = conn.execute(
                        "SELECT video_path, video_title, scheduled_for FROM koinot_posts WHERE status = 'queued' ORDER BY scheduled_for DESC LIMIT ?",
                        (added,)).fetchall()
                for path, title, slot in rows:
                    self._send_admin_preview(path, f"🪐 Koinot Sari navbatiga qo'shildi\n\n📌 {title}\n🗓 {slot}")
            self.check_source_stock(added)
        except Exception as e:
            print(f"⚠️ Koinot navbatini to'ldirish xatoligi: {e}", flush=True)

    def ensure_ufc_queue(self):
        if not read_controls().get("ufc_enabled", True):
            return  # kanal pauzada - yangi Shorts yuklab olinmaydi va montaj qilinmaydi
        try:
            added = self.ufc_pipeline.ensure_queue(min_queued=4, max_new=2)
            if added:
                with sqlite3.connect(self.ufc_db_path, timeout=30.0) as conn:
                    rows = conn.execute(
                        "SELECT video_path, video_title, scheduled_for FROM ufc_posts WHERE status = 'queued' ORDER BY scheduled_for DESC LIMIT ?",
                        (added,)).fetchall()
                for path, title, slot in rows:
                    self._send_admin_preview(path, f"🥊 UFC Highlights navbatiga qo'shildi\n\n📌 {title}\n🗓 {slot}")
        except Exception as e:
            print(f"⚠️ UFC navbatini to'ldirish xatoligi: {e}", flush=True)

    def _publish_youtube(self, conn, video: dict) -> None:
        """YouTube: to'liq inglizcha metadata + inglizcha AI sharhi qo'shilgan versiya."""
        if video.get('yt_posted_at'):
            return
        if not read_controls().get("retrofootball_youtube_enabled", True):
            print("⏸ retrofootball_youtube_enabled=false, YouTube yuklash o'tkazib yuborildi.", flush=True)
            return
        yt_id = self.youtube_uploader.upload_short(
            video['stamped_video_path'], video.get('english_title') or video['uzbek_title'],
            video.get('youtube_description') or video['caption'], tags=video.get('tags'))
        if yt_id:
            conn.execute("UPDATE clean_football_posts SET yt_posted_at = CURRENT_TIMESTAMP WHERE video_id = ?",
                         (video['video_id'],))
            conn.commit()
            print(f"✅ YouTube: https://youtube.com/shorts/{yt_id}", flush=True)
        else:
            print(f"⚠️ YouTube yuklash muvaffaqiyatsiz: {video['video_id']} (keyingi seansda qayta uriniladi)", flush=True)
        self._refresh_rotation_status(conn, video['video_id'])

    def _publish_facebook(self, conn, video: dict) -> None:
        """Facebook Page Reels: YouTube bilan bir xil inglizcha versiya va matn."""
        if video.get('fb_posted_at') or not self.facebook_uploader.enabled:
            return
        caption = video.get('youtube_description') or video.get('caption') or ''
        title = video.get('english_title') or video.get('uzbek_title') or ''
        fb_id = self.facebook_uploader.upload_reel(video['stamped_video_path'], f"{title}\n\n{caption}")
        if fb_id:
            conn.execute("UPDATE clean_football_posts SET fb_posted_at = CURRENT_TIMESTAMP WHERE video_id = ?",
                         (video['video_id'],))
            conn.commit()
            print(f"✅ Facebook Reels: {title}", flush=True)
        else:
            print(f"⚠️ Facebook joylash muvaffaqiyatsiz: {video['video_id']}", flush=True)

    def _publish_telegram(self, conn, video: dict) -> None:
        """Telegram kanaliga manba videosi HECH QANDAY o'zgarishsiz (asl ovoz, asl uzunlik) joylanadi."""
        if video.get('tg_posted_at'):
            return
        source = video.get('raw_video_path') if video.get('raw_video_path') and os.path.exists(video['raw_video_path']) \
            else video['stamped_video_path']
        tg_ok, _ = self.multi_publisher.post_to_telegram_channel(
            source, video['uzbek_title'], thumb_path=video['cover_image_path'])
        if tg_ok:
            conn.execute("UPDATE clean_football_posts SET tg_posted_at = CURRENT_TIMESTAMP WHERE video_id = ?",
                         (video['video_id'],))
            conn.commit()
            print("✅ Telegram kanalga joylandi (o'zgarishsiz)", flush=True)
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

    PLATFORM_COLUMNS = {"youtube": "yt_posted_at", "telegram": "tg_posted_at",
                        "instagram": "ig_posted_at", "facebook": "fb_posted_at"}
    # Facebook qo'shimcha tarmoq: video 3 ta asosiy tarmoqni o'tagandan keyin ham unga chiqa oladi
    PLATFORM_STATUSES = {"youtube": ("ready", "in_rotation"), "telegram": ("ready", "in_rotation"),
                         "instagram": ("ready", "in_rotation"),
                         "facebook": ("ready", "in_rotation", "completed")}

    def _pick_for_platform(self, conn, platform: str, exclude_ids: list) -> dict | None:
        """Shu platformaga hali chiqmagan videoni tanlaydi.

        QAT'IY QOIDA: bitta video boshqa platformada oxirgi `cross_platform_gap_hours` soat ichida chiqqan bo'lsa,
        u hozir tanlanmaydi - shunda bir xil rolik turli tarmoqlarda bir vaqtda paydo bo'lmaydi.
        """
        col = self.PLATFORM_COLUMNS[platform]
        others = [c for c in self.PLATFORM_COLUMNS.values() if c != col]
        gap = self.cross_platform_gap_hours
        placeholders = ",".join("?" for _ in exclude_ids) or "''"
        statuses = ",".join(f"'{st}'" for st in self.PLATFORM_STATUSES[platform])
        gap_conditions = " ".join(
            f"AND ({o} IS NULL OR {o} <= datetime('now', '-{gap} hours'))" for o in others)
        query = f"""
            SELECT * FROM clean_football_posts
            WHERE status IN ({statuses})
              AND {col} IS NULL
              AND stamped_video_path IS NOT NULL
              AND english_title IS NOT NULL
              AND video_id NOT IN ({placeholders})
              {gap_conditions}
            ORDER BY (CASE WHEN status = 'in_rotation' THEN 0 ELSE 1 END), created_at ASC
            LIMIT 1
        """
        row = conn.execute(query, exclude_ids).fetchone()
        return dict(row) if row else None

    def publish_dual_session_rotation(self, slot_name: str):
        """
        Har seansda 3 ta TURLI video, har biri bitta platformaga:
          YouTube -> A, Telegram -> B, Instagram -> C.
        Video keyingi platformaga faqat kamida `cross_platform_gap_hours` soatdan keyin o'tadi,
        shuning uchun bir xil rolik hech qachon ikki tarmoqda bir vaqtda chiqmaydi.
        """
        if not read_controls().get("retrofootball_enabled", True):
            print(f"⏸ retrofootball_enabled=false (Telegram bot orqali pauza qilingan), {slot_name} seansi o'tkazib yuborildi.", flush=True)
            return 0

        print(f"\n=======================================================", flush=True)
        print(f"🚀 [{slot_name} Seansi] ReF Rotatsiyasi (platformalar bo'yicha taqsimlangan)", flush=True)
        print(f"=======================================================", flush=True)

        self.ensure_clean_video_queue(min_queue_size=3, refill_count=3)

        with sqlite3.connect(self.clean_pipeline.db_path, timeout=30.0) as conn:
            conn.row_factory = sqlite3.Row
            used, published = [], 0

            platforms = ["youtube", "telegram", "instagram"]
            if self.facebook_uploader.enabled:
                platforms.append("facebook")
            # Pauzadagi tarmoq rotatsiyadan chiqariladi - video unga "band" qilinmaydi, boshqa tarmoqlar ishlayveradi
            controls = read_controls()
            switches = {"youtube": "retrofootball_youtube_enabled", "telegram": "retrofootball_telegram_enabled",
                        "instagram": "retrofootball_instagram_enabled"}
            paused = [p for p in platforms if p in switches and not controls.get(switches[p], True)]
            if paused:
                print(f"⏸ Pauzadagi tarmoqlar: {', '.join(paused)}", flush=True)
            platforms = [p for p in platforms if p not in paused]

            for platform in platforms:
                video = self._pick_for_platform(conn, platform, used)
                if not video:
                    print(f"ℹ️ {platform}: mos video yo'q (boshqa tarmoqda yaqinda chiqqan yoki navbat bo'sh)", flush=True)
                    continue
                used.append(video["video_id"])
                title = video.get("english_title") or video.get("uzbek_title")
                print(f"▶️ [{slot_name}] {platform.upper()}: {title}", flush=True)
                try:
                    if platform == "youtube":
                        self._publish_youtube(conn, video)
                    elif platform == "telegram":
                        self._publish_telegram(conn, video)
                    elif platform == "facebook":
                        self._publish_facebook(conn, video)
                    else:
                        self._publish_instagram(conn, video)
                    published += 1
                except Exception as e:
                    print(f"⚠️ {platform} xatoligi: {e}", flush=True)

            if not published:
                print("⚠️ Seansda hech narsa nashr etilmadi!", flush=True)
            if not used:  # birorta platforma uchun video topilmadi - xato emas, navbat bo'sh
                self._alert_once("empty_retro", f"🚫 @retrofootball (ReF): {slot_name} slotida hech bir tarmoq uchun video yo'q - navbat tugadi.")

        print(f"🎉 [{slot_name}] Seans yakunlandi ({published} ta tarmoq)\n", flush=True)
        return published

    def publish_koinot_sari_post(self, slot_name: str) -> bool:
        """Koinot Sari uchun navbatdagi kosmik videoni Instagram Reels'ga joylaydi.
        Nashr etilsa yoki navbat bo'sh bo'lsa True; tarmoq/yuklash xatosida False (seans qayta uriniladi)."""
        print(f"\n🌌 [{slot_name} Seansi] @koinot_sari Instagram Reels tekshirilmoqda...", flush=True)
        # Qo'lda rejim: Instagram avtomatik login'ni bloklaganda video va izoh adminga (@YoutubeZanjirBot)
        # yuboriladi, admin telefondan o'zi joylaydi.
        manual = read_controls().get("koinot_instagram_manual", False)
        if not manual and not read_controls().get("koinot_instagram_enabled", True):
            print("⏸ koinot_instagram_enabled=false (Telegram bot orqali pauza qilingan), o'tkazib yuborildi.", flush=True)
            return True
        if not os.path.exists(self.koinot_db_path):
            print("⚠️ Koinot Sari navbat bazasi topilmadi!", flush=True)
            return True

        with sqlite3.connect(self.koinot_db_path) as conn:
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            # Slotning o'zi jadval: navbatdagi eng eski video olinadi. scheduled_for faqat tartib uchun -
            # aks holda slot vaqtlari o'zgarganda (07:00/19:00 -> 07:30/13:00/20:30) oraliq slotlar bo'sh qolardi.
            c.execute("""
                SELECT * FROM koinot_posts
                WHERE status = 'queued'
                ORDER BY scheduled_for ASC, id ASC LIMIT 1
            """)
            row = c.fetchone()
            if not row:
                print("ℹ️ @koinot_sari uchun navbatda yangi video yo'q.", flush=True)
                self._alert_once("empty_instagram", f"🚫 @koinotsari Instagram: {slot_name} slotida joylash uchun video yo'q - navbat tugadi.")
                return True

            post = dict(row)
            video_path = post["video_path"]
            caption = post["caption"]
            title = post["video_title"]

            if not os.path.exists(video_path):
                print(f"⚠️ Video fayli topilmadi: {video_path}", flush=True)
                return False

            if manual:
                if not self._send_admin_video(video_path, f"📲 @koinotsari uchun qo‘lda joylash:\n📌 {title}", caption):
                    return False
                c.execute("UPDATE koinot_posts SET status = 'posted', uploaded_at = CURRENT_TIMESTAMP WHERE id = ?",
                          (post["id"],))
                conn.commit()
                print(f"📲 @koinotsari videosi qo'lda joylash uchun adminga yuborildi: {title}", flush=True)
                return True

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
                    self._notify_admin(f"🌌 @koinot_sari Instagram'ga yuklandi\n📌 {title}")
                    return True
                print("⚠️ @koinot_sari upload_reel natija qaytarmadi.", flush=True)
                err = getattr(self.koinot_uploader, "last_error", "")
                if err:
                    self._alert_once("koinot_graph_error", f"⚠️ @koinotsari Instagram yuklanmadi ({slot_name}):\n{err[:400]}")
            except Exception as e:
                print(f"⚠️ @koinot_sari yuklashda xatolik: {e}", flush=True)
        return False

    def publish_koinot_youtube_post(self, slot_name: str) -> bool:
        """Koinot Sari uchun navbatdagi videoni YouTube Shorts'ga joylaydi (Instagram ketma-ketligida)."""
        print(f"\n🌌 [{slot_name} Seansi] @koinot_sari YouTube Shorts tekshirilmoqda...", flush=True)
        if not read_controls().get("koinot_youtube_enabled", True):
            print("⏸ koinot_youtube_enabled=false (Telegram bot orqali pauza qilingan), o'tkazib yuborildi.", flush=True)
            return True
        if not os.path.exists(self.koinot_db_path):
            print("⚠️ Koinot Sari navbat bazasi topilmadi!", flush=True)
            return True

        with sqlite3.connect(self.koinot_db_path) as conn:
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            c.execute("""
                SELECT * FROM koinot_posts
                WHERE (youtube_status = 'pending' OR youtube_status IS NULL)
                  AND (youtube_scheduled_for IS NULL OR youtube_scheduled_for <= ?)
                ORDER BY id ASC LIMIT 1
            """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
            row = c.fetchone()
            if not row:
                print("ℹ️ @koinot_sari uchun YouTube navbatida video yo'q.", flush=True)
                self._alert_once("empty_youtube", f"🚫 Koinot YouTube: {slot_name} slotida joylash uchun video yo'q - navbat tugadi.")
                return True

            post = dict(row)
            video_path = post["video_path"]
            caption = post["caption"]
            title = post["video_title"]

            if not os.path.exists(video_path):
                print(f"⚠️ Video fayli topilmadi: {video_path}", flush=True)
                return False

            print(f"🚀 [YouTube @koinot_sari] Shorts yuklanmoqda: {title}...", flush=True)
            try:
                yt_id = self.koinot_youtube_uploader.upload_short(video_path, title, caption, channel_type="koinot")
                if yt_id:
                    c.execute("""
                        UPDATE koinot_posts
                        SET youtube_status = 'posted', youtube_uploaded_at = CURRENT_TIMESTAMP, youtube_video_id = ?
                        WHERE id = ?
                    """, (yt_id, post["id"]))
                    conn.commit()
                    print(f"🎉 @koinot_sari YouTube Shorts muvaffaqiyatli nashr etildi! (https://youtube.com/shorts/{yt_id})", flush=True)
                    self._notify_admin(f"🌌 @koinot_sari YouTube'ga yuklandi\n📌 {title}\nhttps://youtube.com/shorts/{yt_id}")
                    return True
                print("⚠️ @koinot_sari YouTube yuklash natija qaytarmadi.", flush=True)
            except Exception as e:
                print(f"⚠️ @koinot_sari YouTube yuklashda xatolik: {e}", flush=True)
        return False

    def publish_veritas_youtube_post(self, slot_name: str) -> bool:
        """@koinot_sari videosining ingliz tilidagi versiyasini @veritascosmica YouTube kanaliga joylaydi.
        Telegram bot orqali pauza qilinishi mumkin (data/bot_controls.json)."""
        if not read_controls().get("veritas_youtube_enabled", True):
            return True
        print(f"\n🪐 [{slot_name} Seansi] @veritascosmica YouTube Shorts tekshirilmoqda...", flush=True)
        if not os.path.exists(self.koinot_db_path):
            return True

        with sqlite3.connect(self.koinot_db_path) as conn:
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            c.execute("""
                SELECT * FROM koinot_posts
                WHERE veritas_status = 'pending'
                  AND veritas_video_path IS NOT NULL AND veritas_video_path != ''
                  AND (veritas_scheduled_for IS NULL OR veritas_scheduled_for <= ?)
                ORDER BY id ASC LIMIT 1
            """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
            row = c.fetchone()
            if not row:
                print("ℹ️ @veritascosmica uchun YouTube navbatida video yo'q.", flush=True)
                self._alert_once("empty_veritas", f"🚫 @veritascosmica YouTube: {slot_name} slotida joylash uchun video yo'q - navbat tugadi.")
                return True

            post = dict(row)
            video_path = post["veritas_video_path"]
            caption = post["veritas_caption"]
            title = post["veritas_video_title"]

            if not os.path.exists(video_path):
                print(f"⚠️ Veritas video fayli topilmadi: {video_path}", flush=True)
                return False

            pkg = self._veritas_package(post, title, caption)
            print(f"🚀 [YouTube @veritascosmica] Shorts yuklanmoqda: {pkg['title']}...", flush=True)
            try:
                yt_id = self.veritas_youtube_uploader.upload_short(video_path, pkg["title"], pkg["description"],
                                                                   tags=pkg["tags"], channel_type="veritas")
                if yt_id:
                    c.execute("""
                        UPDATE koinot_posts
                        SET veritas_status = 'posted', veritas_uploaded_at = CURRENT_TIMESTAMP, veritas_video_id = ?
                        WHERE id = ?
                    """, (yt_id, post["id"]))
                    conn.commit()
                    print(f"🎉 @veritascosmica YouTube Shorts muvaffaqiyatli nashr etildi! (https://youtube.com/shorts/{yt_id})", flush=True)
                    comment_id = self.veritas_youtube_uploader.add_comment(yt_id, pkg["comment"])
                    notify_msg = (
                        f"🪐 <b>@veritascosmica YouTube'ga yuklandi!</b>\n\n"
                        f"📌 <b>{pkg['title']}</b>\n"
                        f"🔗 https://youtube.com/shorts/{yt_id}\n\n"
                        + (f"💬 Izoh qoldirildi: <i>{pkg['comment']}</i>\n"
                           f"(YouTube API izohni tepaga qadab qo'ya olmaydi: Studio → Comments → ⋮ → Pin)"
                           if comment_id else
                           f"💬 Izoh qo'yilmadi, qo'lda qo'y va Pin qil:\n<code>{pkg['comment']}</code>")
                    )
                    self._notify_admin(notify_msg)
                    return True
                print("⚠️ @veritascosmica YouTube yuklash natija qaytarmadi.", flush=True)
                self._alert_once("veritas_upload_fail", "⛔ @veritascosmica YouTube'ga yuklanmadi (token yoki kvota). "
                                 "Scheduler jurnalini tekshir: logs/scheduler.log")
            except Exception as e:
                print(f"⚠️ @veritascosmica YouTube yuklashda xatolik: {e}", flush=True)
        return False

    def _veritas_package(self, post: dict, title: str, caption: str) -> dict:
        """Claude bilan YouTube uchun inglizcha chiroyli sarlavha, tavsif, teglar va izoh (data/ da keshlanadi)."""
        fallback = self._veritas_fallback(title, caption)
        key = self.config.get("anthropic_api_key")
        if not key:
            return fallback
        prompt = f"""You write YouTube Shorts metadata for Veritas Cosmica (@veritascosmica), an English-language space and astronomy channel.
On-screen headline of the video: {title}
Draft description: {caption}

Return ONLY a JSON object: {{"title": "...", "description": "...", "tags": ["..."], "comment": "..."}}
Rules:
- title: catchy and curiosity-driven but faithful to the headline, 45-80 characters, Title Case, no hashtags, at most one emoji, no false claims.
- description: 2 short paragraphs of natural English: what the viewer sees, then why it matters. Then one question for the audience. No hashtags, no links, no emojis spam (max 2). 300-600 characters.
- tags: 10-15 lowercase English search tags: specific to the topic first, then general (space, astronomy, science).
- comment: a friendly, thought-provoking question that invites discussion, max 120 characters, ends with 👇.
- Never invent numbers, names or facts that are not in the headline or draft description."""
        try:
            from modules.claude_client import ClaudeClient
            if not hasattr(self, "_claude"):
                self._claude = ClaudeClient(key, self.config.get("claude_model", ""))
            cache = os.path.join(self.base_dir, "data", "veritas_meta", f"{post['id']}.json")
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            res = self._claude.json(prompt, cache_path=cache, tag="veritas_meta", max_tokens=1500)
            out = {
                "title": str(res.get("title") or title).strip()[:90],
                "description": str(res.get("description") or caption).strip(),
                "tags": [str(t).strip().lower() for t in (res.get("tags") or []) if str(t).strip()][:15],
                "comment": str(res.get("comment") or fallback["comment"]).strip()[:200],
            }
            return out
        except Exception as e:
            print(f"⚠️ Veritas metadata (Claude) xatosi: {e} - asl matn ishlatiladi", flush=True)
            return fallback

    @staticmethod
    def _veritas_fallback(title: str, caption: str) -> dict:
        """AI'siz: tavsifdan hashtag/ssilka qatorlarini olib tashlaydi (uploader o'zi qo'shadi), savolni izohga,
        sarlavhadagi kalit so'zlarni teglarga aylantiradi."""
        import re
        lines = [l.rstrip() for l in (caption or "").splitlines()]
        body = [l for l in lines if not l.strip().startswith(("👉", "#", "📺", "Follow")) and not re.fullmatch(r"(\s*#\S+)+\s*", l)]
        desc = re.sub(r"\n{3,}", "\n\n", "\n".join(body)).strip() or title
        q = [l.strip() for l in body if l.strip().endswith("?")]
        comment = (q[-1] + " 👇") if q else "What do you think about this? Share your thoughts below! 👇"
        stop = {"with", "that", "this", "from", "into", "your", "than", "yet", "can", "could", "would", "seconds",
                "later", "revealed", "reveals", "survive", "touched", "seas", "liquid", "shows", "show", "what", "when", "where", "why", "how", "just", "after"}
        words = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'-]{2,}", title) if w.lower() not in stop]
        tags = list(dict.fromkeys([w.replace("'s", "") for w in words] + ["space facts", "universe", "space news"]))[:12]
        return {"title": title, "description": desc, "tags": tags, "comment": comment[:200]}

    def _generate_veritas_pinned_comment(self, title: str, caption: str) -> str:
        """Veritas Cosmica shortslari ostiga qo'yish uchun bahsli va qiziqarli savol yaratadi"""
        api_key = self.config.get("gemini_api_key")
        if api_key:
            try:
                import re
                from modules.gemini_client import GeminiClient
                if not hasattr(self, "_gemini"):
                    self._gemini = GeminiClient(api_key, self.config.get("gemini_models"))
                prompt = (
                    f"Create an engaging, thought-provoking 1-sentence discussion question in English for YouTube Shorts audience "
                    f"(target audience: USA, India, UAE). The video title is: '{title}'.\n"
                    f"The question should ignite curiosity or friendly debate in the comments section.\n"
                    f"Keep it under 110 characters, end with a pointing-down emoji 👇.\n"
                    f"Return JSON: {{\"pinned_comment\": \"your question\"}}"
                )
                res = self._gemini.json([prompt], lite=True)
                comment = res.get("pinned_comment", "").strip()
                if comment and len(comment) >= 15:
                    return comment
            except Exception as e:
                print(f"⚠️ Gemini pinned comment xatoligi: {e}", flush=True)

        return "What is your honest theory on this? Share your thoughts below! 👇"

    def publish_koinot_carousel(self) -> bool:
        """Navbatdagi kosmik karuselni @koinotsari'ga joylaydi. Joylansa yoki navbat bo'sh bo'lsa True."""
        if not read_controls().get("koinot_carousel_enabled", True):
            print("⏸ koinot_carousel_enabled=false (Telegram bot orqali pauza qilingan), o'tkazib yuborildi.", flush=True)
            return True
        from modules.space_carousel import SpaceCarousel

        manual = read_controls().get("koinot_instagram_manual", False)
        sc = SpaceCarousel(base_dir=self.base_dir)

        if manual:
            with sqlite3.connect(sc.db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    "SELECT code, slides, caption, status FROM carousel_posts WHERE status IN ('pending', 'ready') ORDER BY added_at, rowid LIMIT 3"
                ).fetchall()
            if not rows:
                print("ℹ️ @koinotsari karusel navbati bo'sh.", flush=True)
                return True
            for r in rows:
                code = r["code"]
                try:
                    sc.build(code)
                except Exception as e:
                    print(f"⚠️ Karusel {code} tayyorlanmadi: {e}", flush=True)
                    with sqlite3.connect(sc.db_path) as conn:
                        conn.execute("UPDATE carousel_posts SET status = 'failed', error = ? WHERE code = ?", (str(e)[:500], code))
                    continue
                with sqlite3.connect(sc.db_path) as conn:
                    post = conn.execute("SELECT slides, caption FROM carousel_posts WHERE code = ?", (code,)).fetchone()
                if not post or not post[0]:
                    continue
                slides = json.loads(post[0])
                caption = post[1] or ""
                title_text = f"🖼 @koinotsari Karusel (qo'lda joylash):\n📌 Post: {code}"
                if self._send_admin_album(slides, title_text, caption):
                    with sqlite3.connect(sc.db_path) as conn:
                        conn.execute("UPDATE carousel_posts SET status = 'posted', posted_at = CURRENT_TIMESTAMP WHERE code = ?", (code,))
                        conn.commit()
                    print(f"📲 @koinotsari karuseli adminga yuborildi: {code}", flush=True)
                    self._notify_admin(f"🖼 @koinotsari karusel ({code}) Telegram botga muvaffaqiyatli yuborildi!")
                    return True
                return False

        try:
            media_id = sc.publish_next()
        except Exception as e:
            print(f"⚠️ @koinotsari karusel yuklash xatoligi: {e}", flush=True)
            # Instagram bloklagan taqdirda adminga yuborish
            with sqlite3.connect(sc.db_path) as conn:
                conn.row_factory = sqlite3.Row
                post = conn.execute("SELECT code, slides, caption FROM carousel_posts WHERE status = 'ready' LIMIT 1").fetchone()
            if post and post["slides"]:
                slides = json.loads(post["slides"])
                if self._send_admin_album(slides, f"🖼 @koinotsari Karusel (Instagram xatosi sababli adminga yuborildi):\n📌 Post: {post['code']}", post["caption"] or ""):
                    with sqlite3.connect(sc.db_path) as conn:
                        conn.execute("UPDATE carousel_posts SET status = 'posted', posted_at = CURRENT_TIMESTAMP WHERE code = ?", (post["code"],))
                        conn.commit()
                    self._notify_admin(f"🖼 @koinotsari karusel Telegram botga yuborildi!")
                    return True
            return False
        if media_id:
            self._notify_admin(f"🖼 @koinotsari karusel joylandi (Media ID: {media_id})")
        else:
            print("ℹ️ @koinotsari karusel navbati bo'sh.", flush=True)
        return True

    def publish_ig_repost(self, slot_name: str) -> bool:
        """Instagram manbasidagi navbatdagi reelni RetroFootball YouTube kanaliga o'zgarishsiz joylaydi."""
        if not read_controls().get("ig_repost_youtube_enabled", True):
            print("⏸ ig_repost_youtube_enabled=false (Telegram bot orqali pauza qilingan), o'tkazib yuborildi.", flush=True)
            return True
        print(f"\n📺 [{slot_name} Seansi] Instagram -> RetroFootball YouTube repost...", flush=True)
        yt_id = self.ig_repost.publish_next()
        if not yt_id:
            print("ℹ️ Repost uchun yangi reel topilmadi.", flush=True)
            self._alert_once("empty_repost", f"🚫 Repost YouTube: {slot_name} slotida yangi reel topilmadi - manba tugagan bo'lishi mumkin.")
            return True
        print(f"🎉 Repost YouTube'ga joylandi: https://youtube.com/shorts/{yt_id}", flush=True)
        self._notify_admin(f"📺 Repost RetroFootball YouTube'ga joylandi\nhttps://youtube.com/shorts/{yt_id}")
        return True

    def publish_ufc_post(self, slot_name: str) -> bool:
        """@ufc_hlights uchun navbatdagi videoni Instagram Reels'ga joylaydi."""
        print(f"\n🥊 [{slot_name} Seansi] @ufc_hlights Instagram Reels tekshirilmoqda...", flush=True)
        if not read_controls().get("ufc_enabled", True):
            print("⏸ ufc_enabled=false (Telegram bot orqali pauza qilingan), o'tkazib yuborildi.", flush=True)
            return True
        if not os.path.exists(self.ufc_db_path):
            print("⚠️ UFC Highlights navbat bazasi topilmadi!", flush=True)
            return True

        with sqlite3.connect(self.ufc_db_path) as conn:
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            c.execute("""
                SELECT * FROM ufc_posts
                WHERE status = 'queued'
                ORDER BY scheduled_for ASC, id ASC LIMIT 1
            """)
            row = c.fetchone()
            if not row:
                print("ℹ️ @ufc_hlights uchun navbatda yangi video yo'q.", flush=True)
                self._alert_once("empty_ufc", f"🚫 @ufc_hlights Instagram: {slot_name} slotida joylash uchun video yo'q - navbat tugadi.")
                return True

            post = dict(row)
            video_path = post["video_path"]
            caption = post["caption"]
            title = post["video_title"]

            if not os.path.exists(video_path):
                print(f"⚠️ Video fayli topilmadi: {video_path}", flush=True)
                return False

            print(f"🚀 [Instagram @ufc_hlights] Reels yuklanmoqda: {title}...", flush=True)
            try:
                res = self.ufc_uploader.upload_reel(video_path, caption)
                if res:
                    c.execute("""
                        UPDATE ufc_posts
                        SET status = 'posted', uploaded_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                    """, (post["id"],))
                    conn.commit()
                    print(f"🎉 @ufc_hlights Reels muvaffaqiyatli nashr etildi! (Media ID: {res})", flush=True)
                    self._notify_admin(f"🥊 @ufc_hlights Instagram'ga yuklandi\n📌 {title}")
                    return True
                print("⚠️ @ufc_hlights to'g'ridan-to'g'ri yuklanmadi, adminga Telegram orqali yuborilmoqda...", flush=True)
            except Exception as e:
                print(f"⚠️ @ufc_hlights yuklashda xatolik: {e}", flush=True)

            if self._send_admin_video(video_path, f"🥊 @ufc_hlights ({slot_name} seansi):\n📌 {title}", caption):
                c.execute("""
                    UPDATE ufc_posts
                    SET status = 'posted', uploaded_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (post["id"],))
                conn.commit()
                print(f"📲 @ufc_hlights videosi va o'zbekcha opisaniesi adminga yuborildi: {title}", flush=True)
                return True
        return False

    def _notify_admin(self, text: str) -> None:
        """Adminga (telegram_chat_id) oddiy matnli xabar yuboradi; xato bo'lsa jarayonni to'xtatmaydi."""
        try:
            import requests
            token = self.config.get("telegram_bot_token")
            chat_id = self.config.get("telegram_chat_id")
            if not token or not chat_id:
                return
            data = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
            res = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                                data=data, timeout=15).json()
            if not res.get("ok"):
                data.pop("parse_mode", None)
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                              data=data, timeout=15)
        except Exception as e:
            print(f"⚠️ Admin xabari yuborilmadi: {e}", flush=True)

    def _alert_once(self, key: str, text: str) -> None:
        """Adminga ogohlantirish yuboradi, lekin bitta kalit bo'yicha kuniga ko'pi bilan bir marta
        (holat data/alert_state.json da saqlanadi - scheduler qayta ishga tushsa ham takrorlanmaydi)."""
        path = os.path.join(self.base_dir, "data", "alert_state.json")
        today = datetime.now().strftime("%Y-%m-%d")
        try:
            state = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
        except Exception:
            state = {}
        if state.get(key) == today:
            return
        self._notify_admin(text)
        state[key] = today
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False, indent=1)
        except OSError as e:
            print(f"⚠️ alert_state saqlanmadi: {e}", flush=True)

    def _koinot_counts(self) -> dict:
        """Koinot bazasidagi har bir platforma uchun hali joylanmagan videolar soni."""
        with sqlite3.connect(self.koinot_db_path, timeout=30.0) as conn:
            one = lambda q: conn.execute(q).fetchone()[0]
            return {
                "instagram": one("SELECT COUNT(*) FROM koinot_posts WHERE status = 'queued'"),
                "youtube": one("""SELECT COUNT(*) FROM koinot_posts WHERE (youtube_status = 'pending' OR youtube_status IS NULL)
                                  AND status IN ('queued', 'posted') AND video_path != ''"""),
                "veritas": one("""SELECT COUNT(*) FROM koinot_posts WHERE veritas_status = 'pending'
                                  AND veritas_video_path IS NOT NULL AND veritas_video_path != ''"""),
            }

    def check_source_stock(self, koinot_added: int) -> None:
        """Navbat kamayib, manbalardan yangi video qo'shilmagan bo'lsa adminni oldindan ogohlantiradi."""
        if koinot_added:
            return
        try:
            counts = self._koinot_counts()
        except Exception as e:
            print(f"⚠️ Koinot navbatini sanab bo'lmadi: {e}", flush=True)
            return
        names = {"instagram": "@koinotsari Instagram", "youtube": "Koinot YouTube", "veritas": "@veritascosmica YouTube"}
        controls = read_controls()
        active = {
            "instagram": controls.get("koinot_instagram_enabled", True) or controls.get("koinot_instagram_manual", False),
            "youtube": controls.get("koinot_youtube_enabled", True),
            "veritas": controls.get("veritas_youtube_enabled", True),
        }
        per_day = {"instagram": len(self.koinot_schedule), "youtube": len(self.koinot_schedule),
                   "veritas": len(self.veritas_schedule)}
        for platform, left in counts.items():
            days = left / max(1, per_day[platform])
            if days < 2 and active[platform]:  # 2 kunlik zaxiradan kam; pauzadagi kanal uchun ogohlantirish shart emas
                self._alert_once(
                    f"low_{platform}",
                    f"⚠️ {names[platform]}: navbatda {left} ta video qoldi (~{days:.1f} kunlik), "
                    f"manba kanallardan yangi video qo'shilmadi.\n"
                    f"Manbalar tugagan bo'lishi mumkin - config.json dagi koinot_sources ga yangi kanal qo'shing.")

    def _send_admin_video(self, video_path: str, title_text: str, caption: str) -> bool:
        """Videoni va (nusxalash qulay bo'lishi uchun alohida xabarda) izohni adminga yuboradi."""
        token = self.config.get("telegram_bot_token")
        chat_id = self.config.get("telegram_chat_id")
        filename = os.path.basename(video_path)
        for attempt in range(2):
            try:
                import requests
                with open(video_path, "rb") as f:
                    r = requests.post(f"https://api.telegram.org/bot{token}/sendVideo",
                                      data={"chat_id": chat_id, "caption": title_text, "supports_streaming": "true"},
                                      files={"video": (filename, f, "video/mp4")}, timeout=300).json()
                if not r.get("ok"):
                    print(f"⚠️ Adminga video yuborilmadi: {r.get('description')}", flush=True)
                    return False
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                              data={"chat_id": chat_id, "text": caption}, timeout=30)
                return True
            except Exception as e:
                print(f"⚠️ Adminga video yuborishda urinish {attempt+1} xatosi: {e}", flush=True)
                time.sleep(3)
        return False

    def _send_admin_album(self, photo_paths: list, title_text: str, caption: str) -> bool:
        """Karusel slaydlarini albom qilib va nusxalash oson bo'lishi uchun izohni alohida xabarda adminga yuboradi."""
        token = self.config.get("telegram_bot_token")
        chat_id = self.config.get("telegram_chat_id")
        if not token or not chat_id or not photo_paths:
            return False
        import requests
        import json
        media = []
        files = {}
        file_handles = []
        try:
            for i, p in enumerate(photo_paths):
                if not os.path.exists(p):
                    continue
                fh = open(p, "rb")
                file_handles.append(fh)
                field = f"photo_{i}"
                files[field] = fh
                item = {"type": "photo", "media": f"attach://{field}"}
                if i == 0:
                    item["caption"] = title_text[:1024]
                media.append(item)
            if not media:
                return False
            r = requests.post(
                f"https://api.telegram.org/bot{token}/sendMediaGroup",
                data={"chat_id": chat_id, "media": json.dumps(media)},
                files=files, timeout=120
            ).json()
            for fh in file_handles:
                fh.close()
            if not r.get("ok"):
                print(f"⚠️ Adminga karusel albomi yuborilmadi: {r.get('description')}", flush=True)
                return False
            if caption:
                requests.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    data={"chat_id": chat_id, "text": caption[:4096]}, timeout=30
                )
            return True
        except Exception as e:
            for fh in file_handles:
                try:
                    fh.close()
                except Exception:
                    pass
            print(f"⚠️ Adminga karusel yuborishda xatolik: {e}", flush=True)
            return False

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
        print("⏰ 24/7 MULTI-KANAL SCHEDULER ISHGA TUSHDI", flush=True)
        print(f"📌 Asosiy Video Seanslari (Kuniga 2 ta): {', '.join(self.video_schedule)} (11:00 va 19:00)", flush=True)
        print(f"🎨 Mualliflik Logotipi: Variant 5 'ReF' (Top-Right Floating 3D Wordmark)", flush=True)
        print(f"🔁 Har seans: YouTube / Telegram / Instagram -> 3 ta TURLI video", flush=True)
        print(f"⏳ Platformalararo tanaffus: {self.cross_platform_gap_hours} soat (bitta rolik ikki tarmoqda bir vaqtda chiqmaydi)", flush=True)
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
                if time_str >= v_slot and self._slot_ready(slot_key):
                    print(f"\n🔔 [Avto-Trigger] {v_slot} seansi vaqti keldi!", flush=True)
                    try:
                        published = self.publish_dual_session_rotation(v_slot)
                    except Exception as e:
                        print(f"⚠️ Seans xatoligi: {e}", flush=True)
                        published = 0
                    self._slot_result(slot_key, bool(published))

            # 2. Kunlik Retro Rasm seansi (14:30)
            photo_slot_key = f"{today_str}_photo_{self.photo_schedule_time}"
            if time_str >= self.photo_schedule_time and photo_slot_key not in self.executed_slots_today:
                self.executed_slots_today.add(photo_slot_key)
                if not read_controls().get("retro_photo_enabled", True):
                    print("⏸ retro_photo_enabled=false (pauza), kunlik rasm o'tkazib yuborildi.", flush=True)
                else:
                    try:
                        self.photo_poster.post_daily_photo()
                    except Exception as e:
                        print(f"⚠️ Daily Photo xatoligi: {e}", flush=True)

            # 3. Telegram mirror postlari (24/7 sinxronlash)
            if time.time() - self.last_mirror_check >= self.mirror_interval_seconds:
                self.last_mirror_check = time.time()
                if read_controls().get("telegram_mirror_enabled", True):
                    try:
                        count = self.mirror.sync_new_posts(max_posts=1)
                        if count > 0:
                            print(f"✅ [Telegram Mirror] {count} ta yangi post kanalga joylandi.", flush=True)
                    except Exception as e:
                        print(f"⚠️ Telegram Mirror xatoligi: {e}", flush=True)


            # 4. Koinot Sari seanslari (Har kuni 07:00 va 19:00)
            for k_slot in self.koinot_schedule:
                k_slot_key = f"{today_str}_koinot_{k_slot}"
                if time_str >= k_slot and self._slot_ready(k_slot_key):
                    print(f"\n🚀 [Avto-Trigger] @koinot_sari {k_slot} seansi vaqti keldi!", flush=True)
                    ok_ig, ok_yt = False, False
                    try:
                        ok_ig = self.publish_koinot_sari_post(k_slot)
                    except Exception as e:
                        print(f"⚠️ @koinot_sari Instagram yuklash xatoligi: {e}", flush=True)
                    try:
                        ok_yt = self.publish_koinot_youtube_post(k_slot)
                    except Exception as e:
                        print(f"⚠️ @koinot_sari YouTube yuklash xatoligi: {e}", flush=True)
                    self._slot_result(k_slot_key, bool(ok_ig or ok_yt))

            # 5. Veritas Cosmica seanslari (o'z jadvali - koinot_schedule'dan mustaqil)
            for v_slot in self.veritas_schedule:
                v_slot_key = f"{today_str}_veritas_{v_slot}"
                if time_str >= v_slot and self._slot_ready(v_slot_key):
                    print(f"\n🪐 [Avto-Trigger] @veritascosmica {v_slot} seansi vaqti keldi!", flush=True)
                    ok_veritas = False
                    try:
                        ok_veritas = self.publish_veritas_youtube_post(v_slot)
                    except Exception as e:
                        print(f"⚠️ @veritascosmica YouTube yuklash xatoligi: {e}", flush=True)
                    self._slot_result(v_slot_key, bool(ok_veritas))

            # 6. @koinotsari tarjima qilingan kosmik karusellar (har kuni 12:00)
            for c_slot in self.carousel_schedule:
                c_slot_key = f"{today_str}_carousel_{c_slot}"
                if time_str >= c_slot and self._slot_ready(c_slot_key):
                    print(f"\n🖼 [Avto-Trigger] @koinotsari karusel {c_slot} seansi vaqti keldi!", flush=True)
                    self._slot_result(c_slot_key, self.publish_koinot_carousel())

            # 7. Haftalik @koinotsari natija hisoboti (har dushanba 10:00, slotlar bo'yicha like/izoh)
            report_key = f"{today_str}_koinot_report"
            if now.weekday() == 0 and time_str >= "10:00" and self._slot_ready(report_key):
                try:
                    from modules.koinot_report import build_report
                    self._notify_admin(build_report(self.koinot_pipeline))
                    self._slot_result(report_key, True)
                except Exception as e:
                    print(f"⚠️ Haftalik hisobot tayyorlanmadi: {e}", flush=True)
                    self._slot_result(report_key, False)

            # 8. UFC Highlights seanslari (Har kuni 07:00 va 20:00)
            for u_slot in self.ufc_schedule:
                u_slot_key = f"{today_str}_ufc_{u_slot}"
                if time_str >= u_slot and self._slot_ready(u_slot_key):
                    print(f"\n🥊 [Avto-Trigger] @ufc_hlights {u_slot} seansi vaqti keldi!", flush=True)
                    ok_ufc = False
                    try:
                        ok_ufc = self.publish_ufc_post(u_slot)
                    except Exception as e:
                        print(f"⚠️ @ufc_hlights Instagram yuklash xatoligi: {e}", flush=True)
                    self._slot_result(u_slot_key, bool(ok_ufc))

            # 9. Instagram reels -> RetroFootball YouTube (tarjimasiz)
            for r_slot in self.ig_repost_schedule:
                r_slot_key = f"{today_str}_repost_{r_slot}"
                if time_str >= r_slot and self._slot_ready(r_slot_key):
                    ok_repost = False
                    try:
                        ok_repost = self.publish_ig_repost(r_slot)
                    except Exception as e:
                        print(f"⚠️ Repost YouTube xatoligi: {e}", flush=True)
                    self._slot_result(r_slot_key, bool(ok_repost))

            # 10. Navbatlarni to'ldirish - sikl OXIRIDA: uzoq/og'ir render (Gemini, Demucs) vaqti kelgan
            # postlarni hech qachon to'sib qo'ymasin (avval 3.5-o'rinda edi va ishga tushganda postlardan oldin bajarilardi)
            if time.time() - self.last_queue_check >= self.queue_check_interval:
                self.last_queue_check = time.time()
                if read_controls().get("retrofootball_enabled", True):  # pauzadagi kanal uchun Gemini'ga pul sarflamaymiz
                    self.ensure_clean_video_queue(min_queue_size=3, refill_count=2)
                self.ensure_koinot_queue()
                self.ensure_ufc_queue()

            time.sleep(30)

if __name__ == "__main__":
    scheduler = DailyScheduler()
    scheduler.run_scheduler_loop()
