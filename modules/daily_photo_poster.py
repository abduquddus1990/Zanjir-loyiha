import os
import sys
import json
import sqlite3
import requests
from datetime import datetime

class DailyPhotoPoster:
    def __init__(self, config_path="config.json"):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.base_dir = base_dir
        self.config_path = config_path if os.path.isabs(config_path) else os.path.join(base_dir, config_path)
        self.db_path = os.path.join(base_dir, "data", "shorts_database.db")
        self.photos_dir = os.path.join(base_dir, "data", "retro_photos")
        self.config = self._load_config()
        self.bot_token = self.config.get("telegram_bot_token", "")
        self.target_channel = self.config.get("telegram_channel", "@retrofootball_official")
        os.makedirs(self.photos_dir, exist_ok=True)
        self._init_db()

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _init_db(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS daily_retro_photos (
                    filename TEXT PRIMARY KEY,
                    caption TEXT,
                    posted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'posted'
                )
            """)
            conn.commit()

    def is_posted(self, filename: str) -> bool:
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM daily_retro_photos WHERE filename = ?", (filename,))
            return bool(cursor.fetchone())

    def mark_as_posted(self, filename: str, caption: str):
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO daily_retro_photos (filename, caption, posted_at, status)
                VALUES (?, ?, CURRENT_TIMESTAMP, 'posted')
            """, (filename, caption))
            conn.commit()

    def get_next_unposted_photo(self) -> str | None:
        if not os.path.exists(self.photos_dir):
            return None
        all_files = sorted([f for f in os.listdir(self.photos_dir) if f.lower().endswith(('.jpg', '.jpeg', '.png'))])
        for f in all_files:
            if not self.is_posted(f):
                return os.path.join(self.photos_dir, f)
        return None

    def post_daily_photo(self, custom_caption: str = "📸 Futbol tarixidan bir lavha.\n\nSuratdagi futbolchilardan kimni taniysiz? Izohlarda yozing 👇") -> bool:
        photo_path = self.get_next_unposted_photo()
        if not photo_path or not os.path.exists(photo_path):
            print("ℹ️ [Daily Photo] Barcha retro rasmlar e'lon qilib bo'lingan yoki rasm topilmadi.", flush=True)
            return False

        filename = os.path.basename(photo_path)
        fb_page = self.config.get("facebook_page", "https://facebook.com/retrofootballofficial")
        yt_page = self.config.get("youtube_channel", "https://youtube.com/@retrofootball_official")
        ig_page = self.config.get("instagram_account", "https://instagram.com/retrofootball_official")
        tg_page = "https://t.me/retrofootball_official"

        footer = (
            "\n\n🔥 <b>Futbol olamining eng sara va afsonaviy lahzalari!</b>\n\n"
            "<b>Bizni kuzatib boring:</b>\n"
            f"📺 <a href=\"{yt_page}\">YouTube</a> | 📸 <a href=\"{ig_page}\">Instagram</a>\n"
            f"📘 <a href=\"{fb_page}\">Facebook</a> | ✈️ <a href=\"{tg_page}\">Telegram</a>"
        )

        caption = f"{custom_caption}{footer}"

        print(f"📸 [Daily Photo] Yangi rasm kanalga yuklanmoqda ({filename})...", flush=True)
        url = f"https://api.telegram.org/bot{self.bot_token}/sendPhoto"
        try:
            with open(photo_path, "rb") as f:
                data = {
                    "chat_id": self.target_channel,
                    "caption": caption[:1024],
                    "parse_mode": "HTML"
                }
                res = requests.post(url, data=data, files={"photo": f}, timeout=60).json()
                if not res.get("ok"):
                    f.seek(0)
                    data.pop("parse_mode", None)
                    res = requests.post(url, data=data, files={"photo": f}, timeout=60).json()

                if res.get("ok"):
                    self.mark_as_posted(filename, custom_caption)
                    print(f"✅ [Daily Photo] Rasm muvaffaqiyatli kanalga joylandi ({filename})!", flush=True)
                    return True
                else:
                    print(f"⚠️ [Daily Photo] Xatolik: {res}", flush=True)
                    return False
        except Exception as e:
            print(f"⚠️ [Daily Photo] Yuborishda xatolik: {e}", flush=True)
            return False

if __name__ == '__main__':
    poster = DailyPhotoPoster()
    poster.post_daily_photo()
