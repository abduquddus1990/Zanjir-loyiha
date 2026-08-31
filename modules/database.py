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
            # Ustunlar mavjudligini tekshirish va migratsiya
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
        """Video ilgari qayta ishlanganmi tekshiradi"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM processed_videos WHERE video_id = ?", (video_id,))
            return cursor.fetchone() is not None

    def is_uploaded(self, video_id: str) -> bool:
        """Video ikkala kanalga ham to'liq yuklanganmi tekshiradi"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM processed_videos WHERE video_id = ? AND status = 'uploaded'", (video_id,))
            return cursor.fetchone() is not None

    def add_processed_video(self, video_id: str, title: str, original_url: str, processed_file: str):
        """Yangi qayta ishlangan videoni bazaga kiritadi"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO processed_videos 
                (video_id, title, original_url, processed_file, status, uploaded_youtube, uploaded_instagram, created_at)
                VALUES (?, ?, ?, ?, 'ready', 0, 0, CURRENT_TIMESTAMP)
            """, (video_id, title, original_url, processed_file))
            conn.commit()

    def get_next_for_youtube(self) -> dict | None:
        """YouTube & Telegram ga hali chiqmagan eng birinchi yangi videoni oladi (Premyera)"""
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM processed_videos 
                WHERE (uploaded_youtube = 0 OR uploaded_youtube IS NULL) 
                  AND status != 'uploaded'
                ORDER BY created_at ASC LIMIT 1
            """)
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_next_for_instagram(self) -> dict | None:
        """
        1-Seans oralig'i bilan kechikuvchi navbat:
        Avvalgi seansda YouTubeda chiqqan (uploaded_youtube=1),
        lekin Instagramga hali chiqmagan (uploaded_instagram=0) videoni oladi.
        """
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM processed_videos 
                WHERE uploaded_youtube = 1 
                  AND (uploaded_instagram = 0 OR uploaded_instagram IS NULL)
                ORDER BY uploaded_youtube_at ASC, created_at ASC LIMIT 1
            """)
            row = cursor.fetchone()
            if not row:
                # Agar hali YouTube dan chiqqan navbat bo'lmasa, eng birinchi tayyor videoni oladi
                cursor.execute("""
                    SELECT * FROM processed_videos 
                    WHERE (uploaded_instagram = 0 OR uploaded_instagram IS NULL)
                    ORDER BY created_at ASC LIMIT 1
                """)
                row = cursor.fetchone()
            return dict(row) if row else None

    def mark_youtube_uploaded(self, video_id: str):
        """Videoni YouTube & TG ga joylandi deb belgilaydi"""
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
        """Videoni Instagram & FB ga joylandi deb belgilaydi"""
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
        """Videoni to'liq 'uploaded' deb belgilaydi"""
        self.mark_youtube_uploaded(video_id)
        self.mark_instagram_uploaded(video_id)

    def get_stats(self) -> dict:
        """Baza statistikasini qaytaradi"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM processed_videos")
            total = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM processed_videos WHERE status = 'uploaded'")
            uploaded = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM processed_videos WHERE uploaded_youtube = 0 OR uploaded_instagram = 0")
            in_queue = cursor.fetchone()[0]
            return {"total": total, "completed": uploaded, "in_rotation_queue": in_queue}
