import os
import json
import sqlite3
from datetime import datetime

class VideoDatabase:
    def __init__(self, db_path="data/shorts_database.db"):
        self.db_path = db_path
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
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    uploaded_at TIMESTAMP
                )
            """)
            conn.commit()

    def is_processed(self, video_id: str) -> bool:
        """Video ilgari qayta ishlanganmi tekshiradi"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM processed_videos WHERE video_id = ?", (video_id,))
            return cursor.fetchone() is not None

    def is_uploaded(self, video_id: str) -> bool:
        """Video kanalga yuklanganmi tekshiradi"""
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
                (video_id, title, original_url, processed_file, status, created_at)
                VALUES (?, ?, ?, ?, 'ready', CURRENT_TIMESTAMP)
            """, (video_id, title, original_url, processed_file))
            conn.commit()

    def mark_as_uploaded(self, video_id: str):
        """Videoni 'uploaded' (kanalga joylandi) deb belgilaydi"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE processed_videos 
                SET status = 'uploaded', uploaded_at = CURRENT_TIMESTAMP 
                WHERE video_id = ?
            """, (video_id,))
            conn.commit()

    def get_next_queued_video(self) -> dict | None:
        """Joylashga tayyor navbatdagi videoni oladi"""
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM processed_videos 
                WHERE status = 'ready' 
                ORDER BY created_at ASC LIMIT 1
            """)
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_two_distinct_queued_videos(self) -> list[dict]:
        """2 ta butunlay turli xil navbatdagi videolarni oladi"""
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM processed_videos 
                WHERE status = 'ready' 
                ORDER BY created_at ASC LIMIT 2
            """)
            rows = cursor.fetchall()
            return [dict(r) for r in rows]

    def get_stats(self) -> dict:
        """Baza statistikasini qaytaradi"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM processed_videos")
            total = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM processed_videos WHERE status = 'uploaded'")
            uploaded = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM processed_videos WHERE status = 'ready'")
            ready = cursor.fetchone()[0]
            return {"total": total, "uploaded": uploaded, "ready_in_queue": ready}
