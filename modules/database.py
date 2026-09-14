import os
import json
import sqlite3
from datetime import datetime

class VideoDatabase:
    def __init__(self, db_path="data/shorts_database.db"):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.db_path = db_path if os.path.isabs(db_path) else os.path.join(base_dir, db_path)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _get_connection(self):
        return sqlite3.connect(self.db_path, timeout=30.0)

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS processed_videos (
                    video_id TEXT PRIMARY KEY,
                    title TEXT,
                    original_url TEXT,
                    processed_file TEXT,
                    status TEXT DEFAULT 'ready',
                    uploaded_youtube INTEGER DEFAULT 0,
                    uploaded_instagram INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    uploaded_youtube_at TIMESTAMP,
                    uploaded_instagram_at TIMESTAMP,
                    uploaded_at TIMESTAMP
                )
            """)
            cursor.execute("PRAGMA table_info(processed_videos)")
            cols = [col[1] for col in cursor.fetchall()]
            if "uploaded_youtube" not in cols:
                cursor.execute("ALTER TABLE processed_videos ADD COLUMN uploaded_youtube INTEGER DEFAULT 0")
            if "uploaded_instagram" not in cols:
                cursor.execute("ALTER TABLE processed_videos ADD COLUMN uploaded_instagram INTEGER DEFAULT 0")
            if "uploaded_youtube_at" not in cols:
                cursor.execute("ALTER TABLE processed_videos ADD COLUMN uploaded_youtube_at TIMESTAMP")
            if "uploaded_instagram_at" not in cols:
                cursor.execute("ALTER TABLE processed_videos ADD COLUMN uploaded_instagram_at TIMESTAMP")
            conn.commit()

    def is_processed(self, video_id: str) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM processed_videos WHERE video_id = ?", (video_id,))
            return cursor.fetchone() is not None

    def is_uploaded(self, video_id: str) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM processed_videos WHERE video_id = ? AND status = 'uploaded'", (video_id,))
            return cursor.fetchone() is not None

    def add_processed_video(self, video_id: str, title: str, original_url: str, processed_file: str):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO processed_videos 
                (video_id, title, original_url, processed_file, status, uploaded_youtube, uploaded_instagram, created_at)
                VALUES (?, ?, ?, ?, 'ready', 0, 0, CURRENT_TIMESTAMP)
            """, (video_id, title, original_url, processed_file))
            conn.commit()

    def get_staggered_pair(self) -> tuple[dict | None, dict | None]:
        """
        Barcha platformalarda turli videolarni rotatsiya qilish uchun 2 ta mutlaqo turli videoni tanlaydi:
        - yt_video: YouTube & Telegram premyerasi uchun
        - ig_video: Instagram & Facebook Reels uchun (yt_video dan farq qiluvchi alohida video)
        """
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            # 1. YouTube & TG uchun navbatdagi premyera video
            cursor.execute("""
                SELECT * FROM processed_videos 
                WHERE (uploaded_youtube = 0 OR uploaded_youtube IS NULL) 
                ORDER BY created_at ASC LIMIT 1
            """)
            yt_row = cursor.fetchone()
            yt_video = dict(yt_row) if yt_row else None

            # 2. Instagram & FB uchun navbatdagi video (yt_video bilan bir xil bo'lmagan!)
            exclude_id = yt_video["video_id"] if yt_video else ""
            cursor.execute("""
                SELECT * FROM processed_videos 
                WHERE (uploaded_instagram = 0 OR uploaded_instagram IS NULL)
                  AND video_id != ?
                ORDER BY created_at ASC LIMIT 1
            """, (exclude_id,))
            ig_row = cursor.fetchone()

            if not ig_row and yt_video:
                # Agar faqat 1 dona video qolgan bo'lsa
                ig_row = yt_row

            ig_video = dict(ig_row) if ig_row else None
            return yt_video, ig_video

    def get_next_for_youtube(self) -> dict | None:
        yt_v, _ = self.get_staggered_pair()
        return yt_v

    def get_next_for_instagram(self) -> dict | None:
        _, ig_v = self.get_staggered_pair()
        return ig_v

    def mark_youtube_uploaded(self, video_id: str):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE processed_videos 
                SET uploaded_youtube = 1, uploaded_youtube_at = CURRENT_TIMESTAMP 
                WHERE video_id = ?
            """, (video_id,))
            cursor.execute("""
                UPDATE processed_videos 
                SET status = 'uploaded', uploaded_at = CURRENT_TIMESTAMP 
                WHERE video_id = ? AND uploaded_youtube = 1 AND uploaded_instagram = 1
            """, (video_id,))
            conn.commit()

    def mark_instagram_uploaded(self, video_id: str):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE processed_videos 
                SET uploaded_instagram = 1, uploaded_instagram_at = CURRENT_TIMESTAMP 
                WHERE video_id = ?
            """, (video_id,))
            cursor.execute("""
                UPDATE processed_videos 
                SET status = 'uploaded', uploaded_at = CURRENT_TIMESTAMP 
                WHERE video_id = ? AND uploaded_youtube = 1 AND uploaded_instagram = 1
            """, (video_id,))
            conn.commit()

    def mark_as_uploaded(self, video_id: str):
        self.mark_youtube_uploaded(video_id)
        self.mark_instagram_uploaded(video_id)

    def get_stats(self) -> dict:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM processed_videos")
            total = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM processed_videos WHERE status = 'uploaded'")
            uploaded = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM processed_videos WHERE (uploaded_youtube = 0 OR uploaded_youtube IS NULL)")
            yt_ready = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM processed_videos WHERE uploaded_youtube = 0 OR uploaded_instagram = 0")
            in_queue = cursor.fetchone()[0]
            return {
                "total": total, 
                "completed": uploaded, 
                "ready": yt_ready, 
                "in_rotation_queue": in_queue
            }
