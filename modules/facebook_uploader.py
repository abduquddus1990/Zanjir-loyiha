import os
import sys
import time
import json
import requests

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class FacebookPageUploader:
    def __init__(self, config_path=None):
        if config_path is None:
            config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json")
        self.config_path = config_path
        self.config = self._load_config()
        self.page_id = self.config.get("facebook_page_id", "")
        self.access_token = self.config.get("facebook_access_token", "") or self.config.get("meta_access_token", "")

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def upload_reel(self, video_public_url: str, caption: str) -> str | None:
        """Facebook Sahifasiga (Page) Reels / Video joylash"""
        if not self.page_id or not self.access_token:
            print("⚠️ Facebook Page ID yoki Access Token sozlanmagan!")
            return None

        print(f"📘 [Facebook Meta API] Video Facebook Reels'ga yuklanmoqda (Page ID: {self.page_id})...")
        url = f"https://graph.facebook.com/v20.0/{self.page_id}/videos"
        data = {
            "file_url": video_public_url,
            "description": caption,
            "access_token": self.access_token
        }

        try:
            res = requests.post(url, data=data, timeout=60).json()
            video_id = res.get("id")
            if video_id:
                print(f"🎉 VIDEO FACEBOOK REELS'GA E'LON QILINDI! (Video ID: {video_id})")
                return video_id
            else:
                print(f"⚠️ Facebook yuklashda xatolik: {res}")
                return None
        except Exception as e:
            print(f"⚠️ Facebook API xatoligi: {e}")
            return None
