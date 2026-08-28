import os
import re
import json
import subprocess
from modules.database import VideoDatabase

class ChannelScraper:
    def __init__(self, db: VideoDatabase = None):
        self.db = db or VideoDatabase()

    def extract_video_id(self, url: str) -> str:
        """YouTube linkidan video ID sini ajratib oladi"""
        patterns = [
            r'shorts/([a-zA-Z0-9_-]+)',
            r'v=([a-zA-Z0-9_-]+)',
            r'youtu\.be/([a-zA-Z0-9_-]+)'
        ]
        for p in patterns:
            match = re.search(p, url)
            if match:
                return match.group(1)
        return url

    def fetch_channel_shorts(self, channel_url: str, limit: int = 20) -> list[dict]:
        """
        Manba kanalidan eng so'nggi roliklarni oladi
        va ilgari yuklanmagan yangilarini ro'yxat qilib qaytaradi.
        """
        if not channel_url.endswith("/shorts"):
            channel_url = channel_url.rstrip("/") + "/shorts"

        print(f"🔍 [Scraper] Manba kanali tekshirilmoqda: {channel_url}")
        cmd = f'yt-dlp --flat-playlist --dump-json --playlist-end {limit} "{channel_url}"'
        
        new_shorts = []
        try:
            res = subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL).decode('utf-8', errors='ignore')
            for line in res.strip().split("\n"):
                if not line.strip():
                    continue
                data = json.loads(line)
                vid_id = data.get("id")
                title = data.get("title", "Retro Football Short")
                short_url = f"https://www.youtube.com/shorts/{vid_id}"

                if not self.db.is_processed(vid_id):
                    new_shorts.append({
                        "id": vid_id,
                        "title": title,
                        "url": short_url
                    })
        except Exception as e:
            print(f"⚠️ Kanalni o'qishda xatolik: {e}")

        print(f"✨ Aniqlangan yangi (qayta ishlanmagan) Shorts soni: {len(new_shorts)}")
        return new_shorts

    def fetch_multiple_channels_shorts(self, channel_urls: list[str], limit_per_channel: int = 10) -> list[dict]:
        """Bir nechta kanallardan yangi roliklarni ommaviy yig'ib beradi"""
        all_new = []
        for ch in channel_urls:
            if ch.strip():
                shorts = self.fetch_channel_shorts(ch.strip(), limit=limit_per_channel)
                all_new.extend(shorts)
        return all_new
