"""
Instagram reels -> RetroFootball YouTube kanali (tarjimasiz, o'zgarishsiz qayta joylash).

- Manba akkauntlar: config.json -> "ig_repost_sources" (standart: ["dark7755__"]);
- Har slotda (config.json -> "ig_repost_schedule", standart 11:00 va 19:00) hali joylanmagan, eng ko'p layk olgan
  reel yuklab olinadi va o'zgarishsiz YouTube Shorts sifatida joylanadi;
- Sarlavha va opisanie manbaning o'z matnidan olinadi (tarjima yo'q, AI xarajati yo'q), opisanieda manba ko'rsatiladi;
- Telegram botda /pause repost va /resume repost bilan boshqariladi.
"""
import os
import re
import sys
import json
import time
import sqlite3
import subprocess

project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_dir not in sys.path:
    sys.path.insert(0, project_dir)

from modules.ytdlp import cmd as ytdlp_cmd

MAX_DURATION = 180  # YouTube Shorts 3 daqiqagacha


class IGRepostYouTube:
    def __init__(self, base_dir=None, youtube_uploader=None):
        self.base_dir = base_dir or project_dir
        self.config = self._load_config()
        self.db_path = os.path.join(self.base_dir, "data", "ig_repost.db")
        self.downloads_dir = os.path.join(self.base_dir, "downloads", "ig_repost")
        self.youtube = youtube_uploader
        os.makedirs(self.downloads_dir, exist_ok=True)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS repost_posts (
                    code TEXT PRIMARY KEY,
                    username TEXT,
                    caption TEXT,
                    likes INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'posted',
                    youtube_id TEXT,
                    posted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def _load_config(self) -> dict:
        path = os.path.join(self.base_dir, "config.json")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    @property
    def sources(self) -> list[str]:
        return [s.strip().lstrip("@").rstrip("/").split("/")[-1]
                for s in self.config.get("ig_repost_sources", ["dark7755__"]) if s.strip()]

    def is_known(self, code: str) -> bool:
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            return conn.execute("SELECT 1 FROM repost_posts WHERE code = ?", (code,)).fetchone() is not None

    def _mark(self, code: str, username: str, caption: str, likes: int, status: str, youtube_id: str = "") -> None:
        with sqlite3.connect(self.db_path, timeout=30.0) as conn:
            conn.execute("""INSERT OR REPLACE INTO repost_posts (code, username, caption, likes, status, youtube_id)
                            VALUES (?, ?, ?, ?, ?, ?)""", (code, username, caption[:5000], likes, status, youtube_id))
            conn.commit()

    # ------------------------------------------------------------------ manba ro'yxati
    def _ig_client(self):
        if not hasattr(self, "_ig"):
            from modules.instagram_direct_uploader import InstagramDirectUploader

            up = InstagramDirectUploader(config_path=os.path.join(self.base_dir, "config.json"),
                                         account_key=self.config.get("koinot_source_reader", "retrofootball"))
            if not up.login():
                raise RuntimeError("Instagram manbalarini o'qish uchun sessiya ochilmadi")
            self._ig = up.client
        return self._ig

    def _list_reels(self, username: str) -> list[dict]:
        """Akkauntning reellari (layk bo'yicha kamayish tartibida); ro'yxat 12 soatga keshlanadi."""
        cache_path = os.path.join(self.base_dir, "data", f"ig_repost_source_{username}.json")
        if os.path.exists(cache_path) and time.time() - os.path.getmtime(cache_path) < 12 * 3600:
            with open(cache_path, encoding="utf-8") as f:
                return json.load(f)
        cl = self._ig_client()
        medias = cl.user_clips_v1(cl.user_id_from_username(username), amount=int(self.config.get("ig_repost_history", 200)))
        items = [{"code": m.code, "duration": m.video_duration or 0, "caption": m.caption_text or "",
                  "likes": m.like_count or 0} for m in medias]
        items.sort(key=lambda it: it["likes"], reverse=True)
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False)
        print(f"📥 @{username}: {len(items)} ta reel ro'yxati yangilandi (repost)", flush=True)
        return items

    def next_candidate(self) -> dict | None:
        for username in self.sources:
            try:
                for it in self._list_reels(username):
                    if 0 < it["duration"] <= MAX_DURATION and not self.is_known(it["code"]):
                        return {**it, "username": username}
            except Exception as e:
                print(f"⚠️ Repost manbasi o'qilmadi (@{username}): {e}", flush=True)
        return None

    # ------------------------------------------------------------------ matnlar
    @staticmethod
    def make_title(caption: str, username: str) -> str:
        """Manba matnining birinchi mazmunli qatori (xeshteg va @belgilarsiz); bo'lmasa - 'Video by @username'."""
        for line in (caption or "").splitlines():
            line = re.sub(r"#\S+", "", line)              # xeshteglar olib tashlanadi
            line = re.sub(r"@([\w.]+)", r"\1", line)      # @ism -> ism (gap buzilmasligi uchun)
            line = re.split(r"(?<=[.!?])\s", line)[0]      # faqat birinchi gap
            line = re.sub(r"\s{2,}", " ", line).strip(" -–—:|")
            if len(line) >= 8:
                return line[:85].rsplit(" ", 1)[0] if len(line) > 85 else line
        return f"Video by @{username}"

    @staticmethod
    def make_description(caption: str, username: str, code: str) -> str:
        source = f"📹 Source: @{username} on Instagram\nhttps://www.instagram.com/reel/{code}/"
        body = (caption or "").strip()
        return f"{body}\n\n{source}" if body else source

    # ------------------------------------------------------------------ nashr
    def download(self, code: str) -> str:
        target = os.path.join(self.downloads_dir, f"{code}.mp4")
        if os.path.exists(target) and os.path.getsize(target) > 100_000:
            return target
        subprocess.run(ytdlp_cmd("-f", "bestvideo+bestaudio/best", "--merge-output-format", "mp4", "-o", target,
                                 f"https://www.instagram.com/reel/{code}/"),
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return target

    def publish_next(self) -> str:
        """Bitta reelni YouTube'ga joylaydi. Qaytaradi: YouTube video ID, navbat bo'sh bo'lsa '' (xatoda istisno)."""
        cand = self.next_candidate()
        if not cand:
            return ""
        code, username = cand["code"], cand["username"]
        try:
            path = self.download(code)
        except Exception as e:
            # Yuklab bo'lmaydigan reel (o'chirilgan/yopiq) har safar qayta urinilmasin
            self._mark(code, username, cand["caption"], cand["likes"], "failed")
            raise RuntimeError(f"Reel yuklab olinmadi ({code}): {e}")
        title = self.make_title(cand["caption"], username)
        description = self.make_description(cand["caption"], username, code)
        yt_id = self.youtube.upload_short(path, title, description, tags=[username], channel_type="repost")
        if not yt_id:
            raise RuntimeError("YouTube yuklash natija qaytarmadi")
        self._mark(code, username, cand["caption"], cand["likes"], "posted", yt_id)
        try:
            os.remove(path)  # joy tejash - video YouTube'da
        except OSError:
            pass
        return yt_id
